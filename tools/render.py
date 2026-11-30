#!/usr/bin/env python3
"""
Renders the Barbarik / Shyam vertical Short to raw RGB frames on stdout,
piped into ffmpeg by build.sh. All text layers are pre-rasterised once and
only blended per frame, so the hot loop is crop+resize+mask-composite.
"""

from __future__ import annotations

import argparse
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import timeline as T
from align import align
from harftext import Face, RichText, build_block

W, H, FPS = T.W, T.H, T.FPS
SUPER = 2                     # supersample factor for motion crops
ART_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "assets", "art")
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "fonts")

WHITE = (255, 255, 255)
SAFFRON = (255, 184, 56)


# --------------------------------------------------------------------------- art
class Art:
    """A source painting pre-scaled so motion crops never have to upscale."""

    def __init__(self, name: str, zoom: float):
        path = os.path.join(ART_DIR, name)
        im = Image.open(path).convert("RGB")
        # Scale so that even at the biggest zoom-in the crop is >= 1080x1920
        need_h = H * (1.0 + zoom + 0.02)
        need_w = W * (1.0 + zoom + 0.02)
        s = max(need_w / im.width, need_h / im.height) * 1.02
        self.im = im.resize((int(math.ceil(im.width * s)), int(math.ceil(im.height * s))),
                            Image.LANCZOS)
        self.name = name


def crop_frame(art: Art, z: float, ox: float, oy: float) -> Image.Image:
    """z: 1.0 = framed for 9:16. ox/oy in [-1,1] pan within the spare margin."""
    im = art.im
    base_w = H * W / H                          # = W at z=1 for a 9:16 art
    cw = min(im.width, int((W / z) * (im.height / im.height)))
    # crop width from zoom against the full art width, keeping 9:16 shape
    cw = min(im.width, int(im.width / z))
    ch = min(im.height, int(cw * H / W))
    if ch > im.height:
        ch = im.height
        cw = int(ch * W / H)
    spare_x = im.width - cw
    spare_y = im.height - ch
    x = int((spare_x / 2) + ox * (spare_x / 2))
    y = int((spare_y / 2) + oy * (spare_y / 2))
    x = max(0, min(im.width - cw, x))
    y = max(0, min(im.height - ch, y))
    return im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR)


