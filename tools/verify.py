#!/usr/bin/env python3
"""
Verifies the final encode: duration vs the source MP3, resolution/fps,
audio loudness (EBU R128) and faststart. Usage:

    python3 tools/verify.py output/<file>.mp4 Hanuman_chalisa.mp3
"""
import subprocess
import sys
import os

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()


def run(args):
    p = subprocess.run([FF, "-hide_banner", *args], capture_output=True, text=True)
    return p.stdout + p.stderr


def main():
    out, vo = sys.argv[1], sys.argv[2]
    ok = True

    # --- probe container/stream info
    info = run(["-i", out])
    for line in info.splitlines():
        if "Duration" in line or "Stream" in line:
            print("PROBE:", line.strip())

    # exact durations from decoded PCM
    def pcm_len(path, sr):
        p = subprocess.run(
            [FF, "-hide_banner", "-loglevel", "error", "-i", path,
             "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
            capture_output=True, check=True)
        return len(p.stdout) / 4 / sr

    d_vo = pcm_len(vo, 44100)
    d_out = pcm_len(out, 44100)
    print(f"DURATION vo={d_vo:.4f}s  out_audio={d_out:.4f}s  diff={d_out - d_vo:+.4f}s")
    if abs(d_out - d_vo) > 0.05:
        print("FAIL: audio duration mismatch > 50 ms")
        ok = False

    if "1080x1920" not in info:
        print("FAIL: resolution is not 1080x1920")
        ok = False
    if "30 fps" not in info and "30 tbr" not in info:
        print("WARN: fps not reported as 30")

    # --- loudness (EBU R128 over the whole file)
    loud = run(["-i", out, "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = loud.splitlines()[-30:]
    for line in tail:
        if any(k in line for k in ("Integrated", "Peak", "LRA", "True")):
            print("LOUD:", line.strip())
    import re
    # parse the summary block after "Integrated loudness:" (frame-level lines
    # earlier in the output also match the same pattern)
    m = None
    if "Integrated loudness:" in loud:
        summary = loud.split("Integrated loudness:")[-1]
        m = re.search(r"I:\s*(-?[\d.]+)\s*LUFS", summary)
    if m:
        lufs = float(m.group(1))
        print(f"INTEGRATED LOUDNESS = {lufs} LUFS  (target -14 +/- 1)")
        if abs(lufs + 14) > 1.0:
            print("FAIL: loudness outside -14 +/- 1 LUFS")
            ok = False
    else:
        print("WARN: could not parse integrated loudness")

    # --- faststart (moov atom before mdat)
    with open(out, "rb") as f:
        head = f.read(200)
    pos_moov = head.find(b"moov")
    pos_mdat = head.find(b"mdat")
    print(f"faststart: moov@{pos_moov} mdat@{pos_mdat} -> "
          + ("OK" if 0 <= pos_moov < (pos_mdat if pos_mdat >= 0 else 10**9) else "check"))
    if not (0 <= pos_moov < (pos_mdat if pos_mdat >= 0 else 10**9)):
        ok = False

    print("VERIFY:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
