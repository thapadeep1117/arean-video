#!/usr/bin/env python3
"""Render vertical 1080x1920 frames for the Abhimanyu / Chakravyuha story.

Reads the AI-painted scene images, applies a slow Ken Burns zoom/pan per
scene, crossfades between scenes, and burns in Hindi scene titles + subtitles
(timed proportionally to the narration text and snapped to the real pauses
detected in the ElevenLabs MP3).

Devanagari is shaped with HarfBuzz (tools/harftext.py) because Pillow wheels
ship without Raqm, so a plain draw.text() would break conjuncts and matras.

Usage:
  python3 tools/render.py --out -            # raw RGB frames to stdout (for ffmpeg)
  python3 tools/render.py --preview          # save sample frames to build/preview_*.png
  python3 tools/render.py --duration 248.32 --silences build/silences.txt --out -
"""
import argparse
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from align import aksharas, align  # noqa: E402
from harftext import Face, RichText  # noqa: E402

W, H, FPS = 1080, 1920, 30
CROSSFADE = 0.9  # seconds

TITLE_FONT_PATH = os.path.join(ROOT, "assets/fonts/RozhaOne-Regular.ttf")
SUB_FONT_PATH = os.path.join(ROOT, "assets/fonts/TiroDevanagariHindi-Regular.ttf")
SMALL_FONT_PATH = os.path.join(ROOT, "assets/fonts/NotoSansDevanagari.ttf")

GOLD = (255, 205, 90)
GOLD_LIGHT = (255, 230, 170)
WHITE = (255, 255, 255)
SHADOW = (0, 0, 0)
SUBSCRIBE_RED = (200, 30, 30)

BRAND = "अभिमन्यु"
SUBTITLE = "चक्रव्यूह की कथा"
WATERMARK = "अभिमन्यु  •  चक्रव्यूह कथा"
OUTRO_OM = "ॐ नमः शिवाय"
OUTRO_CTA = "ऐसी ही पौराणिक और जीवन से जुड़ी कहानियों के लिए"
OUTRO_BUTTON = "चैनल को सब्सक्राइब करें"

MAX_CHARS = 80          # subtitle chunk size (characters)
SUB_WRAP = 880          # px
SUB_LINE_H = 62         # px
SUB_BOX_W = 980         # px
SUB_BOTTOM_GAP = 90     # px above the bottom edge

# Emoji are not spoken and the fonts have no emoji glyphs, so they are
# dropped from timing and on-screen text (script.txt keeps them verbatim).
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿]")

