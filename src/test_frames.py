"""Render a handful of still frames + burn captions, for visual QA."""
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import render as R
from timeline import FPS, W, H

TIMES = [1.6, 3.6, 9.0, 14.5, 22.0, 30.5, 36.5, 43.5, 46.1, 49.5,
         57.2, 62.0, 67.2, 69.5, 79.0, 84.5, 89.5, 94.8]

os.makedirs("work/qa", exist_ok=True)
for t in TIMES:
    i = R.locate(t)
    base = R.shot(i, t)
    from timeline import SCENES, XFADE
    d = t - SCENES[i][1]
    if i > 0 and d < XFADE:
        prev = R.shot(i - 1, t)
        a = float(R.smoothstep(d / XFADE))
        base = cv2.addWeighted(prev, 1.0 - a, base, a, 0.0)
    fr = R.effects(base, t, int(t * FPS))
    raw = f"work/qa/raw_{t:05.1f}.png"
    cv2.imwrite(raw, fr)
    out = f"work/qa/cap_{t:05.1f}.jpg"
    cmd = [R.__dict__.get("ff") or __import__("imageio_ffmpeg").get_ffmpeg_exe(),
           "-y", "-hide_banner", "-loglevel", "error",
           "-i", raw, "-vf",
           f"setpts=PTS+{t}/TB,ass=work/captions.ass:fontsdir=assets/fonts",
           "-frames:v", "1", "-q:v", "3", out]
    subprocess.run(cmd, check=True)
    os.remove(raw)
    print("qa", out, flush=True)

# contact sheet
sheet = np.zeros((H // 3 * 3, W // 3 * 6, 3), np.uint8)
for k, t in enumerate(TIMES):
    im = cv2.imread(f"work/qa/cap_{t:05.1f}.jpg")
    im = cv2.resize(im, (W // 3, H // 3), interpolation=cv2.INTER_AREA)
    sheet[(k // 6) * (H // 3):(k // 6 + 1) * (H // 3),
          (k % 6) * (W // 3):(k % 6 + 1) * (W // 3)] = im
cv2.imwrite("work/qa_sheet.jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
print("sheet work/qa_sheet.jpg")
