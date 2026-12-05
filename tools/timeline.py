"""
Timeline for the Shri Hanuman Chalisa vertical short.

Captions are grouped into sentences (verse half-lines); each sentence's time
window is allocated proportionally to Devanagari akshara count over the
detected speech span, then snapped to the nearest real pause in the voiceover
(see align.py). Pause data below comes from tools/analyze_audio.py run on
Hanuman_chalisa.mp3 (111 detected utterances, speech 0.01s-240.65s).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from align import align

W, H = 1080, 1920
FPS = 30
DURATION = 240.88            # exact decoded duration of the voiceover MP3

# Bottom edge of the caption block. Keeps all text above the bottom 20% (1536px)
# where YouTube Shorts puts the title / channel / action buttons.
CAPTION_BOTTOM = 1490.0
CAPTION_TOP_LIMIT = 470.0

# ---------------------------------------------------------------- audio pauses
# silence_end values = speech resumes here; silence_start = speech stops.
# Pause starts are used as snapping candidates for caption boundaries.
PAUSES = [
    (1.3800, 2.0500), (2.4900, 3.2000), (5.1000, 5.6500), (7.0800, 7.7400),
    (9.6000, 10.0900), (11.4800, 12.1900), (13.9000, 14.4200), (15.7500, 16.4100),
    (18.3600, 18.8700), (20.0700, 20.8300), (21.2400, 22.1200), (24.1900, 24.7900),
    (25.6800, 26.0100), (27.0900, 27.7800), (29.8700, 30.4600), (31.3500, 31.6900),
    (32.5700, 33.2200), (35.1400, 35.7000), (37.7400, 38.3900), (40.3000, 40.8700),
    (41.8000, 42.1100), (42.8900, 43.5100), (45.4900, 46.0700), (48.0700, 48.6700),
    (50.6400, 51.2200), (52.0300, 52.3300), (53.3400, 53.9700), (55.8200, 56.3700),
    (58.5200, 59.1600), (61.1600, 61.7600), (62.6100, 62.8900), (64.0500, 64.6000),
    (66.7000, 67.2700), (69.5000, 70.0200), (72.1000, 72.6400), (74.5200, 75.0500),
    (76.9700, 77.5600), (79.6700, 80.2100), (82.1700, 82.7400), (83.6300, 83.9200),
    (85.0800, 85.6300), (87.6100, 88.1600), (90.4300, 90.9100), (92.8800, 93.4600),
    (95.6400, 96.1400), (98.1300, 98.7100), (99.4500, 99.7500), (100.8900, 101.4700),
    (103.5000, 104.0600), (106.2800, 106.8300), (108.5700, 109.1300), (111.4200, 111.9300),
    (113.9000, 114.4700), (116.7000, 117.3300), (119.2200, 119.7400), (122.0700, 122.5600),
    (124.5000, 125.0700), (126.0800, 126.3900), (127.1200, 127.7100), (129.5600, 130.1900),
    (132.1700, 132.7500), (134.6800, 135.2600), (135.8600, 136.2400), (137.2400, 137.7300),
    (139.5400, 140.1300), (140.8500, 141.1400), (142.2000, 142.7400), (144.7100, 145.2800),
    (147.3000, 147.8500), (149.7500, 150.3000), (152.3600, 152.8700), (154.7500, 155.3400),
    (157.5000, 158.0300), (159.8800, 160.4700), (162.6200, 163.1300), (164.9000, 165.5000),
    (166.1800, 166.5100), (167.6100, 168.1400), (169.9500, 170.5300), (172.5200, 173.0700),
    (175.0000, 175.5800), (177.5200, 178.0700), (180.0000, 180.5300), (182.4900, 182.9800),
    (184.8800, 185.4500), (187.6200, 188.1800), (189.9100, 190.4700), (192.3700, 192.8900),
    (194.6400, 195.1900), (197.2200, 197.7700), (199.5300, 200.1400), (202.2000, 202.7200),
    (204.6400, 205.1800), (207.2900, 207.7500), (209.7700, 210.3400), (212.3700, 212.8900),
    (214.7600, 215.3200), (217.4300, 217.9200), (220.0000, 220.5800), (222.6000, 223.0700),
    (224.9000, 225.4600), (226.2300, 226.5500), (227.5100, 228.2300), (228.6300, 229.3500),
    (231.0700, 231.5200), (232.7400, 233.4300), (235.0400, 235.6600), (236.5400, 236.8200),
    (237.4200, 238.3700), (239.1700, 239.7200),
]
SPEECH_START = 0.0100
SPEECH_END = 240.6500
PAUSE_MIDS = [(a + b) / 2.0 for a, b in PAUSES]

# ------------------------------------------------------------------- sentences
# One caption card per entry. "^" marks a word to highlight in saffron.
# Spoken structure of the ElevenLabs narration (verified against detected
# utterances): title, ॥ दोहा ॥ label, doha halves at the commas, ॥ चौपाई ॥
# label, two lines per choupai, closing doha halves, final jai line.

SENTENCES = [
    [("^श्री हनुमान चालीसा", 1)],
    [("॥ ^दोहा ॥", 1)],
    # doha 1
    [("श्रीगुरु चरन सरोज ^रज,", 1)],
    [("निज मनु मुकुरु ^सुधारि।", 1)],
    [("बरनऊँ रघुबर बिमल ^जसु,", 1)],
    [("जो दायकु फल ^चारि॥", 1)],
    # doha 2
    [("बुद्धिहीन तनु ^जानिके,", 1)],
    [("सुमिरौं ^पवन-कुमार।", 1)],
    [("बल बुद्धि विद्या देहु ^मोहिं,", 1)],
    [("हरहु कलेस ^बिकार॥", 1)],
    [("॥ ^चौपाई ॥", 2)],
    # choupai 1-2 -> scene 2
    [("^जय हनुमान ज्ञान गुन सागर।", 2)],
    [("जय कपीस तिहुँ लोक ^उजागर॥", 2)],
    [("राम दूत अतुलित बल ^धामा।", 2)],
    [("अंजनि-पुत्र पवनसुत ^नामा॥", 2)],
    # choupai 3-5 -> scene 3
    [("महाबीर बिक्रम ^बजरंगी।", 3)],
    [("कुमति निवार सुमति के ^संगी॥", 3)],
    [("कंचन बरन बिराज ^सुबेसा।", 3)],
    [("कानन कुण्डल कुंचित ^केसा॥", 3)],
    [("हाथ बज्र औ ध्वजा ^बिराजै।", 3)],
    [("काँधे मूँज जनेऊ ^साजै॥", 3)],
    # choupai 6-8 -> scene 4
    [("शंकर सुवन केसरी ^नंदन।", 4)],
    [("तेज प्रताप महा जग ^वंदन॥", 4)],
    [("विद्यावान गुनी अति ^चातुर।", 4)],
    [("राम काज करिबे को ^आतुर॥", 4)],
    [("प्रभु चरित्र सुनिबे को ^रसिया।", 4)],
    [("राम लखन सीता मन ^बसिया॥", 4)],
    # choupai 9-10 -> scene 5
    [("सूक्ष्म रूप धरि सियहिं ^दिखावा।", 5)],
    [("विकट रूप धरि लंक ^जरावा॥", 5)],
    [("भीम रूप धरि असुर ^सँहारे।", 5)],
    [("रामचंद्र के काज ^सँवारे॥", 5)],
    # choupai 11-12 -> scene 6
    [("लाय सजीवन लखन ^जियाये।", 6)],
    [("श्रीरघुबीर हरषि उर ^लाये॥", 6)],
    [("रघुपति कीन्ही बहुत ^बड़ाई।", 6)],
    [("तुम मम प्रिय भरतहि सम ^भाई॥", 6)],
    # choupai 13-15 -> scene 7
    [("सहस बदन तुम्हरो जस ^गावैं।", 7)],
    [("अस कहि श्रीपति कंठ ^लगावैं॥", 7)],
    [("सनकादिक ब्रह्मादि ^मुनीसा।", 7)],
    [("नारद सारद सहित ^अहीसा॥", 7)],
    [("जम कुबेर दिगपाल जहाँ ^ते।", 7)],
    [("कवि कोविद कहि सके कहाँ ^ते॥", 7)],
    # choupai 16-18 -> scene 8
    [("तुम उपकार सुग्रीवहिं ^कीन्हा।", 8)],
    [("राम मिलाय राज पद ^दीन्हा॥", 8)],
    [("तुम्हरो मंत्र विभीषण ^माना।", 8)],
    [("लंकेश्वर भए सब जग ^जाना॥", 8)],
    [("जुग सहस्र जोजन पर ^भानू।", 8)],
    [("लील्यो ताहि मधुर फल ^जानू॥", 8)],
    # choupai 19-21 -> scene 9
    [("प्रभु मुद्रिका मेलि मुख ^माहीं।", 9)],
    [("जलधि लाँघि गये अचरज ^नाहीं॥", 9)],
    [("दुर्गम काज जगत के ^जेते।", 9)],
    [("सुगम अनुग्रह तुम्हरे ^तेते॥", 9)],
    [("राम दुआरे तुम ^रखवारे।", 9)],
    [("होत न आज्ञा बिनु ^पैसारे॥", 9)],
    # choupai 22-25 -> scene 10
    [("सब सुख लहै तुम्हारी ^सरना।", 10)],
    [("तुम रक्षक काहू को ^डरना॥", 10)],
    [("आपन तेज सम्हारो ^आपै।", 10)],
    [("तीनों लोक हाँक तें ^काँपै॥", 10)],
    [("भूत पिशाच निकट नहिं ^आवै।", 10)],
    [("महावीर जब नाम ^सुनावै॥", 10)],
    [("नासै रोग हरै सब ^पीरा।", 10)],
    [("जपत निरंतर हनुमत ^बीरा॥", 10)],
    # choupai 26-29 -> scene 11
    [("संकट तें हनुमान ^छुड़ावै।", 11)],
    [("मन क्रम वचन ध्यान जो ^लावै॥", 11)],
    [("सब पर राम तपस्वी ^राजा।", 11)],
    [("तिनके काज सकल तुम ^साजा॥", 11)],
    [("और मनोरथ जो कोई ^लावै।", 11)],
    [("सोइ अमित जीवन फल ^पावै॥", 11)],
    [("चारों जुग परताप ^तुम्हारा।", 11)],
    [("है परसिद्ध जगत ^उजियारा॥", 11)],
    # choupai 30-33 -> scene 12
    [("साधु संत के तुम ^रखवारे।", 12)],
    [("असुर निकंदन राम ^दुलारे॥", 12)],
    [("अष्ट सिद्धि नौ निधि के ^दाता।", 12)],
    [("अस बर दीन जानकी ^माता॥", 12)],
    [("राम रसायन तुम्हरे ^पासा।", 12)],
    [("सदा रहो रघुपति के ^दासा॥", 12)],
    [("तुम्हरे भजन राम को ^पावै।", 12)],
    [("जनम जनम के दुख ^बिसरावै॥", 12)],
    # choupai 34-37 -> scene 13
    [("अंत काल रघुबर पुर ^जाई।", 13)],
    [("जहाँ जन्म हरि-भक्त ^कहाई॥", 13)],
    [("और देवता चित्त न ^धरई।", 13)],
    [("हनुमत सेइ सर्व सुख ^करई॥", 13)],
    [("संकट कटै मिटै सब ^पीरा।", 13)],
    [("जो सुमिरै हनुमत ^बलबीरा॥", 13)],
    [("जै जै जै हनुमान ^गोसाईं।", 13)],
    [("कृपा करहु गुरुदेव की ^नाईं॥", 13)],
    # choupai 38-40 -> scene 14
    [("जो सत बार पाठ कर ^कोई।", 14)],
    [("छूटहि बंदि महा सुख ^होई॥", 14)],
    [("जो यह पढ़ै हनुमान ^चालीसा।", 14)],
    [("होय सिद्धि साखी ^गौरीसा॥", 14)],
    [("तुलसीदास सदा हरि ^चेरा।", 14)],
    [("कीजै नाथ हृदय महँ ^डेरा॥", 14)],
    # closing doha + jai -> scene 15
    [("॥ ^दोहा ॥", 15)],
    [("पवनतनय संकट ^हरन,", 15)],
    [("मंगल मूरति ^रूप।", 15)],
    [("राम लखन सीता ^सहित,", 15)],
    [("हृदय बसहु सुर ^भूप॥", 15)],
    [("^जय श्री राम!", 15)],
    [("जय ^बजरंगबली!", 15)],
]

# Captions suppressed when the intro/outro lockup already shows that line.
NO_CAPTION = {0}

# --------------------------------------------------------------- shot timeline
# One beat per scene. Beats longer than ~6.5s are automatically split into
# sub-cuts on real sentence boundaries (see plan_shots) so the frame never
# sits still for too long. Times are derived from the aligned sentence times.
#
# (image, scene title, motion, zoom/pan amount, first sentence, last sentence)
SCENES = [
    ("s01_guru_charan.jpg",          "मंगलाचरण — श्री गुरु चरन",      "zoomin",   0.12,  0,  9),
    ("s02_jai_hanuman.jpg",          "जय हनुमान ज्ञान गुन सागर",     "zoomout",  0.11, 10, 14),
    ("s03_mahabir.jpg",              "महाबीर बजरंगी",                 "panright", 0.11, 15, 20),
    ("s04_shankar_suvan.jpg",        "शंकर सुवन केसरी नंदन",          "zoomin",   0.12, 21, 26),
    ("s05_lanka_dahan.jpg",          "विकट रूप — लंका दहन",           "panleft",  0.11, 27, 30),
    ("s06_sanjivani.jpg",            "संजीवनी — लक्ष्मण जीवन",        "zoomout",  0.12, 31, 34),
    ("s07_raghubeer.jpg",            "श्रीरघुबीर हरषि उर लाये",       "panright", 0.10, 35, 40),
    ("s08_sugriva_vibhishan.jpg",    "सुग्रीव राज — विभीषण लंकेश",    "zoomin",   0.11, 41, 46),
    ("s09_jaldhi_langhi.jpg",        "जलधि लाँघि राम दूत",            "panleft",  0.11, 47, 52),
    ("s10_rakshak.jpg",              "सब सुख लहै तुम्हारी सरना",      "zoomout",  0.11, 53, 60),
    ("s11_sankat_mochan.jpg",        "संकट मोचन हनुमान",              "panright", 0.11, 61, 68),
    ("s12_ashta_siddhi.jpg",         "अष्ट सिद्धि नौ निधि के दाता",   "zoomin",   0.12, 69, 76),
    ("s13_hanumat_bhakti.jpg",       "हनुमत सेइ सर्व सुख",            "panleft",  0.10, 77, 84),
    ("s14_tulsidas.jpg",             "तुलसीदास सदा हरि चेरा",         "zoomout",  0.11, 85, 90),
    ("s15_ram_darbar.jpg",           "राम लखन सीता सहित",             "zoomin",   0.12, 91, 97),
]

# Alternate "fresh visual cuts" used when a beat must be split: (image, motion)
SPLIT_ALTERNATES = {
    "s01_guru_charan.jpg":       [("s01_guru_charan.jpg", "panright"),
                                  ("s02_jai_hanuman.jpg", "zoomout")],
    "s02_jai_hanuman.jpg":       [("s02_jai_hanuman.jpg", "panright"),
                                  ("s03_mahabir.jpg", "zoomin")],
    "s03_mahabir.jpg":           [("s03_mahabir.jpg", "panleft"),
                                  ("s04_shankar_suvan.jpg", "zoomout")],
    "s04_shankar_suvan.jpg":     [("s04_shankar_suvan.jpg", "panright"),
                                  ("s03_mahabir.jpg", "zoomout")],
    "s05_lanka_dahan.jpg":       [("s05_lanka_dahan.jpg", "zoomin"),
                                  ("s06_sanjivani.jpg", "panright")],
    "s06_sanjivani.jpg":         [("s06_sanjivani.jpg", "panright"),
                                  ("s05_lanka_dahan.jpg", "zoomout")],
    "s07_raghubeer.jpg":         [("s07_raghubeer.jpg", "panleft"),
                                  ("s08_sugriva_vibhishan.jpg", "zoomout")],
    "s08_sugriva_vibhishan.jpg": [("s08_sugriva_vibhishan.jpg", "panright"),
                                  ("s07_raghubeer.jpg", "zoomin")],
    "s09_jaldhi_langhi.jpg":     [("s09_jaldhi_langhi.jpg", "zoomin"),
                                  ("s10_rakshak.jpg", "panright")],
    "s10_rakshak.jpg":           [("s10_rakshak.jpg", "panleft"),
                                  ("s11_sankat_mochan.jpg", "zoomin")],
    "s11_sankat_mochan.jpg":     [("s11_sankat_mochan.jpg", "zoomin"),
                                  ("s12_ashta_siddhi.jpg", "panright")],
    "s12_ashta_siddhi.jpg":      [("s12_ashta_siddhi.jpg", "panright"),
                                  ("s11_sankat_mochan.jpg", "zoomout")],
    "s13_hanumat_bhakti.jpg":    [("s13_hanumat_bhakti.jpg", "zoomout"),
                                  ("s14_tulsidas.jpg", "panright")],
    "s14_tulsidas.jpg":          [("s14_tulsidas.jpg", "panleft"),
                                  ("s13_hanumat_bhakti.jpg", "zoomin")],
    "s15_ram_darbar.jpg":        [("s15_ram_darbar.jpg", "panright"),
                                  ("s15_ram_darbar.jpg", "zoomout")],
}

# ------------------------------------------------------------------- lockups
BRAND_LINES = ["श्री हनुमान", "चालीसा"]
BRAND_SUBTITLE = "जय श्री राम । जय बजरंगबली"

OUTRO_LINES = ["ॐ नमः शिवाय"]
OUTRO_SMALL = "ऐसी ही भक्ति कथाओं के लिए"
OUTRO_CTA = "^सब्सक्राइब करें"

INTRO_IN = (0.15, 0.70)          # fade-in window of the intro title card
INTRO_OUT = (3.30, 4.10)         # fade-out window
OUTRO_START = 237.55             # outro lockup fades in over the final jai

# ------------------------------------------------------- derived: beat timing
_SENT_TIMES, _EST = align(SENTENCES, SPEECH_START, SPEECH_END,
                          [a for a, b in PAUSES])
SENTENCE_TIMES = _SENT_TIMES


def _beats():
    out = []
    for i, (img, title, motion, amt, s0, s1) in enumerate(SCENES):
        start = 0.0 if i == 0 else SENTENCE_TIMES[s0][0]
        end = DURATION if i == len(SCENES) - 1 else SENTENCE_TIMES[s1][1]
        out.append(dict(start=start, end=end, name=img, title=title,
                        motion=motion, amt=amt, beat=i + 1,
                        s0=s0, s1=s1))
    return out


BEATS = _beats()

# (start, end, image, motion, amount, beat) — consumed by render.plan_shots
SHOTS = [(b["start"], b["end"], b["name"], b["motion"], b["amt"], b["beat"])
         for b in BEATS]
