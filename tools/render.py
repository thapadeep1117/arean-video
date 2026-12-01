#!/usr/bin/env python3
"""
Renders the Hanuman ("अपनी शक्ति पहचानो") vertical video (1080x1920 @ 30fps)
to raw RGB24 frames on stdout, piped into ffmpeg by build.sh.

Uses C-accelerated Pillow compositing + pre-rasterised HarfBuzz Devanagari
caption cards (with soft drop-shadow & warm devotional glow) so 6,645 full-HD
frames render in well under a minute.
"""

from __future__ import annotations

import argparse
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageEnhance

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import timeline as T
from align import aksharas, align
from harftext import Face, RichText, composite_into

W, H, FPS = T.W, T.H, T.FPS
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART_DIR = os.path.join(ROOT_DIR, "assets", "art_hanuman")
FONT_DIR = os.path.join(ROOT_DIR, "assets", "fonts")

SPAN_WHITE = (255, 255, 255)
SPAN_SAFFRON = (255, 188, 58)

CAPTION_MAX_W = 960
CAPTION_FONT = 92


# --------------------------------------------------------------------------- art
class Art:
    """A source painting pre-scaled (with subtle parchment micro-texture) so crops never upscale."""

    def __init__(self, name: str, zoom: float, rng: np.random.Generator):
        path = os.path.join(ART_DIR, name)
        im = Image.open(path).convert("RGB")
        need_h = H * (1.0 + zoom + 0.04)
        need_w = W * (1.0 + zoom + 0.04)
        s = max(need_w / im.width, need_h / im.height) * 1.02
        nw, nh = int(math.ceil(im.width * s)), int(math.ceil(im.height * s))
        im = im.resize((nw, nh), Image.LANCZOS)
        # Bake ultra-subtle hand-painted canvas grain onto the painting itself so
        # it moves naturally with the camera and compresses cleanly in H.264
        arr = np.asarray(im, np.float32)
        g = rng.normal(0.0, 1.1, size=(nh // 2 + 1, nw // 2 + 1, 1)).astype(np.float32)
        g = np.repeat(np.repeat(g, 2, axis=0), 2, axis=1)[:nh, :nw]
        arr = np.clip(arr + g, 0, 255).astype(np.uint8)
        self.im = Image.fromarray(arr, "RGB")
        self.name = name


def crop_frame(art: Art, z: float, ox: float, oy: float) -> Image.Image:
    """z >= 1.0 zoom factor; ox/oy in [-1, 1] pan within spare margin."""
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
def build_vignette_mask() -> tuple[Image.Image, Image.Image]:
    """Returns (keep_mask_L, dark_bg_RGB) for fast C-level Image.composite."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * 0.5, H * 0.45
    r = np.sqrt(((xx - cx) / (W * 0.74)) ** 2 + ((yy - cy) / (H * 0.64)) ** 2)
    radial = np.clip((r - 0.56) / 0.76, 0, 1) ** 1.5

    top = np.clip(1.0 - yy / (H * 0.14), 0, 1) ** 1.3
    bot = np.clip((yy - H * 0.56) / (H * 0.44), 0, 1) ** 1.65
    band = np.maximum(top * 0.52, bot * 0.82)
    m = np.clip(np.maximum(radial * 0.52, band), 0, 1)
    keep = np.clip((1.0 - m * 0.78) * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(keep, "L"), Image.new("RGB", (W, H), (4, 3, 6))


# ---------------------------------------------------------------- caption layer
def markup_to_rich(face: Face, text: str, base=SPAN_WHITE):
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
    """A single caption line pre-rendered as RGB + L alpha mask."""

    def __init__(self, fonts: list[Face], text: str, bottom_y: float = T.CAPTION_BOTTOM):
        self.text = text
        chosen = None
        for face in fonts:
            rt, _ = markup_to_rich(face, text)
            if rt.width() <= CAPTION_MAX_W:
                chosen = rt
                break
        if chosen is None:
            chosen = rt
        self.rt = chosen
        a, rgb, _w, _asc = chosen.render(bold_px=2.2)

        pad = 28
        ch = a.shape[0] + pad * 2
        cw = a.shape[1] + pad * 2
        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas = composite_into(
            canvas, a, rgb,
            center_x=cw / 2.0,
            top_y=float(pad),
            shadow=(0.90, 0, 7),
            glow=((25, 14, 6), 0.72),
        )
        self.rgba = canvas
        self.rgb_img = canvas.convert("RGB")
        self.alpha_img = canvas.getchannel("A")
        self.w, self.h = canvas.size
        self.x = int(W / 2 - self.w / 2)
        self.y = int(bottom_y - (self.h - pad))


def build_caption_cards(fonts: list[Face], min_dur: float = 0.62, merge_below: float = 0.44):
    """Build timed LineCards directly from T.CLAUSES (exact breath-locked windows)."""
    if hasattr(T, "CLAUSES") and T.CLAUSES:
        clause_windows = [(st, en, list(lines)) for (st, en, lines) in T.CLAUSES]
    else:
        stimes, _ = align(T.SENTENCES, T.SPEECH_START, T.SPEECH_END,
                          [a for a, _ in T.PAUSES])
        clause_windows = [
            (stimes[i][0], stimes[i][1], [txt for txt, _ in sent])
            for i, sent in enumerate(T.SENTENCES)
        ]

    cards = []
    sentence_times = []
    for si, (st, en, lines) in enumerate(clause_windows):
        sentence_times.append((st, en))
        span = max(0.25, en - st)
        parts = [[txt] for txt in lines]
        weights = [aksharas(txt) for txt in lines]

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
        for _ in range(120):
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
            cards.append({
                "start": acc,
                "end": acc + d,
                "card": LineCard(fonts, txt),
                "sent": si,
            })
            acc += d
    return cards, sentence_times


# ---------------------------------------------------------------- scene layer
def plan_shots(fps: int, total_frames: int, sentence_times,
               max_hold: float = 5.6, min_piece: float = 2.1):
    """Split beats > max_hold on real pause midpoints so cuts feel organic."""
    mids = sorted(
        round((sentence_times[i][1] + sentence_times[i + 1][0]) * 0.5, 3)
        for i in range(len(sentence_times) - 1)
    )
    bounds = sorted(set(mids) | {0.0})
    segs = [dict(start=s0, end=s1, name=n, motion=m, amt=a, beat=b)
            for (s0, s1, n, m, a, b) in T.SHOTS]

    out = []
    for seg in segs:
        dur = seg["end"] - seg["start"]
        if dur > max_hold:
            inner = [b for b in bounds if seg["start"] + min_piece < b < seg["end"] - min_piece]
            chosen_cuts = [seg["start"]]
            while seg["end"] - chosen_cuts[-1] > max_hold:
                cur = chosen_cuts[-1]
                target = cur + min(
                    max_hold * 0.82,
                    (seg["end"] - cur) / math.ceil((seg["end"] - cur) / max_hold),
                )
                valid = [
                    b for b in inner
                    if cur + min_piece <= b <= min(cur + max_hold, seg["end"] - min_piece)
                ]
                pick_b = min(valid, key=lambda b: abs(b - target)) if valid else round(target, 3)
                chosen_cuts.append(pick_b)
            pieces = chosen_cuts + [seg["end"]]
        else:
            pieces = [seg["start"], seg["end"]]

        alts = T.SPLIT_ALTERNATES.get(seg["name"], [(seg["name"], seg["motion"])])
        used = []
        alt_idx = 0
        for i in range(len(pieces) - 1):
            if i == 0:
                name, motion = seg["name"], seg["motion"]
            else:
                pool = alts + [(seg["name"], "panleft"), (seg["name"], "zoomin"), (seg["name"], "zoomout")]
                cand = pool[alt_idx % len(pool)]
                alt_idx += 1
                if used and cand == used[-1]:
                    cand = pool[alt_idx % len(pool)]
                    alt_idx += 1
                name, motion = cand
            used.append((name, motion))
            out.append(dict(
                start=pieces[i], end=pieces[i + 1], name=name,
                motion=motion, amt=seg["amt"], beat=seg["beat"],
            ))

    out.sort(key=lambda x: x["start"])
    total = total_frames / fps
    out[0]["start"] = 0.0
    out[-1]["end"] = total
    for i in range(len(out) - 1):
        out[i]["end"] = out[i + 1]["start"]
    return out


def motion_at(motion: str, amt: float, p: float):
    """Cosine-eased camera zoom / pan."""
    e = 0.5 - 0.5 * math.cos(math.pi * p)
    if motion == "zoomin":
        return (1.0 + amt * e, 0.0, 0.0)
    if motion == "zoomout":
        return (1.0 + amt * (1.0 - e), 0.0, 0.0)
    if motion == "panleft":
        return (1.0 + amt * 0.55, (0.55 - 1.10 * e), 0.0)
    if motion == "panright":
        return (1.0 + amt * 0.55, (-0.55 + 1.10 * e), 0.0)
    if motion == "panup":
        return (1.0 + amt * 0.55, 0.0, (0.50 - 1.00 * e))
    return (1.0 + amt * 0.55, 0.0, (-0.50 + 1.00 * e))


# ---------------------------------------------------------------- title cards
def radial_glow(radius: int, color, strength: float = 1.0, falloff: float = 2.1) -> Image.Image:
    yy, xx = np.mgrid[0:radius * 2, 0:radius * 2].astype(np.float32)
    r = np.sqrt((xx - radius) ** 2 + (yy - radius) ** 2) / radius
    a = np.clip(1.0 - r, 0, 1) ** falloff * strength
    layer = np.zeros((radius * 2, radius * 2, 4), np.uint8)
    layer[..., 0] = color[0]
    layer[..., 1] = color[1]
    layer[..., 2] = color[2]
    layer[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(layer, "RGBA")


def build_title_card(brand_text: str, sub_text: str, brand_sizes=(195, 165, 142, 122),
                     y_center: float = 0.40, scale: float = 1.0) -> Image.Image:
    """Builds a devotional gold-serif brand lockup as an RGBA image."""
    face_sub = Face(os.path.join(FONT_DIR, "NotoSansDevanagari-SemiBold.ttf"), 50)
    brand_rt = None
    for sz in brand_sizes:
        fb = Face(os.path.join(FONT_DIR, "NotoSerifDevanagari-Bold.ttf"), sz)
        rt = RichText(fb, brand_text, [(0, len(brand_text), (255, 216, 118))])
        if rt.width() <= 920:
            brand_rt = rt
            break
    if brand_rt is None:
        brand_rt = rt

    a, c, _w, _h = brand_rt.render(bold_px=0.0)
    cx, cy = W // 2, int(H * y_center)

    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    scrim_r = int(max(a.shape[1], 720) * 0.92 * scale)
    scrim = radial_glow(scrim_r, (8, 5, 3), strength=0.82, falloff=1.5)
    card.alpha_composite(scrim, (cx - scrim_r, cy - scrim_r + a.shape[0] // 4))
    glow = radial_glow(int(max(a.shape[1], 560) * 0.72), (255, 148, 38), strength=0.36, falloff=2.3)
    gr = glow.width // 2
    card.alpha_composite(glow, (cx - gr, cy - gr))

    card = composite_into(
        card, a, c, cx, cy - a.shape[0] // 2,
        shadow=(0.88, 0, 12), glow=((255, 170, 58), 0.46),
    )
    sub = RichText(face_sub, sub_text, [(0, len(sub_text), (255, 238, 208))])
    a2, c2, _w2, _h2 = sub.render(bold_px=1.5)
    card = composite_into(card, a2, c2, cx, cy + a.shape[0] // 2 + 8, shadow=(0.82, 0, 8))
    return card


def paste_rgba_faded(dst_rgb: Image.Image, src_rgb: Image.Image,
                     src_alpha: Image.Image, pos: tuple[int, int], opacity: float):
    if opacity <= 0.002:
        return
    if opacity >= 0.995:
        dst_rgb.paste(src_rgb, pos, src_alpha)
    else:
        faded_a = src_alpha.point(lambda v, op=opacity: int(v * op))
        dst_rgb.paste(src_rgb, pos, faded_a)


def prepare_assets():
    fonts = [
        Face(os.path.join(FONT_DIR, "NotoSansDevanagari-Bold.ttf"), sz)
        for sz in (CAPTION_FONT, 82, 74, 66, 58, 52)
    ]
    cards, sentence_times = build_caption_cards(fonts)
    intro_rgba = build_title_card(T.BRAND, T.SUBTITLE, y_center=0.36)
    end_brand = getattr(T, "END_BRAND", T.BRAND)
    end_sub = getattr(T, "END_SUBTITLE", T.SUBTITLE)
    cta_rgba = build_title_card(end_brand, end_sub, y_center=0.42)

    shots = plan_shots(FPS, int(round(T.DURATION * FPS)), sentence_times)
    rng = np.random.default_rng(7)
    arts = {}
    for s in shots:
        if s["name"] not in arts:
            arts[s["name"]] = Art(s["name"], s["amt"], rng)
    vig_mask, vig_dark = build_vignette_mask()
    intro_pair = (intro_rgba.convert("RGB"), intro_rgba.getchannel("A"))
    cta_pair = (cta_rgba.convert("RGB"), cta_rgba.getchannel("A"))
    return cards, sentence_times, shots, arts, vig_mask, vig_dark, intro_pair, cta_pair


def render_single_frame_pil(f: int, cards, shots, arts, vig_mask, vig_dark,
                            intro_pair, cta_pair, ci_hint: int = 0, si_hint: int = 0):
    t = f / FPS
    total = len(shots)
    si = si_hint
    while si < total - 1 and t >= shots[si]["end"]:
        si += 1
    while si > 0 and t < shots[si]["start"]:
        si -= 1

    seg = shots[si]
    dur = max(seg["end"] - seg["start"], 0.001)
    p = min(1.0, max(0.0, (t - seg["start"]) / dur))
    z, ox, oy = motion_at(seg["motion"], seg["amt"], p)
    img = crop_frame(arts[seg["name"]], z, ox, oy)

    # Smooth 0.32s cross-dissolve at every cut (C-level Image.blend)
    cut_in = t - seg["start"]
    if cut_in < 0.32 and si > 0:
        prev = shots[si - 1]
        pz, pox, poy = motion_at(prev["motion"], prev["amt"], 1.0)
        pimg = crop_frame(arts[prev["name"]], pz, pox, poy)
        k = cut_in / 0.32
        k = k * k * (3.0 - 2.0 * k)
        img = Image.blend(pimg, img, k)

    # Subtle warm lamp flicker + C-level vignette composite
    fl = 1.0 + 0.007 * math.sin(t * 6.8) + 0.004 * math.sin(t * 15.7 + 1.1)
    if abs(fl - 1.0) > 0.0015:
        img = ImageEnhance.Brightness(img).enhance(fl)
    img = Image.composite(img, vig_dark, vig_mask)

    # Caption card
    ci = ci_hint
    while ci < len(cards) - 1 and cards[ci]["end"] + 0.09 < t:
        ci += 1
    for j in range(max(0, ci - 1), min(len(cards), ci + 3)):
        c = cards[j]
        if c["start"] - 0.05 <= t <= c["end"] + 0.08:
            card = c["card"]
            if t < c["start"] + 0.09:
                m = max(0.0, (t - (c["start"] - 0.05)) / 0.14)
            elif t > c["end"] - 0.03:
                m = max(0.0, (c["end"] + 0.08 - t) / 0.11)
            else:
                m = 1.0
            if m > 0:
                rise = int(round((1.0 - m) * 12.0))
                paste_rgba_faded(img, card.rgb_img, card.alpha_img, (card.x, card.y + rise), m)
            break

    # Opening devotional title lockup
    intro_end = T.SPEECH_START - 0.08
    if 0.16 <= t <= intro_end:
        k = min(1.0, max(0.0, (t - 0.16) / 0.42))
        if t > intro_end - 0.32:
            k = min(k, max(0.0, (intro_end - t) / 0.32))
        k = k * k * (3.0 - 2.0 * k)
        paste_rgba_faded(img, intro_pair[0], intro_pair[1], (0, 0), k)

    # Finale / CTA lockup
    ct = getattr(T, "CTA_START", T.SPEECH_END + 0.22)
    if t >= ct:
        k = min(1.0, max(0.0, (t - ct) / 0.55))
        k = k * k * (3.0 - 2.0 * k)
        paste_rgba_faded(img, cta_pair[0], cta_pair[1], (0, 0), k)

    return img, ci, si


def render_single_frame(f: int, cards, shots, arts, vig_mask, vig_dark,
                        intro_pair, cta_pair, ci_hint: int = 0, si_hint: int = 0):
    """NumPy compatibility wrapper for tools/preview.py."""
    img, ci, si = render_single_frame_pil(
        f, cards, shots, arts, vig_mask, vig_dark, intro_pair, cta_pair, ci_hint, si_hint
    )
    return np.asarray(img, np.uint8), ci, si


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="-", help="raw rgb24 output path or -")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=T.DURATION)
    args = ap.parse_args()

    out = sys.stdout.buffer if args.out == "-" else open(args.out, "wb")
    cards, _, shots, arts, vig_mask, vig_dark, intro_pair, cta_pair = prepare_assets()

    n0 = int(round(args.start * FPS))
    n1 = int(round(args.end * FPS))
    ci, si = 0, 0
    try:
        for f in range(n0, n1):
            img, ci, si = render_single_frame_pil(
                f, cards, shots, arts, vig_mask, vig_dark, intro_pair, cta_pair, ci, si
            )
            out.write(img.tobytes())
            if args.out == "-" and f % 300 == 0:
                print(f"frame {f}/{n1} ({f/FPS:.1f}s)", file=sys.stderr, flush=True)
    except BrokenPipeError:
        pass
    finally:
        if args.out != "-":
            out.close()


if __name__ == "__main__":
    main()
