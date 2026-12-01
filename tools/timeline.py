"""
Timeline for the Hanuman ("अपनी शक्ति पहचानो") vertical video (1080x1920, 30fps).

Every spoken clause is locked directly to its detected (speech_onset, speech_offset)
interval in the ElevenLabs Hindi voiceover (shifted by VO_DELAY = 1.60s so the
opening devotional title card breathes cleanly over music before the first word).
Within each clause, short 3-5 word caption cards split the window by Devanagari
akshara weight.
"""

W, H = 1080, 1920
FPS = 30

VO_FILE = "ElevenLabs_audio_elevenlabs-v4_एक ऐसा बालक, जि_2026-12-01T10_33_04.mp3"
VO_DELAY = 1.60          # seconds of music + title lockup before VO starts
RAW_SPEECH_START = 0.040
RAW_SPEECH_END = 217.030

SPEECH_START = RAW_SPEECH_START + VO_DELAY   # 1.640s
SPEECH_END = RAW_SPEECH_END + VO_DELAY       # 218.630s
TAIL = 2.87                                  # end card + music fade out
DURATION = 221.50                            # 3:41.50 total

# Bottom edge of caption block — sits above the bottom 20% (1536 px) safe zone
CAPTION_BOTTOM = 1485.0
CAPTION_TOP_LIMIT = 470.0

