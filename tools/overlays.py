#!/usr/bin/env python3
"""overlays.py — builds every text layer as a transparent PNG.

Devanagari needs real shaping (conjuncts, the i-matra reorder, reph).  Pillow
cannot do it here and this ffmpeg's libass has no HarfBuzz, but drawtext *does*
shape with HarfBuzz.  So each string is rasterised to a grayscale coverage mask
by drawtext, then coloured / given a soft shadow here in Pillow.

Output: build/layers/*.png + build/layers.json
        {name, file, x, y, start, end, fin, fout, opacity}
"""
import json
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.environ.get("FF") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
BOLD = os.path.join(ROOT, "assets/fonts/NotoSansDevanagari-Bold.ttf")
REG = os.path.join(ROOT, "assets/fonts/NotoSansDevanagari-Regular.ttf")
OUTDIR = os.path.join(ROOT, "build/layers")
TMP = os.path.join(ROOT, "build/text")
W, H = 1080, 1920

WHITE = (247, 244, 237)
GOLD = (233, 196, 106)
GOLD_DIM = (206, 170, 88)
WARM = (214, 205, 188)
RED = (198, 40, 40)


def mask_for(text, size, font=BOLD, spacing=1.30):
    """Rasterise `text` (may contain \\n) to an L coverage mask, cropped tight."""
    os.makedirs(TMP, exist_ok=True)
    txt = os.path.join(TMP, "t.txt")
    with open(txt, "w", encoding="utf-8") as f:
        f.write(text)
    lines = text.count("\n") + 1
    ch = int(size * spacing * lines) + 40
    png = os.path.join(TMP, "m.png")
    vf = (f"drawtext=fontfile='{font}':textfile='{txt}':fontsize={size}"
          f":fontcolor=white:line_spacing={int(size * (spacing - 1))}"
          f":x=(w-text_w)/2:y=0")
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"color=c=black:s={W}x{ch}:d=1",
                    "-vf", vf + ",format=gray", "-frames:v", "1", "-update", "1", png],
                   check=True)
    im = Image.open(png).convert("L")
    box = im.point(lambda v: 255 if v > 8 else 0).getbbox()
    if not box:
        return Image.new("L", (1, 1), 0)
    return im.crop(box)


def layer_from_mask(mask, color, shadow=True, blur=7, shad_alpha=228):
    """Colourise a coverage mask and add a soft drop shadow."""
    w, h = mask.size
    pad = 34 if shadow else 2
    img = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        black = Image.new("RGBA", (w, h), (0, 0, 0, shad_alpha))
        sh.paste(black, (pad, pad + 3), mask)
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(blur)))
    top = Image.new("RGBA", (w, h), color + (255,))
    img.paste(top, (pad, pad), mask)
    return img, pad


def save(img, name, x, y, start, end, fin=0.18, fout=0.18, opacity=1.0, layers=None):
    os.makedirs(OUTDIR, exist_ok=True)
    fn = f"{name}.png"
    img.save(os.path.join(OUTDIR, fn))
    layers.append({"file": fn, "x": int(x), "y": int(y), "start": start, "end": end,
                   "fin": fin, "fout": fout, "opacity": opacity})


def wrap_text(text, size, maxw=930):
    """split into two balanced lines if the single line is too wide"""
    m = mask_for(text, size)
    if m.size[0] <= maxw:
        return text
    words = text.split(" ")
    f = ImageFont.truetype(BOLD, size)
    full = f.getlength(text)
    best, bestdiff = None, 1e9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        diff = abs(f.getlength(a) - full / 2)
        if diff < bestdiff:
            best, bestdiff = (a, b), diff
    if best is None:
        return text
    return best[0] + "\n" + best[1]


def caption(text, start, end, layers):
    size = 64
    txt = wrap_text(text, size)
    m = mask_for(txt, size)
    if m.size[0] > 940:                       # very long beat -> smaller type
        size = 56
        m = mask_for(txt, size)
    img, pad = layer_from_mask(m, WHITE)
    x = (W - img.size[0]) // 2
    y = 1612 - img.size[1] + pad              # bottom sits at 1612 (Shorts-safe)
    save(img, f"cap_{len(layers):03d}", x, y, start - 0.05, end + 0.09,
         fin=0.16, fout=0.16, opacity=0.98, layers=layers)


def bar(width, height, color, alpha=255, radius=0):
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if radius:
        d.rounded_rectangle((0, 0, width - 1, height - 1), radius=radius,
                            fill=color + (alpha,), outline=(255, 214, 214, 170), width=3)
    else:
        d.rectangle((0, 0, width - 1, height - 1), fill=color + (alpha,))
    return img


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    os.makedirs(TMP, exist_ok=True)
    for f in os.listdir(OUTDIR):
        os.remove(os.path.join(OUTDIR, f))
    tl = json.load(open(os.path.join(ROOT, "build/timeline.json")))
    dur = tl["duration"]
    L = []

    # ---------------- title card
    m = mask_for("कर्ण", 208)
    img, pad = layer_from_mask(m, GOLD, shadow=True, blur=10, shad_alpha=190)
    save(img, "title_main", (W - img.size[0]) // 2, 862 - img.size[1] // 2,
         0.10, 5.00, fin=0.70, fout=0.80, layers=L)
    save(bar(380, 3, GOLD_DIM, 225), "title_rule", (W - 380) // 2, 1012,
         0.55, 4.90, fin=0.55, fout=0.65, layers=L)
    m = mask_for("वचन और स्वाभिमान", 58, REG)
    img, pad = layer_from_mask(m, WHITE, blur=8)
    save(img, "title_tag", (W - img.size[0]) // 2, 1058 - pad,
         0.75, 4.85, fin=0.55, fout=0.65, layers=L)
    m = mask_for("महाभारत की एक अमर कहानी", 34, REG)
    img, pad = layer_from_mask(m, WARM, blur=6, shad_alpha=200)
    save(img, "title_sub", (W - img.size[0]) // 2, 1150 - pad,
         1.20, 4.80, fin=0.55, fout=0.65, layers=L)

    # ---------------- captions
    for s in tl["sentences"]:
        for c in s["chunks"]:
            caption(c["text"], c["start"], c["end"], L)

    # ---------------- subscribe CTA
    pill = bar(660, 126, RED, 245, radius=63)
    save(pill, "cta_pill", (W - 660) // 2, 1196, 86.9, dur + 1,
         fin=0.5, fout=0.01, layers=L)
    m = mask_for("सब्सक्राइब करें", 54)
    img, pad = layer_from_mask(m, (255, 255, 255), blur=6, shad_alpha=170)
    save(img, "cta_text", (W - img.size[0]) // 2, 1259 - img.size[1] // 2,
         86.95, dur + 1, fin=0.5, fout=0.01, layers=L)

    json.dump(L, open(os.path.join(ROOT, "build/layers.json"), "w"), indent=1)

    def st(t):
        h, m, sec = int(t // 3600), int(t % 3600 // 60), t % 60
        return f"{h:02d}:{m:02d}:{sec:06.3f}".replace(".", ",")

    cues = []
    for s_ in tl["sentences"]:
        for c in s_["chunks"]:
            cues.append(f"{len(cues) + 1}\n{st(c['start']) } --> {st(c['end'])}\n{c['text']}\n")
    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
    open(os.path.join(ROOT, "output/Karna_Vachan_Aur_Swabhiman.srt"), "w",
         encoding="utf-8").write("\n".join(cues))
    print(f"built {len(L)} layers in {OUTDIR}")


if __name__ == "__main__":
    main()
