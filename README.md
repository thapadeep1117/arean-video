# arean-video

## Rudra Tandav — "क्या होता अगर… महादेव का तांडव" (1080×1920)

Build the Short from the voiceover MP3 in the repo root:

    python3 -m pip install -r requirements.txt
    ./build.sh            # -> output/Rudra_Tandav_1080x1920.mp4

Pipeline (tools/):
- `probe_vo.py` — measures the MP3 exactly (duration, speech span, pauses) → `vo_timing.json`
- `timeline.py` — Hindi caption sentences, scene list (sentence index, painting, motion, title)
- `render.py` — Ken Burns scenes, 0.9s crossfades, Hindi captions, scene titles,
  intro card, outro "ॐ नमः शिवाय" + subscribe card, progress bar
- `score.py` — ambient tanpura/bell score, generated to the video length
- `align.py`, `harftext.py` — proportional caption timing and HarfBuzz/FreeType Devanagari shaping

Fonts (assets/fonts): Rozha One (titles), Tiro Devanagari Hindi (subtitles),
Noto Sans Devanagari (small text). Paintings: assets/art (see STYLE.md).

Encode: H.264 High CRF 21, 1080×1920, 30 fps, AAC 192k, loudnorm I=-14, faststart.
The rendered MP4 is committed deliberately so it can be downloaded from the PR.
