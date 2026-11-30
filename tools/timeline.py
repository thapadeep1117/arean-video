"""
Timeline for the Barbarik / Shyam vertical short.

Captions are grouped into sentences; each sentence's time window is allocated
proportionally to Devanagari character count over the detected speech span, then
snapped to the nearest real pause in the voiceover. Within a sentence, the
caption lines split that window by the same weight, so text stays in sync with
the spoken words without needing forced alignment.
"""

W, H = 1080, 1920
FPS = 30
DURATION = 104.30

# Bottom edge of the caption block. Keeps all text above the bottom 20% (1536px)
# where YouTube Shorts puts the title / channel / action buttons.
CAPTION_BOTTOM = 1490.0
CAPTION_TOP_LIMIT = 470.0

# ---------------------------------------------------------------- audio pauses
# silence_end values = speech resumes here; silence_start = speech stops.
# Pause midpoints are used as snapping candidates for caption boundaries.
PAUSES = [
    (1.1801, 1.5736), (6.0310, 6.8292), (10.5046, 11.2892), (14.7137, 15.4230),
    (19.9846, 20.6190), (23.0615, 23.7337), (25.9111, 26.2015), (27.1654, 27.4926),
    (28.2598, 29.0095), (34.3394, 35.1160), (35.9477, 36.5978), (39.1915, 39.6304),
    (41.4444, 41.9327), (43.3722, 43.7205), (45.4054, 46.0010), (46.4431, 46.7236),
    (47.6883, 48.4460), (52.2977, 52.9690), (54.8428, 55.2368), (59.5217, 60.2412),
    (65.8161, 66.2773), (68.0519, 68.6051), (69.5084, 69.8283), (75.3980, 76.1275),
    (84.4473, 84.9993), (85.4412, 85.8248), (86.4784, 87.2148), (89.3953, 90.0923),
    (92.3051, 92.8727), (94.3757, 94.6803), (95.7921, 96.1832), (100.4536, 101.2810),
]
SPEECH_START = 1.5736
SPEECH_END = 101.2810
PAUSE_MIDS = [ (a + b) / 2.0 for a, b in PAUSES ]

TAIL = 2.60      # silence after the last word (subscribe card lands here)
LEAD = 0.55      # beat before the first word

# ------------------------------------------------------------------- sentences
# Each sentence -> list of caption lines. "^" marks a word to highlight.
SENTENCES = [
    # 1
    [("एक ऐसा ^योद्धा,", 1),
     ("तीन ^बाणों से", 1),
     ("^पूरी महाभारत", 1),
     ("पलट सकती ^थी", 1)],
    # 2
    [("लेकिन ^युद्ध लड़ने", 2),
     ("से ^पहले ही", 2),
     ("अपना ^शीश दान", 2),
     ("कर ^दिया", 2)],
    # 3
    [("बर्बरिक, ^भीम के", 3),
     ("^पोते और", 3),
     ("^घटोत्कच के", 3),
     ("^पुत्र थे", 3)],
    # 4
    [("^माँ और शिव", 4),
     ("के ^आशीर्वाद से", 4),
     ("तीन ^अमोघ बाण", 4),
     ("^मिले थे", 4)],
    # 5
    [("लेकिन ^बर्बरिक ने", 5),
     ("एक ^नियम बना", 5),
     ("रखा ^था...", 5)],
    # 6
    [("वे ^हमेशा उस", 6),
     ("^पक्ष का साथ", 6),
     ("देंगे जो", 6),
     ("^हार रहा हो", 6),
     ("या ^कमज़ोर हो", 6)],
    # 7
    [("युद्ध से ^पहले", 7),
     ("^श्रीकृष्ण ने", 7),
     ("एक ^साधारण ब्राह्मण", 7),
     ("के रूप में", 7),
     ("^परीक्षा ली", 7)],
    # 8
    [("^कृष्ण ने पूछा...", 8),
     ("अगर तुम ^हमेशा", 8),
     ("^हारने वाले का", 8),
     ("साथ ^दोगे,", 8)],
    # 9
    [("तो एक ^पक्ष", 9),
     ("^हारकर खत्म होगा,", 9),
     ("फिर ^दूसरा कमज़ोर", 9),
     ("^पड़ेगा और तुम", 9),
     ("उसे भी ^समाप्त कर दोगे", 9)],
    # 10
    [("^अंत में", 10),
     ("केवल ^तुम बचोगे", 10)],
    # 11
    [("यह सुनकर ^बर्बरिक को", 11),
     ("अपनी ^प्रतिज्ञा का", 11),
     ("^गहरा अर्थ", 11),
     ("^समझ आया", 11)],
    # 12
    [("जब ^कृष्ण ने", 12),
     ("उनसे ^दान माँगा,", 12)],
    # 13
    [("तो ^बर्बरिक ने", 13),
     ("^बिना हिचकिचाए", 13),
     ("अपना ^शीश काटकर", 13),
     ("उन्हें ^अर्पित", 13),
     ("कर ^दिया", 13)],
    # 14
    [("^श्रीकृष्ण ने उनके", 14),
     ("इस ^त्याग से", 14),
     ("^प्रसन्न होकर", 14),
     ("उनका ^शीश एक", 14),
     ("^ऊँची पहाड़ी पर", 14),
     ("^रख दिया,", 14)],
    # 15
    [("ताकि वे ^पूरा", 15),
     ("^युद्ध देख सकें...", 15)],
    # 16
    [("^और वरदान दिया", 16),
     ("कि ^कलियुग में", 16),
     ("वे ^'श्याम' के नाम", 16),
     ("से ^पूजे जाएंगे", 16)],
    # 17
    [("और ^हारे हुए", 17),
     ("लोगों का", 17),
     ("^सहारा बनेंगे", 17)],
    # 18
    [("आज ^हमारी ज़िंदगी में", 18),
     ("भी हम ^कई बार", 18),
     ("अपनी ^ताकत, समय या", 18),
     ("^भावनाएँ बिना सोचे", 18),
     ("^लगा देते हैं...", 18),
     ("और फिर ^थक जाते हैं", 18)],
    # 19
    [("इस कथा की", 19),
     ("^सबसे बड़ी सीख", 19),
     ("^क्या है?", 19)],
    # 20
    [("^असली ताकत", 20),
     ("केवल ^जीतने में", 20),
     ("^नहीं है...", 20),
     ("बल्कि ^यह समझने", 20),
     ("में है —", 20)],
    # 21
    [("कब ^रुकना है,", 21),
     ("कब ^त्याग करना है,", 21),
     ("और अपनी ^शक्ति", 21),
     ("^किस सही दिशा", 21),
     ("^में लगाना है", 21)],
    # 22
    [("ऐसी ^पौराणिक कहानियों", 22),
     ("के लिए", 22),
     ("^सब्सक्राइब करें", 22)],
]

