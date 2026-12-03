#!/usr/bin/env python3
"""Render vertical 1080x1920 frames for the Jatayu (जटायु) mythological story.

Reads the 10 AI-painted scene images, applies a smooth Ken Burns zoom/pan per
scene, crossfades between scenes (0.9 s), and burns in HarfBuzz-shaped Hindi
scene titles + subtitles (timed proportionally to narration length), intro
title card, outro card + subscribe CTA, and a bottom progress bar.

Usage:
  python3 tools/render.py --out -              # raw RGB frames to stdout (for ffmpeg)
  python3 tools/render.py --preview            # save sample frames to build/preview_*.png
  python3 tools/render.py --duration 190.72 --out -
"""
import argparse
import math
import os
import re
import sys

from PIL import Image, ImageDraw

from harftext import ShapedFont

W, H, FPS = 1080, 1920, 30
CROSSFADE = 0.9  # seconds

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TITLE_FONT_PATH = os.path.join(ROOT, "assets/fonts/RozhaOne-Regular.ttf")
SUB_FONT_PATH = os.path.join(ROOT, "assets/fonts/TiroDevanagariHindi-Regular.ttf")
SMALL_FONT_PATH = os.path.join(ROOT, "assets/fonts/NotoSansDevanagari.ttf")

GOLD = (255, 205, 90)
GOLD_LIGHT = (255, 230, 170)
WHITE = (255, 255, 255)
SHADOW = (0, 0, 0)

