#!/usr/bin/env bash
# build.sh — renders the full vertical Short.
#
#   python frames (render.py)  ->  ffmpeg: libass text burn + H.264/AAC 1080x1920@30
#
#   tools/align.py  measures the pauses in the VO and writes build/timeline.json
#   tools/score.py  synthesises the drone score
#   tools/subs.py   writes build/overlay.ass (title, header, captions, CTA)
#
# The score is side-chain ducked ~11 dB under the narration.
set -euo pipefail

cd "$(dirname "$0")"

FF=${FF:-$(python3 -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")}
VO="ElevenLabs_audio_elevenlabs-v4_एक ऐसा योद्धा, _2026-12-01T03_37_32.mp3"
MUSIC="build/music.wav"
OUT="output/Karna_Vachan_Aur_Swabhiman_1080x1920.mp4"

mkdir -p build output

[ -f build/timeline.json ] || python3 tools/align.py
[ -f "$MUSIC" ] || python3 tools/score.py 90.6
python3 tools/overlays.py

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
           volume=0.26,afade=t=in:st=0:d=2.2,afade=t=out:st=86.6:d=3.4[mu];\
      [mu][vokey]sidechaincompress=threshold=0.05:ratio=12:attack=40:release=700:makeup=1[duck];\
      [vo][duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,\
           loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.97[aout];\
      [0:v]noise=alls=3:allf=t,format=yuv420p[vout]" \
    -map "[vout]" -map "[aout]" \
    -c:v libx264 -profile:v high -level 4.2 -preset medium -crf 23 \
    -pix_fmt yuv420p -x264-params "keyint=60:min-keyint=30:scenecut=0" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 192k -ar 48000 \
    -t 90.10 -movflags +faststart \
    "$OUT"

echo "done -> $OUT"
ls -lh "$OUT"
