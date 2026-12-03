# arean-video — जटायु: सच्चे साहस की कथा

Vertical (1080×1920) Hindi mythological Short built from an ElevenLabs
voiceover MP3. The narration tells the story of Jatayu (जटायु) — how the
aged warrior eagle stood up fearlessly against Ravana to protect Mata Sita
until his very last breath — ending with a life lesson on true courage and a
subscribe CTA.

**Output:** `output/Jatayu_Sahas_Ki_Katha_1080x1920.mp4`
(H.264 + AAC, 30 fps, 3:10.72, loudness-normalized to −14 LUFS for YouTube.)

## How it is built

| Piece | File |
|---|---|
| Voiceover (ElevenLabs MP3, repo root) | `ElevenLabs_audio_*.mp3` |
| Full narration text (Hindi) | `script.txt` |
| 10 AI-painted scene images (768×1376, 9:16) | `assets/scenes/scene*.jpg` |
| Devanagari fonts (Rozha One, Tiro, Noto Sans) | `assets/fonts/*.ttf` |
| HarfBuzz + FreeType Devanagari text shaper | `tools/harftext.py` |
| Frame renderer (Ken Burns, crossfades, Hindi titles/subtitles) | `tools/render.py` |
| Ambient score generator (tanpura drone + pads + bells) | `tools/score.py` |
| One-command build | `build.sh` |

Scene timing is allocated proportionally to each scene's narration length,
so the visuals and burned-in Hindi subtitles track the voiceover smoothly
across the exact MP3 duration. The background score is sidechain-ducked
under the narration.

## Rebuild

```bash
pip install --break-system-packages pillow numpy imageio-ffmpeg uharfbuzz freetype-py
./build.sh
```

`build.sh` probes the MP3 duration, generates `build/music.wav` if needed,
renders raw RGB frames via `tools/render.py`, and encodes with ffmpeg.

Preview sample frames without a full render:

```bash
python3 tools/render.py --preview
```