# Each scene: image, on-screen title, narration text for that scene (one
# paragraph per line). Scene timing follows the narration length; subtitles
# are split from the same text.
SCENES = [
    {
        "img": "assets/scenes/scene01_lone_warrior.jpg",
        "title": "एक ऐसा योद्धा",
        "text": (
            "एक ऐसा योद्धा, जो जानता था कि उसे जिस युद्ध में जाना है... वहां से वापस "
            "निकलने का रास्ता शायद उसे पता ही नहीं था।"
        ),
        "zoom": (1.02, 1.14), "cx": (0.50, 0.50), "cy": (0.55, 0.42), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene02_hero_portrait.jpg",
        "title": "कर्तव्य की पुकार",
        "text": (
            "फिर भी जब अपनी सेना को उसकी जरूरत पड़ी, तो उसने पीछे हटने के बजाय आगे "
            "बढ़ना चुना।\n"
            "यह कहानी है अभिमन्यु की।"
        ),
        "zoom": (1.14, 1.02), "cx": (0.50, 0.50), "cy": (0.42, 0.52), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene03_womb_vision.jpg",
        "title": "गर्भ में सुनी हुई कला",
        "text": (
            "कहते हैं कि अभिमन्यु ने चक्रव्यूह में प्रवेश करने की कला अपनी मां के गर्भ में "
            "रहते हुए ही सुन ली थी।"
        ),
        "zoom": (1.02, 1.15), "cx": (0.50, 0.50), "cy": (0.50, 0.48), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene04_subhadra_sleep.jpg",
        "title": "सुभद्रा की नींद",
        "text": (
            "लेकिन जब भगवान श्रीकृष्ण अर्जुन को चक्रव्यूह से बाहर निकलने की विधि समझा रहे "
            "थे, तब कथा पूरी होने से पहले ही सुभद्रा की नींद आ गई।"
        ),
        "zoom": (1.14, 1.03), "cx": (0.45, 0.55), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene05_incomplete_knowledge.jpg",
        "title": "अधूरी विद्या",
        "text": (
            "इसलिए अभिमन्यु चक्रव्यूह में प्रवेश करना तो जानता था... लेकिन उससे बाहर "
            "निकलने की पूरी विधि नहीं जानता था।"
        ),
        "zoom": (1.03, 1.15), "cx": (0.57, 0.43), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene06_chakravyuha_aerial.jpg",
        "title": "कौरवों का चक्रव्यूह",
        "text": (
            "कुरुक्षेत्र के युद्ध में एक दिन कौरवों ने ऐसी ही एक भयंकर चक्रव्यूह रचना बनाई, "
            "जिसे तोड़ना लगभग असंभव था।\n"
            "उस दिन अर्जुन युद्ध के दूसरे मोर्चे पर थे।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.45, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene07_the_challenge.jpg",
        "title": "सबसे बड़ी चुनौती",
        "text": (
            "पांडवों की सेना के सामने सबसे बड़ी चुनौती थी—चक्रव्यूह को कौन तोड़ेगा?\n"
            "तभी अभिमन्यु आगे आया।"
        ),
        "zoom": (1.15, 1.03), "cx": (0.50, 0.50), "cy": (0.55, 0.45), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene08_resolve_closeup.jpg",
        "title": "जानता था, फिर भी",
        "text": (
            "वह जानता था कि उसे चक्रव्यूह में प्रवेश करना आता है... लेकिन बाहर निकलने का "
            "रास्ता उसे पूरी तरह ज्ञात नहीं था।"
        ),
        "zoom": (1.02, 1.14), "cx": (0.50, 0.50), "cy": (0.45, 0.45), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene09_the_vow.jpg",
        "title": "अभिमन्यु का प्रण",
        "text": (
            "फिर भी उसने कहा कि अगर उसे रास्ता बनाने का मौका दिया जाए, तो वह चक्रव्यूह "
            "को तोड़ सकता है और पांडव सेना को आगे बढ़ने का अवसर दे सकता है।"
        ),
        "zoom": (1.14, 1.03), "cx": (0.56, 0.44), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene10_setting_out.jpg",
        "title": "अकेला प्रस्थान",
        "text": "अभिमन्यु ने अपना धनुष उठाया और अकेला चक्रव्यूह की ओर बढ़ गया।",
        "zoom": (1.02, 1.15), "cx": (0.50, 0.50), "cy": (0.52, 0.46), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene11_breaking_gates.jpg",
        "title": "तीन द्वार टूटे",
        "text": "उसने पहला द्वार तोड़ा।\nफिर दूसरा।\nफिर तीसरा।",
        "zoom": (1.03, 1.17), "cx": (0.50, 0.50), "cy": (0.50, 0.50), "shake": 2.0,
    },
    {
        "img": "assets/scenes/scene12_challenging_maharathis.jpg",
        "title": "महारथियों को चुनौती",
        "text": (
            "एक युवा योद्धा लगातार कौरवों के महारथियों को चुनौती देता हुआ आगे बढ़ता "
            "चला गया।"
        ),
        "zoom": (1.16, 1.04), "cx": (0.44, 0.56), "cy": (0.50, 0.50), "shake": 1.5,
    },
    {
        "img": "assets/scenes/scene13_left_alone.jpg",
        "title": "अकेला रह गया",
        "text": (
            "लेकिन तभी परिस्थितियां बदलने लगीं।\n"
            "पांडव सेना उसके पीछे आगे नहीं बढ़ सकी।\n"
            "अभिमन्यु चक्रव्यूह के भीतर अकेला रह गया।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.45, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene14_everything_lost.jpg",
        "title": "सब कुछ छिन गया",
        "text": (
            "उसके सामने एक साथ कई शक्तिशाली योद्धा खड़े थे।\n"
            "उसका धनुष तोड़ दिया गया।\n"
            "उसका रथ नष्ट कर दिया गया।\n"
            "उसके घोड़े और सारथी मारे गए।"
        ),
        "zoom": (1.14, 1.03), "cx": (0.50, 0.50), "cy": (0.52, 0.48), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene15_broken_sword.jpg",
        "title": "तलवार भी टूटी",
        "text": (
            "लेकिन अभिमन्यु ने हथियार नहीं डाले।\n"
            "उसने तलवार उठाई।\n"
            "तलवार टूट गई।"
        ),
        "zoom": (1.03, 1.16), "cx": (0.50, 0.50), "cy": (0.48, 0.48), "shake": 2.0,
    },
    {
        "img": "assets/scenes/scene16_chariot_wheel.jpg",
        "title": "रथ का पहिया",
        "text": (
            "उसने रथ का पहिया उठा लिया।\n"
            "और उसी पहिए को हथियार बनाकर वह आखिरी क्षण तक लड़ता रहा।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.55, 0.45), "shake": 1.5,
    },
    {
        "img": "assets/scenes/scene17_veergati.jpg",
        "title": "वीरगति",
        "text": (
            "अंत में कई महारथियों ने मिलकर उस युवा योद्धा पर आक्रमण किया... और अभिमन्यु "
            "वीरगति को प्राप्त हुआ।"
        ),
        "zoom": (1.15, 1.03), "cx": (0.50, 0.50), "cy": (0.42, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene18_arjuna_grief.jpg",
        "title": "अर्जुन का शोक",
        "text": (
            "जब अर्जुन को अपने पुत्र की मृत्यु का समाचार मिला, तो उनका हृदय टूट गया।"
        ),
        "zoom": (1.02, 1.13), "cx": (0.50, 0.50), "cy": (0.48, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene19_story_of_courage.jpg",
        "title": "साहस की कहानी",
        "text": (
            "लेकिन अभिमन्यु की कहानी सिर्फ एक युद्ध में मारे गए योद्धा की कहानी नहीं है।\n"
            "यह उस साहस की कहानी है, जिसमें जीत की कोई गारंटी नहीं थी... फिर भी उसने "
            "अपने कर्तव्य से पीछे हटना स्वीकार नहीं किया।"
        ),
        "zoom": (1.03, 1.16), "cx": (0.50, 0.50), "cy": (0.55, 0.45), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene20_lifes_paths.jpg",
        "title": "जीवन के रास्ते",
        "text": (
            "हमारी जिंदगी में भी कई बार ऐसे रास्ते आते हैं, जहां हमें आगे क्या होगा, "
            "इसका कोई भरोसा नहीं होता।"
        ),
        "zoom": (1.14, 1.03), "cx": (0.50, 0.50), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene21_fear.jpg",
        "title": "हर कदम पर डर",
        "text": (
            "कभी नया काम शुरू करते समय डर लगता है... कभी किसी सपने के पीछे जाने में "
            "असफलता का डर होता है... और कभी हमें लगता है कि हमारे पास जीतने के लिए "
            "पर्याप्त अनुभव या शक्ति नहीं है।"
        ),
        "zoom": (1.02, 1.14), "cx": (0.44, 0.56), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene22_no_guarantee.jpg",
        "title": "गारंटी का इंतजार",
        "text": (
            "लेकिन हर बार जीत की गारंटी मिलने का इंतजार करना भी सही नहीं होता।"
        ),
        "zoom": (1.14, 1.03), "cx": (0.50, 0.50), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene23_meaning_of_courage.jpg",
        "title": "साहस का मतलब",
        "text": (
            "अभिमन्यु हमें यह सिखाते हैं कि साहस का मतलब डर का खत्म हो जाना नहीं है।\n"
            "साहस का मतलब है—डर के बावजूद सही कदम उठाना।"
        ),
        "zoom": (1.03, 1.15), "cx": (0.50, 0.50), "cy": (0.52, 0.48), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene24_people_behind.jpg",
        "title": "पीछे खड़े लोग",
        "text": (
            "क्योंकि कुछ लड़ाइयां हमें इसलिए नहीं लड़नी होतीं कि हमें पता है हम जीतेंगे...\n"
            "बल्कि इसलिए लड़नी होती हैं क्योंकि हमारे पीछे खड़े लोगों को हमारी जरूरत "
            "होती है।"
        ),
        "zoom": (1.15, 1.03), "cx": (0.56, 0.44), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene25_courage_larger.jpg",
        "title": "चक्रव्यूह से बड़ा साहस",
        "text": (
            "अभिमन्यु चक्रव्यूह से बाहर नहीं निकल पाए...\n"
            "लेकिन उनका साहस आज भी उस चक्रव्यूह से कहीं ज्यादा बड़ा है।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.55, 0.42), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene26_holding_to_duty.jpg",
        "title": "कर्तव्य का साथ",
        "text": (
            "क्योंकि इंसान की असली पहचान इस बात से नहीं होती कि उसने कितनी लड़ाइयां "
            "जीतीं...\n"
            "बल्कि इस बात से होती है कि मुश्किल समय आने पर उसने अपने कर्तव्य का साथ "
            "छोड़ा या नहीं।"
        ),
        "zoom": (1.03, 1.15), "cx": (0.50, 0.50), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene27_jai_shri_krishna.jpg",
        "title": "जय श्री कृष्ण",
        "text": (
            "जय श्री कृष्ण। 🙏\n"
            "ऐसी ही पौराणिक और जीवन से जुड़ी कहानियों के लिए चैनल को सब्सक्राइब करें।"
        ),
        "zoom": (1.14, 1.04), "cx": (0.50, 0.50), "cy": (0.45, 0.52), "shake": 0.0,
    },
]


def lerp(a, b, p):
    return a + (b - a) * p


def clean(text):
    """Narration text as it is timed and shown (emoji removed, spaces tidied)."""
    return re.sub(r"\s+", " ", EMOJI_RE.sub("", text)).strip()


def split_paragraphs(text):
    return [p.strip() for p in text.split("\n") if p.strip()]


def split_sentences(text):
    """Split on danda / question / exclamation, keeping the mark attached."""
    return [s.strip() for s in re.split(r"(?<=[।?!])\s+", text.strip()) if s.strip()]


def split_words(text, max_chars):
    words, parts, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if cur and len(trial) > max_chars:
            parts.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        parts.append(cur)
    return parts


def split_long(text, max_chars):
    """Split an over-long sentence into chunks of at most max_chars.

    A small dynamic program picks the split with the fewest chunks, then the
    fewest breaks in the middle of a phrase, then the most even lengths. So
    chunks break after punctuation (",", "...", "—", danda) whenever that is
    possible, and are balanced by length otherwise.
    """
    if len(text) <= max_chars:
        return [text]
    words = text.split()
    n = len(words)
    # best[i] = (chunks, mid-phrase breaks, widest chunk, previous cut)
    best = [None] * (n + 1)
    best[0] = (0, 0, 0, -1)
    for i in range(1, n + 1):
        for j in range(i):
            prev = best[j]
            if prev is None:
                continue
            width = len(" ".join(words[j:i]))
            if width > max_chars:
                continue
            natural = (j == 0 or words[j - 1][-1] in ",;:—…।?!"
                       or words[j - 1].endswith("..."))
            cand = (prev[0] + 1, prev[1] + (0 if natural else 1),
                    max(prev[2], width), j)
            if best[i] is None or cand[:3] < best[i][:3]:
                best[i] = cand
    if best[n] is None:                        # a single word is too long
        return split_words(text, max_chars)
    parts, i = [], n
    while i > 0:
        j = best[i][3]
        parts.append(" ".join(words[j:i]))
        i = j
    return parts[::-1]


def parse_silences(path):
    """ffmpeg silencedetect log -> [(silence_start, silence_end), ...]."""
    if not path or not os.path.exists(path):
        return []
    txt = open(path, encoding="utf-8", errors="replace").read()
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", txt)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", txt)]
    pairs = list(zip(starts, ends))
    if len(starts) > len(ends):          # trailing silence runs to the file end
        pairs.append((starts[-1], float("inf")))
    return [(a, b) for a, b in pairs if b > a]


def speech_bounds(total, pauses):
    start = pauses[0][1] if pauses and pauses[0][0] <= 0.05 else 0.0
    end = pauses[-1][0] if pauses and pauses[-1][1] >= total - 0.02 else total
    return start, min(end, total)


def pause_end(t, pauses):
    """If t is the start of a detected pause, return where speech resumes."""
    for a, b in pauses:
        if abs(a - t) < 1e-3:
            return b
    return t


def allocate(units, t0, t1, pauses, max_snap=1.5):
    """Split [t0, t1] between units by syllable weight, snapping the interior
    boundaries to the nearest real pause. Returns [(speech_start, speech_end)]."""
    weights = [aksharas(u) for u in units]
    total_w = sum(weights) or 1.0
    span = t1 - t0
    out, start, acc, prev = [], t0, 0.0, t0
    for i in range(len(units) - 1):
        acc += weights[i]
        est = t0 + span * acc / total_w
        cands = [a for a, _ in pauses
                 if prev + 0.25 <= a <= t1 - 0.25 and abs(a - est) <= max_snap]
        if cands:
            end = min(cands, key=lambda a: abs(a - est))
            resume = pause_end(end, pauses)
        else:
            end = resume = min(max(est, prev + 0.25), max(est, t1 - 0.25))
        out.append((start, end))
        start, prev = resume, end
    out.append((start, t1))
    return out


def build_timeline(total, pauses):
    """Scene starts/durations and subtitle chunks for the whole narration.

    With pauses: paragraphs are snapped to real silences by a DP (align.py),
    sentences and long subtitle chunks are then split proportionally inside
    their paragraph and snapped to the nearest pause. Without pauses: purely
    proportional to text length, as in the earlier renders.
    """
    paras = []                                   # (scene_index, paragraph_text)
    for i, s in enumerate(SCENES):
        for p in split_paragraphs(s["text"]):
            paras.append((i, clean(p)))

    sent_spans = []                              # (scene_index, text, start, end)
    if pauses:
        sp0, sp1 = speech_bounds(total, pauses)
        ptimes, _ = align([[(p, i)] for i, (_, p) in enumerate(paras)], sp0, sp1,
                          [a for a, _ in pauses])
        resume = sp0
        for (si, p), (_st, en) in zip(paras, ptimes):
            sents = split_sentences(p)
            for txt, (a, b) in zip(sents, allocate(sents, resume, en, pauses)):
                sent_spans.append((si, txt, a, b))
            resume = pause_end(en, pauses)
    else:
        weights = [len(p) for _, p in paras]
        tot = sum(weights) or 1.0
        t = 0.0
        for (si, p), w in zip(paras, weights):
            d = total * w / tot
            sents = split_sentences(p)
            sw = [aksharas(x) for x in sents]
            st = sum(sw) or 1.0
            a = t
            for txt, x in zip(sents, sw):
                b = a + d * x / st
                sent_spans.append((si, txt, a, b))
                a = b
            t += d

    # Subtitle chunks: group whole sentences up to MAX_CHARS, split long ones.
    subs = []                                    # [start, end, text]
    for si in range(len(SCENES)):
        groups, cur = [], []
        for (_, txt, a, b) in [x for x in sent_spans if x[0] == si]:
            if cur and len(" ".join(x[0] for x in cur)) + 1 + len(txt) > MAX_CHARS:
                groups.append(cur)
                cur = []
            cur.append((txt, a, b))
        if cur:
            groups.append(cur)
        for g in groups:
            text = " ".join(x[0] for x in g)
            a, b = g[0][1], g[-1][2]
            if len(text) > MAX_CHARS:
                parts = split_long(text, MAX_CHARS)
                for ptxt, (pa, pb) in zip(parts, allocate(parts, a, b, pauses, max_snap=1.2)):
                    subs.append([pa, pb, ptxt])
            else:
                subs.append([a, b, text])
    # A subtitle stays up until the next one starts, so pauses are covered.
    for i in range(len(subs)):
        subs[i][1] = subs[i + 1][0] if i + 1 < len(subs) else total

    starts = [0.0] * len(SCENES)
    for si, _txt, a, _b in sent_spans:
        if starts[si] == 0.0:
            starts[si] = a
    starts[0] = 0.0
    durations = [starts[i + 1] - starts[i] if i + 1 < len(SCENES) else total - starts[i]
                 for i in range(len(SCENES))]
    return starts, durations, subs


def fit_frame(im, trim=0.025):
    """Trim the outer edge (corner marks) and centre-crop to an exact 9:16."""
    w, h = im.size
    tw, th = int(w * trim), int(h * trim)
    im = im.crop((tw, th, w - tw, h - th))
    w, h = im.size
    if w / h > W / H:
        nw = int(round(h * W / H))
        x = (w - nw) // 2
        return im.crop((x, 0, x + nw, h))
    nh = int(round(w * H / W))
    y = (h - nh) // 2
    return im.crop((0, y, w, y + nh))


def measure(face, text):
    return sum(g[1] for g in face.shape(text))


def wrap_text(text, face, max_width):
    """Wrap to max_width, balancing the lines so no line is left a widow."""
    words = text.split()
    n = len(words)
    best = None
    for lines in range(1, 4):
        if lines > n:
            break
        cuts = range(1, n)
        # choose lines-1 cut points with the smallest maximum line width
        if lines == 1:
            cand = [[words]]
        elif lines == 2:
            cand = [[words[:i], words[i:]] for i in cuts]
        else:
            cand = [[words[:i], words[i:j], words[j:]]
                    for i in cuts for j in range(i + 1, n)]
        for parts in cand:
            joined = [" ".join(p) for p in parts]
            widths = [measure(face, s) for s in joined]
            if max(widths) <= max_width:
                score = max(widths) + 0.15 * (max(widths) - min(widths))
                if best is None or score < best[0]:
                    best = (score, joined)
        if best is not None:
            break
    if best is None:                              # very long: greedy fallback
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if not cur or measure(face, trial) <= max_width:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines
    return best[1]


class TextSprite:
    """One line of HarfBuzz-shaped text, pre-rendered as an RGBA image."""

    def __init__(self, face, text, fill, shadow=(3, 3)):
        rt = RichText(face, text, [(0, len(text), fill)])
        alpha, _rgb, adv, _ = rt.render()
        pad = int(face.size * 0.30)
        base_y = pad + int(face.size * 0.80)
        a8 = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L")
        w, h = a8.size
        self.adv = adv
        # PIL-style top (ascender line) -> sprite top, so layouts match a
        # plain ImageDraw.text((x, y)) call.
        asc = ImageFont.truetype(face.path, int(face.size)).getmetrics()[0]
        self.dx, self.dy = -pad, asc - base_y
        img = Image.new("RGBA", (w + abs(shadow[0]), h + abs(shadow[1])), (0, 0, 0, 0))
        if shadow:
            sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            sh.putalpha(a8)
            img.alpha_composite(sh, shadow)
        fg = Image.new("RGBA", (w, h), tuple(fill) + (0,))
        fg.putalpha(a8)
        img.alpha_composite(fg, (0, 0))
        self.img = img

    def paste(self, canvas, x, y):
        canvas.paste(self.img, (int(round(x + self.dx)), int(round(y + self.dy))), self.img)


def put_text(canvas, face, text, fill, y, x=None, shadow=(3, 3)):
    """Draw one centred line on an RGBA canvas; returns its advance width."""
    spr = TextSprite(face, text, fill, shadow)
    if x is None:
        x = (canvas.width - spr.adv) / 2
    spr.paste(canvas, x, y)
    return spr.adv


class Renderer:
    def __init__(self, total_duration, silences=None):
        self.total = total_duration
        # Whole frames that fit inside the narration length, so the video
        # track never runs past the audio and the container duration equals
        # the MP3 duration exactly.
        self.total_frames = int(math.floor(total_duration * FPS + 1e-6))
        self.images = []
        for s in SCENES:
            path = os.path.join(ROOT, s["img"])
            self.images.append(fit_frame(Image.open(path).convert("RGB")))
        self.scene_starts, self.scene_durations, self.subs = build_timeline(
            total_duration, parse_silences(silences))
        # Pre-wrap subtitle lines once (wrapping every frame is wasteful).
        self.title_font = Face(TITLE_FONT_PATH, 68)
        self.sub_font = Face(SUB_FONT_PATH, 46)
        self.small_font = Face(SMALL_FONT_PATH, 30)
        self.intro_font = Face(TITLE_FONT_PATH, 110)
        self.intro_sub_font = Face(SUB_FONT_PATH, 52)
        self.om_font = Face(TITLE_FONT_PATH, 96)
        self.cta_font = Face(SUB_FONT_PATH, 44)
        self.btn_font = Face(SMALL_FONT_PATH, 36)

        self.subs_wrapped = [wrap_text(txt, self.sub_font, SUB_WRAP) for _s, _e, txt in self.subs]

        # Small pre-rendered overlays (pasted per frame, cheap).
        self.watermark = TextSprite(self.small_font, WATERMARK, GOLD_LIGHT, shadow=(2, 2))
        self.title_strips = []
        for s in SCENES:
            strip = Image.new("RGBA", (W, 150), (0, 0, 0, 0))
            tw = put_text(strip, self.title_font, s["title"], GOLD, 0)
            x = (W - tw) / 2
            ImageDraw.Draw(strip).rectangle([x, 92, x + tw, 96], fill=GOLD)  # gold underline
            self.title_strips.append(strip)
        self.sub_cards = []
        for lines in self.subs_wrapped:
            box_h = max(120, len(lines) * SUB_LINE_H + 56)
            card = Image.new("RGBA", (SUB_BOX_W, box_h), (0, 0, 0, 165))
            ty = (box_h - len(lines) * SUB_LINE_H) // 2
            for ln in lines[:3]:
                put_text(card, self.sub_font, ln, WHITE, ty)
                ty += SUB_LINE_H
            self.sub_cards.append(card)

        self.intro_card = Image.new("RGBA", (980, 420), (0, 0, 0, 150))
        put_text(self.intro_card, self.intro_font, BRAND, GOLD, 70)
        put_text(self.intro_card, self.intro_sub_font, SUBTITLE, WHITE, 230)

        self.outro_card = Image.new("RGBA", (980, 520), (0, 0, 0, 155))
        put_text(self.outro_card, self.om_font, OUTRO_OM, GOLD, 50)
        put_text(self.outro_card, self.cta_font, OUTRO_CTA, WHITE, 200)
        d = ImageDraw.Draw(self.outro_card)
        btn_w = int(measure(self.btn_font, OUTRO_BUTTON)) + 90
        btn_x = (980 - btn_w) // 2
        d.rounded_rectangle([btn_x, 300, btn_x + btn_w, 392], radius=46, fill=SUBSCRIBE_RED)
        put_text(self.outro_card, self.btn_font, OUTRO_BUTTON, WHITE, 324, shadow=(0, 0))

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
            amp = 0.0016 * s["shake"]
            cx += amp * math.sin(local_t * 9.0)
            cy += amp * math.cos(local_t * 7.3)
        crop_w = sw / zoom
        crop_h = crop_w * H / W
        left = min(max(cx * sw - crop_w / 2, 0), sw - crop_w)
        top = min(max(cy * sh - crop_h / 2, 0), sh - crop_h)
        # Float box -> sub-pixel accurate Ken Burns (no 1px stepping).
        return img.resize((W, H), Image.LANCZOS, box=(left, top, left + crop_w, top + crop_h))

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
        self.watermark.paste(base, 42, 38)

        # Scene title (first 4.5 s of each scene).
        if local_t < 4.5:
            base.paste(self.title_strips[idx], (0, 120), self.title_strips[idx])

        # Subtitle (bottom).
        k = self.sub_at(t)
        if k is not None:
            card = self.sub_cards[k]
            base.paste(card, ((W - SUB_BOX_W) // 2, H - card.height - SUB_BOTTOM_GAP), card)

        # Intro title (first 3.5 s).
        if t < 3.5:
            base.paste(self.intro_card, ((W - 980) // 2, 620), self.intro_card)

        # Outro: Om + subscribe CTA (last 7 s).
        if t > self.total - 7.0:
            base.paste(self.outro_card, ((W - 980) // 2, 560), self.outro_card)

        # Progress bar (very bottom).
        prog = min(max(t / self.total, 0.0), 1.0)
        draw = ImageDraw.Draw(base)
        draw.rectangle([0, H - 10, W, H], fill=(60, 60, 60))
        draw.rectangle([0, H - 10, int(W * prog), H], fill=GOLD)
        return base

    def sub_at(self, t):
        for k, (st, en, _txt) in enumerate(self.subs):
            if st <= t < en:
                return k
        return None

    def describe(self):
        lines = []
        for i, s in enumerate(SCENES):
            lines.append(f"scene {i + 1:2d} {self.scene_starts[i]:7.2f} -> "
                         f"{self.scene_starts[i] + self.scene_durations[i]:7.2f} "
                         f"({self.scene_durations[i]:5.2f}s)  {s['title']}")
        for (st, en, txt), wrapped in zip(self.subs, self.subs_wrapped):
            lines.append(f"  sub {st:7.2f} -> {en:7.2f} ({en - st:5.2f}s, "
                         f"{len(wrapped)} lines)  {txt}")
        return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=248.32)
    ap.add_argument("--silences", default=None,
                    help="ffmpeg silencedetect log used to snap subtitles to real pauses")
    ap.add_argument("--out", default="-", help="output file or - for stdout rawvideo")
    ap.add_argument("--preview", action="store_true", help="save sample frames instead")
    ap.add_argument("--times", type=float, nargs="*", default=None,
                    help="preview timestamps in seconds (default: one per scene)")
    args = ap.parse_args()

    r = Renderer(args.duration, args.silences)
    print(
        f"scenes: {len(SCENES)}, total {args.duration:.2f}s, "
        f"frames {r.total_frames}, starts {[round(x, 1) for x in r.scene_starts]}",
        file=sys.stderr,
    )

    if args.preview:
        os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
        print(r.describe(), file=sys.stderr)
        times = args.times
        if times is None:
            times = [1.5] + [st + 2.2 for st in r.scene_starts] + [args.duration - 3.0]
        for tt in times:
            img = r.frame(int(tt * FPS))
            out = os.path.join(ROOT, "build", f"preview_{tt:06.2f}s.png")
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