# ----------------------------------------------------------------- exact clauses
# (raw_onset_s, raw_offset_s, [caption_lines_with_^_highlights])
RAW_CLAUSES = [
    # Hook (0:00 - 0:09 raw)
    (0.040,   1.191, ["एक ऐसा ^बालक,"]),
    (1.469,   3.179, ["जिसके भीतर", "इतनी ^शक्ति थी"]),
    (3.406,   4.947, ["कि वह ^आसमान में", "^उड़ सकता था..."]),
    (5.910,   9.025, ["लेकिन ^बचपन में", "उसे अपनी ही ^शक्ति का", "^अंदाज़ा नहीं था"]),

    # Childhood sun leap (0:09 - 0:38 raw)
    (9.870,  12.542, ["एक दिन ^बाल हनुमान ने", "^आकाश की ओर देखा"]),
    (13.247, 17.614, ["उगता हुआ ^सूर्य उन्हें", "एक सुंदर, ^चमकता हुआ", "^लाल फल दिखाई दिया"]),
    (18.517, 20.582, ["^भूखे हनुमान ने", "बिना कुछ ^सोचे"]),
    (20.901, 23.774, ["उस ^फल को पाने के लिए", "आकाश की ओर ^छलांग लगा दी"]),
    (24.450, 26.179, ["जितना ^हनुमान ऊपर जाते गए,"]),
    (26.555, 28.413, ["^सूर्य उतना ही ^पास आता गया"]),
    (29.117, 30.682, ["उनकी ^गति इतनी ^तेज थी"]),
    (30.906, 32.825, ["कि ^देवता भी", "^आश्चर्यचकित रह गए"]),
    (33.524, 35.826, ["हनुमान ^सूर्य के बिल्कुल", "^करीब पहुंच गए"]),
    (36.166, 37.832, ["और उसे ^निगलने के लिए", "^आगे बढ़े"]),

    # Indra's Vajra & Fall (0:38 - 0:48 raw)
    (38.456, 39.455, ["लेकिन ^उसी समय"]),
    (39.752, 42.637, ["^इंद्र ने हनुमान को रोकने के लिए", "अपना ^वज्र चला दिया"]),
    (43.287, 44.825, ["^वज्र उनके ^जबड़े पर लगा"]),
    (45.124, 47.574, ["और ^बाल हनुमान", "आकाश से ^नीचे गिर पड़े"]),

    # Vayu Dev's wrath & Breathless world (0:48 - 1:08 raw)
    (48.264, 51.144, ["जब ^वायु देव ने अपने पुत्र", "^हनुमान को ^घायल देखा,"]),
    (51.549, 53.086, ["तो वे ^अत्यंत ^क्रोधित हो गए"]),
    (53.706, 54.972, ["उन्होंने अपनी ^गति रोक ली"]),
    (55.270, 58.093, ["और ^पूरी सृष्टि से", "^वायु का प्रवाह ^बंद हो गया"]),
    (58.760, 60.777, ["अचानक ^पेड़-पौधे", "^मुरझाने लगे,"]),
    (61.202, 63.565, ["^जीव-जंतु ^सांस के लिए", "परेशान होने लगे"]),
    (64.077, 65.680, ["और ^देवताओं को समझ आ गया"]),
    (66.002, 67.519, ["कि स्थिति ^गंभीर हो चुकी है"]),

    # Devas' Boons (1:08 - 1:25 raw)
    (68.246, 70.549, ["तब ^सभी देवता", "^वायु देव के पास पहुंचे"]),
    (70.882, 72.886, ["और ^बाल हनुमान को", "^वरदान देने लगे"]),
    (73.533, 75.216, ["किसी ने उन्हें ऐसी ^शक्ति दी"]),
    (75.442, 77.835, ["कि कोई ^अस्त्र उन्हें", "^नुकसान न पहुंचा सके"]),
    (78.477, 80.249, ["किसी ने उन्हें ^अपार बल दिया"]),
    (80.863, 81.721, ["किसी ने ^बुद्धि,"]),
    (82.023, 82.790, ["किसी ने ^गति"]),
    (83.122, 85.192, ["और किसी ने ^अमरता का", "^आशीर्वाद दिया"]),

    # Forgotten Powers (1:25 - 1:40 raw)
    (85.826, 88.368, ["लेकिन इन ^शक्तियों के साथ", "एक ^बात भी हुई"]),
    (89.038, 91.692, ["^बाल हनुमान अपनी", "^शक्तियों को ^भूल गए"]),
    (92.547, 93.616, ["^समय बीतता गया"]),
    (94.151, 95.176, ["^हनुमान बड़े हुए,"]),
    (95.661,100.318, ["लेकिन उन्हें ^याद ही नहीं रहा", "कि उनके भीतर कितनी", "^अद्भुत शक्ति छिपी हुई है"]),

    # Vanara Sena at the Ocean Shore (1:41 - 2:05 raw)
    (100.992,102.372, ["फिर एक ^दिन ऐसा आया,"]),
    (102.674,106.730, ["जब ^श्रीराम की खोज में", "पूरी ^वानर सेना", "^समुद्र के किनारे खड़ी थी"]),
    (107.382,109.131, ["सामने ^विशाल समुद्र था"]),
    (109.514,110.996, ["और दूसरी ओर थी ^लंका"]),
    (111.610,113.478, ["सब ^एक-दूसरे की ओर", "^देखने लगे"]),
    (114.089,116.870, ["किसी ने कहा कि वह", "^दस योजन तक जा सकता है"]),
    (117.423,120.651, ["किसी ने कहा कि वह", "^पचास योजन तक", "^छलांग लगा सकता है"]),
    (121.282,124.839, ["लेकिन ^कोई भी लंका तक", "पहुंचने का ^विश्वास", "नहीं कर पा रहा था"]),

    # Jambavan's Reminder (2:05 - 2:21 raw)
    (125.525,129.177, ["तभी ^जामवंत ने हनुमान को", "उनकी ^असली शक्ति ^याद दिलाई"]),
    (129.838,130.481, ["उन्होंने ^कहा—"]),
    (131.089,136.048, ["तुम वह ^हनुमान हो,", "जो बचपन में ^सूर्य को फल समझकर", "^आकाश में पहुंच गए थे"]),
    (136.721,138.542, ["तुम्हारे भीतर ^इतनी शक्ति है"]),
    (138.841,141.229, ["कि तुम इस ^पूरे समुद्र को", "^पार कर सकते हो"]),

    # Awakening & Colossal Ocean Leap (2:22 - 3:00 raw)
    (141.925,144.312, ["^हनुमान को अपनी ^शक्ति का", "^एहसास हुआ"]),
    (144.968,146.659, ["उन्होंने ^श्रीराम का नाम लिया..."]),
    (147.088,148.903, ["अपना ^विशाल रूप धारण किया..."]),
    (149.309,152.551, ["और ^एक ही छलांग में", "^समुद्र पार करने के लिए", "^निकल पड़े"]),
    (153.208,155.655, ["जिस ^शक्ति को हनुमान", "खुद ^भूल चुके थे..."]),
    (156.116,159.823, ["वही ^शक्ति आज पूरी", "^वानर सेना की ^उम्मीद बन गई"]),

    # Life Reflection & Moral (3:00 - 3:37 raw)
    (160.571,163.342, ["हमारी ^जिंदगी में भी", "कई बार ^ऐसा ही होता है"]),
    (163.996,165.365, ["हम अपनी ^असफलताओं,"]),
    (165.613,166.604, ["लोगों की ^बातों"]),
    (166.901,170.532, ["और ^मुश्किल परिस्थितियों के बीच", "अपनी ही ^क्षमता ^भूल जाते हैं"]),
    (171.132,173.756, ["कभी हमें लगता है", "कि हम ^इतना नहीं कर सकते"]),
    (174.389,176.281, ["कभी कोई हमें ^कमजोर समझता है..."]),
    (176.521,179.486, ["और धीरे-धीरे हम ^खुद भी", "^वही मानने लगते हैं"]),
    (179.949,183.989, ["लेकिन हमारी ^क्षमता हमेशा", "हमारी ^वर्तमान स्थिति से", "^तय नहीं होती"]),
    (184.451,187.321, ["कभी-कभी हमें भी एक", "^जामवंत की जरूरत होती है—"]),
    (187.713,188.686, ["ऐसे ^इंसान की,"]),
    (189.038,191.309, ["जो हमें हमारी वह ^ताकत", "^याद दिला सके"]),
    (191.597,193.016, ["जिसे हम ^खुद भूल चुके हैं"]),
    (193.468,195.773, ["इस कहानी की ^सबसे बड़ी सीख यही है—"]),
    (196.180,198.110, ["^शक्ति हमेशा बाहर से ^नहीं आती"]),
    (198.491,201.552, ["कई बार वह ^हमारे भीतर", "पहले से ^मौजूद होती है..."]),
    (202.001,204.758, ["बस हमें उसे ^पहचानने की", "^जरूरत होती है"]),
    (205.152,207.881, ["क्योंकि ^हनुमान को शक्ति", "किसी ने ^उस दिन नहीं दी थी..."]),
    (208.263,210.869, ["उन्हें सिर्फ उनकी ^शक्ति", "^याद दिलाई गई थी"]),
    (211.367,212.341, ["^जय ^बजरंगबली"]),
    (212.823,215.520, ["ऐसी ही ^पौराणिक और जीवन से जुड़ी", "कहानियों के लिए"]),
    (215.817,217.030, ["चैनल को ^सब्सक्राइब करें"]),
]

