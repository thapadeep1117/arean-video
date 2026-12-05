#!/usr/bin/env python3
"""
Probes the voiceover MP3: exact decoded duration, speech span and pause list.

The numbers feed tools/timeline.py so caption/scene boundaries snap to the
real pauses in the narration. Usage:

    python3 tools/analyze_audio.py <voiceover.mp3>
"""
from __future__ import annotations

import subprocess
import sys
import os
import struct

import numpy as np

SR = 16000
WIN = 0.025          # RMS window
HOP = 0.010
THRESH_DB = -40.0    # speech is well above this on clean ElevenLabs VO
MIN_PAUSE = 0.28     # pauses shorter than this are just consonant gaps


def ffmpeg_bin() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def decode(path: str) -> tuple[np.ndarray, float]:
    """Decode to mono float32 at SR. Returns (samples, exact_original_seconds)."""
    ff = ffmpeg_bin()
    # exact original duration in seconds from the decoded 44.1k PCM (native rate)
    p = subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-i", path,
         "-f", "f32le", "-ac", "1", "-ar", "44100", "-"],
        capture_output=True, check=True)
    pcm44 = np.frombuffer(p.stdout, dtype=np.float32)
    dur_exact = len(pcm44) / 44100.0

    p2 = subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-i", path,
         "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True, check=True)
    x = np.frombuffer(p2.stdout, dtype=np.float32).copy()
    return x, dur_exact


def main() -> None:
    path = sys.argv[1]
    x, dur = decode(path)
    n = len(x)
    print(f"# decoded {n/SR:.3f}s @ {SR}Hz   exact_duration={dur:.4f}s")

    win = int(WIN * SR)
    hop = int(HOP * SR)
    nfr = max(1, (n - win) // hop + 1)
    frames = np.lib.stride_tricks.as_strided(
        x, shape=(nfr, win), strides=(hop * x.itemsize, x.itemsize))
    rms = np.sqrt((frames.astype(np.float64) ** 2).mean(axis=1))
    db = 20 * np.log10(np.maximum(rms, 1e-9))
    speech = db > THRESH_DB

    # fill tiny holes (< 60 ms) so consonant closures don't count as pauses:
    # find runs of silence and fill the short ones wholesale (no chain-fill)
    k = max(1, int(0.06 / HOP))
    i = 0
    while i < len(speech):
        if not speech[i]:
            j = i
            while j < len(speech) and not speech[j]:
                j += 1
            if (j - i) <= k and i > 0 and j < len(speech):
                speech[i:j] = True
            i = j
        else:
            i += 1

    segs = []
    t = 0
    in_seg = False
    for i, s in enumerate(speech):
        if s and not in_seg:
            start = i * HOP
            in_seg = True
        elif not s and in_seg:
            segs.append((start, i * HOP))
            in_seg = False
    if in_seg:
        segs.append((start, len(speech) * HOP))

    # merge segments separated by gaps < MIN_PAUSE
    merged = []
    for s0, s1 in segs:
        if merged and s0 - merged[-1][1] < MIN_PAUSE:
            merged[-1] = (merged[-1][0], s1)
        else:
            merged.append((s0, s1))

    pauses = [(merged[i][1], merged[i + 1][0]) for i in range(len(merged) - 1)]
    speech_start = merged[0][0]
    speech_end = merged[-1][1]

    print(f"# speech segments: {len(merged)}   pauses: {len(pauses)}")
    print(f"SPEECH_START = {speech_start:.4f}")
    print(f"SPEECH_END   = {speech_end:.4f}")
    print(f"DURATION     = {dur:.4f}")
    print("PAUSES = [")
    for a, b in pauses:
        print(f"    ({a:.4f}, {b:.4f}),")
    print("]")
    print("# first 5 speech segs:", [(round(a, 2), round(b, 2)) for a, b in merged[:5]])
    print("# last 3 speech segs:", [(round(a, 2), round(b, 2)) for a, b in merged[-3:]])
    print(f"# tail silence after last word: {dur - speech_end:.3f}s")
    print(f"# lead silence before first word: {speech_start:.3f}s")


if __name__ == "__main__":
    main()
