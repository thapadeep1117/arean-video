"""HarfBuzz + FreeType Devanagari text shaping and rasterisation for PIL.

Pillow without libraqm cannot shape Devanagari conjuncts or pre-base matras
(such as 'ि' or reph 'र्'). This lightweight helper shapes text with uharfbuzz
and rasterises glyphs via freetype-py, returning cached RGBA PIL images so
frame-by-frame rendering stays fast while Devanagari typography is 100% crisp.
"""
from __future__ import annotations

import freetype
import numpy as np
import uharfbuzz as hb
from PIL import Image


class ShapedFont:
    """Shaped Devanagari font face at a fixed pixel size with bitmap caching."""

    def __init__(self, path: str, size_px: float, weight: int | None = None):
        self.path = path
        self.size = float(size_px)
        blob = hb.Blob.from_file_path(path)
        self.hb_face = hb.Face(blob)
        self.hb_font = hb.Font(self.hb_face)
        scale = int(round(self.size * 64))
        self.hb_font.scale = (scale, scale)

        self.ft = freetype.Face(path)
        self.ft.set_char_size(scale)

        if weight is not None and self.ft.has_multiple_masters:
            try:
                self.hb_font.set_variations({"wght": float(weight)})
                mm = self.ft.get_variation_info()
                coords = []
                for ax in mm.axes:
                    if ax.tag == "wght":
                        coords.append(float(weight))
                    else:
                        coords.append(float(ax.default))
                self.ft.set_var_design_coords(coords)
            except Exception:
                pass

        self._glyph_cache: dict[int, tuple[np.ndarray, int, int]] = {}
        self._line_cache: dict[tuple, tuple[Image.Image, float, int]] = {}

    def _glyph_bitmap(self, gid: int) -> tuple[np.ndarray, int, int]:
        cached = self._glyph_cache.get(gid)
        if cached is not None:
            return cached
        self.ft.load_glyph(gid, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
        bmp = self.ft.glyph.bitmap
        if bmp.width == 0 or bmp.rows == 0:
            res = (np.zeros((1, 1), dtype=np.float32), 0, 0)
        else:
            arr = np.array(bmp.buffer, dtype=np.uint8).reshape(bmp.rows, bmp.pitch)
            arr = arr[:, : bmp.width].astype(np.float32) / 255.0
            res = (arr, int(self.ft.glyph.bitmap_left), int(self.ft.glyph.bitmap_top))
        self._glyph_cache[gid] = res
        return res

    def shape(self, text: str) -> list[tuple[int, float, float, float]]:
        """Shape one line of Hindi/Devanagari text."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.direction = "ltr"
        buf.script = "Deva"
        buf.language = "hi"
        hb.shape(self.hb_font, buf)
        out = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((
                info.codepoint,
                pos.x_advance / 64.0,
                pos.x_offset / 64.0,
                pos.y_offset / 64.0,
            ))
        return out

    def textlength(self, text: str) -> float:
        """Return horizontal advance width in pixels."""
        return sum(g[1] for g in self.shape(text))

    def render_line(
        self,
        text: str,
        fill: tuple[int, int, int],
        shadow: tuple[int, int, int] | None = (0, 0, 0),
        shadow_offset: tuple[int, int] = (3, 3),
    ) -> tuple[Image.Image, float, int]:
        """Render a single line to an RGBA PIL image.

        Returns (rgba_image, advance_width, pad_px). Results are cached.
        """
        key = (text, fill, shadow, shadow_offset)
        cached = self._line_cache.get(key)
        if cached is not None:
            return cached

        glyphs = self.shape(text)
        adv = sum(g[1] for g in glyphs)
        pad = max(8, int(round(self.size * 0.25)))
        ascent = int(round(self.size * 0.92))
        descent = int(round(self.size * 0.38))
        sx, sy = shadow_offset if shadow is not None else (0, 0)

        w = max(1, int(round(adv)) + pad * 2 + abs(sx) + 4)
        h = max(1, ascent + descent + pad * 2 + abs(sy) + 4)

        alpha = np.zeros((h, w), dtype=np.float32)
        pen_x = float(pad)
        base_y = float(pad + ascent)

        for gid, xadv, xoff, yoff in glyphs:
            mask, left, top = self._glyph_bitmap(gid)
            gx = int(round(pen_x + xoff + left))
            gy = int(round(base_y - yoff - top))
            mh, mw = mask.shape
            x0, y0 = gx, gy
            x1, y1 = gx + mw, gy + mh
            cx0, cy0 = max(0, x0), max(0, y0)
            cx1, cy1 = min(w, x1), min(h, y1)
            if cx1 > cx0 and cy1 > cy0:
                sub = mask[cy0 - y0 : cy1 - y0, cx0 - x0 : cx1 - x0]
                alpha[cy0:cy1, cx0:cx1] = np.maximum(alpha[cy0:cy1, cx0:cx1], sub)
            pen_x += xadv

        out = np.zeros((h, w, 4), dtype=np.uint8)

        # Draw crisp shadow first, then foreground glyphs composited on top.
        if shadow is not None:
            sh_a = np.zeros((h, w), dtype=np.float32)
            dx, dy = sx, sy
            src_y0 = max(0, -dy)
            src_y1 = min(h, h - dy)
            src_x0 = max(0, -dx)
            src_x1 = min(w, w - dx)
            dst_y0 = max(0, dy)
            dst_y1 = dst_y0 + (src_y1 - src_y0)
            dst_x0 = max(0, dx)
            dst_x1 = dst_x0 + (src_x1 - src_x0)
            if dst_y1 > dst_y0 and dst_x1 > dst_x0:
                sh_a[dst_y0:dst_y1, dst_x0:dst_x1] = alpha[src_y0:src_y1, src_x0:src_x1] * 0.85

            # Porter-Duff source-over: fg over shadow
            fg_a = alpha
            out_a = fg_a + sh_a * (1.0 - fg_a)
            safe_a = np.where(out_a > 1e-6, out_a, 1.0)
            for c in range(3):
                val = (fill[c] * fg_a + shadow[c] * sh_a * (1.0 - fg_a)) / safe_a
                out[:, :, c] = np.clip(val, 0, 255).astype(np.uint8)
            out[:, :, 3] = np.clip(out_a * 255.0, 0, 255).astype(np.uint8)
        else:
            for c in range(3):
                out[:, :, c] = fill[c]
            out[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)

        img = Image.fromarray(out, mode="RGBA")
        res = (img, adv, pad)
        self._line_cache[key] = res
        return res
