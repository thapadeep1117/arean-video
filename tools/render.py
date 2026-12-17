#!/usr/bin/env python3
"""
Renders the "क्या होता अगर… / रुद्र तांडव" vertical Short to raw RGB frames on
stdout, piped into ffmpeg by build.sh. All text layers are pre-rasterised once
and only blended per frame, so the hot loop is crop+resize+mask-composite.

Layers, bottom to top:
  Ken Burns painting (per scene, eased zoom/pan, 0.9s crossfades)
  -> vignette + film grain
  -> Hindi captions (Tiro Devanagari Hindi, karaoke highlight)
  -> scene titles (Rozha One) at the top of each scene
  -> intro title card, outro "ॐ नमः शिवाय" + subscribe card
  -> progress bar along the bottom edge
"""

from __future__ import annotations

import argparse
import math
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import timeline as T
from align import align
from harftext import Face, RichText, composite_into

W, H, FPS = T.W, T.H, T.FPS
SUPER = 2                     # supersample factor for motion crops
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART_DIR = os.path.join(ROOT, "assets", "art")
FONT_DIR = os.path.join(ROOT, "assets", "fonts")

# Font roles (see README): titles, subtitles, small text.
FONT_TITLE = os.path.join(FONT_DIR, "RozhaOne-Regular.ttf")
FONT_SUBTITLE = os.path.join(FONT_DIR, "TiroDevanagariHindi-Regular.ttf")
FONT_SMALL_BOLD = os.path.join(FONT_DIR, "NotoSansDevanagari-Bold.ttf")
FONT_SMALL_SEMI = os.path.join(FONT_DIR, "NotoSansDevanagari-SemiBold.ttf")

SAFFRON = (255, 184, 56)
GOLD_TEXT = (255, 214, 120)
CREAM = (255, 236, 205)
WHITE = (255, 255, 255)


# --------------------------------------------------------------------- art
class Art:
    """A source painting pre-scaled so motion crops never have to upscale."""

    def __init__(self, name: str, zoom: float):
        path = os.path.join(ART_DIR, name)
        im = Image.open(path).convert("RGB")
        need_h = H * (1.0 + zoom + 0.02)
        need_w = W * (1.0 + zoom + 0.02)
        s = max(need_w / im.width, need_h / im.height) * 1.02
        self.im = im.resize((int(math.ceil(im.width * s)), int(math.ceil(im.height * s))),
                            Image.LANCZOS)
        self.name = name


def crop_frame(art: Art, z: float, ox: float, oy: float) -> Image.Image:
    """z: 1.0 = framed for 9:16. ox/oy in [-1,1] pan within the spare margin."""
    im = art.im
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
    top = np.clip((1.0 - yy / (H * 0.14)), 0, 1) ** 1.3
    bot = np.clip((yy - H * 0.55) / (H * 0.45), 0, 1) ** 1.7
    band = np.maximum(top * 0.55, bot * 0.80)
    m = np.maximum(radial * 0.55, band)
    return np.clip(m, 0, 1).astype(np.float32)


def apply_vignette(frame: np.ndarray, vig: np.ndarray) -> np.ndarray:
    return frame * (1.0 - vig[..., None] * 0.78)