CLAUSES = [(s + VO_DELAY, e + VO_DELAY, lines) for (s, e, lines) in RAW_CLAUSES]
SENTENCES = [[(ln, idx + 1) for ln in lines] for idx, (_, _, lines) in enumerate(CLAUSES)]
PAUSES = [(CLAUSES[i][1], CLAUSES[i + 1][0]) for i in range(len(CLAUSES) - 1)]

# ---------------------------------------------------------------- shot timeline
# Story-beat shots in video time (already includes VO_DELAY = 1.60s).
# Any beat > 5.6s is automatically sub-cut on real clause pauses by plan_shots().
SHOTS = [
    # 1. Hook: Bal Hanuman & hidden sky-soaring aura
    (0.00,   11.05, "h01_bal_hanuman_sky_aura.jpg",        "zoomin",   0.12, 1),
    # 2. Seeing the rising sun as a glowing crimson fruit
    (11.05,  19.65, "h02_bal_hanuman_sees_sun.jpg",        "panup",    0.11, 2),
    # 3. Childhood leap into the sky, astonishing the Devas
    (19.65,  34.80, "h03_leap_toward_sun.jpg",             "zoomin",   0.12, 3),
    # 4. Right before the giant blazing sun, reaching to swallow it
    (34.80,  39.75, "h04_reaching_for_sun.jpg",            "zoomin",   0.13, 4),
    # 5. Indra's Vajra lightning strike & Bal Hanuman falling
    (39.75,  49.50, "h05_indra_vajra_fall.jpg",            "zoomout",  0.11, 5),
    # 6. Vayu Dev's grief & anger — halting cosmic wind
    (49.50,  60.00, "h06_vayu_dev_grief.jpg",              "zoomin",   0.11, 6),
    # 7. Wilting trees, gasping creatures, alarmed Devas
    (60.00,  69.50, "h07_breathless_world.jpg",            "panup",    0.10, 7),
    # 8. All Devas blessing Bal Hanuman with divine boons
    (69.50,  87.10, "h08_devas_boons_blessing.jpg",        "zoomout",  0.12, 8),
    # 9. Forgotten powers — Hanuman grows up unaware
    (87.10, 102.25, "h09_forgotten_power_growing_up.jpg",  "zoomin",   0.11, 9),
    # 10. Vanara Sena at the vast ocean shore before distant Lanka
    (102.25,126.80, "h10_vanara_army_ocean_shore.jpg",     "panright", 0.11, 10),
    # 11. Jambavan reminds Hanuman of his childhood sun-leap
    (126.80,143.15, "h11_jambavan_reminds_hanuman.jpg",    "zoomin",   0.12, 11),
    # 12. Hanuman remembers his power & takes Shri Ram's name
    (143.15,148.50, "h12_hanuman_awakening_eyes.jpg",      "zoomin",   0.14, 12),
    # 13a. Assumes Vishwaroopa & leaps across the ocean in a single bound!
    (148.50,154.50, "h13_vishwaroopa_ocean_leap.jpg",      "zoomin",   0.13, 13),
    # 13b. Flashback contrast: the power he himself had forgotten...
    (154.50,157.50, "h09_forgotten_power_growing_up.jpg",  "zoomout",  0.10, 13),
    # 13c. ...became the hope of the entire Vanara army!
    (157.50,161.80, "h13_vishwaroopa_ocean_leap.jpg",      "panright", 0.12, 13),
    # 14. Modern life reflection — self-doubt & difficult times
    (161.80,185.80, "h14_modern_reflection_doubt.jpg",     "panleft",  0.10, 14),
    # 15. Everyone needs a Jambavan & recognizing strength already within
    (185.80,206.55, "h15_inner_flame_shakti.jpg",          "zoomin",   0.12, 15),
    # 16. Finale — "उन्हें सिर्फ उनकी शक्ति याद दिलाई गई थी। जय बजरंगबली।" + Subscribe
    (206.55,221.50, "h16_jai_bajrangbali_finale.jpg",      "zoomout",  0.12, 16),
]

