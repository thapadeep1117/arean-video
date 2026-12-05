#!/usr/bin/env bash
# build.sh — renders the full vertical Short.
#
#   raw RGB frames (python) | ffmpeg  ->  H.264 + AAC 1080x1920 30fps
#
# The background score is sidechain-ducked under the voiceover, so it drops
# whenever the narration is speaking. Output duration matches the MP3 exactly.
#
# CRF/VBV note: at 241 s the CRF 21 master is ~256 MB which exceeds GitHub's
# 100 MB per-file push limit, so the committed encode uses CRF 28 -preset slow
# behind a 2850k VBV ceiling (~90 MB). Same 1080x1920/30fps/H.264/AAC-192k/
# loudnorm -14 LUFS/faststart spec otherwise.
set -euo pipefail

cd "$(dirname "$0")"

FF=${FF:-$(python3 -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")}
VO="Hanuman_chalisa.mp3"
MUSIC="build/music.wav"
OUT="output/Hanuman_Chalisa_1080x1920.mp4"

# exact decoded duration of the VO (see tools/analyze_audio.py)
DUR=240.88
MUSIC_FADE_OUT=236.98   # DUR - 3.9
VIDEO_FADE_OUT=240.08   # DUR - 0.80

[ -f "$MUSIC" ] || python3 tools/score.py "$MUSIC" 245.0
mkdir -p output

python3 tools/render.py --out - \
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
      [0:v]fade=t=out:st=${VIDEO_FADE_OUT}:d=0.80,format=yuv420p[vout]" \
    -map "[vout]" -map "[aout]" \
    -c:v libx264 -profile:v high -level 4.2 -preset slow -crf 28 \
    -maxrate 2850k -bufsize 5700k \
    -pix_fmt yuv420p -x264-params "keyint=60:min-keyint=30:scenecut=0" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 192k -ar 48000 \
    -t ${DUR} -movflags +faststart \
    "$OUT"

echo "done -> $OUT"
ls -lh "$OUT"
