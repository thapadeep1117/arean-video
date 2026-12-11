# arean-video

Vertical 1080×1920 Hindi mythology Shorts rendered from an ElevenLabs
narration MP3, using a pure-Python frame renderer piped into ffmpeg.

This checkout builds **शिव और पार्वती — अमर प्रेम की कथा** (Shiv & Parvati,
"the eternal love that conquered death"), following the same pipeline as the
earlier *Samudra Manthan / Neelkanth* build.

## Build

```bash
./build.sh
```

The script picks up the single `*.mp3` in the repo root, probes its exact
duration, renders one AI-painted scene per story beat with Ken Burns
zoom/pan + 0.9 s crossfades, burns in Hindi titles/subtitles, and encodes:

* 1080×1920, 30 fps, H.264 (CRF 21, `high` profile, faststart)
* AAC 192 kb/s @ 48 kHz, loudnorm **I = -14 LUFS**, true peak ≤ −1.5 dBTP
* ambient tanpura/pad/bell/bansuri score sidechain-ducked ≈11 dB under the
  voiceover

Output: `output/Shiv_Aur_Parvati_Amar_Prem_1080x1920.mp4`

```bash
python3 tools/verify.py        # duration / resolution / codecs / loudness
python3 tools/render.py --duration 129.28 --preview   # sample stills
```

## Layout

| path | what |
| --- | --- |
| `script.txt` | narration script (matches the MP3) |
| `assets/scenes/` | one AI-painted 9:16 image per story beat (14) |
| `assets/fonts/` | Rozha One (titles), Tiro Devanagari Hindi (subtitles), Noto Sans Devanagari (small text) |
| `tools/story.py` | scene table, exact audio probing, output name |
| `tools/render.py` | frame renderer: Ken Burns, crossfades, titles, subtitles, intro/outro, progress bar |
| `tools/score.py` | generative ambient background score |
| `tools/harftext.py` | HarfBuzz + FreeType Devanagari shaping (Pillow here has no Raqm) |
| `tools/verify.py` | MP4 verification report |
| `build.sh` | render → ffmpeg (ducking, loudnorm, encode) |

Scene starts are allocated proportionally to each scene's narration length,
so the picture always matches the voiceover; subtitle cues are timed
proportionally inside each scene the same way.

Font note: Devanagari must be shaped (conjuncts + matra reordering). Pillow in this image is built without Raqm, so plain
`ImageDraw.text()` produces wrong ligatures; `tools/render.py` shapes with
uharfbuzz and rasterises with freetype-py via `tools/harftext.py`.
