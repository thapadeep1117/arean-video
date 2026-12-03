#!/usr/bin/env python3
"""Generate a soft ambient background score (tanpura-style drone + pads + bells).

Usage: python3 tools/score.py build/music.wav [duration_seconds]
The score is intentionally quiet — build.sh sidechain-ducks it under the
voiceover, so it should sit well below the narration.
"""
import math
import os
import sys
import wave
import numpy as np

SR = 44100


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "build/music.wav"
    duration = float(sys.argv[2]) if len(sys.argv) > 2 else 190.72
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    n = int(round(duration * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # --- Tanpura-style drone: Sa - Pa - Sa' with slow breathing LFO ---
    drone_freqs = [130.81, 196.00, 261.63, 329.63]
    drone_amps = [0.50, 0.34, 0.24, 0.11]
    lfo = 0.75 + 0.25 * np.sin(2 * np.pi * 0.07 * t)
    drone = np.zeros(n)
    for f, a in zip(drone_freqs, drone_amps):
        drone += a * np.sin(2 * np.pi * f * t)
        drone += a * 0.25 * np.sin(2 * np.pi * f * 2 * t)  # gentle harmonic
    drone *= lfo

    # --- Slow pad chords (one every ~22 s, cycling across the full duration) ---
    base_chords = [
        [110.00, 164.81, 261.63, 329.63],  # Am
        [87.31, 174.61, 261.63, 349.23],   # F
        [130.81, 196.00, 329.63, 392.00],  # C
        [98.00, 196.00, 293.66, 392.00],   # G
    ]
    pad = np.zeros(n)
    seg = 22.0
    num_segs = int(math.ceil(duration / seg))
    for i in range(num_segs):
        chord = base_chords[i % len(base_chords)]
        start = int(i * seg * SR)
        end = min(n, int((i + 1) * seg * SR) + SR)  # 1 s overlap for smoothness
        if start >= n:
            break
        tt = t[start:end] - t[start]
        env = np.minimum(1.0, tt / 3.0) * np.minimum(1.0, (end / SR - t[start:end]) / 3.0)
        env = np.clip(env, 0, 1)
        sig = np.zeros(end - start)
        for f in chord:
            sig += np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2 * tt)
        pad[start:end] += sig * env * 0.10

    # --- Sparse temple bells spaced across the full duration ---
    bells = np.zeros(n)
    pentatonic = [523.25, 587.33, 659.25, 783.99, 880.00]
    bell_times = [8.0]
    bt = 26.0
    while bt < duration - 6.0:
        bell_times.append(bt)
        bt += 21.0
    if duration - 6.0 > bell_times[-1] + 6.0:
        bell_times.append(duration - 6.0)
    for i, bt in enumerate(bell_times):
        start = int(bt * SR)
        if start >= n:
            break
        length = int(3.5 * SR)
        end = min(n, start + length)
        tt = t[start:end] - t[start]
        f = pentatonic[i % len(pentatonic)]
        env = np.exp(-tt * 1.4)
        bells[start:end] += (
            np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt)
        ) * env * 0.14

    mix = drone * 0.55 + pad + bells

    # Stereo width: tiny detune on the right channel
    mix_r = mix * 0.97 + np.roll(mix, 220) * 0.03

    # Fades
    fade_in = min(n, int(2.0 * SR))
    fade_out = min(n, int(4.0 * SR))
    mix[:fade_in] *= np.linspace(0, 1, fade_in)
    mix_r[:fade_in] *= np.linspace(0, 1, fade_in)
    mix[-fade_out:] *= np.linspace(1, 0, fade_out)
    mix_r[-fade_out:] *= np.linspace(1, 0, fade_out)

    # Normalize to a modest peak (ducking in ffmpeg does the rest)
    peak = max(np.max(np.abs(mix)), np.max(np.abs(mix_r)), 1e-9)
    mix = mix / peak * 0.55
    mix_r = mix_r / peak * 0.55

    stereo = np.stack([mix, mix_r], axis=1)
    pcm = (stereo * 32767).astype(np.int16)

    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote {out} ({duration:.2f}s)")


if __name__ == "__main__":
    main()
