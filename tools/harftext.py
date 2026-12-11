"""
Correct Devanagari text rendering: HarfBuzz shaping + FreeType rasterisation.

Pillow's ImageDraw.text() cannot shape Devanagari (no Raqm/HarfBuzz in this
environment), so matras and conjuncts would be rendered in the wrong order.
This module shapes each line with uharfbuzz, rasterises each glyph with
FreeType, and composites per-glyph colours (for karaoke-style highlighting).
"""

from __future__ import annotations

import numpy as np
import freetype
import uharfbuzz as hb
from PIL import Image, ImageFilter

LATIN_FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


class Face:
    """A font at a given pixel size, with glyph rasterisation + fallback."""

    def __init__(self, path: str, size_px: float, fallback: str | None = LATIN_FALLBACK):
        self.path = path
        self.size = size_px
        blob = hb.Blob.from_file_path(path)
        self.hb_face = hb.Face(blob)
        self.hb_font = hb.Font(self.hb_face)
        self.upem = self.hb_face.upem
        # 26.6 fixed point scaling, as HarfBuzz expects
        scale = int(round(size_px * 64))
        self.hb_font.scale = (scale, scale)
        self.ft = freetype.Face(path)
        self.ft.set_char_size(int(round(size_px * 64)))
        self._cache: dict[int, tuple] = {}

        self.fallback = None
        if fallback:
            fb_blob = hb.Blob.from_file_path(fallback)
            fb_face = hb.Face(fb_blob)
            fb_font = hb.Font(fb_face)
            fb_font.scale = (scale, scale)
            ft_fb = freetype.Face(fallback)
            ft_fb.set_char_size(int(round(size_px * 64)))
            self.fallback = (fb_font, ft_fb)
        self._coverage = None

    # ------------------------------------------------------------------ utils
    def has_glyph(self, codepoint: int) -> bool:
        return self.hb_font.get_nominal_glyph(codepoint) is not None

    def _glyph_bitmap(self, gid: int, use_fallback: bool):
        key = (gid, use_fallback)
        if key in self._cache:
            return self._cache[key]
        ft = self.fallback[1] if use_fallback else self.ft
        ft.load_glyph(gid, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
        bmp = ft.glyph.bitmap
        if bmp.width == 0 or bmp.rows == 0:
            out = (np.zeros((1, 1), np.float32), 0, 0)
        else:
            arr = np.array(bmp.buffer, dtype=np.uint8).reshape(bmp.rows, bmp.pitch)
            arr = arr[:, : bmp.width].astype(np.float32) / 255.0
            out = (arr, ft.glyph.bitmap_left, ft.glyph.bitmap_top)
        self._cache[key] = out
        return out

    # ------------------------------------------------------------------ shape
    def shape(self, text: str):
        """Shape one line. Returns list of (glyph_id, x_adv, y_adv, x_off, y_off, cluster, fallback)."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.direction = "ltr"
        buf.script = "Deva"
        buf.language = "hi"
        hb.shape(self.hb_font, buf)
        glyphs = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            fb = False
            gid = info.codepoint
            if gid == 0 and self.fallback is not None:
                cp = ord(text[info.cluster]) if info.cluster < len(text) else 0
                fb_gid = self.fallback[0].get_nominal_glyph(cp) if cp else None
                if fb_gid:
                    gid, fb = fb_gid, True
            glyphs.append(
                (gid, pos.x_advance / 64.0, pos.y_advance / 64.0,
                 pos.x_offset / 64.0, pos.y_offset / 64.0, info.cluster, fb)
            )
        return glyphs

    def measure(self, text: str) -> tuple[float, float]:
        glyphs = self.shape(text)
        adv = sum(g[1] for g in glyphs)
        top = 0.0
        bot = 0.0
        for gid, _, _, _, yoff, _, fb in glyphs:
            _, _, t = self._glyph_bitmap(gid, fb)
            bot = min(bot, -yoff - self.size * 0.28)
            top = max(top, t - yoff)
        return adv, top - bot


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask
    out = mask.copy()
    for _ in range(radius):
        padded = np.pad(out, 1, mode="constant")
        neigh = [padded[1 + dy: 1 + dy + out.shape[0], 1 + dx: 1 + dx + out.shape[1]]
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        out = np.maximum.reduce(neigh)
    return out


class RichText:
    """Build an (alpha, rgb) pair for one line of shaped text at a given colouring
    function f(word_index, char_offset) -> (r, g, b)."""

    def __init__(self, face: Face, text: str, spans: list[tuple[int, int, tuple]]):
        """spans: list of (start_char, end_char, rgb) applied to char offsets."""
        self.face = face
        self.text = text
        self.spans = spans
        self.glyphs = face.shape(text)

    def color_at(self, cluster: int):
        for s, e, rgb in self.spans:
            if s <= cluster < e:
                return rgb
        return self.spans[-1][2] if self.spans else (255, 255, 255)

    def render(self, bold_px: float = 0.0):
        face = self.face
        pad = int(self.face.size * 0.30)
        adv = sum(g[1] for g in self.glyphs)

        # vertical extents (tight: Devanagari needs headroom for matras + hanging tails)
        ascent = self.face.size * 0.80
        descent = self.face.size * 0.34
        h = int(ascent + descent + pad * 2)
        w = int(adv + pad * 2)
        alpha = np.zeros((h, w), np.float32)
        rgb = np.zeros((h, w, 3), np.float32)

        pen_x = pad
        base_y = pad + ascent
        for gid, xadv, _, xoff, yoff, cluster, fb in self.glyphs:
            mask, left, top = face._glyph_bitmap(gid, fb)
            gx = int(round(pen_x + xoff + left))
            gy = int(round(base_y - yoff - top))
            mh, mw = mask.shape
            x0, y0 = gx, gy
            x1, y1 = gx + mw, gy + mh
            cx0, cy0 = max(0, x0), max(0, y0)
            cx1, cy1 = min(w, x1), min(h, y1)
            if cx1 > cx0 and cy1 > cy0:
                sub = mask[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
                alpha[cy0:cy1, cx0:cx1] = np.maximum(alpha[cy0:cy1, cx0:cx1], sub)
                col = np.array(self.color_at(cluster), np.float32)
                region = rgb[cy0:cy1, cx0:cx1]
                m3 = sub[..., None]
                region += (col - region) * m3
            pen_x += xadv

        if bold_px > 0:
            dil = _dilate(alpha, int(np.ceil(bold_px)))
            alpha = np.maximum(alpha, dil)
        return alpha, rgb, (pen_x - pad), ascent + pad

    def width(self) -> float:
        return sum(g[1] for g in self.glyphs)


def build_block(lines: list[RichText], bold_px: float = 0.0,
                line_gap: float = 0.0, super_scale: int = 2):
    """Render several RichText lines into one (alpha, rgb) block, centred."""
    rendered = [ln.render(bold_px) for ln in lines]
    widths = [r[0].shape[1] for r in rendered]
    heights = [r[0].shape[0] for r in rendered]
    total_w = int(max(widths)) + 8
    total_h = int(sum(heights) + line_gap * (len(lines) - 1)) + 8
    alpha = np.zeros((total_h, total_w), np.float32)
    rgb = np.zeros((total_h, total_w, 3), np.float32)
    y = 4
    for (a, c, _tw, _asc), hh in zip(rendered, heights):
        wid = a.shape[1]
        x = int((total_w - wid) / 2)
        alpha[y:y + hh, x:x + a.shape[1]] = np.maximum(
            alpha[y:y + hh, x:x + a.shape[1]], a)
        m3 = a[..., None]
        region = rgb[y:y + hh, x:x + a.shape[1]]
        region += (c - region) * m3
        y += hh + int(line_gap)
    return alpha, rgb


def composite_into(canvas: Image.Image, alpha: np.ndarray, rgb: np.ndarray,
                   center_x: float, top_y: float,
                   shadow: tuple[float, int, int] = (0.62, 0, 8),
                   glow: tuple[tuple, float] | None = None,
                   center_y: bool = False, shadow_px: int | None = None):
    """Composite a (alpha,rgb) block onto an RGBA PIL canvas with soft shadow.

    top_y is the block's top edge unless center_y=True, in which case it is the
    block's vertical centre (used for the full-frame intro/outro cards).
    """
    H, W = alpha.shape
    ax = int(round(center_x - W / 2))
    ay = int(round(top_y - H / 2)) if center_y else int(round(top_y))

    alpha_img = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L")
    rgb_img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")

    base = canvas.convert("RGBA")

    # soft drop shadow
    op, dx, dy = shadow
    if op > 0:
        blur = shadow_px if shadow_px is not None else max(2, int(H / 14) | 1)
        sh = alpha_img.filter(ImageFilter.GaussianBlur(blur))
        sh = sh.point(lambda v: int(v * op))
        sh_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh_layer.putalpha(sh)
        base.alpha_composite(sh_layer, (ax + dx, ay + dy))

    if glow is not None:
        gcol, gamt = glow
        gm = alpha_img.filter(ImageFilter.GaussianBlur(max(3, int(H / 10) | 1)))
        gm = gm.point(lambda v: int(v * gamt))
        gl = Image.new("RGBA", (W, H), gcol + (0,))
        gl.putalpha(gm)
        base.alpha_composite(gl, (ax, ay))

    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    txt.paste(rgb_img, (0, 0))
    txt.putalpha(alpha_img)
    base.alpha_composite(txt, (ax, ay))
    return base
