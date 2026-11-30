# रावण की अंतिम ३ सीख — Hindi YouTube Short

Vertical 9:16 mythic-art Short built from the uploaded ElevenLabs voiceover.

**Deliverable:** `video/ravana-final-teaching-short.mp4`

| | |
|---|---|
| Resolution | 1080 × 1920 (9:16) |
| Frame rate | 30 fps constant |
| Duration | 97.6 s (voiceover 96.16 s + 1.4 s CTA tail) |
| Video | H.264 High, CRF 22, capped 6 Mbps, yuv420p, BT.709 |
| Audio | AAC 192 kbps, 48 kHz stereo, loudness-normalised to −14 LUFS / −1.5 dBTP |
| Captions | Burned-in Hindi (Devanagari), gold emphasis words |
| Sidecar | `video/captions-hi.srt` — same cues as plain SRT for re-editing |

> **On length:** the supplied narration runs 1:36, so the Short is 1:37 rather than
> 45–60 s. YouTube Shorts accepts up to 3 minutes, so this uploads as a Short as-is.
> To force a 60 s cut, trim the audio first and re-run the pipeline — every timing
> in `src/timeline.py` is derived from the narration, not hard-coded guesses.

---

## What's in the video

13 shots cut from 10 generated plates, in story order:

| # | Time | Plate | Beat |
|---|---|---|---|
| 1 | 0:00–0:07 | `01_establish` | Hook — battlefield, fallen Ravana, golden Lanka |
| 2 | 0:07–0:12 | `03_ravan_dying` | Ravana's last breaths |
| 3 | 0:12–0:19 | `02_ram_command` | "जाओ… सबसे बड़ा विद्वान है" |
| 4 | 0:19–0:27 | `04_lakshman_proud` | Lakshmana proud at the head; Ravana silent |
| 5 | 0:27–0:34 | `05_ram_smile` | Ram smiles — knowledge is at the feet |
| 6 | 0:34–0:41 | `06_lakshman_feet` | Ego dropped; Ravana begins to speak |
| 7 | 0:41–0:46 | `07_ravan_teaching` | The three causes + **पहला** badge |
| 8 | 0:46–0:56 | `08_stairway` | Lesson 1 — unfinished stairway to heaven |
| 9 | 0:56–1:06 | `09_vanara_army` | Lesson 2 — the "weak" vanaras + **दूसरा** badge |
| 10 | 1:06–1:17 | `10_vibhishan` | Lesson 3 — Vibhishana + **तीसरा** badge |
| 11 | 1:17–1:22 | `07_ravan_teaching` (tight) | The biggest lesson |
| 12 | 1:22–1:33 | `06_lakshman_feet` (wide) | Your rival can teach you |
| 13 | 1:33–1:37 | `01_establish` (pull-back) | Subscribe CTA |

**Motion & finish:** sub-pixel Ken Burns push/pull on every shot (no static holds),
0.45 s dissolves, drifting smoke haze, 80 floating embers, warm bloom, filmic
grade, vignette, caption scrim, fine grain, fade in/out.

**Captions:** Mukta ExtraBold 76 px, white with `#FFD24A` gold emphasis runs,
6 px dark outline, bottom third at ~78 % height — clear of the Shorts UI.
Lesson numbers get oversized Rozha One badges. All text is rendered by
libass/HarfBuzz so Devanagari conjuncts and matras shape correctly.

**Score:** fully synthesised in `src/build_audio.py` (no third-party music) —
tanpura-style drone, evolving pads, sparse bell motif, sub-drop + bell on each
lesson badge, riser into "तीन कारण", closing swell. Ducked ~15 dB under speech
with an envelope follower.

---

## Re-rendering

```bash
python3 -m venv .venv
.venv/bin/pip install numpy pillow opencv-python-headless imageio-ffmpeg

.venv/bin/python src/build_subs.py     # -> work/captions.ass
.venv/bin/python src/build_audio.py    # -> work/mix.wav
.venv/bin/python src/render.py         # -> video/ravana-final-teaching-short.mp4
.venv/bin/python src/export_srt.py     # -> video/captions-hi.srt
```

`src/test_frames.py` renders QA stills without encoding the whole timeline.

### Files

```
assets/voiceover.mp3      original upload, untouched
assets/scenes/*.png       10 generated plates (941×1672)
assets/fonts/*.ttf        Mukta, Rozha One, Hind (SIL OFL, google/fonts)
src/timeline.py           shot list + caption grid (single source of truth)
src/build_subs.py         ASS generator with gold emphasis markup
src/build_audio.py        score synthesis, ducking, mix
src/render.py             frame compositor -> ffmpeg
```

### Image style block

Every plate used this suffix, which keeps the set visually consistent:

> Rich traditional Indian miniature painting fused with cinematic mythic realism,
> ornate gold-leaf detailing, deep saffron / crimson / indigo / gold palette,
> dramatic volumetric god rays, fine painterly brushwork, cinematic depth of
> field. Vertical 9:16, full bleed. No text, no letters, no watermark, no
> signature, no modern objects, no blood, no gore. Correct anatomy, dignified
> respectful depiction.

Ravana is deliberately shown with a single head and no visible wounds — ten heads
and battle damage are the two things image models reliably mangle, and the story
needs him to read as a scholar-king, not a monster.
