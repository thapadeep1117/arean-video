#!/usr/bin/env python3
"""
Generates an original, royalty-free ambient score for the short:
a D-drone tanpura (Sa-Pa-Sa-Sa), a soft sub pad and distant temple bells,
then a convolution reverb. Written to build/music.wav.

    python3 tools/score.py build/music.wav [duration_seconds]
"""
import os
import sys
import wave

import numpy as np

SR = 44100
DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 245.0
OUT = sys.argv[1] if len(sys.argv) > 1 else "build/music.wav"

# D drone
D2, A2, D3 = 73.42, 110.00, 146.83


def tanpura_note(freq, dur, sr=SR, amp=0.5, jawari=1.0):
    """A plucked tanpura string: harmonic stack with individual decays."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n, np.float32)
    partials = [(1, 1.00, 1.00), (2, 0.55, 0.72), (3, 0.34, 0.55),
                (4, 0.22, 0.42), (5, 0.15, 0.33), (6, 0.10, 0.27),
                (7, 0.07, 0.22), (9, 0.045, 0.17)]
    for k, (h, a, dec) in enumerate(partials):
        f = freq * h * (1.0 + 0.0007 * ((h % 3) - 1))
        d = dec * 0.55
        env = np.exp(-t / d)
        # jawari: high partials bloom a touch after the attack
        bloom = 1.0 - np.exp(-t / 0.012)
        out += (a * (jawari if h > 3 else 1.0)) * env * bloom * \
            np.sin(2 * np.pi * f * t + k * 0.7).astype(np.float32)
    attack = 1.0 - np.exp(-t / 0.004)
    out *= attack
    # soft body resonance
    out += 0.10 * np.sin(2 * np.pi * freq * t) * np.exp(-t / 1.6)
    m = np.max(np.abs(out)) or 1.0
    return (out / m * amp).astype(np.float32)


def bell(freq, dur=4.5, sr=SR, amp=0.16):
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n, np.float32)
    for h, a, d in [(1, 1.0, 2.4), (2.01, 0.5, 1.7), (2.99, 0.28, 1.2),
                    (4.07, 0.15, 0.8), (5.42, 0.08, 0.55), (6.79, 0.05, 0.4)]:
        out += a * np.exp(-t / d) * np.sin(2 * np.pi * freq * h * t)
    out *= (1 - np.exp(-t / 0.002))
    return (out / (np.max(np.abs(out)) or 1) * amp).astype(np.float32)


def reverb_ir(dur=2.1, sr=SR, decay=3.2):
    n = int(dur * sr)
    t = np.arange(n) / sr
    rng = np.random.default_rng(11)
    noise = rng.normal(0, 1, n).astype(np.float32)
    # simple one-pole lowpass to make it a warm hall rather than white hiss
    lp = np.zeros(n, np.float32)
    a = 0.30
    prev = 0.0
    for i in range(n):
        prev = a * noise[i] + (1 - a) * prev
        lp[i] = prev
    ir = lp * np.exp(-t * decay)
    ir[: int(0.018 * sr)] *= np.linspace(0, 1, int(0.018 * sr))
    return (ir / (np.max(np.abs(ir)) or 1)).astype(np.float32)


def convolve(x, ir):
    n = 1
    while n < len(x) + len(ir):
        n *= 2
    X = np.fft.rfft(x, n)
    H = np.fft.rfft(ir, n)
    y = np.fft.irfft(X * H, n)[: len(x)]
    return y.astype(np.float32)


def main():
    n = int(DUR * SR)
    dry = np.zeros(n, np.float32)

    # --- tanpura cycle: Pa2, Sa3, Sa3, Sa2 at a slow 1.5s pulse
    cycle = [(A2, 1.00), (D3, 1.00), (D3, 0.85), (D2, 1.15)]
    step = 1.50
    t0 = 0.0
    i = 0
    while t0 < DUR - 1:
        freq, amp = cycle[i % 4]
        note = tanpura_note(freq, min(6.0, DUR - t0), amp=0.30 * amp)
        s = int(t0 * SR)
        e = min(n, s + len(note))
        dry[s:e] += note[: e - s]
        t0 += step
        i += 1

    # --- sub pad (very quiet, gives the low body)
    t = np.arange(n) / SR
    pad = (np.sin(2 * np.pi * D2 * t) * 0.5 + np.sin(2 * np.pi * D3 * t) * 0.22
           + np.sin(2 * np.pi * A2 * 0.5 * t) * 0.18)
    pad *= 0.055 * (0.80 + 0.20 * np.sin(2 * np.pi * 0.055 * t))
    pad *= np.clip(t / 3.0, 0, 1) * np.clip((DUR - t) / 4.0, 0, 1)
    dry += pad.astype(np.float32)

    # --- distant bells spread across the piece
    for frac, f, a in [(0.12, 587.33, 0.10), (0.29, 440.00, 0.085),
                       (0.455, 587.33, 0.075), (0.62, 440.00, 0.085),
                       (0.78, 587.33, 0.070), (0.92, 659.26, 0.095)]:
        at = frac * DUR
        b = bell(f, dur=5.0, amp=a)
        s = int(at * SR)
        e = min(n, s + len(b))
        dry[s:e] += b[: e - s]

    # --- warm reverb
    wet = convolve(dry, reverb_ir())
    mix = dry * 0.62 + wet * 0.55

    # gentle lowpass (removes any harshness, keeps it "under" a voice)
    k = 0.25
    sm = np.copy(mix)
    for _ in range(2):
        sm[1:] = sm[1:] * (1 - k) + sm[:-1] * k
    mix = sm

    # fades
    fade_in = int(1.8 * SR)
    mix[:fade_in] *= np.linspace(0, 1, fade_in) ** 1.4
    fade_out = int(4.0 * SR)
    mix[-fade_out:] *= np.linspace(1, 0, fade_out) ** 1.6

    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak * 0.55          # leave headroom; ducking happens at mix time

    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with wave.open(OUT, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    print(f"wrote {OUT}  {len(mix)/SR:.1f}s")


if __name__ == "__main__":
    main()