SPLIT_ALTERNATES = {
    "h01_bal_hanuman_sky_aura.jpg": [
        ("h01_bal_hanuman_sky_aura.jpg", "zoomout"),
        ("h01_bal_hanuman_sky_aura.jpg", "panup"),
    ],
    "h02_bal_hanuman_sees_sun.jpg": [
        ("h02_bal_hanuman_sees_sun.jpg", "zoomin"),
        ("h04_reaching_for_sun.jpg", "zoomout"),
    ],
    "h03_leap_toward_sun.jpg": [
        ("h03_leap_toward_sun.jpg", "panup"),
        ("h04_reaching_for_sun.jpg", "zoomin"),
        ("h03_leap_toward_sun.jpg", "zoomout"),
    ],
    "h04_reaching_for_sun.jpg": [
        ("h04_reaching_for_sun.jpg", "panleft"),
    ],
    "h05_indra_vajra_fall.jpg": [
        ("h05_indra_vajra_fall.jpg", "panleft"),
        ("h05_indra_vajra_fall.jpg", "zoomin"),
    ],
    "h06_vayu_dev_grief.jpg": [
        ("h06_vayu_dev_grief.jpg", "panright"),
        ("h06_vayu_dev_grief.jpg", "zoomout"),
    ],
    "h07_breathless_world.jpg": [
        ("h07_breathless_world.jpg", "zoomout"),
        ("h07_breathless_world.jpg", "panleft"),
    ],
    "h08_devas_boons_blessing.jpg": [
        ("h08_devas_boons_blessing.jpg", "zoomin"),
        ("h08_devas_boons_blessing.jpg", "panup"),
        ("h01_bal_hanuman_sky_aura.jpg", "zoomin"),
    ],
    "h09_forgotten_power_growing_up.jpg": [
        ("h01_bal_hanuman_sky_aura.jpg", "panleft"),
        ("h09_forgotten_power_growing_up.jpg", "zoomout"),
        ("h09_forgotten_power_growing_up.jpg", "panright"),
    ],
    "h10_vanara_army_ocean_shore.jpg": [
        ("h10_vanara_army_ocean_shore.jpg", "zoomin"),
        ("h10_vanara_army_ocean_shore.jpg", "panleft"),
        ("h09_forgotten_power_growing_up.jpg", "zoomin"),
        ("h10_vanara_army_ocean_shore.jpg", "zoomout"),
    ],
    "h11_jambavan_reminds_hanuman.jpg": [
        ("h03_leap_toward_sun.jpg", "zoomin"),
        ("h11_jambavan_reminds_hanuman.jpg", "panup"),
        ("h11_jambavan_reminds_hanuman.jpg", "zoomout"),
    ],
    "h12_hanuman_awakening_eyes.jpg": [
        ("h12_hanuman_awakening_eyes.jpg", "panup"),
    ],
    "h13_vishwaroopa_ocean_leap.jpg": [
        ("h13_vishwaroopa_ocean_leap.jpg", "panright"),
        ("h13_vishwaroopa_ocean_leap.jpg", "zoomout"),
        ("h12_hanuman_awakening_eyes.jpg", "zoomin"),
    ],
    "h14_modern_reflection_doubt.jpg": [
        ("h14_modern_reflection_doubt.jpg", "zoomin"),
        ("h09_forgotten_power_growing_up.jpg", "panleft"),
        ("h14_modern_reflection_doubt.jpg", "panup"),
        ("h15_inner_flame_shakti.jpg", "zoomout"),
    ],
    "h15_inner_flame_shakti.jpg": [
        ("h11_jambavan_reminds_hanuman.jpg", "zoomin"),
        ("h15_inner_flame_shakti.jpg", "panup"),
        ("h12_hanuman_awakening_eyes.jpg", "zoomout"),
        ("h15_inner_flame_shakti.jpg", "zoomout"),
    ],
    "h16_jai_bajrangbali_finale.jpg": [
        ("h13_vishwaroopa_ocean_leap.jpg", "zoomin"),
        ("h16_jai_bajrangbali_finale.jpg", "panup"),
        ("h16_jai_bajrangbali_finale.jpg", "zoomin"),
    ],
}

BRAND = "हनुमान"
SUBTITLE = "अपनी शक्ति पहचानो"

END_BRAND = "जय बजरंगबली"
END_SUBTITLE = "अपनी शक्ति पहचानो"
CTA_START = 218.85
