"""Frame renderer: Ken Burns motion, dissolves, embers, smoke, grade, grain.

Pipes raw BGR frames straight into ffmpeg, which burns the ASS caption track
(libass + HarfBuzz gives correct Devanagari shaping) and muxes the audio mix.
"""
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from timeline import SCENES, XFADE, W, H, FPS, VIDEO_DURATION

cv2.setNumThreads(2)
SRC = "assets/scenes"
UP = 2                      # source upscale factor for zoom headroom
N_FRAMES = int(round(VIDEO_DURATION * FPS))

# ------------------------------------------------------------------ utilities
def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def value_noise(rng, gw, gh, out_w, out_h):
    """Tileable-ish smooth value noise in [0,1]."""
    g = rng.random((gh, gw), dtype=np.float32)
    g = np.concatenate([g, g[:, :1]], axis=1)
    g = np.concatenate([g, g[:1, :]], axis=0)
    return cv2.resize(g, (out_w, out_h), interpolation=cv2.INTER_CUBIC)


def octave_noise(rng, out_w, out_h, octaves=4, base=6, persistence=0.55):
    acc = np.zeros((out_h, out_w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        n = base * (2 ** o)
        acc += amp * value_noise(rng, n, max(3, int(n * out_h / out_w)), out_w, out_h)
        tot += amp
        amp *= persistence
    acc /= tot
    acc -= acc.min()
    acc /= max(1e-6, acc.max())
    return acc


# ------------------------------------------------------------------ load art
_cache = {}


def load(name):
    if name not in _cache:
        im = cv2.imread(os.path.join(SRC, name), cv2.IMREAD_COLOR)
        if im is None:
            raise FileNotFoundError(name)
        im = cv2.resize(im, (im.shape[1] * UP, im.shape[0] * UP), interpolation=cv2.INTER_LANCZOS4)
        _cache[name] = im
    return _cache[name]


ASPECT = W / H


def shot(idx, t):
    name, a, b, z0, z1, p0, p1 = SCENES[idx]
    img = load(name)
    sh, sw = img.shape[:2]
    e = float(smoothstep((t - a) / max(1e-6, b - a)))
    z = z0 + (z1 - z0) * e
    px = p0[0] + (p1[0] - p0[0]) * e
    py = p0[1] + (p1[1] - p0[1]) * e

    ch = sh / z
    cw = ch * ASPECT
    if cw > sw:
        cw = sw
        ch = cw / ASPECT
    x0 = min(max(px * sw - cw / 2.0, 0.0), sw - cw)
    y0 = min(max(py * sh - ch / 2.0, 0.0), sh - ch)
    s = W / cw
    M = np.array([[s, 0, -x0 * s], [0, s, -y0 * s]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def locate(t):
    for i, sc in enumerate(SCENES):
        if sc[1] <= t < sc[2]:
            return i
    return len(SCENES) - 1


# ------------------------------------------------------------------ overlays
rng = np.random.default_rng(7)

# vignette
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
VIG = (1.0 - 0.30 * np.clip(r - 0.35, 0, 1.4) ** 1.7)[..., None].astype(np.float32)

# soft caption scrim: a gentle dark band behind the lower-third text so the
# captions stay legible over the busier parts of the painting
_band = np.exp(-((np.arange(H, dtype=np.float32) - 1430.0) / 250.0) ** 2)
_floor = np.clip((np.arange(H, dtype=np.float32) - 1500.0) / 420.0, 0, 1) * 0.10
SCRIM = (1.0 - 0.26 * _band - _floor)[:, None, None].astype(np.float32)
VMASK = (VIG * SCRIM).astype(np.float32)

# warm bloom tint (BGR)
WARM = np.array([0.62, 0.86, 1.0], np.float32)

# smoke layers (small, scrolled + upscaled each frame)
SW, SH = 270, 480
SMOKE = [octave_noise(rng, SW, SH, 4, 5, 0.6), octave_noise(rng, SW, SH, 4, 9, 0.5)]
SMOKE = [np.clip((s - 0.42) / 0.58, 0, 1) ** 1.6 for s in SMOKE]

# embers
NE = 80
EX = rng.random(NE).astype(np.float32)
EY = rng.random(NE).astype(np.float32)
ESP = (0.012 + 0.030 * rng.random(NE)).astype(np.float32)
EAMP = (0.006 + 0.022 * rng.random(NE)).astype(np.float32)
EFRQ = (0.25 + 0.75 * rng.random(NE)).astype(np.float32)
EPH = (rng.random(NE) * 6.283).astype(np.float32)
ESZ = (2.0 + 5.0 * rng.random(NE)).astype(np.float32)
EBR = (0.35 + 0.65 * rng.random(NE)).astype(np.float32)

# grain bank
GRAIN = [np.repeat(np.clip(128 + rng.normal(0, 1.0, (H, W, 1)) * 42, 0, 255)
                   .astype(np.uint8), 3, axis=2) for _ in range(8)]

# colour LUT: gentle filmic lift + warm shadows
_x = np.arange(256, dtype=np.float32) / 255.0
_c = np.clip((_x - 0.5) * 1.055 + 0.5, 0, 1)
_c = _c ** 0.985
LUT = np.stack([
    np.clip(_c * 255.0 + 3.0 * (1 - _c), 0, 255),   # B  (lift shadows slightly cool)
    np.clip(_c * 255.0 + 1.5 * (1 - _c), 0, 255),   # G
    np.clip(_c * 255.0 + 5.0 * (1 - _c), 0, 255),   # R  (warm)
], axis=-1).astype(np.uint8)[None, ...]


def scroll_noise(tex, dx, dy):
    h, w = tex.shape
    sx, sy = int(dx) % w, int(dy) % h
    out = np.roll(np.roll(tex, sy, axis=0), sx, axis=1)
    return out


def effects(frame, t, fi):
    f = frame.astype(np.float32)

    # --- bloom (quarter res) -----------------------------------------
    small = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    lum = small @ np.array([0.114, 0.587, 0.299], np.float32)
    bright = np.clip((lum - 168.0) / 87.0, 0, 1)
    blur = cv2.GaussianBlur(bright, (0, 0), 9.0)
    bloom = cv2.resize(blur, (W, H), interpolation=cv2.INTER_LINEAR)[..., None] * WARM
    f += bloom * 26.0

    # --- drifting smoke ----------------------------------------------
    s1 = scroll_noise(SMOKE[0], t * 5.0, -t * 9.0)
    s2 = scroll_noise(SMOKE[1], -t * 8.0, -t * 15.0)
    sm = cv2.resize(0.62 * s1 + 0.38 * s2, (W, H), interpolation=cv2.INTER_LINEAR)
    sm = np.clip(sm, 0, 1)[..., None]
    # smoke reads as warm haze, strongest in the lower half
    grad = np.clip((yy / H - 0.18) / 0.82, 0, 1)[..., None] ** 1.2
    f += sm * grad * np.array([44.0, 52.0, 60.0], np.float32) * 0.55

    # --- embers --------------------------------------------------------
    py = (EY - ESP * t) % 1.18 - 0.09
    px = EX + EAMP * np.sin(EFRQ * t + EPH)
    tw = 0.55 + 0.45 * np.sin(1.7 * EFRQ * t + EPH * 2.1)
    for i in range(NE):
        x = px[i] * W
        y = py[i] * H
        s = ESZ[i]
        x0, x1 = int(x - s * 3), int(x + s * 3 + 1)
        y0, y1 = int(y - s * 3), int(y + s * 3 + 1)
        if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
            continue
        cx0, cy0 = max(0, x0), max(0, y0)
        cx1, cy1 = min(W, x1), min(H, y1)
        gx = np.arange(cx0, cx1, dtype=np.float32) - x
        gy = np.arange(cy0, cy1, dtype=np.float32) - y
        d2 = gy[:, None] ** 2 + gx[None, :] ** 2
        g = np.exp(-d2 / (2.0 * s * s)) * (EBR[i] * tw[i])
        f[cy0:cy1, cx0:cx1] += g[..., None] * np.array([40.0, 130.0, 235.0], np.float32)

    # --- grade, vignette, grain ---------------------------------------
    f *= VMASK
    np.clip(f, 0, 255, out=f)
    out = cv2.LUT(f.astype(np.uint8), LUT)
    out = cv2.addWeighted(out, 1.0, GRAIN[fi % 8], 0.035, -4.48)

    # --- fades ----------------------------------------------------------
    fade = 1.0
    if t < 0.65:
        fade = t / 0.65
    elif t > VIDEO_DURATION - 0.85:
        fade = max(0.0, (VIDEO_DURATION - t) / 0.85)
    if fade < 1.0:
        out = (out.astype(np.float32) * fade).astype(np.uint8)
    return out


# ------------------------------------------------------------------ pipeline
def main():
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs("video", exist_ok=True)

    vf = (
        "ass=work/captions.ass:fontsdir=assets/fonts,"
        "format=yuv420p"
    )
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "warning", "-stats",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", "work/mix.wav",
        "-vf", vf,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-maxrate", "6M", "-bufsize", "12M",
        "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
        "-g", str(FPS * 2), "-bf", "2", "-refs", "3",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-movflags", "+faststart",
        "-t", f"{VIDEO_DURATION:.3f}",
        "video/ravana-final-teaching-short.mp4",
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, bufsize=10 ** 8)

    try:
        for fi in range(N_FRAMES):
            t = fi / FPS
            i = locate(t)
            base = shot(i, t)
            d = t - SCENES[i][1]
            if i > 0 and d < XFADE:
                prev = shot(i - 1, t)
                a = float(smoothstep(d / XFADE))
                base = cv2.addWeighted(prev, 1.0 - a, base, a, 0.0)
            frame = effects(base, t, fi)
            proc.stdin.write(frame.tobytes())
            if fi % 150 == 0:
                print(f"frame {fi}/{N_FRAMES}  t={t:6.2f}s  shot={i}", flush=True)
    finally:
        proc.stdin.close()
        rc = proc.wait()
    print("ffmpeg exit", rc, flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
