# arean-video — Shri Hanuman Chalisa (1080x1920 Short)

Vertical devotional Short generated from the ElevenLabs narration
`Hanuman_chalisa.mp3` (240.88 s), with AI-generated Indian-mythology scene
art, burned-in Hindi titles/subtitles, an ambient tanpura score that is
sidechain-ducked under the voiceover, and a progress bar.

**Output:** `output/Hanuman_Chalisa_1080x1920.mp4`
(1080x1920, 30 fps, H.264 + AAC 192 kbps, loudnorm -14 LUFS, faststart,
duration exactly matching the narration MP3)

## Rebuild from source

```sh
./build.sh                          # renders + encodes the full video
python3 tools/preview.py 5 60 239   # quick still-frame QA into build/
python3 tools/verify.py output/Hanuman_Chalisa_1080x1920.mp4 Hanuman_chalisa.mp3
```

Dependencies: `pip install numpy pillow freetype-py uharfbuzz imageio-ffmpeg mutagen`
(ffmpeg comes bundled with `imageio-ffmpeg`).

## Pipeline

| piece | role |
| --- | --- |
| `tools/analyze_audio.py` | probes the MP3: exact duration, speech span, pause list |
| `tools/timeline.py` | the full Chalisa script split into 98 timed caption lines and 15 scenes |
| `tools/align.py` | akshara-weighted timing snapped to the detected pauses (every caption boundary lands exactly on a pause) |
| `tools/harftext.py` | HarfBuzz Devanagari shaping + FreeType rasterisation (karaoke-style word highlights) |
| `tools/render.py` | Ken Burns crops, 0.9 s crossfades, vignette + grain, subtitles, scene titles, intro/outro lockups, progress bar |
| `tools/score.py` | original royalty-free D-drone tanpura + temple bells ambient score |
| `build.sh` | pipes raw RGB frames into ffmpeg: VO processing, sidechain ducking, loudnorm, x264/AAC mux |

## Fonts (assets/fonts)

Rozha One (titles) · Tiro Devanagari Hindi (subtitles) ·
Noto Sans Devanagari (small text)

## Encode note

At 241 s the original CRF 21 master is ~256 MB which exceeds GitHub's 100 MB
per-file push limit, so the committed encode uses CRF 28 `-preset slow`
behind a 2850k VBV ceiling (~90 MB). Everything else matches the spec:
1080x1920 / 30 fps / H.264 / AAC 192 kbps / loudnorm I=-14 LUFS / faststart.
