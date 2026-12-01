#!/usr/bin/env bash
# build.sh — renders the full Hanuman vertical story video (1080x1920, 30fps).
#
#   raw RGB frames (python) | ffmpeg  ->  H.264 + AAC 1080x1920 30fps
#
# Voiceover is delayed by 1.60s (so the opening title lockup breathes over the
# tanpura intro) and padded at the tail so the background score plays smoothly
# under the end card before fading out.
set -euo pipefail

cd "$(dirname "$0")"

FF=${FF:-/usr/local/lib/python3.11/dist-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2}
VO="ElevenLabs_audio_elevenlabs-v4_एक ऐसा बालक, जि_2026-12-01T10_33_04.mp3"
MUSIC="build/music_hanuman.wav"
OUT="output/Hanuman_Shakti_Video_1080x1920.mp4"

mkdir -p build output
[ -f "$MUSIC" ] || python3 tools/score.py "$MUSIC"

python3 tools/render.py --out - \
| "$FF" -y -hide_banner -loglevel error \
    -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - \
    -i "$VO" -i "$MUSIC" \
    -filter_complex "\
      [1:a]aformat=sample_rates=48000:channel_layouts=stereo,\
           highpass=f=75,acompressor=threshold=-16dB:ratio=2.6:attack=6:release=180,\
           alimiter=limit=0.94,volume=1.9,\
           adelay=1600|1600,apad=whole_dur=221.50[vo0];\
      [vo0]asplit=2[vo][vokey];\
      [2:a]aformat=sample_rates=48000:channel_layouts=stereo,\
           volume=0.34,afade=t=in:st=0:d=1.8,afade=t=out:st=217.8:d=3.7[mu];\
      [mu][vokey]sidechaincompress=threshold=0.05:ratio=12:attack=40:release=700:makeup=1[duck];\
      [vo][duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,\
           loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.97[aout];\
      [0:v]fade=t=in:st=0:d=0.45,fade=t=out:st=220.55:d=0.95,format=yuv420p[vout]" \
    -map "[vout]" -map "[aout]" \
    -c:v libx264 -profile:v high -level 4.2 -preset fast -crf 22 \
    -maxrate 2800k -bufsize 5600k \
    -pix_fmt yuv420p -x264-params "keyint=60:min-keyint=30:scenecut=0" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 192k -ar 48000 \
    -t 221.50 -movflags +faststart \
    "$OUT"

echo "done -> $OUT"
ls -lh "$OUT"
