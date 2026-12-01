#!/usr/bin/env python3
"""render.py — paints every background frame of the Short, streams raw RGB.

    python3 tools/render.py --out - | ffmpeg -f rawvideo ...

1080x1920 @ 30 fps: six AI-painted scenes with a Ken-Burns move and cross-fades,
a warm film grade, vignette, grain, a dimmed opening for the title card and a
gold progress bar.  All lettering is burnt afterwards by libass
(build/overlay.ass), which shapes Devanagari correctly.
"""
import argparse
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30

SCENES = [
    # (image, start, end, zoom_from, zoom_to, pan_x, pan_y)
    ("scene1.jpg", 0.00, 13.42, 1.06, 1.16, 0.00, -0.02),
    ("scene2.jpg", 13.42, 27.08, 1.16, 1.05, -0.03, 0.10),
    ("scene3.jpg", 27.08, 45.90, 1.05, 1.17, 0.03, -0.04),
    ("scene4.jpg", 45.90, 56.48, 1.15, 1.05, -0.02, 0.06),
    ("scene5.jpg", 56.48, 73.57, 1.06, 1.16, 0.02, 0.08),
    ("scene6.jpg", 73.57, 90.08, 1.17, 1.04, -0.02, -0.06),
]
XFADE = 0.45
TITLE_IN, TITLE_OUT = 0.15, 5.05
SAT = 1.10


