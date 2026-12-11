# arean-video

Vertical 1080x1920 Hindi mythology Shorts rendered from an ElevenLabs
narration MP3 with a pure-Python frame renderer piped straight into ffmpeg.

This checkout contains **शिव और पार्वती — अमर प्रेम की कथा**
(Shiv & Parvati: the eternal love that conquered death), built with the same
pipeline as the earlier *Samudra Manthan / Neelkanth* Short.

**Output:** `output/Shiv_Aur_Parvati_Amar_Prem_1080x1920.mp4`

| | |
| --- | --- |
| duration | 129.28 s (exactly the narration MP3) |
| video | 1080x1920, 30 fps, H.264 High, CRF 21, faststart |
| audio | AAC 192 kb/s @ 48 kHz, loudnorm I = -14 LUFS, TP <= -1.5 dBTP |
| scenes | 14 AI-painted 9:16 images, Ken Burns zoom/pan, 0.9 s crossfades |
| text | Rozha One titles, Tiro Devanagari Hindi subtitles, Noto Sans Devanagari chrome |
| score | generative tanpura / pad / temple bells / bansuri, sidechain-ducked 10.3 dB under the voice |

## Build

```bash
./build.sh                                                   # full render
python3 tools/verify.py                                      # checks the MP4
python3 tools/render.py --duration 129.28 --preview          # sample stills
python3 tools/story.py                                       # scene table + exact MP3 duration
```

`build.sh` picks up the single `*.mp3` in the repo root, probes its exact
duration, and drives everything from it:

* scene slices are allocated proportionally to each scene's narration length,
  so the picture always matches the voiceover
* subtitle cues are timed proportionally to their *spoken* weight inside the
  scene (punctuation is silent; short cues are merged, long holds capped)
* intro title card (0-3.5 s), scene titles (first 4.5 s per scene),
  outro "ॐ नमः शिवाय" + subscribe CTA (last 7 s), gold progress bar
* env audio: `highpass -> compressor -> limiter` on the voice, the score at
  `volume=0.34`, `sidechaincompress` keyed by the voice, `amix`, then
  `loudnorm=I=-14:TP=-1.5:LRA=9` + limiter
* encode: `libx264 -profile:v high -crf 21 -preset fast`,
  `keyint=60:min-keyint=30:scenecut=0`, bt709, `-movflags +faststart`

## Layout

| path | what |
| --- | --- |
| `script.txt` | narration script (matches the MP3) |
| `assets/scenes/` | one AI-painted 9:16 image per story beat (14) |
| `assets/fonts/` | Rozha One, Tiro Devanagari Hindi, Noto Sans Devanagari |
| `tools/story.py` | scene table, exact audio probing, output name |
| `tools/render.py` | frame renderer: Ken Burns, crossfades, titles, subtitles, intro/outro, progress bar |
| `tools/score.py` | generative ambient background score |
| `tools/harftext.py` | HarfBuzz + FreeType Devanagari shaping |
| `tools/verify.py` | MP4 verification report |
| `build.sh` | render -> ffmpeg (ducking, loudnorm, encode) |

## Font / shaping note

Devanagari must be shaped (conjuncts + matra reordering). Pillow in this
environment is built **without Raqm**, so plain `ImageDraw.text()` silently
produces wrong ligatures and misplaced matras. `tools/render.py` shapes text
with `uharfbuzz` and rasterises each glyph with `freetype-py`
(`tools/harftext.py`), shaping **word by word** (HarfBuzz clusters are per
string, so shaping a whole line makes every word's glyphs share the first
character's cluster and breaks per-word colouring).

Dependencies: `pillow`, `numpy`, `imageio-ffmpeg`, `uharfbuzz`, `freetype-py`.

`build/` (rendered score WAV, preview stills) is git-ignored; the MP4 is
committed deliberately so it can be downloaded straight from the branch.
