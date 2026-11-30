#!/usr/bin/env bash
# build.sh — renders the full vertical Short.
#
#   raw RGB frames (python) | ffmpeg  ->  H.264 + AAC 1080x1920 30fps
#
# The background score is sidechain-ducked under the voiceover, so it drops
# ~11 dB whenever the narration is speaking.
set -euo pipefail

cd "$(dirname "$0")"

FF=${FF:-/usr/local/lib/python3.11/dist-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2}
VO="ElevenLabs_audio_elevenlabs-v4_एक ऐसा योद्धा, _2026-11-30T08_59_12.mp3"
MUSIC="build/music.wav"
OUT="output/Barbarik_Shyam_Short_1080x1920.mp4"

[ -f "$MUSIC" ] || python3 tools/score.py "$MUSIC"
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
           volume=0.34,afade=t=in:st=0:d=2.2,afade=t=out:st=100.4:d=3.9[mu];\
      [mu][vokey]sidechaincompress=threshold=0.05:ratio=12:attack=40:release=700:makeup=1[duck];\
      [vo][duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,\
           loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.97[aout];\
      [0:v]fade=t=out:st=103.50:d=0.80,format=yuv420p[vout]" \
    -map "[vout]" -map "[aout]" \
    -c:v libx264 -profile:v high -level 4.2 -preset fast -crf 21 \
    -pix_fmt yuv420p -x264-params "keyint=60:min-keyint=30:scenecut=0" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 192k -ar 48000 \
    -t 104.30 -movflags +faststart \
    "$OUT"

echo "done -> $OUT"
ls -lh "$OUT"
