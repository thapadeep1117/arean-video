#!/usr/bin/env python3
"""Render vertical 1080x1920 frames for the Govardhan Leela (Shree Krishna) story.

Reads the 10 AI-painted scene images, applies a slow Ken Burns zoom/pan per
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
        "img": "assets/scenes/scene01_adbhut_leela.jpg",
        "title": "अद्भुत लीला",
        "text": (
            "एक ऐसा बालक, जिसने अपनी छोटी सी उंगली पर पूरा पहाड़ उठा लिया... और "
            "हजारों लोगों को एक भयंकर तूफान से बचा लिया। यह कहानी है भगवान श्री "
            "कृष्ण की।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.55, 0.44), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene02_indra_puja.jpg",
        "title": "इंद्र की पूजा",
        "text": (
            "एक समय की बात है, वृंदावन में हर साल देवराज इंद्र की पूजा की जाती थी, "
            "क्योंकि लोगों का मानना था कि इंद्र की कृपा से ही बारिश होती है और उनकी "
            "फसलें अच्छी होती हैं।"
        ),
        "zoom": (1.14, 1.02), "cx": (0.50, 0.50), "cy": (0.46, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene03_govardhan_puja.jpg",
        "title": "गोवर्धन की पूजा",
        "text": (
            "लेकिन एक दिन बाल कृष्ण ने गांव वालों से पूछा... हम इंद्र की पूजा क्यों "
            "करते हैं? हमें तो हमारा गोवर्धन पर्वत, हमारी गायें और प्रकृति जीवन देती "
            "हैं। हमें इनका सम्मान करना चाहिए। कृष्ण की बात सुनकर गांव वालों ने इंद्र "
            "की पूजा छोड़कर गोवर्धन पर्वत की पूजा की।"
        ),
        "zoom": (1.02, 1.15), "cx": (0.44, 0.56), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene04_indra_krodh.jpg",
        "title": "इंद्र क्रोधित",
        "text": (
            "यह देखकर देवराज इंद्र क्रोधित हो गए। उन्होंने अपने बादलों को आदेश दिया "
            "कि वृंदावन पर इतनी भयंकर बारिश बरसाओ कि पूरा गांव डूब जाए।"
        ),
        "zoom": (1.05, 1.18), "cx": (0.50, 0.50), "cy": (0.52, 0.42), "shake": 1.5,
    },
    {
        "img": "assets/scenes/scene05_bhayankar_toofan.jpg",
        "title": "भयंकर तूफान",
        "text": (
            "कुछ ही देर में आसमान काला पड़ गया... बिजली चमकने लगी... और मूसलाधार "
            "बारिश से पूरा वृंदावन डर गया।"
        ),
        "zoom": (1.02, 1.18), "cx": (0.50, 0.50), "cy": (0.55, 0.45), "shake": 2.5,
    },
    {
        "img": "assets/scenes/scene06_raksha_vachan.jpg",
        "title": "रक्षा का वचन",
        "text": (
            "लोग अपने बच्चों और पशुओं को लेकर इधर-उधर भागने लगे। तभी कृष्ण ने सभी "
            "से कहा... डरो मत, मैं तुम्हारी रक्षा करूंगा।"
        ),
        "zoom": (1.15, 1.03), "cx": (0.50, 0.50), "cy": (0.48, 0.55), "shake": 1.0,
    },
    {
        "img": "assets/scenes/scene07_govardhan_lila.jpg",
        "title": "गोवर्धन लीला",
        "text": (
            "और फिर उन्होंने अपनी छोटी सी उंगली उठाई... और देखते ही देखते पूरा "
            "गोवर्धन पर्वत अपनी उंगली पर उठा लिया। सभी गांव वाले, गायें और पशु उस "
            "पर्वत के नीचे आकर सुरक्षित हो गए।"
        ),
        "zoom": (1.04, 1.17), "cx": (0.50, 0.50), "cy": (0.56, 0.42), "shake": 0.8,
    },
    {
        "img": "assets/scenes/scene08_indra_gurv_toota.jpg",
        "title": "इंद्र का गर्व टूटा",
        "text": (
            "सात दिनों तक इंद्र लगातार बारिश बरसाते रहे... लेकिन कृष्ण अपनी उंगली पर "
            "पर्वत उठाए खड़े रहे। आखिरकार इंद्र को अपनी गलती का एहसास हुआ। उनका "
            "अहंकार टूट गया और उन्होंने श्री कृष्ण से क्षमा मांगी।"
        ),
        "zoom": (1.14, 1.02), "cx": (0.50, 0.50), "cy": (0.46, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene09_katha_sikh.jpg",
        "title": "कथा की सीख",
        "text": (
            "इस कहानी से हमें एक बहुत बड़ी सीख मिलती है... शक्ति मिलने पर अहंकार नहीं "
            "करना चाहिए, क्योंकि सच्ची महानता दूसरों को डराने में नहीं... बल्कि उनकी "
            "रक्षा करने में होती है।"
        ),
        "zoom": (1.02, 1.14), "cx": (0.56, 0.46), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene10_jay_shri_krishna.jpg",
        "title": "जय श्री कृष्ण",
        "text": (
            "श्री कृष्ण ने सिर्फ एक पर्वत नहीं उठाया था... उन्होंने पूरे वृंदावन को "
            "विश्वास दिलाया था कि जब भगवान साथ हों, तो सबसे बड़ा संकट भी छोटा पड़ "
            "जाता है। जय श्री कृष्ण! ऐसी ही पौराणिक और प्रेरणादायक कहानियों के लिए "
            "चैनल को सब्सक्राइब करें।"
        ),
        "zoom": (1.03, 1.16), "cx": (0.50, 0.50), "cy": (0.56, 0.44), "shake": 0.0,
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
    # Split into sentences on । . … — keep delimiters attached. ASCII dot-runs
    # ("...") are first collapsed to a single ellipsis so they neither split
    # into empty chunks nor render as spaced dots.
    import re
    text = re.sub(r"\.{2,}", "…", text)
    parts = re.split(r"(?<=[।\.…])\s*", text)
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
        wm = "गोवर्धन लीला  •  श्री कृष्ण कथा"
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
            self.draw_centered(draw, by + 70, "गोवर्धन लीला", self.intro_font, GOLD)
            self.draw_centered(draw, by + 230, "श्री कृष्ण की दिव्य लीला", self.intro_sub_font, WHITE)

        # Outro: Om + subscribe CTA (last 7 s).
        if t > self.total - 7.0:
            bx, by = (W - 980) // 2, 560
            base.paste(self.outro_box, (bx, by), self.outro_box)
            draw = ImageDraw.Draw(base)
            self.draw_centered(draw, by + 50, "ॐ नमः शिवाय", self.om_font, GOLD)
            self.draw_centered(
                draw, by + 200,
                "ऐसी ही पौराणिक और प्रेरणादायक कहानियों के लिए",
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
    ap.add_argument("--duration", type=float, default=129.44)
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
        for tt in [2, 12, 26, 42, 55, 68, 82, 98, 112, 126]:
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