# Each scene: image, on-screen title, narration text for that scene.
# Scene durations are allocated proportionally to the narration length.
SCENES = [
    {
        "img": "assets/scenes/scene01_warrior_oath.jpg",
        "title": "एक निडर योद्धा",
        "text": (
            "एक ऐसा योद्धा, जो जानता था कि वह अपने सामने खड़े शत्रु को हरा नहीं सकता... "
            "फिर भी जब उसने एक स्त्री को संकट में देखा, तो अपनी जान की परवाह किए बिना "
            "उसके लिए लड़ने निकल पड़ा। यह कहानी है जटायु की।"
        ),
        "zoom": (1.02, 1.14), "cx": (0.50, 0.50), "cy": (0.54, 0.42), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene02_sita_abduction.jpg",
        "title": "माता सीता का हरण",
        "text": (
            "जब रावण माता सीता का हरण करके उन्हें लंका ले जा रहा था, तब सीता ने आकाश "
            "में उड़ते हुए जटायु को देखा। उन्होंने सहायता के लिए पुकार लगाई।"
        ),
        "zoom": (1.14, 1.02), "cx": (0.50, 0.50), "cy": (0.44, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene03_jatayu_courage.jpg",
        "title": "वृद्ध पंखों का साहस",
        "text": (
            "जटायु उस समय वृद्ध हो चुके थे। उनके पंखों में पहले जैसी शक्ति नहीं थी... "
            "लेकिन जब उन्होंने सीता को देखा, तो उनके भीतर का साहस जाग उठा। "
            "उन्होंने रावण का रास्ता रोक लिया।"
        ),
        "zoom": (1.02, 1.15), "cx": (0.45, 0.55), "cy": (0.50, 0.46), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene04_confrontation.jpg",
        "title": "रावण को चेतावनी",
        "text": (
            "जटायु ने कहा—\"रावण, जिस स्त्री को तुम जबरदस्ती ले जा रहे हो, वह अयोध्या के "
            "राजा श्रीराम की पत्नी हैं। उन्हें छोड़ दो और अपने विनाश को मत बुलाओ।\" "
            "लेकिन रावण ने उनकी बात नहीं मानी।"
        ),
        "zoom": (1.15, 1.03), "cx": (0.54, 0.46), "cy": (0.46, 0.54), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene05_sky_battle.jpg",
        "title": "आकाश में महायुद्ध",
        "text": (
            "तब एक वृद्ध पक्षी और लंका के शक्तिशाली राजा के बीच युद्ध शुरू हुआ। "
            "जटायु ने अपनी पूरी शक्ति लगा दी। उन्होंने रावण के रथ को रोक दिया, उसके "
            "घोड़ों को घायल किया और उसके हथियारों को नष्ट कर दिया। कुछ समय के लिए "
            "रावण भी जटायु के सामने कमजोर पड़ गया।"
        ),
        "zoom": (1.02, 1.18), "cx": (0.50, 0.50), "cy": (0.50, 0.44), "shake": 2.5,
    },
    {
        "img": "assets/scenes/scene06_wings_severed.jpg",
        "title": "अंतिम प्रहार",
        "text": (
            "लेकिन जटायु बूढ़े थे... और रावण एक शक्तिशाली योद्धा। अंततः रावण ने अपनी "
            "तलवार उठाई और जटायु के पंख काट दिए। जटायु धरती पर गिर पड़े। रावण सीता को "
            "लेकर आगे बढ़ गया... लेकिन जटायु ने हार नहीं मानी। उन्होंने अपनी आखिरी सांसों "
            "तक सीता की रक्षा करने की कोशिश की।"
        ),
        "zoom": (1.03, 1.16), "cx": (0.50, 0.50), "cy": (0.42, 0.56), "shake": 1.6,
    },
    {
        "img": "assets/scenes/scene07_ram_finds_jatayu.jpg",
        "title": "श्रीराम की गोद में जटायु",
        "text": (
            "कुछ समय बाद श्रीराम और लक्ष्मण सीता की खोज करते हुए वहां पहुंचे। उन्होंने "
            "धरती पर घायल जटायु को देखा। श्रीराम ने उन्हें अपनी बाहों में उठाया और पूछा—"
            "\"मेरी सीता को कौन ले गया?\" जटायु ने अपनी अंतिम सांसों में रावण का नाम लिया "
            "और बताया कि वह सीता को दक्षिण दिशा की ओर लेकर गया है।"
        ),
        "zoom": (1.15, 1.02), "cx": (0.50, 0.50), "cy": (0.52, 0.46), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene08_father_honor.jpg",
        "title": "पिता समान सम्मान",
        "text": (
            "यह सुनकर श्रीराम की आंखों में आंसू आ गए। जटायु ने अपना कर्तव्य निभाया था। "
            "उन्होंने सीता को बचाने के लिए अपनी जान दे दी थी... जबकि वह जानते थे कि "
            "सामने रावण जैसा शक्तिशाली योद्धा था। और कहते हैं, श्रीराम ने जटायु को वही "
            "सम्मान दिया जो एक पिता को दिया जाता है। जटायु के लिए इससे बड़ी बात और क्या "
            "हो सकती थी?"
        ),
        "zoom": (1.02, 1.14), "cx": (0.50, 0.50), "cy": (0.54, 0.44), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene09_stand_against_injustice.jpg",
        "title": "जीवन का संदेश",
        "text": (
            "हमारी जिंदगी में भी कई बार ऐसे मौके आते हैं, जब हमें पता होता है कि किसी "
            "सही काम को करने में हमें नुकसान हो सकता है। कभी किसी कमजोर व्यक्ति के लिए "
            "आवाज उठानी पड़ती है... कभी किसी अन्याय के सामने खड़ा होना पड़ता है... "
            "और कभी सही रास्ता चुनने के लिए हमें अपने आराम और सुरक्षा को छोड़ना पड़ता है।"
        ),
        "zoom": (1.14, 1.02), "cx": (0.48, 0.52), "cy": (0.54, 0.44), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene10_true_courage_victory.jpg",
        "title": "सच्चा साहस",
        "text": (
            "जटायु हमें यही सिखाते हैं—साहस का मतलब यह नहीं कि हमें जीत का भरोसा हो। "
            "सच्चा साहस तब दिखाई देता है, जब हमें पता हो कि सामने वाला हमसे कहीं ज्यादा "
            "शक्तिशाली है... फिर भी हम अन्याय के सामने झुकने से इनकार कर दें। क्योंकि "
            "जटायु रावण को हरा नहीं पाए... लेकिन अपनी आखिरी सांस तक सही के लिए खड़े रहे। "
            "और शायद यही उनकी सबसे बड़ी जीत थी। जय श्री राम। ऐसी ही पौराणिक और जीवन से "
            "जुड़ी कहानियों के लिए चैनल को सब्सक्राइब करें।"
        ),
        "zoom": (1.02, 1.14), "cx": (0.50, 0.50), "cy": (0.52, 0.42), "shake": 0.0,
    },
]


def lerp(a, b, p):
    return a + (b - a) * p


def wrap_text(text, font, max_width):
    """Word-wrap Devanagari text to fit max_width pixels using HarfBuzz metrics."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if font.textlength(trial) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def split_subtitles(text, max_chars=74):
    """Split scene narration into subtitle chunks (sentences grouped)."""
    parts = re.split(r"(?:(?<=[।?…])|(?<=\.\.\.))\s+", text)
    parts = [p.strip() for p in parts if p.strip()]
    chunks, cur = [], ""
    for p in parts:
        if len(cur) + len(p) + 1 <= max_chars or not cur:
            cur = (cur + " " + p).strip()
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    # Further split any over-long chunk by words so it fits cleanly in <= 3 lines.
    out = []
    for c in chunks:
        while len(c) > max_chars + 16:
            cut = c.rfind(" ", 0, max_chars)
            if cut <= 0:
                break
            out.append(c[:cut].strip())
            c = c[cut:].strip()
        out.append(c)
    return out


class Renderer:
    def __init__(self, total_duration):
        self.total = total_duration
        self.total_frames = int(round(total_duration * FPS))
        self.images = []
        for s in SCENES:
            path = os.path.join(ROOT, s["img"])
            self.images.append(Image.open(path).convert("RGB"))

        # Scene timing proportional to narration length.
        weights = [len(s["text"]) for s in SCENES]
        total_w = sum(weights)
        self.scene_starts = []
        acc = 0.0
        for w in weights:
            self.scene_starts.append(acc)
            acc += total_duration * w / total_w
        self.scene_durations = []
        for i in range(len(SCENES)):
            end = self.scene_starts[i + 1] if i + 1 < len(SCENES) else total_duration
            self.scene_durations.append(end - self.scene_starts[i])

        # HarfBuzz-shaped Devanagari fonts.
        self.title_font = ShapedFont(TITLE_FONT_PATH, 68)
        self.intro_font = ShapedFont(TITLE_FONT_PATH, 114)
        self.intro_sub_font = ShapedFont(SUB_FONT_PATH, 52)
        self.sub_font = ShapedFont(SUB_FONT_PATH, 46)
        self.small_font = ShapedFont(SMALL_FONT_PATH, 30, weight=600)
        self.om_font = ShapedFont(TITLE_FONT_PATH, 96)
        self.cta_font = ShapedFont(SUB_FONT_PATH, 44)
        self.btn_font = ShapedFont(SMALL_FONT_PATH, 36, weight=700)

        # Subtitle chunks per scene with local start/end times and pre-wrapped lines.
        self.subs_wrapped = []
        for i, s in enumerate(SCENES):
            chunks = split_subtitles(s["text"])
            cw = [len(c) for c in chunks]
            tw = sum(cw)
            wrapped_scene, acc2 = [], 0.0
            for c, w in zip(chunks, cw):
                d = self.scene_durations[i] * w / tw
                wrapped_lines = wrap_text(c, self.sub_font, 880)
                wrapped_scene.append((acc2, acc2 + d, wrapped_lines))
                acc2 += d
            self.subs_wrapped.append(wrapped_scene)

        # Reusable translucent box templates.
        self._box_cache = {}
        self.intro_box = Image.new("RGBA", (980, 420), (0, 0, 0, 150))
        self.outro_box = Image.new("RGBA", (980, 520), (0, 0, 0, 155))

        # Pre-render persistent watermark once.
        self.wm_img, _, self.wm_pad = self.small_font.render_line(
            "जटायु  •  सच्चे साहस की कथा", GOLD_LIGHT, shadow=SHADOW, shadow_offset=(2, 2)
        )

    def _get_sub_box(self, box_h):
        box = self._box_cache.get(box_h)
        if box is None:
            box = Image.new("RGBA", (980, box_h), (0, 0, 0, 165))
            self._box_cache[box_h] = box
        return box

    def scene_at(self, t):
        for i in range(len(SCENES)):
            start = self.scene_starts[i]
            end = start + self.scene_durations[i]
            if t < end or i == len(SCENES) - 1:
                return i, t - start
        return len(SCENES) - 1, self.scene_durations[-1]

    def render_scene_frame(self, idx, local_t):
        s = SCENES[idx]
        img = self.images[idx]
        sw, sh = img.size
        dur = self.scene_durations[idx]
        p = min(max(local_t / dur, 0.0), 1.0)
        # Smoothstep easing on zoom/pan.
        pe = p * p * (3 - 2 * p)
        zoom = lerp(s["zoom"][0], s["zoom"][1], pe)
        cx = lerp(s["cx"][0], s["cx"][1], pe)
        cy = lerp(s["cy"][0], s["cy"][1], pe)
        if s["shake"]:
            amp = 0.0016 * s["shake"]
            cx += amp * math.sin(local_t * 9.0)
            cy += amp * math.cos(local_t * 7.3)
        max_crop_w = min(sw, sh * W / H)
        crop_w = max_crop_w / zoom
        crop_h = crop_w * H / W
        left = min(max(cx * sw - crop_w / 2, 0), sw - crop_w)
        top = min(max(cy * sh - crop_h / 2, 0), sh - crop_h)
        box = (int(left), int(top), int(left + crop_w), int(top + crop_h))
        return img.crop(box).resize((W, H), Image.LANCZOS)

    def paste_centered_text(self, base, y, text, font, fill, shadow=SHADOW):
        line_img, adv, pad = font.render_line(text, fill, shadow=shadow, shadow_offset=(3, 3))
        x = int(round((W - adv) / 2)) - pad
        base.paste(line_img, (x, int(round(y)) - pad), line_img)
        return adv

    def frame(self, frame_idx):
        t = frame_idx / FPS
        idx, local_t = self.scene_at(t)
        base = self.render_scene_frame(idx, local_t)

        # Crossfade into next scene near the boundary.
        remaining = self.scene_durations[idx] - local_t
        if idx + 1 < len(SCENES) and remaining < CROSSFADE:
            nxt = self.render_scene_frame(idx + 1, 0.0)
            alpha = 1.0 - remaining / CROSSFADE
            base = Image.blend(base, nxt, alpha)

        # Persistent small watermark (top-left).
        base.paste(self.wm_img, (42 - self.wm_pad, 36 - self.wm_pad), self.wm_img)

        # Scene title (first 4.5 s of each scene).
        if local_t < 4.5:
            title = SCENES[idx]["title"]
            y = 120
            tw = self.paste_centered_text(base, y, title, self.title_font, GOLD)
            x = (W - tw) / 2
            draw = ImageDraw.Draw(base)
            draw.rectangle([x, y + 104, x + tw, y + 108], fill=GOLD)

        # Subtitle (bottom).
        lines = None
        for st, en, wrapped in self.subs_wrapped[idx]:
            if st <= local_t < en:
                lines = wrapped
                break
        if lines is None and self.subs_wrapped[idx]:
            lines = self.subs_wrapped[idx][-1][2]
        if lines:
            shown = lines[:3]
            line_h = 62
            box_h = max(124, len(shown) * line_h + 56)
            bx = (W - 980) // 2
            by = H - box_h - 90
            box = self._get_sub_box(box_h)
            base.paste(box, (bx, by), box)
            ty = by + (box_h - len(shown) * line_h) // 2
            for ln in shown:
                self.paste_centered_text(base, ty, ln, self.sub_font, WHITE)
                ty += line_h

        # Intro title card (first 3.5 s).
        if t < 3.5:
            bx, by = (W - 980) // 2, 620
            base.paste(self.intro_box, (bx, by), self.intro_box)
            self.paste_centered_text(base, by + 65, "जटायु", self.intro_font, GOLD)
            self.paste_centered_text(base, by + 235, "सच्चे साहस की कथा", self.intro_sub_font, WHITE)

        # Outro: Jai Shri Ram + subscribe CTA (last 7 s).
        if t > self.total - 7.0:
            bx, by = (W - 980) // 2, 560
            base.paste(self.outro_box, (bx, by), self.outro_box)
            self.paste_centered_text(base, by + 50, "जय श्री राम", self.om_font, GOLD)
            self.paste_centered_text(
                base, by + 205,
                "ऐसी ही पौराणिक और जीवन से जुड़ी कहानियों के लिए",
                self.cta_font, WHITE,
            )
            btn_text = "चैनल को सब्सक्राइब करें"
            btw = int(round(self.btn_font.textlength(btn_text))) + 96
            btn_x = (W - btw) // 2
            btn_y = by + 308
            draw = ImageDraw.Draw(base)
            draw.rounded_rectangle(
                [btn_x, btn_y, btn_x + btw, btn_y + 92],
                radius=46, fill=(200, 30, 30),
            )
            self.paste_centered_text(base, btn_y + 22, btn_text, self.btn_font, WHITE, shadow=None)

        # Progress bar (very bottom).
        draw = ImageDraw.Draw(base)
        prog = min(max(t / self.total, 0.0), 1.0)
        draw.rectangle([0, H - 10, W, H], fill=(60, 60, 60))
        draw.rectangle([0, H - 10, int(W * prog), H], fill=GOLD)
        return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=190.72)
    ap.add_argument("--out", default="-", help="output file or - for stdout rawvideo")
    ap.add_argument("--preview", action="store_true", help="save sample frames instead")
    args = ap.parse_args()

    r = Renderer(args.duration)
    print(
        f"scenes: {len(SCENES)}, total {args.duration:.2f}s, "
        f"frames {r.total_frames}, starts {[round(x, 1) for x in r.scene_starts]}",
        file=sys.stderr,
    )

    if args.preview:
        os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
        # Sample across intro, every scene, and outro.
        times = [1.5] + [round(st + 2.0, 1) for st in r.scene_starts[1:]] + [round(args.duration - 2.5, 1)]
        for tt in times:
            fi = min(r.total_frames - 1, int(tt * FPS))
            img = r.frame(fi)
            out = os.path.join(ROOT, "build", f"preview_{int(round(tt)):03d}s.png")
            img.save(out)
            print(f"saved {out}", file=sys.stderr)
        return

    out_f = sys.stdout.buffer if args.out == "-" else open(args.out, "wb")
    try:
        for i in range(r.total_frames):
            img = r.frame(i)
            out_f.write(img.tobytes())
            if i % 300 == 0:
                print(f"frame {i}/{r.total_frames}", file=sys.stderr)
    finally:
        if out_f is not sys.stdout.buffer:
            out_f.close()


if __name__ == "__main__":
    main()
