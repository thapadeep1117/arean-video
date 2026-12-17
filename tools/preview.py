#!/usr/bin/env python3
"""Quick still-frame preview without encoding video."""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render as R
import timeline as T
from harftext import Face

ROOT = os.path.dirname(HERE)


def main(times, outdir="build"):
    fonts = [Face(os.path.join(R.FONT_DIR, "NotoSansDevanagari-Bold.ttf"), sz)
             for sz in (R.CAPTION_FONT, 86, 76, 68)]
    face_brand = Face(os.path.join(R.FONT_DIR, "NotoSerifDevanagari-Bold.ttf"), 210)
    face_sub = Face(os.path.join(R.FONT_DIR, "NotoSansDevanagari-SemiBold.ttf"), 52)

    cards, sentence_times = R.build_caption_cards(fonts)
    print(f"{len(cards)} caption cards")
    for c in cards:
        print(f"  {c['start']:6.2f}-{c['end']:6.2f}  {c['card'].text}")

    shots = R.plan_shots(R.FPS, int(round(T.DURATION * R.FPS)), sentence_times)
    arts = {}
    for s in shots:
        if s["name"] not in arts:
            arts[s["name"]] = R.Art(s["name"], s["amt"])
    vig = R.build_vignette()
    cta = np.asarray(R.build_title_card(face_brand, face_sub, 0.40), np.float32)
    intro = np.asarray(R.build_title_card(face_brand, face_sub, 0.34), np.float32)
    rng = np.random.default_rng(7)

    def frame_at(t):
        si = len(shots) - 1
        for i, s in enumerate(shots):
            if s["start"] <= t < s["end"]:
                si = i
                break
        seg = shots[si]
        dur = max(seg["end"] - seg["start"], 0.001)
        p = min(1.0, max(0.0, (t - seg["start"]) / dur))
        z, ox, oy = R.motion_at(seg["motion"], seg["amt"], p)
        fr = R.to_np(R.crop_frame(arts[seg["name"]], z, ox, oy))
        fr = R.grain_and_flicker(R.apply_vignette(fr, vig), t, rng)
        for c in cards:
            if c["start"] - 0.05 <= t <= c["end"] + 0.09:
                card = c["card"]
                a, rgb = card.alpha, card.rgb
                x, y = card.x, card.y
                h, w = a.shape
                x0, y0 = max(0, x), max(0, y)
                x1, y1 = min(R.W, x + w), min(R.H, y + h)
                sub = a[y0 - y:y1 - y, x0 - x:x1 - x]
                col = rgb[y0 - y:y1 - y, x0 - x:x1 - x]
                reg = fr[y0:y1, x0:x1]
                reg *= (1 - sub[..., None])
                reg += col * sub[..., None]
                break
        if 0.20 <= t <= T.SPEECH_START - 0.05:
            k = min(1.0, max(0.0, (t - 0.20) / 0.45))
            if t > T.SPEECH_START - 0.35:
                k = min(k, max(0.0, (T.SPEECH_START - 0.05 - t) / 0.30))
            k = k * k * (3 - 2 * k)
            src = intro * k
            fr = fr * (1 - src[..., 3:4] / 255.0) + src[..., :3] * (src[..., 3:4] / 255.0)
        ct = 101.55
        if t >= ct:
            k = min(1.0, max(0.0, (t - ct) / 0.60))
            k = k * k * (3 - 2 * k)
            src = cta * k
            fr = fr * (1 - src[..., 3:4] / 255.0) + src[..., :3] * (src[..., 3:4] / 255.0)
        return np.clip(fr, 0, 255).astype(np.uint8)

    os.makedirs(outdir, exist_ok=True)
    for t in times:
        Image.fromarray(frame_at(t)).save(os.path.join(outdir, f"p_{int(t*100):05d}.png"))
    print("wrote", len(times), "previews")


if __name__ == "__main__":
    ts = [float(x) for x in sys.argv[1:]] or [3.0, 8.0, 18.0, 30.0, 46.0, 60.0, 78.0, 103.0]
    main(ts)
