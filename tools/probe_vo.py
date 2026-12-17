#!/usr/bin/env python3
"""
Probes the voiceover MP3: exact duration (by decoding and counting samples),
speech span, and the pauses inside it. Writes tools/vo_timing.json, which
timeline.py reads, so the video length is always derived from the real file.

usage: probe_vo.py <voiceover.mp3>
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FF = os.environ.get("FF") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
FPS = 30
SR = 44100
THRESH_DB = -35.0
MIN_PAUSE = 0.15


def decode(path, sr, fmt):
    raw = subprocess.run(
        [FF, "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", fmt, "-"],
        check=True, capture_output=True).stdout
    return raw


def main():
    src = sys.argv[1]
    # exact duration: count decoded samples at native-ish rate
    pcm = np.frombuffer(decode(src, SR, "s16le"), dtype=np.int16)
    duration = len(pcm) / SR

    x = np.frombuffer(decode(src, 16000, "f32le"), dtype=np.float32)
    sr = 16000
    hop, win = int(0.02 * sr), int(0.05 * sr)
    n = (len(x) - win) // hop
    idx = np.arange(n)[:, None] * hop + np.arange(win)[None, :]
    rms = np.sqrt(np.mean(x[idx] ** 2, axis=1))
    db = 20 * np.log10(rms + 1e-9)
    t = np.arange(n) * 0.02
    sp = db > THRESH_DB

    first = int(np.argmax(sp))
    last = n - 1 - int(np.argmax(sp[::-1]))
    speech_start = round(float(t[first]), 3)
    speech_end = round(float(t[last] + 0.05), 3)

    pauses = []
    i = first
    while i <= last:
        if not sp[i]:
            j = i
            while j <= last and not sp[j]:
                j += 1
            if (j - i) * 0.02 >= MIN_PAUSE:
                pauses.append([round(float(t[i]), 3), round(float(t[j - 1] + 0.02), 3)])
            i = j
        else:
            i += 1

    out = {
        "source": os.path.basename(src),
        "duration": round(duration, 6),
        "frames_30fps": int(round(duration * FPS)),
        "speech_start": speech_start,
        "speech_end": speech_end,
        "pauses": pauses,
    }
    path = os.path.join(HERE, "vo_timing.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"duration {duration:.4f}s  frames@30 {out['frames_30fps']}  "
          f"speech {speech_start:.2f}-{speech_end:.2f}s  pauses {len(pauses)}")


if __name__ == "__main__":
    main()
