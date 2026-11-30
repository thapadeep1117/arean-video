"""Build the audio bed: original voiceover + synthesised cinematic score,
ducked under speech, plus a soft sub-drop on each lesson badge.

Everything is synthesised locally (no third-party music), so the result is
safe to publish.
"""
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from timeline import VIDEO_DURATION, BADGES, SEGS

import imageio_ffmpeg

SR = 48000
N = int(VIDEO_DURATION * SR)
FF = imageio_ffmpeg.get_ffmpeg_exe()
rng = np.random.default_rng(11)


def decode(path):
    raw = subprocess.run(
        [FF, "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        check=True, capture_output=True).stdout
    x = np.frombuffer(raw, np.float32).copy()
    out = np.zeros(N, np.float32)
    out[:min(N, len(x))] = x[:N]
    return out


def env_follow(x, attack, release):
    """Simple peak envelope follower (vectorised via chunked max + smoothing)."""
    a = np.abs(x)
    win = int(0.010 * SR)
    pad = np.pad(a, (0, win - len(a) % win))
    peaks = pad.reshape(-1, win).max(axis=1)
    t = np.arange(len(peaks)) * win / SR
    e = np.zeros_like(peaks)
    ka = np.exp(-win / (SR * attack))
    kr = np.exp(-win / (SR * release))
    prev = 0.0
    for i, p in enumerate(peaks):
        k = ka if p > prev else kr
        prev = k * prev + (1 - k) * p
        e[i] = prev
    return np.interp(np.arange(N) / SR, t, e).astype(np.float32)


def lowpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1.0 / (1.0 + (f / cutoff) ** 4)
    return np.fft.irfft(X, n=len(x)).astype(np.float32)


def note(freq, dur, kind="pad", detune=0.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    if kind == "pad":
        s = np.zeros(n, np.float32)
        for h, amp in [(1, 1.0), (2, 0.34), (3, 0.17), (4, 0.08), (5, 0.045)]:
            s += amp * np.sin(2 * np.pi * freq * h * t + rng.random() * 6.28)
        s += 0.20 * np.sin(2 * np.pi * freq * (1 + detune) * t)
        s *= np.exp(-t / (dur * 0.85))
        atk = int(0.35 * SR)
        if atk < n:
            s[:atk] *= np.linspace(0, 1, atk) ** 1.5
        rel = int(min(0.9, dur * 0.4) * SR)
        s[-rel:] *= np.linspace(1, 0, rel) ** 1.2
        return s.astype(np.float32)
    if kind == "drone":
        s = np.zeros(n, np.float32)
        for h, amp in [(1, 1.0), (2, 0.42), (3, 0.22), (4, 0.11), (6, 0.05)]:
            s += amp * np.sin(2 * np.pi * freq * h * t + 0.4 * np.sin(2 * np.pi * 0.07 * t))
        s *= (0.82 + 0.18 * np.sin(2 * np.pi * 0.05 * t))
        fade = int(2.0 * SR)
        s[:fade] *= np.linspace(0, 1, fade)
        s[-fade:] *= np.linspace(1, 0, fade)
        return s.astype(np.float32)
    if kind == "bell":
        s = np.zeros(n, np.float32)
        for h, amp, dec in [(1, 1.0, 1.0), (2.76, 0.42, 0.55), (5.4, 0.22, 0.32), (8.9, 0.10, 0.2)]:
            s += amp * np.sin(2 * np.pi * freq * h * t) * np.exp(-t / (dur * dec))
        atk = int(0.004 * SR)
        s[:atk] *= np.linspace(0, 1, atk)
        return s.astype(np.float32)
    raise ValueError(kind)


def add(buf, sig, at, gain=1.0):
    i = int(at * SR)
    if i >= N:
        return
    j = min(N, i + len(sig))
    buf[i:j] += sig[:j - i] * gain


def main():
    os.makedirs("work", exist_ok=True)
    vo = decode("assets/voiceover.mp3")

    # --- voice conditioning: gentle HP, de-harsh, normalise --------------
    X = np.fft.rfft(vo)
    f = np.fft.rfftfreq(len(vo), 1 / SR)
    hp = 1.0 / (1.0 + (95.0 / np.maximum(f, 1)) ** 4)          # rumble cut
    pres = 1.0 + 0.16 * np.exp(-((f - 2600) / 1500) ** 2)      # presence lift
    tame = 1.0 - 0.22 * np.exp(-((f - 6800) / 1800) ** 2)      # sibilance tame
    vo = np.fft.irfft(X * hp * pres * tame, n=len(vo)).astype(np.float32)

    # soft compression
    e = env_follow(vo, 0.006, 0.12)
    thresh = 0.20
    gain = np.where(e > thresh, (thresh + (e - thresh) / 3.2) / np.maximum(e, 1e-6), 1.0)
    vo *= gain
    vo /= max(1e-6, np.abs(vo).max())
    vo *= 0.86

    # --- score -----------------------------------------------------------
    music = np.zeros(N, np.float32)

    # tanpura-like drone on Sa (D3 ~ 146.83) + Pa (A3 220)
    add(music, note(73.42, VIDEO_DURATION, "drone"), 0.0, 0.16)     # D2
    add(music, note(146.83, VIDEO_DURATION, "drone"), 0.0, 0.11)    # D3
    add(music, note(220.00, VIDEO_DURATION, "drone"), 0.0, 0.055)   # A3

    # slow harmonic pads: Dm -> Bb -> F -> C  (each ~12 s), evolving
    prog = [
        (0.0,  [146.83, 174.61, 220.00], 0.052),
        (12.0, [116.54, 146.83, 174.61], 0.050),
        (24.0, [174.61, 220.00, 261.63], 0.050),
        (36.0, [130.81, 164.81, 196.00], 0.052),
        (46.6, [146.83, 174.61, 220.00], 0.058),
        (56.9, [116.54, 146.83, 174.61], 0.058),
        (66.9, [130.81, 155.56, 196.00], 0.058),
        (77.8, [174.61, 220.00, 261.63], 0.055),
        (86.0, [146.83, 220.00, 293.66], 0.060),
        (93.0, [146.83, 174.61, 220.00, 293.66], 0.062),
    ]
    for k, (at, freqs, g) in enumerate(prog):
        end = prog[k + 1][0] if k + 1 < len(prog) else VIDEO_DURATION
        dur = min(end - at + 2.4, VIDEO_DURATION - at)
        for fq in freqs:
            add(music, note(fq, dur, "pad", detune=0.0025), at, g)

    # sparse bansuri-ish bell motif at emotional beats
    for at, fq, g in [(0.6, 587.33, .085), (7.7, 440.0, .070), (27.2, 659.25, .075),
                      (34.9, 587.33, .080), (41.9, 440.0, .070), (77.9, 880.0, .075),
                      (83.2, 659.25, .070), (93.2, 587.33, .085)]:
        add(music, note(fq, 3.4, "bell"), at, g)

    # lesson badge hits: sub drop + metallic bell
    for _, (b0, _b1) in BADGES.items():
        n = int(1.6 * SR)
        t = np.arange(n) / SR
        drop = np.sin(2 * np.pi * (58 - 22 * np.clip(t / 0.5, 0, 1)) * t) * np.exp(-t / 0.42)
        add(music, drop.astype(np.float32), b0 - 0.06, 0.30)
        add(music, note(1174.66, 1.5, "bell"), b0, 0.055)
        nz = lowpass(rng.normal(0, 1, int(0.7 * SR)).astype(np.float32), 2600)
        nz *= np.exp(-np.arange(len(nz)) / (0.16 * SR))
        add(music, nz, b0 - 0.02, 0.045)

    # soft riser into the "three reasons" line
    n = int(2.6 * SR)
    t = np.arange(n) / SR
    rise = lowpass(rng.normal(0, 1, n).astype(np.float32), 1800) * (t / t[-1]) ** 2.4
    add(music, rise, 39.4, 0.055)

    # closing swell
    n = int(3.0 * SR)
    t = np.arange(n) / SR
    swell = lowpass(rng.normal(0, 1, n).astype(np.float32), 1200) * np.sin(np.pi * t / t[-1]) ** 2
    add(music, swell, 93.0, 0.05)

    music = lowpass(music, 5200)
    music *= 0.70          # sit the score ~15 dB under the narration

    # --- duck the score under speech -------------------------------------
    speech = env_follow(vo, 0.020, 0.30)
    active = np.clip(speech / 0.055, 0, 1)
    duck = 1.0 - 0.80 * active
    # smooth the duck curve
    k = int(0.06 * SR)
    duck = np.convolve(duck, np.ones(k) / k, mode="same").astype(np.float32)
    music *= duck

    # --- overall fades ----------------------------------------------------
    fi = int(0.5 * SR)
    fo = int(1.1 * SR)
    music[:fi] *= np.linspace(0, 1, fi)
    music[-fo:] *= np.linspace(1, 0, fo)
    vo[-int(0.15 * SR):] *= np.linspace(1, 0, int(0.15 * SR))

    # --- mix ---------------------------------------------------------------
    mix = vo + music
    peak = np.abs(mix).max()
    if peak > 0.985:
        mix *= 0.985 / peak

    # gentle stereo width on the music only
    delay = int(0.011 * SR)
    mside = np.concatenate([np.zeros(delay, np.float32), music[:-delay]])
    L = vo + 0.92 * music + 0.20 * mside
    Rr = vo + 0.92 * mside + 0.20 * music
    st = np.stack([L, Rr], axis=1)
    st = np.clip(st, -0.99, 0.99)

    with open("work/mix.wav", "wb") as fh:
        import wave
        fh.write(b"")
    import wave
    with wave.open("work/mix.wav", "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())

    print(f"mix.wav  {VIDEO_DURATION:.2f}s  peak={np.abs(st).max():.3f}  "
          f"vo_rms={np.sqrt((vo**2).mean()):.4f} music_rms={np.sqrt((music**2).mean()):.4f}")


if __name__ == "__main__":
    main()
