#!/usr/bin/env python3
"""Quick still-frame preview without encoding video."""
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render as R


def main(times, outdir="build"):
    ctx = R.build_context()
    print(f"{len(ctx.cards)} caption cards, {len(ctx.shots)} shots")
    for c in ctx.cards[:12]:
        print(f"  {c['start']:7.2f}-{c['end']:7.2f}  {c['card'].text}")
    os.makedirs(outdir, exist_ok=True)
    for t in times:
        img = R.compose_frame(ctx, t)
        Image.fromarray(img).save(os.path.join(outdir, f"p_{int(t*100):06d}.png"))
    print("wrote", len(times), "previews")


if __name__ == "__main__":
    ts = [float(x) for x in sys.argv[1:]] or [1.0, 4.0, 25.0, 60.0, 120.0, 180.0, 239.5]
    main(ts)
