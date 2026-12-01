#!/usr/bin/env python3
"""Quick still-frame preview without encoding the full video."""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render as R
import timeline as T


def main(times, outdir="build"):
    cards, _, shots, arts, vig_mul, grain_pool, intro_a, cta_a = R.prepare_assets()
    print(f"{len(cards)} caption cards across {len(shots)} camera cuts (total {T.DURATION:.2f}s)")
    for i, s in enumerate(shots):
        print(f"  shot {i+1:2d}: {s['start']:6.2f}s -> {s['end']:6.2f}s ({s['end']-s['start']:4.2f}s)  {s['name']} [{s['motion']}]")

    os.makedirs(outdir, exist_ok=True)
    for t in times:
        f = int(round(t * R.FPS))
        fr, _, _ = R.render_single_frame(f, cards, shots, arts, vig_mul, grain_pool, intro_a, cta_a)
        im = Image.fromarray(np.clip(fr, 0, 255).astype(np.uint8))
        outp = os.path.join(outdir, f"p_{int(round(t*100)):05d}.png")
        im.save(outp)
        print(f"  saved preview {outp} (t={t:.2f}s)")


if __name__ == "__main__":
    default_ts = [0.8, 3.0, 15.0, 27.0, 42.0, 56.0, 76.0, 98.0, 118.0, 134.0, 145.5, 152.0, 180.0, 200.0, 213.4, 220.0]
    ts = [float(x) for x in sys.argv[1:]] or default_ts
    main(ts)