def make_mask():
    """vignette * bottom/top scrim as one fixed-point multiplier (0..256)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = (xx / W - 0.5) * 2.0, (yy / H - 0.5) * 2.0
    r = np.sqrt(nx ** 2 * 0.85 + ny ** 2)
    vig = 1.0 - 0.42 * np.clip((r - 0.42) / 1.25, 0, 1) ** 1.5
    y = np.arange(H, dtype=np.float32)
    bottom = np.clip((y - 1180) / (H - 1180), 0, 1) ** 1.5 * 0.80
    top = np.clip((230 - y) / 230, 0, 1) ** 1.6 * 0.55
    scr = np.clip(bottom + top, 0, 0.88)[:, None]
    m = vig * (1.0 - scr)
    m = np.clip(m * 1.03, 0, 1.0)              # +3% overall gain
    return (m * 256).astype(np.uint16)[..., None]


def make_contrast_lut():
    i = np.arange(256, dtype=np.float32) / 255.0
    x = np.clip((i - 0.5) * 1.075 + 0.5, 0, 1) ** 1.02
    return (np.clip(x, 0, 1) * 255).astype(np.uint8)


class Scene:
    def __init__(self, path, start, end, z0, z1, px, py):
        im = Image.open(os.path.join(ROOT, "assets/scenes", path)).convert("RGB")
        im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
        # light prefilter: keeps the bilinear downscale from aliasing
        im = im.filter(ImageFilter.GaussianBlur(0.7))
        self.im = im.filter(ImageFilter.UnsharpMask(radius=2.4, percent=120, threshold=3))
        self.start, self.end = start, end
        self.z0, self.z1, self.px, self.py = z0, z1, px, py
        self.dur = end - start

    def frame(self, t):
        p = float(np.clip((t - self.start) / max(self.dur, 1e-3), 0, 1))
        e = 0.5 - 0.5 * math.cos(math.pi * p)              # ease in/out
        z = (self.z0 + (self.z1 - self.z0) * e) * (1.0 + 0.006 * math.sin(2 * math.pi * 0.23 * t))
        cw = min(W / z, self.im.width)
        ch = min(H / z, self.im.height)
        sx = max(0.0, self.im.width - cw) / 2
        sy = max(0.0, self.im.height - ch) / 2
        amt = 0.35 + 0.65 * e
        cx = self.im.width / 2 + self.px * sx * amt
        cy = self.im.height / 2 + self.py * sy * amt
        box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        return self.im.transform((W, H), Image.EXTENT, box, resample=Image.BILINEAR)


def fade_alpha(t, start, end, fin=0.35, fout=0.35):
    if t < start or t > end:
        return 0.0
    a = 1.0
    if t < start + fin:
        a = (t - start) / fin
    if t > end - fout:
        a = min(a, (end - t) / fout)
    return float(max(0.0, min(1.0, a)))


def load_layers():
    path = os.path.join(ROOT, "build/layers.json")
    if not os.path.exists(path):
        raise SystemExit("run tools/overlays.py first")
    out = []
    for e in json.load(open(path)):
        im = Image.open(os.path.join(ROOT, "build/layers", e["file"])).convert("RGBA")
        rgba = np.asarray(im)
        out.append((e, rgba[..., :3].astype(np.uint16), rgba[..., 3].astype(np.uint16)))
    return out


def stamp(frame, rgb, alpha, x, y, a):
    """alpha-composite one layer onto the uint8 frame (region only)."""
    if a <= 0.004:
        return
    lh, lw = alpha.shape
    x0, y0 = max(int(x), 0), max(int(y), 0)
    x1, y1 = min(int(x) + lw, W), min(int(y) + lh, H)
    if x1 <= x0 or y1 <= y0:
        return
    sx0, sy0 = x0 - int(x), y0 - int(y)
    al = alpha[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    col = rgb[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    a16 = ((al * int(round(256 * min(1.0, a)))) >> 8)[..., None]
    dst = frame[y0:y1, x0:x1].astype(np.uint16)
    dst = (dst * (256 - a16) + col * a16) >> 8
    frame[y0:y1, x0:x1] = dst.astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="-")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--stills-at", default="")
    args = ap.parse_args()

    tl = json.load(open(os.path.join(ROOT, "build/timeline.json")))
    dur = tl["duration"]
    n_frames = int(round(dur * FPS))

    mask, lut = make_mask(), make_contrast_lut()
    layers = load_layers()
    maskf = mask.astype(np.float32) / 256.0
    scenes = [Scene(*sc) for sc in SCENES]
    gold = np.array([233, 196, 106], dtype=np.uint8)

    def frame_at(t):
        idx = len(scenes) - 1
        for i, s in enumerate(scenes):
            if s.start <= t < s.end:
                idx = i
                break
        img = scenes[idx].frame(t)
        if idx + 1 < len(scenes) and scenes[idx].end - t < XFADE:
            a = 1.0 - (scenes[idx].end - t) / XFADE
            nxt = scenes[idx + 1].frame(max(t, scenes[idx + 1].start))
            img = Image.blend(img, nxt, a * a * 0.85)       # soft dissolve
        return img

    def render(t, fi):
        arr = np.asarray(frame_at(t))
        arr = lut[arr]
        x = arr.astype(np.float32)
        g = x[..., 0] * 0.299 + x[..., 1] * 0.587 + x[..., 2] * 0.114
        y = g[..., None] + (x - g[..., None]) * SAT
        ta = fade_alpha(t, TITLE_IN, TITLE_OUT, fin=0.7, fout=0.75)
        y *= maskf * (1.0 - 0.48 * ta) if ta > 0 else maskf
        np.clip(y, 0, 255, out=y)
        arr = y.astype(np.uint8)

        # progress bar
        pw = max(2, int(W * t / dur))
        arr[0:5, :, :] = (arr[0:5, :, :] * 0.35).astype(np.uint8)
        arr[0:5, :pw, :] = gold

        for e, rgb, al in layers:
            a = fade_alpha(t, e["start"], e["end"], e["fin"], e["fout"]) * e["opacity"]
            if a > 0.004:
                stamp(arr, rgb, al, e["x"], e["y"], a)

        if t < 0.8:
            arr = (arr.astype(np.float32) * (t / 0.8)).astype(np.uint8)
        if t > dur - 1.0:
            arr = (arr.astype(np.float32) * max(0.0, 1.0 - (t - (dur - 1.0)))).astype(np.uint8)
        return arr

    if args.stills:
        os.makedirs(args.stills, exist_ok=True)
        for ts in [float(x) for x in args.stills_at.split(",") if x.strip()]:
            fi = int(round(ts * FPS))
            Image.fromarray(render(ts, fi)).save(
                os.path.join(args.stills, f"still_{ts:07.2f}.png"))
        return

    out = sys.stdout.buffer if args.out == "-" else open(args.out, "wb")
    t1 = dur if args.end is None else args.end
    f0, f1 = int(round(args.start * FPS)), min(n_frames, int(round(t1 * FPS)))
    for fi in range(f0, f1):
        out.write(render(fi / FPS, fi).tobytes())
        if fi % 300 == 0:
            print(f"  frame {fi}/{f1}", file=sys.stderr, flush=True)
    out.flush()


if __name__ == "__main__":
    main()
