# arean-video — समुद्र मंथन: नीलकंठ की कथा

Vertical (1080×1920) Hindi mythological Short built from an ElevenLabs
voiceover MP3. The narration tells the Samudra Manthan story — how Lord
Shiva drank the Halahal poison and became Neelkanth — ending with a life
lesson and a subscribe CTA.

**Output:** `output/Neelkanth_Samudra_Manthan_1080x1920.mp4`
(H.264 + AAC, 30 fps, ~2:55, loudness-normalized to −14 LUFS for YouTube.)

## How it is built

| Piece | File |
|---|---|
| Voiceover (ElevenLabs MP3, repo root) | `ElevenLabs_audio_*.mp3` |
| Full narration text (Hindi) | `script.txt` |
| 8 AI-painted scene images (768×1376) | `assets/scenes/scene*.jpg` |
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
renders raw frames via `tools/render.py`, and encodes with ffmpeg.

Preview sample frames without a full render:

```bash
python3 tools/render.py --preview
```
