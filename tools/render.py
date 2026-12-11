#!/usr/bin/env python3
"""Render vertical 1080x1920 frames for the Shiv–Parvati "Amar Prem" story.

Design (deliberately similar to the Samudra Manthan / Neelkanth build):
  * 14 AI-painted vertical scenes, slow Ken Burns zoom/pan, 0.9 s crossfades
  * burned-in Hindi scene titles (Rozha One) + subtitles (Tiro Devanagari
    Hindi), small chrome in Noto Sans Devanagari
  * intro title card (3.5 s), outro "ॐ नमः शिवाय" + subscribe CTA (last 7 s)
  * gold progress bar along the very bottom
  * scene timings follow the narration length proportionally, so the video
    always matches the MP3 duration.

Devanagari is shaped with HarfBuzz + rasterised with FreeType (tools/harftext.py)
because Pillow in this image lacks Raqm — plain ImageDraw.text() would put the
matras and conjuncts in the wrong order.

Usage:
  python3 tools/render.py --duration 129.28 --out -     # raw RGB to stdout
  python3 tools/render.py --duration 129.28 --preview   # sample PNGs
"""
from __future__ import annotations

import argparse
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import story as T  # noqa: E402
from harftext import Face, RichText, composite_into  # noqa: E402

W, H, FPS = 1080, 1920, 30
CROSSFADE = 0.9  # seconds
INTRO_DUR = 3.5
OUTRO_DUR = 7.0
TITLE_DUR = 4.5
FADE_IN = 0.5

ROOT = T.ROOT
FONT_DIR = os.path.join(ROOT, "assets/fonts")
F_TITLE = os.path.join(FONT_DIR, "RozhaOne-Regular.ttf")
F_SUB = os.path.join(FONT_DIR, "TiroDevanagariHindi-Regular.ttf")
F_SMALL = os.path.join(FONT_DIR, "NotoSansDevanagari.ttf")

GOLD = (255, 205, 96)
GOLD_LIGHT = (255, 232, 176)
CREAM = (255, 244, 226)
SAFFRON = (255, 163, 64)
WHITE = (255, 255, 255)


def lerp(a, b, p):
    return a + (b - a) * p


