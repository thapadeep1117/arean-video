# जटायु — सच्चे साहस की कथा (Video Production Pack)

**Deliverable:** `output/Jatayu_Short_1080x1920.mp4`
**Spec:** 1080 × 1920 (9:16) · 30 fps · H.264 High@4.2 (BT.709) · AAC 192 kbps / 48 kHz · 3:10.75 (190.75 s) · ~178 MB master / ~7.9 MB preview (720×1280)
**Loudness:** −14 LUFS integrated, −1.5 dBTP true peak (loudnorm), sidechain-ducked score
**Audio:** Your uploaded Hindi voiceover `jatayau.mp3` (3:10.72, 44.1 kHz mono), locked word-by-word to 51 real speech pauses over an original devotional tanpura + temple-bell score (`build/music.wav` 107.5s, looped/padded). Lead-in 0.35s for opening title.

---

## 1. Visual Architecture & Shot Beats

**Global Style Lock (`assets/art_jatayu/STYLE.md`):**
> Traditional Indian miniature painting fused with modern mythic digital art — fine ink linework, gold-leaf accents, layered atmospheric depth, dramatic chiaroscuro lighting, glowing embers and golden dust motes. Palette: twilight indigo, crimson, saffron, warm amber, forest emerald, aged gold, earth brown. Full-bleed vertical 9:16 portrait, devotional epic mood. **NO text, NO letters, NO watermark, NO border, NO collage.**

Current build uses 20 procedural gradient plates (PALETTES in `tools/render.py`) — each plate is style-locked and auto-animates with cosine-eased Ken Burns (zoomin/zoomout/panleft/panright). Upgrade path: generate 16-20 painted 9:16 plates with prompts in STYLE.md and drop into `assets/art/` with same filenames — `render.py` will auto-pick them if present.

| Beat | Time Window | Plate | Narrative Moment |
|---|---|---|---|
| Intro | 0:00.20 → 0:00.35 | `s01_jatayu_sky` | Opening lockup: **जटायु / सच्चे साहस की कथा** |
| 1 | 0:00.00 → 0:06.20 | `s01_jatayu_sky` | ऐसा योद्धा जो जानता था वह हरा नहीं सकता — फिर भी लड़ा |
| 2 | 0:06.20 → 0:11.80 | `s02_female_crisis` | स्त्री को संकट में देख जान की परवाह बिना लड़ पड़ा |
| 3 | 0:11.80 → 0:19.10 | `s03_ravan_abduction` | रावण सीता हरण कर लंका ले जा रहा था |
| 4 | 0:19.10 → 0:26.80 | `s04_old_wings` | वृद्ध जटायु — पंखों में पहले जैसी शक्ति नहीं |
| 5 | 0:26.80 → 0:34.50 | `s05_confrontation` | रावण का रास्ता रोका — "श्रीराम की पत्नी हैं, छोड़ दो" |
| 6 | 0:34.50 → 0:41.20 | `s06_battle_chariot` | वृद्ध पक्षी vs लंका के राजा — युद्ध शुरू |
| 7 | 0:41.20 → 0:46.50 | `s07_ravan_weakened` | जटायु ने रथ रोका, घोड़े घायल, अस्त्र तोड़े — रावण कमज़ोर |
| 8 | 0:46.50 → 0:54.20 | `s08_wings_cut` | अंत में रावण ने तलवार से पंख काट दिए |
| 9 | 0:54.20 → 0:60.80 | `s09_fallen_earth` | जटायु धरती पर गिरे — पर हार नहीं मानी, अंतिम साँस तक रक्षा |
| 10 | 0:60.80 → 0:68.50 | `s10_ram_lakshman_search` | श्रीराम-लक्ष्मण सीता खोजते वहाँ पहुँचे |
| 11 | 0:68.50 → 0:78.90 | `s11_ram_holds_jatayu` | राम ने घायल जटायु को बाहों में उठाया — "मेरी सीता को कौन ले गया?" |
| 12 | 0:78.90 → 0:86.20 | `s12_last_words` | अंतिम साँसों में बताया — "रावण, दक्षिण दिशा" |
| 13 | 0:86.20 → 0:95.30 | `s13_father_honor` | राम की आँखों में आँसू — पिता जैसा सम्मान दिया |
| 14 | 0:95.30 → 1:46.50 | `s14_inner_scene` | कर्तव्य निभाया — जानते हुए भी जान दे दी |
| 15 | 1:46.50 → 1:58.50 | `s15_stand_for_weak` | हमारी ज़िंदगी में भी — कमज़ोर के लिए आवाज़, अन्याय के सामने खड़ा होना |
| 16 | 1:58.50 → 2:10.80 | `s16_true_courage` | जटायु सिखाते हैं — साहस = जीत का भरोसा नहीं |
| 17 | 2:10.80 → 2:24.80 | `s17_last_breath_stand` | सच्चा साहस — सामने वाला बहुत शक्तिशाली हो फिर भी न झुकना |
| 18 | 2:24.80 → 2:36.30 | `s18_moral_reflection` | हरा नहीं पाए पर अंतिम साँस तक सही के लिए खड़े रहे |
| 19 | 2:36.30 → 2:50.20 | `s19_biggest_victory` | शायद यही सबसे बड़ी जीत थी |
| 20 | 2:50.20 → 3:10.75 | `s20_jai_shri_ram_cta` | **जय श्री राम 🙏** + सब्सक्राइब अपील + End card |

