# arean-video — अभिमन्यु: चक्रव्यूह की कथा

Vertical (1080×1920) Hindi mythological Short built from an ElevenLabs
voiceover MP3. The narration tells the story of Abhimanyu and the
Chakravyuha — the young warrior who knew how to enter the formation but not
how to leave it — ending with a life lesson on courage and a subscribe CTA.

**Output:** `output/Abhimanyu_1080x1920.mp4`
(H.264 + AAC, 30 fps, 4:08, loudness-normalized to −14 LUFS for YouTube.)

## How it is built

| Piece | File |
|---|---|
| Voiceover (ElevenLabs MP3, repo root) | `abhimanyau.mp3` |
| Full narration text (Hindi) | `script.txt` |
| 27 AI-painted scene images (768×1376) | `assets/scenes/scene*.jpg` |
| Devanagari fonts (Rozha One, Tiro, Noto Sans) | `assets/fonts/*.ttf` |
| Frame renderer (Ken Burns, crossfades, Hindi titles/subtitles) | `tools/render.py` |
| Ambient score generator (drone + pads + bells) | `tools/score.py` |
| One-command build | `build.sh` |

Scene timing follows the narration: scene cuts and burned-in Hindi subtitles
are snapped to the real pauses detected in the MP3 (ffmpeg `silencedetect`),
so the visuals track the voiceover without needing word-level timestamps.
Devanagari is shaped with HarfBuzz (`tools/harftext.py`). The background
score is sidechain-ducked under the narration.

## Rebuild

```bash
python3 -m venv .venv
.venv/bin/pip install pillow numpy freetype-py uharfbuzz imageio-ffmpeg
./build.sh
```

`build.sh` probes the MP3 duration, generates `build/music.wav` if needed,
detects the narration pauses, renders raw frames via `tools/render.py`, and
encodes with ffmpeg (x264 CRF 21 with a 2.7 Mb/s VBV cap so the file stays
under GitHub's 100 MB limit, AAC 192 kb/s, `-movflags +faststart`).

Preview sample frames without a full render:

```bash
.venv/bin/python3 tools/render.py --preview
```