def ease(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


# ---------------------------------------------------------------------------
# Text helpers (HarfBuzz shaped)
# ---------------------------------------------------------------------------
def wrap_face(face: Face, text: str, max_width: float):
    """Word-wrap shaped Devanagari to max_width. Returns list[str]."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if face.measure(trial)[0] <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def spans_for(text: str, base=CREAM, hi=SAFFRON):
    """Build colour spans from '^word' markers. Returns (clean_text, spans)."""
    spans, clean, i = [], [], 0
    for tok in re.split(r"(\s+)", text):
        if not tok:
            continue
        hot = tok.startswith("^")
        word = tok.lstrip("^")
        start = i
        clean.append(word)
        i += len(word)
        spans.append((start, i, hi if hot else base, hot))
    out = []
    for s, e, rgb, _hot in spans:
        if out and out[-1][2] == rgb:
            out[-1] = (out[-1][0], e, rgb)
        else:
            out.append((s, e, rgb))
    return "".join(clean), out


def shape_words(face: Face, text: str, color_of, space_px: float = 0.0):
    """Shape each word independently and compose a line.

    HarfBuzz clusters are per-*string*, so shaping a word list as one string
    makes every word's glyphs share the cluster of its first character; when
    the words are later assembled with RichText the per-glyph colour lookup and
    the width estimates go wrong (overlapping text). Shaping word-by-word and
    laying the words out ourselves is exact and lets us colour words freely.
    """
    from harftext import _dilate  # noqa: F401  (kept for parity / future use)

    words = text.split()
    if not words:
        return None
    space_px = space_px or face.size * 0.30
    glyph_lines = []  # list of (glyphs, rgb)
    for wi, w in enumerate(words):
        glyph_lines.append((face.shape(w), color_of(wi, w)))
    adv_total = 0.0
    for wi, (glyphs, _rgb) in enumerate(glyph_lines):
        adv_total += sum(g[1] for g in glyphs)
        if wi < len(glyph_lines) - 1:
            adv_total += space_px
    # vertical extents
    ascent = face.size * 0.82
    descent = face.size * 0.36
    pad = int(face.size * 0.26)
    bw = int(adv_total) + pad * 2
    bh = int(ascent + descent) + pad * 2
    alpha = np.zeros((bh, bw), np.float32)
    rgb = np.zeros((bh, bw, 3), np.float32)
    pen = pad
    for wi, (glyphs, col) in enumerate(glyph_lines):
        base_y = pad + ascent
        for gid, xadv, _yadv, xoff, yoff, _cl, fb in glyphs:
            mask, left, top = face._glyph_bitmap(gid, fb)
            gx = int(round(pen + xoff + left))
            gy = int(round(base_y - yoff - top))
            mh, mw = mask.shape
            x0, y0 = gx, gy
            x1, y1 = gx + mw, gy + mh
            cx0, cy0 = max(0, x0), max(0, y0)
            cx1, cy1 = min(bw, x1), min(bh, y1)
            if cx1 > cx0 and cy1 > cy0:
                sub = mask[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
                alpha[cy0:cy1, cx0:cx1] = np.maximum(
                    alpha[cy0:cy1, cx0:cx1], sub)
                c = np.array(col, np.float32)
                region = rgb[cy0:cy1, cx0:cx1]
                region += (c - region) * sub[..., None]
            pen += xadv
        if wi < len(glyph_lines) - 1:
            pen += space_px
    return alpha, rgb


def shape_lines_block(face: Face, lines: list[str], spans_fn, gap: float):
    """Stack already-wrapped lines (each shaped word-by-word) into one block."""
    rendered = []
    for ln in lines:
        clean, spans = spans_fn(ln)
        words = clean.split()
        offset, cols = 0, []
        for w in words:
            pp = clean.find(w, offset)
            if pp < 0:
                pp = offset
            offset = pp + len(w)
            col = spans[-1][2] if spans else (255, 255, 255)
            for st, en, rgb in spans:
                if st <= pp < en:
                    col = rgb
                    break
            cols.append(col)
        out = shape_words(face, clean, lambda wi, w, _c=cols: _c[wi])
        if out is not None:
            rendered.append(out)
    if not rendered:
        return None
    total_w = max(r[0].shape[1] for r in rendered)
    total_h = int(sum(r[0].shape[0] for r in rendered) + gap * (len(rendered) - 1))
    alpha = np.zeros((total_h, total_w), np.float32)
    rgb = np.zeros((total_h, total_w, 3), np.float32)
    y = 0
    for a, c in rendered:
        h, w = a.shape
        x = max(0, (total_w - w) // 2)
        alpha[y:y + h, x:x + w] = np.maximum(alpha[y:y + h, x:x + w], a)
        region = rgb[y:y + h, x:x + w]
        region += (c - region) * a[..., None]
        y += h + int(gap)
    return alpha, rgb


def shaped_block(face: Face, lines: list[str], spans_fn, gap: float,
                 align: str = "center"):
    """Render shaped lines into one (alpha, rgb) block.

    spans_fn(line) -> (clean_line, [(start, end, rgb), ...]) in char offsets.
    Each word is shaped with HarfBuzz on its own (see shape_words) and the
    colour spans are resolved per word.
    """
    rendered = []
    for ln in lines:
        clean, spans = spans_fn(ln)
        words = clean.split()
        offset, cols = 0, []
        for w in words:
            p = clean.find(w, offset)
            if p < 0:
                p = offset
            offset = p + len(w)
            col = spans[-1][2] if spans else (255, 255, 255)
            for s, e, rgb in spans:
                if s <= p < e:
                    col = rgb
                    break
            cols.append(col)

        def color_of(wi, _word, _cols=cols):
            return _cols[wi] if wi < len(_cols) else (255, 255, 255)

        out = shape_words(face, clean, color_of)
        if out is None:
            continue
        a, c = out
        rendered.append((a, c, a.shape[1], a.shape[0]))
    widths = [r[0].shape[1] for r in rendered]
    heights = [r[0].shape[0] for r in rendered]
    total_w = max(widths)
    total_h = int(sum(heights) + gap * (len(lines) - 1)) + 4
    alpha = np.zeros((total_h, total_w), np.float32)
    rgb = np.zeros((total_h, total_w, 3), np.float32)
    y = 2
    for a, c, _w, _asc in rendered:
        ah, aw = a.shape
        x = 0 if align == "left" else max(0, int((total_w - aw) / 2))
        sl_y = slice(y, y + ah)
        sl_x = slice(x, x + aw)
        alpha[sl_y, sl_x] = np.maximum(alpha[sl_y, sl_x], a)
        m3 = a[..., None]
        region = rgb[sl_y, sl_x]
        region += (c - region) * m3
        y = y + ah + int(gap)
    return alpha, rgb


def spoken_len(text: str) -> int:
    """Rough syllable/character weight used to time cues to the voiceover.

    Danda/ellipsis/punctuation are silent and count for nothing, and the long
    'ा ी ो...' matras speak about as long as a consonant, so plain char count
    is a decent proxy once punctuation is removed.
    """
    import unicodedata

    return sum(1 for ch in text
               if not ch.isspace()
               and unicodedata.category(ch)[0] not in ("P", "Z"))


def subtitle_cues(text: str, face: Face, total_dur: float, max_chars=40,
                  max_lines=3, max_w=930, max_hold=4.6, min_hold=1.2):
    """Split narration into subtitle cues and time them inside the scene.

    Returns [(start, end, text)]. Cue durations are proportional to their
    spoken weight (not raw length, so trailing '।' fragments don't stretch),
    with a short hold on very short cues and a cap on long ones (the slack is
    redistributed) so text never sits on screen after the line is spoken.
    """
    text = text.replace("^", "")
    # Sentence-ish pieces: split after danda / period / ellipsis, keeping them.
    parts = re.split(r"(?<=[।\.\…])(?=\s|$)", text)
    parts = [p.strip() for p in parts if p.strip()]

    # Greedily group short sentences into <= max_chars cues.
    merged, cur = [], ""
    for p in parts:
        cand = (cur + " " + p).strip()
        if len(cand) <= max_chars or not cur:
            cur = cand
        else:
            merged.append(cur)
            cur = p
    if cur:
        merged.append(cur)

    # Split over-long cues at word boundaries so they wrap to <= max_lines.
    cues, overflow = [], []
    for c in merged:
        while True:
            lines = wrap_face(face, c, max_w)
            if len(lines) <= max_lines:
                cues.append(c)
                break
            words = c.split()
            lo, hi, best = 1, len(words) - 1, 1
            while lo <= hi:
                mid = (lo + hi) // 2
                if len(wrap_face(face, " ".join(words[:mid]), max_w)) <= max_lines:
                    best, lo = mid, mid + 1
                else:
                    hi = mid - 1
            cues.append(" ".join(words[:best]))
            c = " ".join(words[best:])
            if not c:
                break

    # Merge punctuation-only / very short fragments into the previous cue.
    cleaned = []
    for c in cues:
        if cleaned and spoken_len(c) < 10:
            cleaned[-1] = (cleaned[-1] + " " + c).strip()
        else:
            cleaned.append(c)
    cues = cleaned

    # Allocate the scene time by spoken weight; a minimum weight keeps tiny
    # cues (=~0.8 s once scaled) from flashing, and max_hold caps long ones.
    weights = [max(spoken_len(c), 10) for c in cues]
    floor_d = ((total_dur / float(sum(weights))) * 10) if total_dur else 0.0
    floor_d = min(min_hold, max(floor_d, 0.0))
    durs = [max(floor_d, total_dur * w / float(sum(weights))) for w in weights]
    # if the floor inflated the total, trim the longest cues first
    excess = sum(durs) - total_dur
    if excess > 0:
        order = sorted(range(len(durs)), key=lambda i: durs[i], reverse=True)
        for i in order:
            if excess <= 0:
                break
            room = durs[i] - floor_d
            cut = min(excess, max(room, 0.0))
            durs[i] -= cut
            excess -= cut
    durs = [min(d, max_hold) for d in durs]
    # spread any remaining slack (capped cues) back over cues with headroom
    for _ in range(60):
        diff = total_dur - sum(durs)
        if abs(diff) < 0.02:
            break
        elif diff > 0:
            room = [max(0.0, max_hold - d) for d in durs]
            rs = sum(room)
            if rs <= 1e-6:
                break
            durs = [d + diff * r / rs for d, r in zip(durs, room)]
        else:
            room = [max(0.0, d - floor_d) for d in durs]
            rs = sum(room)
            if rs <= 1e-6:
                break
            durs = [d - (-diff) * r / rs for d, r in zip(durs, room)]

    out, t = [], 0.0
    for c, d in zip(cues, durs):
        out.append((t, t + d, c))
        t += d
    if out:
        s0, _e0, t0 = out[-1]
        out[-1] = (s0, total_dur, t0)
    return out


# ---------------------------------------------------------------------------
class Renderer:
    def __init__(self, total_duration: float):
        self.total = float(total_duration)
        self.total_frames = int(round(self.total * FPS))
        self.n_scenes = len(T.SCENES)

        # Scene timing proportional to narration length.
        weights = [len(T.clean_text(s["text"])) for s in T.SCENES]
        tw = sum(weights)
        self.scene_starts = []
        acc = 0.0
        for w in weights:
            self.scene_starts.append(acc)
            acc += self.total * w / tw
        self.scene_durations = []
        for i in range(self.n_scenes):
            end = self.scene_starts[i + 1] if i + 1 < self.n_scenes else self.total
            self.scene_durations.append(end - self.scene_starts[i])

        # Images
        self.images = [
            Image.open(os.path.join(ROOT, s["img"])).convert("RGB")
            for s in T.SCENES
        ]

        # Fonts
        self.title_font = Face(F_TITLE, 70)
        self.intro_font = Face(F_TITLE, 104)
        self.intro_sub_font = Face(F_SUB, 54)
        self.sub_font = Face(F_SUB, 47)
        self.small_font = Face(F_SMALL, 31)
        self.om_font = Face(F_TITLE, 92)
        self.cta_font = Face(F_SUB, 40)
        self.btn_font = Face(F_SMALL, 37)
        self.honor_font = Face(F_TITLE, 58)

        self.plate_font = ImageFont.truetype(F_SMALL, 26)
        self.plate_sub_font = ImageFont.truetype(F_TITLE, 30)

        # Subtitle cues per scene, timed proportionally to the spoken text.
        self.cues = []
        for i, s in enumerate(T.SCENES):
            subs = subtitle_cues(s["text"], self.sub_font,
                                 self.scene_durations[i])
            # pre-shape / pre-wrap so the hot loop is only compositing
            prepped = []
            for st, en, txt in subs:
                lines = wrap_face(self.sub_font, txt, 920)
                alpha, rgb = shaped_block(
                    self.sub_font, lines,
                    lambda t: spans_for(t, CREAM, SAFFRON), 12,
                )
                prepped.append((st, en, alpha, rgb))
            self.cues.append(prepped)

        # Prebuild static overlays.
        self.brand = self._make_brand()
        self.plate = self._make_plate()
        self.intro_layer = self._make_intro()
        self.outro_layer = self._make_outro()

    # ------------------------------------------------------------------ chrome
    def _make_brand(self):
        clean, spans = spans_for(T.BRAND, (242, 222, 186), GOLD_LIGHT)
        return shape_lines_block(self.small_font, [clean],
                                 lambda _t: (clean, spans), 0)

    def _make_plate(self):
        """Top-right badge: a small hand-drawn golden trishul (vector, no emoji)."""
        S = 3  # supersample
        img = Image.new("RGBA", (92 * S, 92 * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        m = 3 * S
        d.ellipse([m, m, 92 * S - m, 92 * S - m], fill=(10, 7, 3, 140),
                  outline=(255, 205, 96, 165), width=2 * S)
        cx, top, bot = 46 * S, 20 * S, 72 * S
        gold = (255, 216, 136, 255)
        # shaft
        d.rectangle([cx - 2 * S, top + 8 * S, cx + 2 * S, bot], fill=gold)
        # side prongs
        for dx in (-15, 15):
            d.line([(cx + dx * S, top + 26 * S), (cx + dx * S, top + 4 * S)],
                   fill=gold, width=3 * S)
            d.line([(cx + dx * S, top + 24 * S), (cx, top + 26 * S)],
                   fill=gold, width=2 * S)
            # spear tips
            d.polygon([(cx + dx * S, top - 2 * S), (cx + dx * S - 4 * S, top + 6 * S),
                       (cx + dx * S + 4 * S, top + 6 * S)], fill=gold)
        # centre prong (taller)
        d.line([(cx, top + 22 * S), (cx, top - 2 * S)], fill=gold, width=3 * S)
        d.polygon([(cx, top - 9 * S), (cx - 5 * S, top + 2 * S),
                   (cx + 5 * S, top + 2 * S)], fill=gold)
        # damaru-ish band at the shaft base
        d.rounded_rectangle([cx - 8 * S, bot - 16 * S, cx + 8 * S, bot - 8 * S],
                            radius=3 * S, fill=(214, 92, 44, 255))
        return img.resize((92, 92), Image.LANCZOS)

    def _make_intro(self):
        """Intro card: title + subtitle on a dark plate with a gold rule."""
        title = T.TITLE
        sub = T.SUBTITLE
        a_t, c_t = shape_words(self.intro_font, title, lambda wi, w: GOLD)
        a_s, c_s = shape_words(self.intro_sub_font, sub, lambda wi, w: CREAM)
        pad_x, gap = 58, 26
        bw = int(max(a_t.shape[1], a_s.shape[1]) + pad_x * 2)
        bh = int(a_t.shape[0] + a_s.shape[0] + gap + 40)
        alpha = np.zeros((bh, bw), np.float32)
        rgb = np.zeros((bh, bw, 3), np.float32)
        y = 14
        x = int((bw - a_t.shape[1]) / 2)
        alpha[y:y + a_t.shape[0], x:x + a_t.shape[1]] = a_t
        rgb[y:y + a_t.shape[0], x:x + a_t.shape[1]] = c_t
        ry = y + a_t.shape[0] + 1
        alpha[ry:ry + 3, int(bw * 0.17):int(bw * 0.83)] = 1.0
        rgb[ry:ry + 3, int(bw * 0.17):int(bw * 0.83)] = GOLD
        y = ry + gap - 8
        x = int((bw - a_s.shape[1]) / 2)
        alpha[y:y + a_s.shape[0], x:x + a_s.shape[1]] = a_s
        rgb[y:y + a_s.shape[0], x:x + a_s.shape[1]] = c_s
        return alpha, rgb

    def _make_outro(self):
        """Outro: ॐ नमः शिवाय + subscribe CTA line (button drawn per frame)."""
        om = T.OUTRO_MANTRA
        a_o, c_o = shape_words(self.om_font, om, lambda wi, w: GOLD)
        cta_lines = wrap_face(self.cta_font, T.OUTRO_CTA, 840)
        a_c, c_c = shape_lines_block(self.cta_font, cta_lines,
                                     lambda t: (t, [(0, len(t), CREAM)]), 10)
        pad_x = 46
        bw = int(max(a_o.shape[1], a_c.shape[1]) + pad_x * 2)
        bh = int(a_o.shape[0] + a_c.shape[0] + 44)
        alpha = np.zeros((bh, bw), np.float32)
        rgb = np.zeros((bh, bw, 3), np.float32)
        x = int((bw - a_o.shape[1]) / 2)
        alpha[6:6 + a_o.shape[0], x:x + a_o.shape[1]] = a_o
        rgb[6:6 + a_o.shape[0], x:x + a_o.shape[1]] = c_o
        x = int((bw - a_c.shape[1]) / 2)
        y = 6 + a_o.shape[0] + 18
        alpha[y:y + a_c.shape[0], x:x + a_c.shape[1]] = a_c
        rgb[y:y + a_c.shape[0], x:x + a_c.shape[1]] = c_c
        return alpha, rgb

    # ------------------------------------------------------------------ frames
    def scene_at(self, t: float):
        for i in range(self.n_scenes):
            end = self.scene_starts[i] + self.scene_durations[i]
            if t < end or i == self.n_scenes - 1:
                return i, t - self.scene_starts[i]
        return self.n_scenes - 1, self.scene_durations[-1]

    def render_scene_frame(self, idx: int, local_t: float) -> Image.Image:
        s = T.SCENES[idx]
        img = self.images[idx]
        sw, sh = img.size
        dur = max(self.scene_durations[idx], 1e-3)
        p = ease(local_t / dur)
        zoom = lerp(s["zoom"][0], s["zoom"][1], p)
        cx = lerp(s["cx"][0], s["cx"][1], p)
        cy = lerp(s["cy"][0], s["cy"][1], p)
        if s.get("shake"):
            cx += 0.004 * math.sin(local_t * 9.0)
            cy += 0.004 * math.cos(local_t * 7.3)
        crop_w = sw / zoom
        crop_h = crop_w * H / W
        if crop_h > sh:  # keep the crop inside the image
            crop_h = sh
            crop_w = crop_h * W / H
        left = min(max(cx * sw - crop_w / 2, 0), sw - crop_w)
        top = min(max(cy * sh - crop_h / 2, 0), sh - crop_h)
        box = (int(left), int(top), int(left + crop_w), int(top + crop_h))
        return img.crop(box).resize((W, H), Image.BILINEAR)

    def compose(self, base: Image.Image, alpha, rgb, cx, top_y, glow=None):
        return composite_into(base, alpha, rgb, cx, top_y,
                              shadow=(0.66, 0, 7), glow=glow)

    def card(self, base, layer, cy, f, pad=24, pad_bottom=None):
        """Draw a frosted plate + gold-glow text block centred at cy."""
        pa, pc = layer
        bh, bw = pa.shape
        pb = pad if pad_bottom is None else pad_bottom
        bx, by = (W - bw) // 2, int(cy - bh / 2)
        d = ImageDraw.Draw(base)
        d.rounded_rectangle([bx - pad, by - pad, bx + bw + pad, by + bh + pb],
                            radius=30, fill=(6, 4, 2, int(152 * f)))
        return composite_into(base, pa * f, pc, W / 2, cy, center_y=True,
                              shadow=(0.8, 0, 9), glow=(GOLD, 0.12 * f))

    def frame(self, frame_idx: int) -> Image.Image:
        t = frame_idx / FPS
        idx, local_t = self.scene_at(t)
        base = self.render_scene_frame(idx, local_t)

        # crossfade into the next scene
        remaining = self.scene_durations[idx] - local_t
        if idx + 1 < self.n_scenes and remaining < CROSSFADE:
            nxt = self.render_scene_frame(idx + 1, 0.0)
            alpha = 1.0 - remaining / CROSSFADE
            base = Image.blend(base, nxt, alpha)

        base = base.convert("RGBA")

        # Brand strip (top-left) + plate (top-right)
        a, c = self.brand
        base = composite_into(base, a, c, 44 + a.shape[1] / 2, 34,
                              shadow=(0.6, 0, 3))
        base.alpha_composite(self.plate, (W - 92 - 34, 28))

        # Scene title (first 4.5 s of each scene): gold, with a rule.
        if local_t < TITLE_DUR:
            title = T.SCENES[idx]["title"]
            a_t, c_t, w_t, _ = RichText(self.title_font, title,
                                        [(0, len(title), GOLD)]).render()
            fade = min(1.0, local_t / 0.45) * min(1.0, (TITLE_DUR - local_t) / 0.55)
            y = 118
            base = composite_into(base, a_t * fade, c_t, W / 2, y,
                                  shadow=(0.7, 0, 6))
            # gold divider under the title
            if fade > 0.05:
                d = ImageDraw.Draw(base)
                line_w = int(min(430, max(220, w_t * 0.9)) * fade)
                lx = (W - line_w) // 2
                d.rectangle([lx, y + a_t.shape[0] + 6, lx + line_w,
                             y + a_t.shape[0] + 10],
                            fill=(255, 205, 96, int(220 * fade)))

        # Subtitle (bottom) for the current scene
        cue = None
        for st, en, pa, pc in self.cues[idx]:
            if st <= local_t < en:
                cue = (pa, pc)
                break
        if cue is None and self.cues[idx]:
            cue = (self.cues[idx][-1][2], self.cues[idx][-1][3])
        if cue is not None:
            pa, pc = cue
            bh, bw = pa.shape
            box_h = bh + 34
            y0 = H - 112 - box_h
            d = ImageDraw.Draw(base)
            d.rounded_rectangle(
                [(W - 996) // 2, y0, (W + 996) // 2, y0 + box_h],
                radius=26, fill=(8, 6, 4, 156),
            )
            base = composite_into(base, pa, pc, W / 2, y0 + 17,
                                  shadow=(0.85, 0, 4))

        # Intro title card (centred, fades in / out)
        if t < INTRO_DUR:
            f = min(1.0, t / 0.55) * min(1.0, (INTRO_DUR - t) / 0.7)
            base = self.card(base, self.intro_layer, H * 0.36, f, pad=24)

        # Outro: ॐ नमः शिवाय + subscribe CTA
        if t > self.total - OUTRO_DUR:
            f = min(1.0, (t - (self.total - OUTRO_DUR)) / 0.8)
            base = self.card(base, self.outro_layer, H * 0.34, f,
                             pad=30, pad_bottom=18)
            pa, _pc = self.outro_layer
            bh = pa.shape[0]
            btn = T.OUTRO_BTN
            a_b, c_b = shape_words(self.btn_font, btn, lambda wi, w: WHITE)
            btw, bth = a_b.shape[1] + 100, 96
            bx2 = (W - btw) // 2
            by2 = int(H * 0.34 - bh / 2 + bh + 30)
            d = ImageDraw.Draw(base)
            d.rounded_rectangle([bx2, by2, bx2 + btw, by2 + bth], radius=bth // 2,
                                fill=(198, 32, 32, int(255 * f)))
            d.rounded_rectangle([bx2, by2, bx2 + btw, by2 + bth], radius=bth // 2,
                                outline=(255, 226, 180, int(190 * f)), width=3)
            base = composite_into(base, a_b * f, c_b, W / 2,
                                  by2 + (bth - a_b.shape[0]) / 2,
                                  shadow=(0.7, 0, 3))

        # Progress bar (very bottom)
        d = ImageDraw.Draw(base)
        prog = min(max(t / self.total, 0.0), 1.0)
        d.rectangle([0, H - 10, W, H], fill=(52, 44, 32, 255))
        d.rectangle([0, H - 10, int(W * prog), H], fill=(255, 205, 96, 255))

        out = base.convert("RGB")
        # global fade in
        if t < FADE_IN:
            k = t / FADE_IN
            out = Image.fromarray(
                (np.asarray(out, np.float32) * k).astype(np.uint8))
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--out", default="-", help="output file or - for stdout rawvideo")
    ap.add_argument("--preview", action="store_true",
                    help="save sample frames to build/preview_*.png")
    args = ap.parse_args()

    if args.duration is None:
        mp3s = sorted(f for f in os.listdir(ROOT) if f.lower().endswith(".mp3"))
        args.duration = T.probe_duration(os.path.join(ROOT, mp3s[0]))

    r = Renderer(args.duration)
    print(
        f"scenes: {len(T.SCENES)}, total {args.duration:.2f}s, "
        f"frames {r.total_frames}, "
        f"starts {[round(x, 1) for x in r.scene_starts]}",
        file=sys.stderr,
    )
    for i, (s, d) in enumerate(zip(T.SCENES, r.scene_durations)):
        print(f"  s{i + 1:02d} {d:6.2f}s  {s['title']}", file=sys.stderr)

    if args.preview:
        os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
        times = [1.5, 6.0, 14.0, 30.0, 39.0, 45.0, 52.0, 61.0, 66.0, 75.0,
                 86.0, 92.0, 100.0, 106.0, 115.0, 120.0, 124.5, 128.2]
        for tt in times:
            fi = min(int(tt * FPS), r.total_frames - 1)
            img = r.frame(fi)
            out = os.path.join(ROOT, "build", f"preview_{tt:06.2f}s.png")
            img.save(out)
            print(f"saved {out}", file=sys.stderr)
        return

    out_f = sys.stdout.buffer if args.out == "-" else open(args.out, "wb")
    try:
        for i in range(r.total_frames):
            out_f.write(r.frame(i).tobytes())
            if i % 300 == 0:
                print(f"frame {i}/{r.total_frames}", file=sys.stderr)
    finally:
        if out_f is not sys.stdout.buffer:
            out_f.close()


if __name__ == "__main__":
    main()