def grain_and_flicker(frame: np.ndarray, t: float, rng: np.random.Generator) -> np.ndarray:
    n = rng.normal(0.0, 1.5, size=(H // 2, W // 2, 1)).astype(np.float32)
    n = np.repeat(np.repeat(n, 2, axis=0), 2, axis=1)[:H, :W]
    frame = frame + n
    fl = 1.0 + 0.008 * math.sin(t * 7.3) + 0.005 * math.sin(t * 17.1 + 1.2)
    return frame * fl


def to_np(img: Image.Image) -> np.ndarray:
    return np.asarray(img, dtype=np.float32)


# ---------------------------------------------------------------- captions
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
            chosen = rt
        self.rt = chosen
        a, rgb, _w, _asc = chosen.render(bold_px=2.0)
        self.alpha, self.rgb = a, rgb
        self.h, self.w = a.shape
        self.x = int(W / 2 - self.w / 2)
        self.y = int(bottom_y - self.h)


def build_caption_cards(fonts, min_dur=0.72, merge_below=0.46):
    """One card per authored caption line, timed inside its sentence."""
    from align import aksharas
    sentence_times, _ = align(T.SENTENCES, T.SPEECH_START, T.SPEECH_END,
                              [a for a, b in T.PAUSES])
    cards = []
    for si, sent in enumerate(T.SENTENCES):
        st, en = sentence_times[si]
        span = en - st
        parts = [[txt] for txt, _ in sent]
        weights = [aksharas(txt) for txt, _ in sent]

        while len(parts) > 1 and span / len(parts) < merge_below:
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


# ---------------------------------------------------------------- scenes
MAX_HOLD = 6.0        # no painting stays still longer than this
MIN_PIECE = 2.0


def plan_shots(sentence_times, total):
    """Turn the scene list into cuts on real sentence boundaries.

    A scene runs from its first sentence to the next scene's first sentence.
    Scenes longer than MAX_HOLD are split into fresh cuts: the cut points snap
    to sentence boundaries when one is close, and each piece gets a different
    camera move on the same painting so the split still reads as a new shot.
    """
    starts = [0.0] + [sentence_times[s[0]][0] for s in T.SCENES[1:]]
    bounds = sorted({round(x[0], 3) for x in sentence_times} |
                    {round(x[1], 3) for x in sentence_times})
    pieces = []
    for i, (sidx, name, motion, amt, title) in enumerate(T.SCENES):
        s0 = starts[i]
        s1 = starts[i + 1] if i + 1 < len(T.SCENES) else total
        dur = s1 - s0
        n = max(1, int(math.ceil(dur / MAX_HOLD)))
        cuts = [s0]
        for k in range(1, n):
            target = s0 + dur * k / n
            near = [b for b in bounds
                    if abs(b - target) <= 0.9 and cuts[-1] + MIN_PIECE <= b <= s1 - MIN_PIECE]
            cuts.append(min(near, key=lambda b: abs(b - target)) if near else target)
        cuts.append(s1)
        prev_motion = None
        for j in range(len(cuts) - 1):
            if j == 0:
                mo = motion
            else:
                mo = next(m for m in (T.SPLIT_MOTIONS[(j + k) % 4] for k in range(4))
                          if m != prev_motion)
            prev_motion = mo
            pieces.append(dict(start=cuts[j], end=cuts[j + 1], name=name, motion=mo,
                               amt=amt, title=title if j == 0 else None,
                               scene_start=(j == 0)))
    pieces[0]["start"] = 0.0
    pieces[-1]["end"] = total
    for i in range(len(pieces) - 1):
        pieces[i]["end"] = pieces[i + 1]["start"]
    return pieces


def motion_at(motion, amt, p):
    """p in 0..1 -> (zoom, ox, oy). Slow, eased, always in motion."""
    e = 0.5 - 0.5 * math.cos(math.pi * p)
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


# ------------------------------------------------------------- card helpers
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


def tight_card(card: Image.Image):
    """Crop a full-frame RGBA card to its painted area: (x0, y0, float RGBA array)."""
    bbox = card.getbbox()
    x0, y0, x1, y1 = bbox
    return x0, y0, np.asarray(card.crop(bbox), np.float32)


def build_lockup(face_main, text_main, rgb_main, face_sub, text_sub, y_center):
    """Title lockup with a dark scrim and warm glow: main line + optional sub line."""
    brand = RichText(face_main, text_main, [(0, len(text_main), rgb_main)])
    a, c, _w, _h = brand.render(bold_px=3.0)
    cx, cy = W // 2, int(H * y_center)

    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    scrim_r = int(max(a.shape[1], 700) * 0.95)
    scrim = radial_glow(scrim_r, (8, 5, 3), strength=0.80, falloff=1.5)
    card.alpha_composite(scrim, (cx - scrim_r, cy - scrim_r + a.shape[0] // 3))
    glow = radial_glow(int(a.shape[1] * 0.75), (255, 150, 40), strength=0.34, falloff=2.4)
    gr = glow.width // 2
    card.alpha_composite(glow, (cx - gr, cy - gr))

    card = composite_into(card, a, c, cx, cy - a.shape[0] // 2,
                          shadow=(0.85, 0, 12), glow=((255, 170, 60), 0.45))
    if text_sub:
        sub = RichText(face_sub, text_sub, [(0, len(text_sub), CREAM)])
        a2, c2, _w2, _h2 = sub.render(bold_px=1.6)
        card = composite_into(card, a2, c2, cx, cy + a.shape[0] // 2 + 6,
                              shadow=(0.8, 0, 8))
    return tight_card(card)


def build_scene_title(face, text, top_y=330):
    """Hindi scene title at the top of the frame (Rozha One), soft shadow only."""
    rt = RichText(face, text, [(0, len(text), GOLD_TEXT)])
    a, c, _w, _h = rt.render(bold_px=2.5)
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    card = composite_into(card, a, c, W // 2, top_y, shadow=(0.9, 0, 10),
                          glow=((255, 150, 40), 0.30))
    return tight_card(card)


def blend_card(frame, card, k):
    """Alpha-blend a tight card (x0, y0, RGBA array) at opacity k onto the frame."""
    x0, y0, arr = card
    if k <= 0:
        return
    h, w = arr.shape[:2]
    x1, y1 = min(W, x0 + w), min(H, y0 + h)
    x0c, y0c = max(0, x0), max(0, y0)
    if x1 <= x0c or y1 <= y0c:
        return
    src = arr[y0c - y0:y1 - y0, x0c - x0:x1 - x0] * k
    a = src[..., 3:4] / 255.0
    reg = frame[y0c:y1, x0c:x1]
    reg[:] = reg * (1 - a) + src[..., :3] * a


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def draw_progress(frame, t):
    bar_h = 10
    frac = min(1.0, max(0.0, t / T.DURATION))
    fill = int(round(W * frac))
    frame[H - bar_h:H, :, :] *= 0.35
    frame[H - bar_h:H, :fill, :] = np.array(SAFFRON, np.float32)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="-", help="raw rgb24 output path or -")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=T.DURATION)
    args = ap.parse_args()

    rng = np.random.default_rng(7)
    out = sys.stdout.buffer if args.out == "-" else open(args.out, "wb")

    fonts = [Face(FONT_SUBTITLE, sz) for sz in (CAPTION_FONT, 86, 76, 68)]
    face_title = Face(FONT_TITLE, 124)
    face_brand = Face(FONT_TITLE, 180)
    face_sub = Face(FONT_SMALL_SEMI, 52)

    cards, sentence_times = build_caption_cards(fonts)
    shots = plan_shots(sentence_times, T.DURATION)

    intro = build_lockup(face_brand, T.BRAND, GOLD_TEXT, face_sub, T.SUBTITLE, 0.36)
    cta_start = sentence_times[21][0]
    cta = build_lockup(face_brand, T.OUTRO_BRAND, SAFFRON, face_sub, T.OUTRO_SUB, 0.40)
    titles = [(s["start"], build_scene_title(face_title, s["title"]))
              for s in shots if s["title"]]

    zooms = {}
    for s in shots:
        zooms[s["name"]] = max(zooms.get(s["name"], 0.0), s["amt"])
    arts = {name: Art(name, z) for name, z in zooms.items()}
    vig = build_vignette()

    try:
        _render(args, out, rng, cards, shots, arts, vig, intro, cta, cta_start,
                titles, sentence_times)
    except BrokenPipeError:
        pass


def _render(args, out, rng, cards, shots, arts, vig, intro, cta, cta_start,
            titles, sentence_times):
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
        frame = to_np(crop_frame(arts[seg["name"]], z, ox, oy))

        # crossfade every cut (0.9s): previous piece settles into the new one
        cut_in = t - seg["start"]
        if cut_in < T.CROSSFADE and si > 0:
            prev = shots[si - 1]
            pz, pox, poy = motion_at(prev["motion"], prev["amt"], 1.0)
            pimg = to_np(crop_frame(arts[prev["name"]], pz, pox, poy))
            k = smooth(cut_in / T.CROSSFADE)
            frame = pimg * (1 - k) + frame * k

        frame = apply_vignette(frame, vig)
        frame = grain_and_flicker(frame, t, rng)

        # captions: one line at a time, rising in and out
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
                        sub = a[y0 - y:y1 - y, x0 - x:x1 - x0] * m
                        col = rgb[y0 - y:y1 - y, x0 - x:x1 - x0]
                        reg = frame[y0:y1, x0:x1]
                        reg *= (1 - sub[..., None])
                        reg += col * sub[..., None]
                break

        # scene titles: fade in 0.35s, hold, fade out 0.5s
        for t0, card in titles:
            if t0 - 0.01 <= t <= t0 + 3.2:
                k = smooth((t - t0) / 0.35) * smooth((t0 + 3.2 - t) / 0.5)
                blend_card(frame, card, k)
                break

        # intro title card over the opening seconds
        if t <= 3.2:
            k = smooth(t / 0.45) * smooth((3.2 - t) / 0.5)
            blend_card(frame, intro, k)

        # outro: ॐ नमः शिवाय + subscribe card from the CTA sentence onwards
        if t >= cta_start:
            blend_card(frame, cta, smooth((t - cta_start) / 0.6))

        draw_progress(frame, t)

        np.clip(frame, 0, 255, out=frame)
        out.write(frame.astype(np.uint8).tobytes())
        if args.out == "-" and f % 60 == 0:
            print(f"frame {f}/{n1}", file=sys.stderr, flush=True)

    if args.out != "-":
        out.close()


if __name__ == "__main__":
    main()
