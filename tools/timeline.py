"""
Timeline for the "क्या होता अगर… / रुद्र तांडव" vertical short.

Timing comes from the real voiceover: tools/probe_vo.py measures the MP3 and
writes vo_timing.json (exact duration, speech span, pauses). Captions are
grouped into sentences; each sentence's window is allocated proportionally to
its syllable (akshara) weight across the speech span, then snapped to the
nearest real pause. Lines inside a sentence split that window by the same
weight, so captions track the narration without forced alignment.
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "vo_timing.json"), encoding="utf-8") as _f:
    _VO = json.load(_f)

W, H = 1080, 1920
FPS = 30

# Video length is the voiceover length rounded to whole frames. The audio is
# padded with silence by build.sh to exactly this length (< 7 ms difference).
FRAMES = _VO["frames_30fps"]
DURATION = FRAMES / FPS
AUDIO_DURATION = _VO["duration"]

SPEECH_START = _VO["speech_start"]
SPEECH_END = _VO["speech_end"]
PAUSES = [tuple(p) for p in _VO["pauses"]]

# Bottom edge of the caption block. Keeps text above the bottom 20% (1536px)
# where YouTube Shorts puts the title / channel / action buttons.
CAPTION_BOTTOM = 1490.0

# ------------------------------------------------------------------- sentences
# Each sentence -> list of caption lines. "^" marks a word to highlight.
SENTENCES = [
    # 0  क्या होता अगर... ?
    [("क्या होता ^अगर...", 0), ("एक दिन ^महादेव ने", 0), ("अपना ^रौद्र रूप", 0),
     ("धारण करके", 0), ("^तांडव शुरू कर", 0), ("दिया होता?", 0)],
    # 1
    [("^कल्पना कीजिए...", 1)],
    # 2
    [("आसमान में ^बादल गरजने लगते...", 2), ("धरती ^कांपने लगती...", 2),
     ("समुद्र की लहरें", 2), ("आसमान को ^छूने लगतीं।", 2)],
    # 3
    [("और ^कैलाश पर्वत पर", 3), ("ध्यान में लीन", 3),
     ("भगवान ^शिव अचानक", 3), ("अपनी ^आंखें खोल देते।", 3)],
    # 4
    [("उनकी ^तीसरी आंख से", 4), ("निकलती ^अग्नि", 4),
     ("पूरे ^ब्रह्मांड को", 4), ("प्रकाशित ^कर देती।", 4)],
    # 5
    [("फिर ^महादेव अपना", 5), ("^डमरू उठाते...", 5)],
    # 6
    [("^डम... डम... डम...", 6)],
    # 7
    [("हर एक ^ध्वनि के साथ", 7), ("^ब्रह्मांड की ऊर्जा", 7),
     ("बदलने लगती।", 7)],
    # 8
    [("उनके ^कदमों की गूंज", 8), ("से ^दिशाएं कांप उठतीं।", 8)],
    # 9
    [("उनकी ^जटाओं से बहती", 9), ("^गंगा उफान मारने लगती।", 9)],
    # 10
    [("उनके चारों ओर", 10), ("^अग्नि का ^विशाल चक्र", 10),
     ("घूमने लगता।", 10)],
    # 11
    [("^देवता भी उस दिव्य", 11), ("दृश्य को देखकर", 11),
     ("^नतमस्तक हो जाते।", 11)],
    # 12
    [("क्योंकि यह कोई", 12), ("^साधारण नृत्य", 12), ("नहीं था...", 12)],
    # 13
    [("यह था ^महादेव का", 13), ("^रुद्र तांडव।", 13)],
    # 14
    [("एक ऐसा ^नृत्य,", 14), ("जो ^सृष्टि के अंत", 14),
     ("और एक ^नए आरंभ का", 14), ("^प्रतीक माना जाता है।", 14)],
    # 15
    [("^लेकिन याद रखिए...", 15)],
    # 16
    [("महादेव का तांडव", 16), ("^केवल विनाश का", 16),
     ("प्रतीक ^नहीं है।", 16)],
    # 17
    [("यह हमें ^सिखाता है कि", 17), ("जब ^अधर्म, अहंकार", 17),
     ("और ^अन्याय अपनी", 17), ("सीमाएं ^पार कर देते हैं,", 17),
     ("तब ^परिवर्तन अनिवार्य", 17), ("हो जाता है।", 17)],
    # 18
    [("क्योंकि जहां ^अंत होता है...", 18), ("वहीं से एक ^नई शुरुआत", 18),
     ("भी ^जन्म लेती है।", 18)],
    # 19
    [("^महादेव विनाश भी हैं...", 19), ("और नई ^सृष्टि का आधार भी।", 19)],
    # 20
    [("^हर हर महादेव!", 20)],
    # 21
    [("ऐसी ही ^अद्भुत पौराणिक", 21), ("और ^What If कहानियों", 21),
     ("के लिए चैनल को", 21), ("^Subscribe करें।", 21)],
]

# --------------------------------------------------------------- scene timeline
# One scene per entry: (first sentence index, image, camera motion, zoom/pan
# amount, Hindi scene title). A scene runs until the next scene's first
# sentence. Scenes longer than ~6s are split into fresh cuts (plan_shots).
# Images reused at the end (no dedicated painting yet) are noted in the pack.
SCENES = [
    (0,  "s01_kailash_stillness.jpg",  "zoomin",  0.12, "कैलाश की शांति"),
    (2,  "s02_storm_ocean.jpg",        "zoomout", 0.10, "गरजते बादल"),
    (3,  "s03_third_eye_open.jpg",     "panleft", 0.11, "तीसरी आंख"),
    (5,  "s04_damru_cosmos.jpg",       "zoomin",  0.11, "डमरू का नाद"),
    (8,  "s05_tandav_steps.jpg",       "panright", 0.10, "कदमों की गूंज"),
    (9,  "s06_ganga_jata.jpg",         "zoomout", 0.12, "गंगा का उफान"),
    (10, "s07_fire_chakra.jpg",        "panleft", 0.10, "अग्नि का चक्र"),
    (11, "s08_devas_bow.jpg",          "zoomin",  0.11, "देवताओं का नमन"),
    (12, "s09_rudra_tandav_wide.jpg",  "zoomout", 0.13, "रुद्र तांडव"),
    (15, "s10_end_and_beginning.jpg",  "panright", 0.10, "अंत और आरंभ"),
    (17, "s02_storm_ocean.jpg",        "zoomin",  0.12, "परिवर्तन अनिवार्य"),
    (19, "s01_kailash_stillness.jpg",  "zoomout", 0.10, "विनाश और सृजन"),
    (21, "s03_third_eye_open.jpg",     "panright", 0.10, None),
]

# Motions used when a long scene is split into fresh cuts on the same painting.
SPLIT_MOTIONS = ["zoomin", "panright", "zoomout", "panleft"]

# Crossfade between cuts (seconds).
CROSSFADE = 0.9

BRAND = "रुद्र तांडव"
SUBTITLE = "क्या होता अगर...?"

OUTRO_BRAND = "ॐ नमः शिवाय"
OUTRO_SUB = "Subscribe करें"