# ------------------------------------------------------------------ overlays
def build_vignette() -> np.ndarray:
    """Darkened top and bottom bands + radial falloff, as a float mask 0..1."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * 0.5, H * 0.46
    r = np.sqrt(((xx - cx) / (W * 0.72)) ** 2 + ((yy - cy) / (H * 0.62)) ** 2)
    radial = np.clip((r - 0.55) / 0.75, 0, 1) ** 1.5

    top = np.clip((yy - 0) / (H * 0.16), 0, 1) ** 1.4
    top = 1.0 - top                                  # strong at very top
    top = np.clip((1.0 - yy / (H * 0.14)), 0, 1) ** 1.3
    bot = np.clip((yy - H * 0.55) / (H * 0.45), 0, 1) ** 1.7
    band = np.maximum(top * 0.55, bot * 0.80)
    m = np.maximum(radial * 0.55, band)
    return np.clip(m, 0, 1).astype(np.float32)


def to_np(img: Image.Image) -> np.ndarray:
    return np.asarray(img, dtype=np.float32)


def apply_vignette(frame: np.ndarray, vig: np.ndarray) -> np.ndarray:
    # darken toward 22% brightness at the strongest points
    f = frame * (1.0 - vig[..., None] * 0.78)
    return f


def grain_and_flicker(frame: np.ndarray, t: float, rng: np.random.Generator) -> np.ndarray:
    # very subtle film grain (kept low: grain is expensive to encode and
    # reads as mosquito noise on a phone at 1080x1920)
    n = rng.normal(0.0, 1.5, size=(H // 2, W // 2, 1)).astype(np.float32)
    n = np.repeat(np.repeat(n, 2, axis=0), 2, axis=1)[:H, :W]
    frame = frame + n
    # warm "lamp" flicker on the whole frame
    fl = 1.0 + 0.008 * math.sin(t * 7.3) + 0.005 * math.sin(t * 17.1 + 1.2)
    return frame * fl


# ---------------------------------------------------------------- caption layer
CAPTION_MAX_W = 950          # px; keeps a line inside the 9:16 safe area
CAPTION_FONT = 96

SPAN_WHITE = (255, 255, 255)
SPAN_SAFFRON = (255, 184, 56)


def markup_to_rich(face, text, base=SPAN_WHITE):
    """'^word' -> saffron word. Returns a RichText plus its clean string."""
    spans, clean, idx = [], [], 0
    for word in text.split(" "):
        hi = word.startswith("^")
        w = word[1:] if hi else word
        start = idx
        clean.append(w)
        idx += len(w) + 1
        spans.append((start, start + len(w), SPAN_SAFFRON if hi else base))
    return RichText(face, " ".join(clean), spans), " ".join(clean)


class LineCard:
    """A single caption line, pre-rendered at the largest size that fits."""

    def __init__(self, fonts, text, bottom_y=T.CAPTION_BOTTOM):
        self.text = text
        chosen = None
        for face in fonts:
            rt, clean = markup_to_rich(face, text)
            if rt.width() <= CAPTION_MAX_W:
                chosen = rt
                break
        if chosen is None:
            chosen = rt                      # smallest face, accept overflow
        self.rt = chosen
        a, rgb, _w, _asc = chosen.render(bold_px=2.4)
        self.alpha, self.rgb = a, rgb
        self.h, self.w = a.shape
        self.x = int(W / 2 - self.w / 2)
        self.y = int(bottom_y - self.h)


def build_caption_cards(fonts, min_dur=0.72, merge_below=0.46):
    """One card per authored caption line, timed inside its sentence.

    Durations follow akshara weight, then are nudged (iteratively) so no card
    is on screen for less than `merge_below` seconds. Lines that still cannot
    fit are merged with a neighbour, and only inside their own sentence.
    """
    from align import aksharas
    sentence_times, _ = align(T.SENTENCES, T.SPEECH_START, T.SPEECH_END,
                              [a for a, b in T.PAUSES])
    cards = []
    for si, sent in enumerate(T.SENTENCES):
        st, en = sentence_times[si]
        span = en - st
        parts = [[txt] for txt, _ in sent]
        weights = [aksharas(txt) for txt, _ in sent]

        # collapse lines that even at best share would get < merge_below seconds
        while len(parts) > 1 and span / len(parts) < merge_below:
            # merge the two shortest neighbours
            durs = [weights[i] / sum(weights) * span for i in range(len(weights))]
            j = durs.index(min(durs))
            k = j + 1 if j + 1 < len(parts) else j - 1
            lo, hi = min(j, k), max(j, k)
            parts[lo][0] = parts[lo][0] + " " + parts[hi][0]
            weights[lo] += weights[hi]
            parts.pop(hi)
            weights.pop(hi)

        tot = sum(weights) or 1.0
        durs = [w / tot * span for w in weights]
        # raise anything under min_dur by pulling time from the longest line
        for _ in range(200):
            short = [i for i, d in enumerate(durs) if d < min_dur]
            if not short:
                break
            i = short[0]
            need = min_dur - durs[i]
            donor = max(range(len(durs)), key=lambda j: durs[j])
            if donor == i or durs[donor] - need < min_dur:
                break
            durs[i] += need
            durs[donor] -= need

        acc = st
        for (txt,), d in zip(parts, durs):
            cards.append({"start": acc, "end": acc + d,
                          "card": LineCard(fonts, txt), "sent": si})
            acc += d
    return cards, sentence_times


# ---------------------------------------------------------------- scene layer
def plan_shots(fps, total_frames, sentence_times, max_hold=6.0, min_piece=2.0):
    """Turn the beat list into actual cuts.

    Every beat longer than `max_hold` is split so no card sits longer than that:
    first on the real sentence boundaries inside it (so cuts land on pauses),
    then, if still too long, on evenly spaced points. Each piece gets a fresh
    image or a different camera move so a split always reads as a new shot.
    """
    bounds = sorted({round(x[0], 3) for x in sentence_times} |
                    {round(x[1], 3) for x in sentence_times} | {0.0})
    segs = [dict(start=s0, end=s1, name=n, motion=m, amt=a, beat=b)
            for (s0, s1, n, m, a, b) in T.SHOTS]

    out = []
    for seg in segs:
        dur = seg["end"] - seg["start"]
        pieces = []
        if dur > max_hold:
            inner = [b for b in bounds if seg["start"] + min_piece < b < seg["end"] - min_piece]
            pieces = [seg["start"]] + inner + [seg["end"]]
            # still too long somewhere? add evenly spaced cuts
            refined = [pieces[0]]
            for nxt in pieces[1:]:
                span = nxt - refined[-1]
                k = int(math.ceil(span / max_hold))
                if k > 1:
                    for j in range(1, k):
                        refined.append(refined[-1] + span / k)
                        if refined[-1] >= nxt - min_piece:
                            refined.pop()
                            break
                refined.append(nxt)
            pieces = refined
        else:
            pieces = [seg["start"], seg["end"]]

        alts = T.SPLIT_ALTERNATES.get(seg["name"], [(seg["name"], seg["motion"])])
        used = [(seg["name"], seg["motion"])]
        for i in range(len(pieces) - 1):
            if i == 0:
                name, motion = seg["name"], seg["motion"]
            else:
                # rotate through the alternates, skipping anything identical
                # to the previous piece so every split really looks new
                pick = None
                for cand in alts + [(seg["name"], seg["motion"])] * 3:
                    if cand != used[-1]:
                        pick = cand
                        break
                name, motion = pick or (seg["name"], "panleft")
            used.append((name, motion))
            out.append(dict(start=pieces[i], end=pieces[i + 1], name=name,
                            motion=motion, amt=seg["amt"], beat=seg["beat"]))

    out.sort(key=lambda x: x["start"])
    total = total_frames / fps
    out[0]["start"] = 0.0
    out[-1]["end"] = total
    for i in range(len(out) - 1):
        out[i]["end"] = out[i + 1]["start"]
    return out


def motion_at(motion, amt, p):
    """p in 0..1 -> (zoom, ox, oy). Slow, eased, always in motion."""
    e = 0.5 - 0.5 * math.cos(math.pi * p)          # ease in/out
    if motion == "zoomin":
        return (1.0 + amt * e, 0.0, 0.0)
    if motion == "zoomout":
        return (1.0 + amt * (1 - e), 0.0, 0.0)
    if motion == "panleft":
        return (1.0 + amt * 0.55, (0.55 - 1.10 * e), 0.0)
    if motion == "panright":
        return (1.0 + amt * 0.55, (-0.55 + 1.10 * e), 0.0)
    if motion == "panup":
        return (1.0 + amt * 0.55, 0.0, (0.5 - e))
    return (1.0 + amt * 0.55, 0.0, (-0.5 + e))


# ------------------------------------------------------------------ CTA card
def radial_glow(radius: int, color, strength: float = 1.0,
                falloff: float = 2.1) -> Image.Image:
    """Soft circular glow with a smooth radial falloff (no visible edges)."""
    yy, xx = np.mgrid[0:radius * 2, 0:radius * 2].astype(np.float32)
    r = np.sqrt((xx - radius) ** 2 + (yy - radius) ** 2) / radius
    a = np.clip(1.0 - r, 0, 1) ** falloff * strength
    layer = np.zeros((radius * 2, radius * 2, 4), np.uint8)
    layer[..., 0] = color[0]
    layer[..., 1] = color[1]
    layer[..., 2] = color[2]
    layer[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(layer, "RGBA")


def build_title_card(face_brand, face_sub, y_center=0.42, scale=1.0):
    """The 'श्याम / हारे का सहारा' lockup, reused for the opening and the CTA."""
    from harftext import composite_into
    brand = RichText(face_brand, T.BRAND, [(0, len(T.BRAND), (255, 214, 120))])
    a, c, _w, _h = brand.render(bold_px=3.0)
    cx, cy = W // 2, int(H * y_center)

    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # soft dark scrim so the type reads over any artwork
    scrim_r = int(max(a.shape[1], 700) * 0.95 * scale)
    scrim = radial_glow(scrim_r, (8, 5, 3), strength=0.80, falloff=1.5)
    card.alpha_composite(scrim, (cx - scrim_r, cy - scrim_r + a.shape[0] // 3))
    glow = radial_glow(int(a.shape[1] * 0.75), (255, 150, 40), strength=0.34, falloff=2.4)
    gr = glow.width // 2
    card.alpha_composite(glow, (cx - gr, cy - gr))

    card = composite_into(card, a, c, cx, cy - a.shape[0] // 2,
                          shadow=(0.85, 0, 12), glow=((255, 170, 60), 0.45))
    sub = RichText(face_sub, T.SUBTITLE,
                   [(0, len(T.SUBTITLE), (255, 236, 205))])
    a2, c2, _w2, _h2 = sub.render(bold_px=1.6)
    card = composite_into(card, a2, c2, cx, cy + a.shape[0] // 2 + 6,
                          shadow=(0.8, 0, 8))
    return card


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="-", help="raw rgb24 output path or -")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=T.DURATION)
    args = ap.parse_args()

    rng = np.random.default_rng(7)
    out = sys.stdout.buffer if args.out == "-" else open(args.out, "wb")

    fonts = [Face(os.path.join(FONT_DIR, "NotoSansDevanagari-Bold.ttf"), sz)
             for sz in (CAPTION_FONT, 86, 76, 68)]
    face_brand = Face(os.path.join(FONT_DIR, "NotoSerifDevanagari-Bold.ttf"), 210)
    face_sub = Face(os.path.join(FONT_DIR, "NotoSansDevanagari-SemiBold.ttf"), 52)

    cards, sentence_times = build_caption_cards(fonts)
    cta = build_title_card(face_brand, face_sub, y_center=0.40)
    cta_a = np.asarray(cta, np.float32)
    intro = build_title_card(face_brand, face_sub, y_center=0.34)
    intro_a = np.asarray(intro, np.float32)

    shots = plan_shots(FPS, int(round(T.DURATION * FPS)), sentence_times)
    arts = {}
    for s in shots:
        if s["name"] not in arts:
            arts[s["name"]] = Art(s["name"], s["amt"])
    vig = build_vignette()

    try:
        _render(args, out, rng, cards, shots, arts, vig, cta_a, intro_a, face_brand, face_sub)
    except BrokenPipeError:
        pass


def _render(args, out, rng, cards, shots, arts, vig, cta_a, intro_a, face_brand, face_sub):
    n0 = int(round(args.start * FPS))
    n1 = int(round(args.end * FPS))
    si = 0
    total = len(shots)
    for f in range(n0, n1):
        t = f / FPS
        while si < total - 1 and t >= shots[si]["end"]:
            si += 1
        seg = shots[si]
        dur = max(seg["end"] - seg["start"], 0.001)
        p = min(1.0, max(0.0, (t - seg["start"]) / dur))
        z, ox, oy = motion_at(seg["motion"], seg["amt"], p)
        img = crop_frame(arts[seg["name"]], z, ox, oy)
        frame = to_np(img)

        # cross-fade the first 0.28s of each cut to hide hard seams
        cut_in = t - seg["start"]
        if cut_in < 0.30 and seg is not shots[0]:
            prev = shots[max(0, si - 1)]
            pdur = max(prev["end"] - prev["start"], 0.001)
            pz, pox, poy = motion_at(prev["motion"], prev["amt"], 1.0)
            pimg = to_np(crop_frame(arts[prev["name"]], pz, pox, poy))
            k = cut_in / 0.30
            frame = pimg * (1 - k) + frame * k

        frame = apply_vignette(frame, vig)
        frame = grain_and_flicker(frame, t, rng)

        # caption card
        for c in cards:
            if c["start"] - 0.05 <= t <= c["end"] + 0.09:
                card = c["card"]
                a, rgb = card.alpha, card.rgb
                if t < c["start"] + 0.09:
                    m = max(0.0, (t - (c["start"] - 0.05)) / 0.14)
                elif t > c["end"] - 0.02:
                    m = max(0.0, (c["end"] + 0.09 - t) / 0.11)
                else:
                    m = 1.0
                if m > 0:
                    rise = (1.0 - m) * 12.0
                    x, y = card.x, int(card.y + rise)
                    h, w = a.shape
                    x0, y0 = max(0, x), max(0, y)
                    x1, y1 = min(W, x + w), min(H, y + h)
                    if x1 > x0 and y1 > y0:
                        sub = a[y0 - y:y1 - y, x0 - x:x1 - x] * m
                        col = rgb[y0 - y:y1 - y, x0 - x:x1 - x]
                        reg = frame[y0:y1, x0:x1]
                        reg *= (1 - sub[..., None])
                        reg += col * sub[..., None]
                break

        # opening title lockup
        if 0.20 <= t <= T.SPEECH_START - 0.05:
            k = min(1.0, max(0.0, (t - 0.20) / 0.45))
            if t > T.SPEECH_START - 0.35:
                k = min(k, max(0.0, (T.SPEECH_START - 0.05 - t) / 0.30))
            k = k * k * (3 - 2 * k)
            src = intro_a * k
            frame = frame * (1 - src[..., 3:4] / 255.0) + src[..., :3] * (src[..., 3:4] / 255.0)

        # CTA card at the tail
        ct = 101.55
        if t >= ct:
            k = min(1.0, max(0.0, (t - ct) / 0.60))
            k = k * k * (3 - 2 * k)
            src = cta_a * k
            frame = frame * (1 - src[..., 3:4] / 255.0) + src[..., :3] * (src[..., 3:4] / 255.0)

        np.clip(frame, 0, 255, out=frame)
        out.write(frame.astype(np.uint8).tobytes())
        if args.out == "-" and f % 60 == 0:
            print(f"frame {f}/{n1}", file=sys.stderr, flush=True)

    if args.out != "-":
        out.close()


if __name__ == "__main__":
    main()
