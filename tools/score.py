#!/usr/bin/env python3
"""
Generates an original, royalty-free devotional score for the Hanuman video
(224.0s):
  - D-drone tanpura cycle (Pa2 - Sa3 - Sa3 - Sa2) with organic jawari bloom
  - Meditative sub-pad that swells gently during emotional peaks (Devas' boons,
    Jambavan's reminder, Hanuman's Vishwaroopa ocean leap, Jai Bajrangbali)
  - Sacred temple bells (ghanti) aligned to narrative turning points
  - Warm hall convolution reverb
"""
import os
import sys
import wave

import numpy as np

SR = 44100
DUR = 224.0
OUT = sys.argv[1] if len(sys.argv) > 1 else "build/music_hanuman.wav"

# D drone (Sa = D, Pa = A)
D2, A2, D3, F3S, A3 = 73.42, 110.00, 146.83, 185.00, 220.00


def tanpura_note(freq, dur, sr=SR, amp=0.5, jawari=1.0):
    """A plucked tanpura string: harmonic stack with individual decays."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n, np.float32)
    partials = [
        (1, 1.00, 1.00), (2, 0.55, 0.74), (3, 0.35, 0.56),
        (4, 0.22, 0.43), (5, 0.15, 0.34), (6, 0.10, 0.27),
        (7, 0.07, 0.22), (9, 0.045, 0.17),
    ]
    for k, (h, a, dec) in enumerate(partials):
        f = freq * h * (1.0 + 0.0007 * ((h % 3) - 1))
        d = dec * 0.58
        env = np.exp(-t / d)
        bloom = 1.0 - np.exp(-t / 0.012)
        out += (a * (jawari if h > 3 else 1.0)) * env * bloom * \
            np.sin(2 * np.pi * f * t + k * 0.7).astype(np.float32)
    attack = 1.0 - np.exp(-t / 0.004)
    out *= attack
    out += 0.11 * np.sin(2 * np.pi * freq * t) * np.exp(-t / 1.7)
    m = np.max(np.abs(out)) or 1.0
    return (out / m * amp).astype(np.float32)


def bell(freq, dur=5.0, sr=SR, amp=0.15):
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n, np.float32)
    for h, a, d in [
        (1.00, 1.00, 2.6), (2.01, 0.48, 1.8), (2.99, 0.27, 1.25),
        (4.07, 0.14, 0.85), (5.42, 0.08, 0.55), (6.79, 0.05, 0.40),
    ]:
        out += a * np.exp(-t / d) * np.sin(2 * np.pi * freq * h * t)
    out *= (1 - np.exp(-t / 0.002))
    return (out / (np.max(np.abs(out)) or 1) * amp).astype(np.float32)


def warm_swell(dur, freqs, sr=SR, amp=0.11):
    """Soft devotional chord swell (like a distant bansuri/harmonium aura)."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6
    out = np.zeros(n, np.float32)
    for i, f in enumerate(freqs):
        vib = 1.0 + 0.0015 * np.sin(2 * np.pi * (4.2 + 0.3 * i) * t)
        phase = 2 * np.pi * np.cumsum(f * vib) / sr
        out += np.sin(phase).astype(np.float32) * (0.65 ** i)
        out += 0.25 * np.sin(2 * phase).astype(np.float32) * (0.65 ** i)
    out *= env
    return (out / (np.max(np.abs(out)) or 1) * amp).astype(np.float32)


