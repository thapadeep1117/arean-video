#!/usr/bin/env python3
"""Generate a soft ambient background score (tanpura-style drone + pads +
temple bells + a breathy bansuri flute line).

Usage: python3 tools/score.py build/music.wav [duration_seconds]
The score is intentionally quiet — build.sh sidechain-ducks it under the
voiceover, so it should sit well below the narration.
"""
import sys
import wave

import numpy as np

SR = 44100

# D-major-ish devotional palette (Sa = D3), matching the reference build.
DRONE = [(146.83, 0.50), (220.00, 0.34), (293.66, 0.24), (369.99, 0.11)]  # D A D F#
CHORDS = [
    [146.83, 220.00, 293.66, 369.99],  # D
    [123.47, 185.00, 293.66, 369.99],  # Bm
    [196.00, 246.94, 293.66, 392.00],  # G
    [220.00, 277.18, 329.63, 440.00],  # A
    [146.83, 220.00, 293.66, 369.99],  # D
    [123.47, 185.00, 293.66, 369.99],  # Bm
    [196.00, 246.94, 293.66, 392.00],  # G
    [220.00, 277.18, 329.63, 440.00],  # A
]
PENTA = [587.33, 659.25, 739.99, 880.00, 987.77]  # D E F# A B


def env_pluck(n: int, attack: float, decay: float) -> np.ndarray:
    tt = np.arange(n) / SR
    a = np.clip(tt / max(attack, 1e-4), 0, 1)
    return a * np.exp(-tt * decay)


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "build/music.wav"
    duration = float(sys.argv[2]) if len(sys.argv) > 2 else 129.28
    n = int(duration * SR)
    t = np.arange(n, dtype=np.float64) / SR

    # --- Tanpura drone: Sa - Pa - Sa' - Ga, slow breathing LFO ---
    lfo = 0.75 + 0.25 * np.sin(2 * np.pi * 0.07 * t)
    drone = np.zeros(n)
    for f, a in DRONE:
        drone += a * np.sin(2 * np.pi * f * t)
        drone += a * 0.25 * np.sin(2 * np.pi * f * 2 * t)
        drone += a * 0.08 * np.sin(2 * np.pi * f * 3 * t)
    drone *= lfo

    # --- Slow pad chords (one every ~18 s, 2.4 s crossfade) ---
    pad = np.zeros(n)
    seg = 18.0
    fade = 2.4
    for i, chord in enumerate(CHORDS):
        start = int(i * seg * SR)
        if start >= n:
            break
        end = min(n, int((i + 1) * seg * SR) + int(fade * SR))
        tt = t[start:end] - t[start]
        rel = (end / SR) - t[start:end]
        env = np.clip(tt / fade, 0, 1) * np.clip(rel / fade, 0, 1)
        sig = np.zeros(end - start)
        for f in chord:
            sig += np.sin(2 * np.pi * f * tt) + 0.30 * np.sin(2 * np.pi * f * 2 * tt)
        pad[start:end] += sig * env * 0.10

    # --- Sparse temple bells, every ~19 s ---
    bells = np.zeros(n)
    bt = 6.0
    bi = 0
    while bt < duration - 2:
        start = int(bt * SR)
        end = min(n, start + int(4.0 * SR))
        tt = t[start:end] - t[start]
        f = PENTA[bi % len(PENTA)]
        env = np.exp(-tt * 1.35)
        bells[start:end] += (
            np.sin(2 * np.pi * f * tt)
            + 0.42 * np.sin(2 * np.pi * f * 2.76 * tt)
            + 0.18 * np.sin(2 * np.pi * f * 5.40 * tt)
        ) * env * 0.13
        bt += 19.0
        bi += 1

    # --- Bansuri-ish flute phrases: short pentatonic motifs, breathy tone ---
    flute = np.zeros(n)
    motifs = [
        [0, 2, 3, 4], [4, 3, 2, 1], [1, 2, 3, 2], [3, 4, 2, 0], [2, 1, 0, 2],
    ]
    ft = 15.0
    mi = 0
    while ft < duration - 6:
        motif = motifs[mi % len(motifs)]
        note = 0.0
        for k, deg in enumerate(motif):
            d = 0.95 if k < len(motif) - 1 else 1.9
            start = int((ft + note) * SR)
            end = min(n, start + int((d + 0.35) * SR))
            if start >= n:
                break
            tt = t[start:end] - t[start]
            f = PENTA[deg]
            e = env_pluck(end - start, 0.09, 1.9 if d > 1.0 else 2.6)
            vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.1 * tt)
            tone = (
                np.sin(2 * np.pi * f * tt * vib)
                + 0.24 * np.sin(2 * np.pi * f * 2 * tt)
                + 0.06 * np.sin(2 * np.pi * f * 3 * tt)
            )
            breath = np.random.RandomState(7 + start % 97).randn(end - start) * 0.012
            flute[start:end] += (tone * 0.075 + breath) * e
            note += d
        ft += 21.0
        mi += 1

    mix = drone * 0.55 + pad + bells + flute

    # Stereo width: tiny detune on the right channel
    mix_r = mix * 0.97 + np.roll(mix, 220) * 0.03

    # Fades
    fade_in = int(2.0 * SR)
    fade_out = int(4.0 * SR)
    mix[:fade_in] *= np.linspace(0, 1, fade_in)
    mix_r[:fade_in] *= np.linspace(0, 1, fade_in)
    mix[-fade_out:] *= np.linspace(1, 0, fade_out)
    mix_r[-fade_out:] *= np.linspace(1, 0, fade_out)

    # Normalize to a modest peak (ducking in ffmpeg does the rest)
    peak = max(np.max(np.abs(mix)), np.max(np.abs(mix_r)), 1e-9)
    mix = mix / peak * 0.55
    mix_r = mix_r / peak * 0.55

    stereo = np.stack([mix, mix_r], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)

    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote {out} ({duration:.2f}s)")


if __name__ == "__main__":
    main()
