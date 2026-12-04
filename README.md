# arean-video — गोवर्धन लीला: श्री कृष्ण की दिव्य लीला

Vertical (1080×1920) Hindi mythological Short built from an ElevenLabs
voiceover MP3. The narration tells the Govardhan Leela story — how child
Krishna lifted the Govardhan hill on his little finger and sheltered all of
Vrindavan (with its cows and animals) from Indra's fury for seven days —
ending with the moral, a life lesson and a subscribe CTA.

**Output:** `output/Govardhan_Lila_1080x1920.mp4`
(H.264 + AAC, 30 fps, ~2:09, loudness-normalized to −14 LUFS for YouTube.)

## How it is built

| Piece | File |
|---|---|
| Voiceover (ElevenLabs MP3, repo root) | `shree krishna.mp3` |
| Full narration text (Hindi) | `script.txt` |
| 10 AI-painted scene images (9:16) | `assets/scenes/scene*.jpg` |
| Devanagari fonts (Rozha One, Tiro, Noto Sans) | `assets/fonts/*.ttf` |
| Frame renderer (Ken Burns, crossfades, Hindi titles/subtitles) | `tools/render.py` |
| Ambient score generator (drone + pads + bells) | `tools/score.py` |
| One-command build | `build.sh` |

Scene timing is allocated proportionally to each scene's narration length,
so the visuals and burned-in Hindi subtitles track the voiceover without
needing word-level timestamps. The background score is sidechain-ducked
under the narration.

## Rebuild

```bash
pip install --break-system-packages pillow numpy imageio-ffmpeg
./build.sh
```

`build.sh` probes the MP3 duration, generates `build/music.wav` if needed,
renders raw frames via `tools/render.py`, and encodes with ffmpeg
(1080×1920, 30 fps, H.264 CRF 21 + AAC 192k, loudnorm I=−14, faststart).

Preview sample frames without a full render:

```bash
python3 tools/render.py --preview
```