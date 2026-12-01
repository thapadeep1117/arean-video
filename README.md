# Karna — वचन और स्वाभिमान

Vertical Short (1080×1920, 30 fps, 90 s) built from the uploaded ElevenLabs
voiceover and the Hindi script. Everything is generated from source by
`./build.sh` — no manual editing step.

**Deliverables**

| file | what it is |
| --- | --- |
| `output/Karna_Vachan_Aur_Swabhiman_1080x1920.mp4` | the finished H.264/AAC video |
| `output/Karna_Vachan_Aur_Swabhiman.srt` | the same 54 cues as a subtitle file |
| `output/verification_contact_sheet.png` | frame pulled from the MP4 at the midpoint of every cue — proof of the text/timing match |

## How the timing is derived

`tools/align.py` decodes the MP3 to 16 kHz mono, measures every pause ≥ 0.28 s
and aligns the 16 sentences of the script onto those pauses with a DP that keeps
each sentence's spoken length proportional to its Devanagari syllable weight.
The 54 on-screen cues are then cut inside each sentence at the real pauses where
possible, otherwise proportionally. `build/layers.json` holds the result and
`build/timeline.json` the sentence table.

## Pipeline

```
tools/align.py     MP3 -> pauses -> build/timeline.json
tools/score.py     tanpura drone + pad + temple bells -> build/music.wav
tools/overlays.py  drawtext (HarfBuzz shaping) -> masks -> build/layers/*.png
tools/render.py    Ken Burns + grade + vignette + grain  -> raw RGB frames
ffmpeg             libass/text composite, x264 + AAC, loudnorm -14 LUFS
```

`build.sh` runs all of it. `build.sh` is deterministic apart from the film grain
seed, which is the frame index.

## Notes

* Devanagari is rasterised with ffmpeg's `drawtext` because this ffmpeg's libass
  has no HarfBuzz — libass would print "क र ण" instead of "कर्ण". Pillow is used
  only for layout, shading and compositing.
* Fonts: Noto Sans Devanagari, instanced to static Regular/Bold
  (`assets/fonts`, source variable font in `assets/fonts/src`).
* The spare area at the bottom ~300 px is kept clear of text for the Shorts UI;
  captions sit above it and the CTA pill above that.

Rebuild:

```bash
pip install --break-system-packages imageio-ffmpeg pillow numpy fonttools
./build.sh          # ~8 min on 2 vCPU
```
