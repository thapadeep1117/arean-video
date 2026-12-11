#!/usr/bin/env python3
"""Story metadata + media probing helpers for the Parvati–Shiva video.

The narration MP3 (ElevenLabs) has no word-level timestamps, so the script is
split into scenes here and each scene's subtitles are timed proportionally to
its narration length inside the scene's time slice (see tools/render.py).

`python3 tools/story.py` prints the scene table + the exact audio duration.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TITLE = "शिव और पार्वती"
SUBTITLE = "अमर प्रेम की कथा"
OUT_NAME = "Shiv_Aur_Parvati_Amar_Prem_1080x1920.mp4"
BRAND = "शिव और पार्वती  •  अमर प्रेम की कथा"
OUTRO_MANTRA = "ॐ नमः शिवाय"
OUTRO_CTA = "ऐसी ही पौराणिक और प्रेरणादायक कहानियों के लिए"
OUTRO_BTN = "चैनल को सब्सक्राइब करें"

# ---------------------------------------------------------------------------
# Scenes: image, on-screen title, narration text for the scene, Ken Burns moves.
# `^word` marks a word that should be highlighted in saffron in the subtitles.
# Scene durations are allocated proportionally to len(text).
# ---------------------------------------------------------------------------
SCENES = [
    {
        "img": "assets/scenes/scene1_eternal_love.jpg",
        "title": "अमर प्रेम",
        "text": (
            "एक ऐसा प्रेम... जिसने मृत्यु को भी हरा दिया, जिसने एक जन्म में "
            "बिछड़ने के बाद दूसरे जन्म में फिर से अपने प्रेम को पा लिया।"
        ),
        "zoom": (1.02, 1.15), "cx": (0.50, 0.50), "cy": (0.56, 0.44), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene2_sati_daksha.jpg",
        "title": "माता सती का बलिदान",
        "text": (
            "यह कहानी है ^भगवान ^शिव और ^माता ^पार्वती की। एक समय की बात है, जब "
            "^माता ^सती भगवान शिव की पत्नी थीं। लेकिन अपने पिता ^दक्ष के यज्ञ में "
            "भगवान शिव का अपमान सहन न कर पाने के कारण, माता सती ने अपने प्राण "
            "त्याग दिए।"
        ),
        "zoom": (1.14, 1.03), "cx": (0.50, 0.50), "cy": (0.46, 0.55), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene3_shiva_ashram.jpg",
        "title": "शिव की तपस्या",
        "text": (
            "इस घटना के बाद भगवान शिव पूरी तरह संसार से विरक्त हो गए। वे गहरी "
            "तपस्या में लीन हो गए और ^हिमालय की एकांत गुफाओं में रहने लगे।"
        ),
        "zoom": (1.02, 1.13), "cx": (0.50, 0.50), "cy": (0.52, 0.44), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene4_parvati_avatar.jpg",
        "title": "पार्वती का जन्म",
        "text": (
            "लेकिन माता सती ने अगले जन्म में हिमालय राज के घर ^पार्वती के रूप में "
            "जन्म लिया।"
        ),
        "zoom": (1.13, 1.02), "cx": (0.47, 0.55), "cy": (0.48, 0.56), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene5_young_devotion.jpg",
        "title": "बचपन की भक्ति",
        "text": (
            "बचपन से ही माता पार्वती के मन में भगवान शिव के प्रति अटूट ^प्रेम और "
            "^भक्ति थी।"
        ),
        "zoom": (1.02, 1.17), "cx": (0.52, 0.44), "cy": (0.50, 0.50), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene6_resolve.jpg",
        "title": "प्रेम का संकल्प",
        "text": (
            "जब उन्हें पता चला कि भगवान शिव तपस्या में लीन हैं, तो उन्होंने उन्हें "
            "अपने पति के रूप में पाने का ^संकल्प लिया।"
        ),
        "zoom": (1.15, 1.02), "cx": (0.50, 0.50), "cy": (0.44, 0.54), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene7_tapasya.jpg",
        "title": "कठोर तपस्या",
        "text": (
            "उन्होंने कठिन तपस्या शुरू कर दी। ^कभी भोजन त्याग दिया... कभी केवल "
            "पत्तों पर जीवन बिताया... और कभी बिना कुछ खाए-पिए भगवान शिव का ध्यान "
            "करती रहीं।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.56, 0.46), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene8_austerities.jpg",
        "title": "देवताओं का विस्मय",
        "text": (
            "उनकी तपस्या इतनी कठोर थी कि देवता भी ^आश्चर्यचकित हो गए।"
        ),
        "zoom": (1.14, 1.03), "cx": (0.48, 0.54), "cy": (0.50, 0.47), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene9_gods_amazed.jpg",
        "title": "भक्ति से प्रसन्न",
        "text": (
            "आखिरकार भगवान शिव उनकी भक्ति और समर्पण से ^प्रसन्न हुए। उन्होंने "
            "माता पार्वती को ^अपनी ^पत्नी के रूप में स्वीकार कर लिया।"
        ),
        "zoom": (1.03, 1.17), "cx": (0.50, 0.50), "cy": (0.42, 0.52), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene10_shiva_pleased.jpg",
        "title": "कैलाश का विवाह",
        "text": (
            "और फिर वह शुभ दिन आया, जब कैलाश पर्वत पर भगवान शिव और माता पार्वती "
            "का ^विवाह हुआ।"
        ),
        "zoom": (1.02, 1.13), "cx": (0.50, 0.50), "cy": (0.54, 0.45), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene11_wedding.jpg",
        "title": "शक्ति और शिव",
        "text": (
            "यह केवल दो लोगों का मिलन नहीं था... यह ^शक्ति और ^शिव का मिलन था। "
            "क्योंकि शिव के बिना शक्ति अधूरी है... और शक्ति के बिना शिव भी अधूरे हैं।"
        ),
        "zoom": (1.13, 1.02), "cx": (0.50, 0.50), "cy": (0.46, 0.56), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene12_shakti_shiva.jpg",
        "title": "सच्चे प्रेम की सीख",
        "text": (
            "इस कहानी से हमें एक बहुत बड़ी ^सीख मिलती है... सच्चा प्रेम केवल पाने "
            "का नाम नहीं है। उसमें ^विश्वास, ^धैर्य, ^समर्पण और एक-दूसरे के प्रति "
            "सम्मान भी होना चाहिए।"
        ),
        "zoom": (1.02, 1.16), "cx": (0.50, 0.50), "cy": (0.50, 0.40), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene13_lesson.jpg",
        "title": "हर हर महादेव",
        "text": (
            "भगवान शिव और माता पार्वती का प्रेम हमें सिखाता है कि सच्चा रिश्ता केवल "
            "सुंदर पलों से नहीं... बल्कि अटूट विश्वास और साथ निभाने से बनता है।"
        ),
        "zoom": (1.15, 1.02), "cx": (0.50, 0.50), "cy": (0.52, 0.44), "shake": 0.0,
    },
    {
        "img": "assets/scenes/scene14_kailash_blessing.jpg",
        "title": "ॐ नमः शिवाय",
        "text": (
            "^हर ^हर ^महादेव! ऐसी ही पौराणिक और प्रेरणादायक कहानियों के लिए चैनल "
            "को सब्सक्राइब करें।"
        ),
        "zoom": (1.03, 1.15), "cx": (0.50, 0.50), "cy": (0.50, 0.42), "shake": 0.0,
    },
]


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        from shutil import which

        return which("ffmpeg") or "ffmpeg"


def probe_duration(path: str) -> float:
    """Exact audio duration in seconds (from the audio stream, not the container)."""
    ff = ffmpeg_exe()
    proc = subprocess.run(
        [ff, "-hide_banner", "-i", path], capture_output=True, text=True,
        stdin=subprocess.DEVNULL,
    )
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", proc.stderr)
    if not m:
        raise RuntimeError(f"cannot probe duration of {path}")
    return float(m.group(1)) * 3600 + float(m.group(2)) * 60 + float(m.group(3))


def clean_text(text: str) -> str:
    """Strip the '^' highlight markers."""
    return text.replace("^", "")


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if path is None:
        mp3s = sorted(f for f in os.listdir(ROOT) if f.lower().endswith(".mp3"))
        path = os.path.join(ROOT, mp3s[0]) if mp3s else ""
    dur = probe_duration(path) if path else 0.0
    weights = [len(clean_text(s["text"])) for s in SCENES]
    total = sum(weights)
    print(json.dumps({
        "audio": os.path.basename(path),
        "duration": dur,
        "scenes": [
            {
                "n": i + 1,
                "title": s["title"],
                "start": round(dur * sum(weights[:i]) / total, 2),
                "dur": round(dur * w / total, 2),
                "chars": w,
            }
            for i, (s, w) in enumerate(zip(SCENES, weights))
        ],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
