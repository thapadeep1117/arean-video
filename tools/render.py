#!/usr/bin/env python3
"""Render vertical 1080x1920 frames for the Samudra Manthan / Neelkanth story.

Reads the 8 AI-painted scene images, applies a slow Ken Burns zoom/pan per
scene, crossfades between scenes, and burns in Hindi scene titles + subtitles
(timed proportionally to the narration text, since the ElevenLabs MP3 has no
word-level timestamps).

Usage:
  python3 tools/render.py --out -            # raw RGB frames to stdout (for ffmpeg)
  python3 tools/render.py --preview          # save sample frames to build/preview_*.png
  python3 tools/render.py --duration 175.2 --out -
"""
import argparse
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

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
        "img": "assets/scenes/scene1_devas_weak.jpg",
        "title": "देवताओं का संकट",
        "text": (
            "एक ऐसा समय था, जब देवता अपनी शक्ति खो चुके थे... और असुरों का प्रभाव "
            "लगातार बढ़ता जा रहा था। लेकिन देवताओं के सामने सबसे बड़ी समस्या सिर्फ "
            "हार की नहीं थी—पूरी सृष्टि का संतुलन खतरे में था।"
        ),
        "zoom": (1.02, 1.14), "cx": (0.50, 0.50), "cy": (0.55, 0.42), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene2_vishnu_kshirsagar.jpg",
        "title": "विष्णु की सलाह",
        "text": (
            "देवताओं ने भगवान विष्णु से सहायता मांगी। तब विष्णु ने उन्हें क्षीर सागर का "
            "मंथन करने की सलाह दी। कहा गया कि समुद्र के भीतर अमृत छिपा है, जो देवताओं "
            "को फिर से शक्तिशाली बना सकता है। लेकिन इस विशाल कार्य के लिए देवताओं को "
            "अपने सबसे बड़े शत्रुओं—असुरों के साथ मिलकर काम करना पड़ा।"
        ),
        "zoom": (1.14, 1.02), "cx": (0.50, 0.50), "cy": (0.45, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene3_churning.jpg",
        "title": "समुद्र मंथन",
        "text": (
            "मंदराचल पर्वत को मथनी बनाया गया और विशाल नाग वासुकी को रस्सी। देवता और "
            "असुर समुद्र के दोनों ओर खड़े होकर पूरी शक्ति से मंथन करने लगे। समुद्र में "
            "हलचल मचने लगी... और एक-एक करके अद्भुत वस्तुएं बाहर आने लगीं।"
        ),
        "zoom": (1.02, 1.15), "cx": (0.42, 0.58), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene4_halahal.jpg",
        "title": "हलाहल विष",
        "text": (
            "लेकिन अमृत से पहले जो बाहर आया... उसने पूरी सृष्टि को भय में डाल दिया। "
            "वह था भयंकर हलाहल विष। उस विष की शक्ति इतनी प्रचंड थी कि उसकी अग्नि और "
            "धुएं से देवता, असुर और सभी जीव-जंतु संकट में पड़ गए। अगर वह विष फैल "
            "जाता, तो पूरी सृष्टि का विनाश निश्चित था।"
        ),
        "zoom": (1.02, 1.18), "cx": (0.50, 0.50), "cy": (0.50, 0.45), "shake": 2.5,
    },
    {
        "img": "assets/scenes/scene5_kailash_shiva.jpg",
        "title": "कैलाश पर प्रार्थना",
        "text": (
            "तब सभी देवता कैलाश पहुंचे और भगवान शिव से सहायता की प्रार्थना की। महादेव "
            "ने संसार की ओर देखा... और बिना किसी भय के उस विष को अपने हाथों में उठा लिया।"
        ),
        "zoom": (1.15, 1.02), "cx": (0.50, 0.50), "cy": (0.42, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene6_neelkanth.jpg",
        "title": "नीलकंठ",
        "text": (
            "उन्होंने हलाहल विष पी लिया। लेकिन माता पार्वती ने तुरंत महादेव का कंठ पकड़ "
            "लिया, ताकि विष उनके शरीर में नीचे न जा सके। विष उनके कंठ में ही रुक गया... "
            "और उनका कंठ नीला पड़ गया। तभी से महादेव को नीलकंठ कहा गया।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.48, 0.44), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene7_amrit.jpg",
        "title": "अमृत की प्राप्ति",
        "text": (
            "समुद्र मंथन आगे भी चलता रहा और अंत में अमृत प्राप्त हुआ। लेकिन इस पूरी "
            "कथा में सबसे महान बात अमृत का मिलना नहीं थी। सबसे महान बात थी—जब पूरी "
            "सृष्टि के सामने विष आया, तब किसी ने उसे लेने की इच्छा नहीं की... लेकिन "
            "महादेव ने उसे स्वीकार कर लिया।"
        ),
        "zoom": (1.15, 1.02), "cx": (0.50, 0.50), "cy": (0.55, 0.45), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene8_om.jpg",
        "title": "जीवन का संदेश",
        "text": (
            "हमारी ज़िंदगी में भी कई बार ऐसा होता है। परिवार में, रिश्तों में या काम की "
            "जगह पर कुछ परिस्थितियां ऐसी आती हैं, जिनका दर्द कोई और नहीं लेना चाहता। "
            "कई बार हमें भी किसी मुश्किल को अपने हिस्से में लेना पड़ता है। लेकिन इसका "
            "मतलब यह नहीं कि हमें हर दुख चुपचाप सहते रहना चाहिए। महादेव की तरह असली "
            "शक्ति यह समझने में है कि कौन-सी चीज़ को स्वीकार करना है... और कौन-सी "
            "चीज़ को अपने भीतर फैलने नहीं देना है। समुद्र मंथन हमें यही सिखाता है—अमृत "
            "पाने की यात्रा में विष भी सामने आएगा। लेकिन हमारा चरित्र इस बात से तय "
            "होता है कि उस विष के सामने हम क्या करते हैं। क्योंकि महान वही नहीं जो "
            "सुख में मुस्कुराए... महान वह है जो कठिन समय में भी दूसरों के लिए खड़ा "
            "रहे। ॐ नमः शिवाय। ऐसी ही पौराणिक और जीवन से जुड़ी कहानियों के लिए "
            "चैनल को सब्सक्राइब करें।"
        ),
        "zoom": (1.02, 1.13), "cx": (0.50, 0.50), "cy": (0.50, 0.42), "shake": 0.0,
    },
]


def lerp(a, b, p):
    return a + (b - a) * p


def wrap_text(text, font, max_width, draw):
    """Word-wrap Devanagari text to fit max_width pixels."""
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def split_subtitles(text, max_chars=78):
    """Split scene narration into subtitle chunks (sentences grouped)."""
    # Split into sentences on । . ... — keep delimiters attached.
    import re
    parts = re.split(r"(?<=[।\.\…])\s*", text)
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
    # Further split any over-long chunk by words.
    out = []
    for c in chunks:
        while len(c) > max_chars + 20:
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
        # Subtitle chunks per scene with local start times.
        self.subs = []
        for i, s in enumerate(SCENES):
            chunks = split_subtitles(s["text"])
            cw = [len(c) for c in chunks]
            tw = sum(cw)
            subs, acc2 = [], 0.0
            for c, w in zip(chunks, cw):
                d = self.scene_durations[i] * w / tw
                subs.append((acc2, acc2 + d, c))
                acc2 += d
            self.subs.append(subs)
        # Fonts
        self.title_font = ImageFont.truetype(TITLE_FONT_PATH, 68)
        # Pre-wrap subtitle lines once (wrapping every frame is wasteful).
        _tmp = Image.new("RGB", (10, 10))
        _draw = ImageDraw.Draw(_tmp)
        _sub_font = ImageFont.truetype(SUB_FONT_PATH, 46)
        self.subs_wrapped = []
        for scene_subs in self.subs:
            self.subs_wrapped.append(
                [(st, en, wrap_text(txt, _sub_font, 880, _draw)) for st, en, txt in scene_subs]
            )
        self.intro_font = ImageFont.truetype(TITLE_FONT_PATH, 110)
        self.intro_sub_font = ImageFont.truetype(SUB_FONT_PATH, 52)
        self.sub_font = ImageFont.truetype(SUB_FONT_PATH, 46)
        self.small_font = ImageFont.truetype(SMALL_FONT_PATH, 30)
        self.om_font = ImageFont.truetype(TITLE_FONT_PATH, 96)
        self.cta_font = ImageFont.truetype(SUB_FONT_PATH, 44)
        self.btn_font = ImageFont.truetype(SMALL_FONT_PATH, 36)
        # Small semi-transparent box templates (pasted per frame, cheap).
        self.sub_box = Image.new("RGBA", (980, 240), (0, 0, 0, 165))
        self.intro_box = Image.new("RGBA", (980, 420), (0, 0, 0, 150))
        self.outro_box = Image.new("RGBA", (980, 520), (0, 0, 0, 155))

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
        # Ease the zoom slightly (smooth start/end).
        pe = p * p * (3 - 2 * p)
        zoom = lerp(s["zoom"][0], s["zoom"][1], pe)
        cx = lerp(s["cx"][0], s["cx"][1], pe)
        cy = lerp(s["cy"][0], s["cy"][1], pe)
        if s["shake"]:
            cx += 0.004 * math.sin(local_t * 9.0)
            cy += 0.004 * math.cos(local_t * 7.3)
        crop_w = sw / zoom
        crop_h = crop_w * H / W
        left = min(max(cx * sw - crop_w / 2, 0), sw - crop_w)
        top = min(max(cy * sh - crop_h / 2, 0), sh - crop_h)
        box = (int(left), int(top), int(left + crop_w), int(top + crop_h))
        return img.crop(box).resize((W, H), Image.LANCZOS)

    def draw_centered(self, draw, y, text, font, fill):
        tw = draw.textlength(text, font=font)
        x = (W - tw) / 2
        draw.text((x + 3, y + 3), text, font=font, fill=SHADOW)
        draw.text((x, y), text, font=font, fill=fill)
        return y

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
        draw = ImageDraw.Draw(base)

        # Persistent small watermark (top-left).
        wm = "समुद्र मंथन  •  नीलकंठ कथा"
        draw.text((44, 40), wm, font=self.small_font, fill=SHADOW)
        draw.text((42, 38), wm, font=self.small_font, fill=GOLD_LIGHT)

        # Scene title (first 4.5 s of each scene).
        if local_t < 4.5:
            title = SCENES[idx]["title"]
            tw = draw.textlength(title, font=self.title_font)
            x = (W - tw) / 2
            y = 120
            # Gold underline accent.
            draw.rectangle([x, y + 92, x + tw, y + 96], fill=GOLD)
            draw.text((x + 3, y + 3), title, font=self.title_font, fill=SHADOW)
            draw.text((x, y), title, font=self.title_font, fill=GOLD)

        # Subtitle (bottom).
        lines = None
        for st, en, wrapped in self.subs_wrapped[idx]:
            if st <= local_t < en:
                lines = wrapped
                break
        if lines is None and self.subs_wrapped[idx]:
            lines = self.subs_wrapped[idx][-1][2]
        if lines:
            line_h = 62
            box_h = max(120, len(lines) * line_h + 56)
            box_w = 980
            bx = (W - box_w) // 2
            by = H - box_h - 90
            # Reuse a box image sized to content (cache by height).
            box = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 165))
            base.paste(box, (bx, by), box)
            draw = ImageDraw.Draw(base)
            ty = by + (box_h - len(lines) * line_h) // 2
            for ln in lines[:3]:
                self.draw_centered(draw, ty, ln, self.sub_font, WHITE)
                ty += line_h

        # Intro title (first 3.5 s).
        if t < 3.5:
            bx, by = (W - 980) // 2, 620
            base.paste(self.intro_box, (bx, by), self.intro_box)
            draw = ImageDraw.Draw(base)
            self.draw_centered(draw, by + 70, "समुद्र मंथन", self.intro_font, GOLD)
            self.draw_centered(draw, by + 230, "नीलकंठ की कथा", self.intro_sub_font, WHITE)

        # Outro: Om + subscribe CTA (last 7 s).
        if t > self.total - 7.0:
            bx, by = (W - 980) // 2, 560
            base.paste(self.outro_box, (bx, by), self.outro_box)
            draw = ImageDraw.Draw(base)
            self.draw_centered(draw, by + 50, "ॐ नमः शिवाय", self.om_font, GOLD)
            self.draw_centered(
                draw, by + 200,
                "ऐसी ही पौराणिक और जीवन से जुड़ी कहानियों के लिए",
                self.cta_font, WHITE,
            )
            # Subscribe button.
            btn_text = "चैनल को सब्सक्राइब करें"
            btw = int(draw.textlength(btn_text, font=self.btn_font)) + 90
            btn_x = (W - btw) // 2
            btn_y = by + 300
            draw.rounded_rectangle(
                [btn_x, btn_y, btn_x + btw, btn_y + 92],
                radius=46, fill=(200, 30, 30),
            )
            tw = draw.textlength(btn_text, font=self.btn_font)
            draw.text(((W - tw) / 2, btn_y + 24), btn_text, font=self.btn_font, fill=WHITE)

        # Progress bar (very bottom).
        prog = min(max(t / self.total, 0.0), 1.0)
        draw.rectangle([0, H - 10, W, H], fill=(60, 60, 60))
        draw.rectangle([0, H - 10, int(W * prog), H], fill=GOLD)
        return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=175.2)
    ap.add_argument("--out", default="-", help="output file or - for stdout rawvideo")
    ap.add_argument("--preview", action="store_true", help="save sample frames instead")
    args = ap.parse_args()

    r = Renderer(args.duration)
    print(
        f"scenes: {len(SCENES)}, total {args.duration:.1f}s, "
        f"frames {r.total_frames}, starts {[round(x,1) for x in r.scene_starts]}",
        file=sys.stderr,
    )

    if args.preview:
        os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
        for tt in [2, 15, 35, 60, 85, 105, 125, 150, 172]:
            fi = int(tt * FPS)
            img = r.frame(fi)
            out = os.path.join(ROOT, "build", f"preview_{tt:03d}s.png")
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