def reverb_ir(dur=2.2, sr=SR, decay=3.1):
    n = int(dur * sr)
    t = np.arange(n) / sr
    rng = np.random.default_rng(11)
    noise = rng.normal(0, 1, n).astype(np.float32)
    lp = np.zeros(n, np.float32)
    a = 0.28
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

    # --- tanpura cycle: Pa2, Sa3, Sa3, Sa2 at a calm 1.55s pulse
    cycle = [(A2, 1.00), (D3, 1.00), (D3, 0.85), (D2, 1.15)]
    step = 1.55
    t0 = 0.0
    i = 0
    while t0 < DUR - 1:
        freq, amp = cycle[i % 4]
        note = tanpura_note(freq, min(6.2, DUR - t0), amp=0.29 * amp)
        s = int(t0 * SR)
        e = min(n, s + len(note))
        dry[s:e] += note[: e - s]
        t0 += step
        i += 1

    # --- warm low drone pad
    t = np.arange(n) / SR
    pad = (np.sin(2 * np.pi * D2 * t) * 0.52
           + np.sin(2 * np.pi * D3 * t) * 0.22
           + np.sin(2 * np.pi * A2 * 0.5 * t) * 0.18)
    pad *= 0.055 * (0.82 + 0.18 * np.sin(2 * np.pi * 0.048 * t))
    pad *= np.clip(t / 2.5, 0, 1) * np.clip((DUR - t) / 4.0, 0, 1)
    dry += pad.astype(np.float32)

    # --- emotional harmonic swells at heroic/devotional turning points
    swells = [
        (0.1,   7.5, [D3, A3, D3 * 2], 0.085),     # Opening aura
        (19.5, 11.0, [D3, F3S, A3],    0.080),     # Childhood leap toward sun
        (69.5, 14.0, [D3, F3S, A3, D3 * 2], 0.095),# Devas granting boons
        (127.0,13.0, [A2, D3, A3],     0.085),     # Jambavan's reminder
        (143.2,16.5, [D3, F3S, A3, D3 * 2], 0.115),# Awakening & Ocean Leap!
        (194.5,14.0, [D3, A3, D3 * 2], 0.090),     # Core life lesson
        (212.5,10.5, [D3, F3S, A3, D3 * 2], 0.120),# Jai Bajrangbali + End card
    ]
    for st, dur, freqs, amp in swells:
        sw = warm_swell(dur, freqs, amp=amp)
        s = int(st * SR)
        e = min(n, s + len(sw))
        dry[s:e] += sw[: e - s]

    # --- distant sacred temple bells on real story beats
    bells = [
        (0.25,  587.33, 0.105),   # Title lockup
        (19.80, 587.33, 0.080),   # Leap to sun
        (49.60, 440.00, 0.075),   # Vayu Dev
        (69.80, 587.33, 0.095),   # Devas' boons
        (102.40,440.00, 0.075),   # Ocean shore
        (127.10,587.33, 0.085),   # Jambavan speaks
        (143.50,659.26, 0.100),   # Hanuman awakens
        (150.90,587.33, 0.105),   # Colossal leap
        (195.00,587.33, 0.080),   # Inner Shakti lesson
        (212.95,659.26, 0.115),   # Jai Bajrangbali!
        (218.85,587.33, 0.105),   # End card
    ]
    for at, f, a in bells:
        b = bell(f, dur=5.2, amp=a)
        s = int(at * SR)
        e = min(n, s + len(b))
        dry[s:e] += b[: e - s]

    # --- warm hall convolution reverb
    wet = convolve(dry, reverb_ir())
    mix = dry * 0.60 + wet * 0.56

    # gentle lowpass so score sits warmly underneath spoken Hindi consonants
    k = 0.25
    sm = np.copy(mix)
    for _ in range(2):
        sm[1:] = sm[1:] * (1 - k) + sm[:-1] * k
    mix = sm

    # smooth master fades
    fade_in = int(1.6 * SR)
    mix[:fade_in] *= np.linspace(0, 1, fade_in) ** 1.4
    fade_out = int(3.8 * SR)
    mix[-fade_out:] *= np.linspace(1, 0, fade_out) ** 1.6

    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak * 0.56

    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with wave.open(OUT, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    print(f"wrote {OUT}  {len(mix)/SR:.1f}s")


if __name__ == "__main__":
    main()
