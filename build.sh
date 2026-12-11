#!/usr/bin/env bash
# build.sh — renders the full vertical Short: Shiv–Parvati "Amar Prem" katha.
#
#   raw RGB frames (python) | ffmpeg  ->  H.264 + AAC 1080x1920 30fps
#
# The background score is sidechain-ducked under the voiceover, so it drops
# whenever the narration is speaking. Scene timing follows the narration
# length (see tools/render.py), so the video always matches the MP3 duration.
set -euo pipefail

cd "$(dirname "$0")"

# ffmpeg: prefer the imageio-ffmpeg binary, fall back to PATH.
if [ -z "${FF:-}" ]; then
  FF=$(python3 -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())" 2>/dev/null || command -v ffmpeg)
fi
echo "ffmpeg: $FF"

# Voiceover: the single MP3 in the repo root (ElevenLabs narration).
VO=$(ls *.mp3 2>/dev/null | head -n 1)
[ -n "$VO" ] || { echo "no MP3 found in repo root" >&2; exit 1; }
echo "voiceover: $VO"

# Probe the exact narration duration (seconds) from the MP3.
DUR=$("$FF" -hide_banner -i "$VO" -f null - 2>&1 | python3 -c "
import sys, re
m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', sys.stdin.read())
print(f'{float(m.group(1))*3600 + float(m.group(2))*60 + float(m.group(3)):.3f}' if m else '129.280')
")
echo "duration: ${DUR}s"

MUSIC="build/music.wav"
OUT="output/Shiv_Aur_Parvati_Amar_Prem_1080x1920.mp4"

# Rebuild the score whenever it is missing or shorter than the narration.
NEED_SCORE=1
if [ -f "$MUSIC" ]; then
  MDUR=$(python3 -c "
import wave
try:
    with wave.open('$MUSIC') as w: print(w.getnframes() / w.getframerate())
except Exception: print(0)
")
  NEED_SCORE=$(python3 -c "print(0 if float('$MDUR') >= float('$DUR') - 0.05 else 1)")
fi
[ "$NEED_SCORE" = "1" ] && python3 tools/score.py "$MUSIC" "$DUR"
mkdir -p output

# Points derived from the narration duration.
FADE_OUT_START=$(python3 -c "print(max(0.0, $DUR - 0.8))")
MUSIC_FADE_OUT=$(python3 -c "print(max(0.0, $DUR - 3.9))")

python3 tools/render.py --duration "$DUR" --out - \
| "$FF" -y -hide_banner -loglevel error \
    -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - \
    -i "$VO" -i "$MUSIC" \
    -filter_complex "\
      [1:a]aformat=sample_rates=48000:channel_layouts=stereo,\
           highpass=f=75,acompressor=threshold=-16dB:ratio=2.6:attack=6:release=180,\
           alimiter=limit=0.94,volume=1.9[vo0];\
      [vo0]asplit=2[vo][vokey];\
      [2:a]aformat=sample_rates=48000:channel_layouts=stereo,\
           volume=0.34,afade=t=in:st=0:d=2.2,afade=t=out:st=${MUSIC_FADE_OUT}:d=3.9[mu];\
      [mu][vokey]sidechaincompress=threshold=0.05:ratio=12:attack=40:release=700:makeup=1[duck];\
      [vo][duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,\
           loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.97[aout];\
      [0:v]fade=t=in:st=0:d=0.5,fade=t=out:st=${FADE_OUT_START}:d=0.8,\
           vignette=angle=PI/4.5,format=yuv420p[vout]" \
    -map "[vout]" -map "[aout]" \
    -c:v libx264 -profile:v high -level 4.2 -preset fast -crf 21 \
    -pix_fmt yuv420p -x264-params "keyint=60:min-keyint=30:scenecut=0" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 192k -ar 48000 \
    -t "$DUR" -movflags +faststart \
    "$OUT"

echo "done -> $OUT"
ls -lh "$OUT"
