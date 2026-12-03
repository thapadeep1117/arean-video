#!/usr/bin/env bash
# build.sh — renders the full vertical Short: Abhimanyu / Chakravyuha katha.
#
#   raw RGB frames (python) | ffmpeg  ->  H.264 + AAC 1080x1920 30fps
#
# The background score is sidechain-ducked under the voiceover, so it drops
# whenever the narration is speaking. Scene timing follows the narration
# length (see tools/render.py), so the video always matches the MP3 duration.
set -euo pipefail

cd "$(dirname "$0")"

# Python: prefer a local venv, else the system interpreter.
if [ -z "${PY:-}" ]; then
  if [ -x ".venv/bin/python3" ]; then PY=".venv/bin/python3"; else PY="python3"; fi
fi

# ffmpeg: prefer the imageio-ffmpeg binary, fall back to PATH.
if [ -z "${FF:-}" ]; then
  FF=$("$PY" -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())" 2>/dev/null || command -v ffmpeg)
fi
echo "ffmpeg: $FF"

# Voiceover: the single MP3 in the repo root (ElevenLabs narration).
VO=$(ls *.mp3 2>/dev/null | head -n 1)
[ -n "$VO" ] || { echo "no MP3 found in repo root" >&2; exit 1; }
echo "voiceover: $VO"

# Probe the exact narration duration (seconds) from the MP3.
DUR=$("$FF" -hide_banner -i "$VO" -f null - 2>&1 | "$PY" -c "
import sys, re
m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', sys.stdin.read())
print(float(m.group(1))*3600 + float(m.group(2))*60 + float(m.group(3)) if m else 248.32)
")
echo "duration: ${DUR}s"

MUSIC="build/music.wav"
OUT="${OUT:-output/Abhimanyu_1080x1920.mp4}"
mkdir -p build output

[ -f "$MUSIC" ] || "$PY" tools/score.py "$MUSIC" "$DUR"

# Real pauses in the narration: scene cuts and subtitles snap to them.
"$FF" -hide_banner -nostats -i "$VO" -af "silencedetect=noise=-38dB:d=0.22" -f null - 2>&1 \
  | grep -E "silence_(start|end)" > build/silences.txt || true

# Fade points derived from the narration duration.
FADE_OUT_START=$("$PY" -c "print(max(0.0, $DUR - 0.8))")
MUSIC_FADE_OUT=$("$PY" -c "print(max(0.0, $DUR - 3.9))")

"$PY" tools/render.py --duration "$DUR" --silences build/silences.txt --out - \
| "$FF" -y -hide_banner -loglevel error \
    -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - \
    -i "$VO" -i "$MUSIC" \
    -filter_complex "\
      [1:a]asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,\
           highpass=f=75,acompressor=threshold=-16dB:ratio=2.6:attack=6:release=180,\
           alimiter=limit=0.94,volume=1.9[vo0];\
      [vo0]asplit=2[vo][vokey];\
      [2:a]aformat=sample_rates=48000:channel_layouts=stereo,\
           volume=0.34,afade=t=in:st=0:d=2.2,afade=t=out:st=${MUSIC_FADE_OUT}:d=3.9[mu];\
      [mu][vokey]sidechaincompress=threshold=0.05:ratio=12:attack=40:release=700:makeup=1[duck];\
      [vo][duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,\
           loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.97,\
           asetpts=N/SR/TB,apad=whole_dur=${DUR}[aout];\
      [0:v]fade=t=in:st=0:d=0.6,fade=t=out:st=${FADE_OUT_START}:d=0.8,vignette=angle=PI/4.5,format=yuv420p[vout]" \
    -map "[vout]" -map "[aout]" \
    -c:v libx264 -profile:v high -level 4.2 -preset fast -crf 21 \
    -maxrate 2700k -bufsize 5400k \
    -pix_fmt yuv420p -x264-params "keyint=60:min-keyint=30:scenecut=0" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 192k -ar 48000 \
    -t "$DUR" -movflags +faststart \
    "$OUT"

echo "done -> $OUT"
ls -lh "$OUT"