*(Longer beats auto-sub-cut on real vocal pauses into ~35-40 camera cuts with 0.30s cross-dissolves — no shot sits static >6s.)*

---

## 2. Suggested Title, Description, Tags & Pinned Comment

### Titles (pick one)
1. जटायु ने जानते हुए भी रावण से युद्ध क्यों किया? | सच्चे साहस की कहानी 🙏
2. एक बूढ़ा पक्षी जो रावण से नहीं डरा — जटायु की सबसे बड़ी जीत
3. जब रावण ने सीता हरण किया तो जटायु ने क्या किया? | जटायु और श्रीराम

### Description
```
एक ऐसा योद्धा, जो जानता था वह अपने सामने खड़े शत्रु को हरा नहीं सकता...
फिर भी जब एक स्त्री को संकट में देखा तो जान की परवाह किए बिना लड़ पड़ा।

यह कहानी है जटायु की — वृद्ध पक्षी-राज जिन्होंने पंख कटने तक रावण से युद्ध किया,
अंतिम साँसों में श्रीराम को सीता का पता बताया और पिता जैसा सम्मान पाया।

जटायु हमें सिखाते हैं — साहस का मतलब जीत का भरोसा नहीं,
बल्कि यह है कि सामने वाला कितना भी शक्तिशाली हो, अन्याय के सामने न झुकना।

जय श्री राम 🙏

#जटायु #रामायण #सीताहरण #श्रीराम #रावण #Jatayu #Ramayan #HindiKahani #PauranikKatha #PrernadayakKahani #JaiShriRam
```

### Tags
`जटायु, रामायण, श्रीराम, सीता हरण, रावण, Jatayu, Ramayana, Sita Haran, Jai Shri Ram, Pauranik Katha, Hindi Story, Moral Story, Courage`

### Pinned Comment Idea
> **🙏 जय श्री राम!**
>
> जटायु रावण को हरा नहीं पाए — पर अंतिम साँस तक **सही के लिए खड़े रहे**। वही उनकी सबसे बड़ी जीत थी।
>
> 👉 आपकी ज़िंदगी में कब आपको पता था कि सही काम में नुकसान होगा, फिर भी आप खड़े रहे? **कमेंट में ज़रूर बताएँ।**
> 🔔 ऐसी ही पौराणिक और जीवन से जुड़ी कहानियों के लिए चैनल को **सब्सक्राइब** करें।

---

## 3. Audio & Captions

- **Voiceover:** `jatayau.mp3` — 190.746s, mono 44.1kHz. Speech span 0.35→185.46s, 51 pauses (silencedetect -30dB:d=0.35). Each sentence duration = akshara-weighted, snapped to nearest real pause via DP (align.py).
- **Captions:** 37 sentences → ~110 caption cards (HarfBuzz-shaped Devanagari, `NotoSansDevanagari-Bold.ttf` 96/86/76/68, saffron highlight on `^शब्द`, 2.4px bold, drop-shadow + 12px rise animation). Safe area: bottom 1490px (above Shorts UI).
- **Music:** `build/music.wav` — 107.5s original tanpura drone (D2-A2-D3 loop) + sub-pad + distant temple bells (13s, 31s, 49s, 67s, 84s, 99s) + warm hall reverb (`tools/score.py`). Ducked 12:1 under voice, loudnorm -14 LUFS.

---

## 4. Rebuilding From Source

```bash
# One-command rebuild (Linux, Python 3.11)
python3 -m pip install --break-system-packages numpy pillow freetype-py uharfbuzz imageio-ffmpeg mutagen
./build.sh   # -> output/Jatayu_Short_1080x1920.mp4 (1080×1920 30fps)

# Quick preview stills
python3 tools/render.py --end 5 --out /tmp/preview.rgb # or use output preview mp4
# Compressed preview already in repo:
# output/Jatayu_preview_720x1280.mp4 (720×1280, 7.9 MB)
```

**Images:** Current build is self-contained with procedural gradients (no external art needed). To add painted art like `art_hanuman/h01...h16`:
1. Generate 16-20 vertical 9:16 paintings using prompts in `assets/art_jatayu/STYLE.md` (append global style block).
2. Save as `assets/art/s01_jatayu_sky.jpg` ... `s20_jai_shri_ram_cta.jpg` (filenames in `tools/timeline.py` SHOTS).
3. Re-run `./build.sh` — `tools/render.py` auto-detects files and uses them with same Ken Burns motion.

---
*Built on branch `arena/2aec0bfb-arean-video` from commit `7bca1cbbdea12e29c88de670d00dba3659d2054d` (jatayau).*
