#!/usr/bin/env python3
"""Verify the rendered MP4: duration, resolution, fps, codecs, loudness.

Usage: python3 tools/verify.py output/Shiv_Aur_Parvati_Amar_Prem_1080x1920.mp4
Prints a report and exits non-zero if a hard requirement is not met.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import story as T  # noqa: E402

FF = T.ffmpeg_exe()


def run(args):
    return subprocess.run([FF, "-hide_banner"] + args, capture_output=True,
                          text=True, stdin=subprocess.DEVNULL)


def probe(video: str) -> dict:
    p = run(["-i", video])
    stderr = p.stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", stderr)
    dur = (float(m.group(1)) * 3600 + float(m.group(2)) * 60
           + float(m.group(3))) if m else None
    v = re.search(r"Video: (\w+).*?, (\d+)x(\d+)[^\n]*?, ([\d.]+) fps", stderr)
    a = re.search(r"Audio: (\w+) \(LC\).*?, (\d+) Hz, (\w+), \w+, (\d+) kb/s", stderr)
    return {
        "duration": dur,
        "vcodec": v.group(1) if v else None,
        "width": int(v.group(2)) if v else None,
        "height": int(v.group(3)) if v else None,
        "fps": float(v.group(4)) if v else None,
        "acodec": a.group(1) if a else None,
        "sample_rate": int(a.group(2)) if a else None,
        "channels": a.group(3) if a else None,
        "abitrate": int(a.group(4)) if a else None,
    }


def loudness(video: str) -> dict:
    p = run(["-i", video, "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = p.stderr.split("Summary:")[-1]
    def grab(label):
        m = re.search(rf"{label}:\s+(-?[\d.]+)", tail)
        return float(m.group(1)) if m else None
    return {"I": grab("I"), "LRA": grab("LRA"),
            "peak": grab("Peak")}


def main() -> int:
    video = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        T.ROOT, "output", T.OUT_NAME)
    expected = T.probe_duration(
        os.path.join(T.ROOT, sorted(f for f in os.listdir(T.ROOT)
                                    if f.lower().endswith(".mp3"))[0]))
    info = probe(video)
    lra = loudness(video)
    size = os.path.getsize(video)

    # last frame must not be black (the fades/outro should still be visible)
    tail = run(["-sseof", "-0.4", "-i", video, "-frames:v", "1",
                "-vf", "scale=8:8,format=gray", "-f", "rawvideo", "-"])
    import numpy as _np
    raw = tail.stdout
    if isinstance(raw, str):
        raw = raw.encode("latin1")
    tail_luma = float(_np.frombuffer(raw, _np.uint8).mean()) if raw else 0.0

    checks = [
        ("duration matches narration (±0.15 s)",
         abs((info["duration"] or 0) - expected) <= 0.15,
         f'{info["duration"]:.3f}s vs {expected:.3f}s'),
        ("resolution 1080x1920", (info["width"], info["height"]) == (1080, 1920),
         f'{info["width"]}x{info["height"]}'),
        ("frame rate 30 fps", abs((info["fps"] or 0) - 30.0) < 0.01,
         f'{info["fps"]}'),
        ("video H.264", info["vcodec"] == "h264", str(info["vcodec"])),
        ("audio AAC 192 kb/s @48k",
         info["acodec"] == "aac" and info["sample_rate"] == 48000
         and (info["abitrate"] or 0) >= 180,
         f'{info["acodec"]} {info["sample_rate"]}Hz {info["abitrate"]}kb/s'),
        ("loudness ≈ -14 LUFS (I=-14±1.5)", lra["I"] is not None
         and abs(lra["I"] + 14) <= 1.5, f'I={lra["I"]} LUFS'),
        ("true peak ≤ -1.0 dBTP", lra["peak"] is not None
         and lra["peak"] <= -1.0, f'peak={lra["peak"]} dBTP'),
        ("last frame not black (outro present)", tail_luma > 8.0,
         f"mean luma {tail_luma:.1f}/255"),
    ]

    print(f"file: {video}")
    print(f"size: {size / 1e6:.1f} MB")
    print(json.dumps({**{k: info[k] for k in ("duration", "width", "height",
                                              "fps", "vcodec", "acodec")},
                      "loudness": lra}, ensure_ascii=False, indent=1))
    print()
    ok = True
    for name, passed, detail in checks:
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}: {detail}")
        ok &= bool(passed)
    print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