# --------------------------------------------------------------- shot timeline
# One shot per story beat. Any shot longer than ~6s is automatically split into
# sub-cuts on real sentence boundaries (see plan_shots) so the frame never sits
# still for more than ~6s.
SHOTS = [
    (0.00,   6.03, "s01_three_arrows.jpg",         "zoomin",  0.12, 1),
    (6.03,  10.50, "s02_barbarik_portrait.jpg",    "zoomout", 0.10, 2),
    (10.50, 14.71, "s04_three_arrows_closeup.jpg", "panleft", 0.11, 3),
    (14.71, 19.98, "s03_boon_shiva_mother.jpg",    "zoomin",  0.11, 4),
    (19.98, 25.91, "s02_barbarik_portrait.jpg",    "panright",0.10, 5),
    (25.91, 31.21, "s05_oath_under_moon.jpg",      "zoomout", 0.10, 6),
    (31.21, 35.55, "s06_krishna_brahmin.jpg",      "zoomin",  0.12, 7),
    (35.55, 42.86, "s07_brahmin_question.jpg",     "panleft", 0.09, 8),
    (42.86, 44.90, "s02_barbarik_portrait.jpg",    "zoomin",  0.13, 9),
    (44.90, 50.09, "s10_realisation.jpg",          "zoomin",  0.15, 10),
    (50.09, 58.14, "s04_three_arrows_closeup.jpg", "panright",0.10, 11),
    (58.14, 64.89, "s09_krishna_reveal.jpg",       "zoomout", 0.13, 12),
    (64.89, 71.75, "s03_boon_shiva_mother.jpg",    "panleft", 0.10, 13),
    (71.75, 83.88, "s09_krishna_reveal.jpg",       "zoomin",  0.11, 14),
    (83.88, 91.48, "s02_barbarik_portrait.jpg",    "panleft", 0.10, 15),
    (91.48, 97.57, "s10_realisation.jpg",          "zoomout", 0.13, 16),
    (97.57, 104.30,"s01_three_arrows.jpg",         "zoomout", 0.12, 17),
]

# Alternate "fresh visual cuts" used when a shot must be split: (image, motion)
SPLIT_ALTERNATES = {
    "s01_three_arrows.jpg":         [("s01_three_arrows.jpg", "panright"),
                                     ("s04_three_arrows_closeup.jpg", "zoomin")],
    "s02_barbarik_portrait.jpg":    [("s02_barbarik_portrait.jpg", "panright"),
                                     ("s10_realisation.jpg", "zoomin")],
    "s03_boon_shiva_mother.jpg":    [("s03_boon_shiva_mother.jpg", "panright"),
                                     ("s04_three_arrows_closeup.jpg", "zoomout")],
    "s04_three_arrows_closeup.jpg": [("s04_three_arrows_closeup.jpg", "panright"),
                                     ("s01_three_arrows.jpg", "zoomout")],
    "s05_oath_under_moon.jpg":      [("s05_oath_under_moon.jpg", "panleft")],
    "s06_krishna_brahmin.jpg":      [("s06_krishna_brahmin.jpg", "panright"),
                                     ("s07_brahmin_question.jpg", "zoomin")],
    "s07_brahmin_question.jpg":     [("s07_brahmin_question.jpg", "panright"),
                                     ("s06_krishna_brahmin.jpg", "zoomout")],
    "s08_battlefield_symmetric.jpg":[("s08_battlefield_symmetric.jpg", "panright"),
                                     ("s08_battlefield_symmetric.jpg", "zoomin")],
    "s09_krishna_reveal.jpg":       [("s09_krishna_reveal.jpg", "panright"),
                                     ("s10_realisation.jpg", "zoomout")],
    "s10_realisation.jpg":          [("s10_realisation.jpg", "panleft"),
                                     ("s02_barbarik_portrait.jpg", "zoomout")],
}

BRAND = "श्याम"
SUBTITLE = "हारे का सहारा"

CTA_LINES = [("ऐसी ही ^पौराणिक कहानियों", (255, 255, 255)),
             ("के लिए", (255, 255, 255)),
             ("^सब्सक्राइब करें", (255, 184, 56))]
