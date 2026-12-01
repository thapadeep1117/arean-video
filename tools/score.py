#!/usr/bin/env python3
"""score.py — synthesises the background score (build/music.wav, 48 kHz stereo).

A tanpura-style drone in D (Sa = 146.83 Hz) with slow harmonic shimmer, a soft
pad and a distant temple bell every ~16 s. Deliberately sparse: it sits under
the narration and is side-chain ducked by build.sh.
"""
import os
import sys
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000


def drone(t, f0, amp=1.0, detune=0.0):
    f = f0 * (1.0 + detune)
    # tanpura-ish spectrum: strong fundamental + 2nd/3rd harmonics with own beats
    h = [(1.0, 1.00, 0.11), (2.0, 0.42, 0.07), (3.0, 0.22, 0.05), (4.0, 0.12, 0.03)]
    out = np.zeros_like(t)
    for mult, a, beat in h:
        out += a * np.sin(2 * np.pi * f * mult * t + 0.4 * mult)
        out += 0.45 * a * np.sin(2 * np.pi * f * mult * (1 + 0.0008) * t + 1.1)
    lfo = 0.82 + 0.18 * np.sin(2 * np.pi * 0.055 * t + 0.7)
    return amp * out * lfo


def pad(t, notes, amp=1.0):
    out = np.zeros_like(t)
    for i, f in enumerate(notes):
        for k, a in ((1, 1.0), (2, 0.35), (3, 0.15)):
            out += a * np.sin(2 * np.pi * f * k * t + 0.3 * k + i)
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * 0.021 * t + 2.0)
    return amp * out * swell / len(notes)


def bell(t, when, f=587.33, amp=0.20, length=5.0):
    out = np.zeros_like(t)
    m = (t >= when) & (t < when + length)
    tt = t[m] - when
    env = np.exp(-tt * 1.35)
    out[m] = amp * env * (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tt)
                          + 0.22 * np.sin(2 * np.pi * f * 5.4 * tt))
    return out


def reverb(x, sr=SR, wet=0.35):
    # cheap Schroeder-ish: a few decaying comb taps
    y = x.copy()
    for d, g in ((0.031, 0.42), (0.047, 0.34), (0.071, 0.26), (0.113, 0.19)):
        n = int(d * sr)
        buf = np.zeros_like(x)
        buf[n:] = x[:-n] * g
        y += buf
    return (1 - wet) * x + wet * (y / (1 + wet))


def main():
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 90.6
    n = int(dur * SR)
    t = np.arange(n) / SR

    d2 = 73.42
    left = drone(t, d2, 0.22) + drone(t, d2 * 1.5, 0.13, 0.0012) + drone(t, d2 * 2, 0.10, -0.0011)
    right = drone(t, d2, 0.22, 0.0007) + drone(t, d2 * 1.5, 0.13, -0.0009) + drone(t, d2 * 2, 0.10, 0.0013)

    # pad: D minor-ish shimmer, very quiet
    chords = [(d2 * 4, d2 * 4.75, d2 * 6), (d2 * 4, d2 * 4.75, d2 * 5.6)]
    padL = pad(t, chords[0], 0.055) + pad(t, chords[1], 0.035)
    padR = pad(t, chords[0], 0.055) + pad(t, chords[1], 0.035)

    L = left + padL
    R = right + padR

    for when, f in ((6.0, 587.33), (22.0, 440.0), (38.0, 587.33), (54.0, 493.88),
                    (70.0, 587.33), (85.0, 880.0)):
        b = bell(t, when, f)
        L += b * 0.95
        R += b

    L, R = reverb(L), reverb(R)
    # slow global swell so it breathes
    env = np.minimum(1.0, t / 3.0) * np.minimum(1.0, (dur - t) / 4.0)
    L *= env
    R *= env
    peak = max(np.abs(L).max(), np.abs(R).max())
    L, R = L / peak * 0.62, R / peak * 0.62

    pcm = (np.stack([L, R], axis=1) * 32767).astype(np.int16)
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    path = os.path.join(ROOT, "build", "music.wav")
    with wave.open(path, "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote {path } ({dur:.1f}s)")


if __name__ == "__main__":
    main()
