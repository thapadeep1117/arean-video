#!/usr/bin/env bash
# build.sh — renders the full vertical Short.
#
#   1. probe the voiceover MP3 (exact duration, speech span, pauses)
#   2. generate the ambient score for exactly that duration
#   3. raw RGB frames (python) | ffmpeg -> H.264 + AAC 1080x1920 30fps
#
# The background score is sidechain-ducked under the voiceover, so it drops
# ~11 dB whenever the narration is speaking. Loudness: loudnorm I=-14 LUFS.
set -euo pipefail

cd "$(dirname "$0")"

PY=${PY:-python3}
FF=${FF:-$("$PY" -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')}
VO=${VO:-$(ls -1 ElevenLabs_audio_*.mp3 | head -n 1)}
STORY=${STORY:-Rudra_Tandav}
OUT=${OUT:-output/${STORY}_1080x1920.mp4}
MUSIC=build/music.wav

# 1. probe the voiceover — the video length is taken from this file
"$PY" tools/probe_vo.py "$VO"
DUR=$("$PY" -c "import sys; sys.path.insert(0,'tools'); import timeline as T; print(f'{T.DURATION:.6f}')")
AUDIO_DUR=$("$PY" -c "import json; print(json.load(open('tools/vo_timing.json'))['duration'])")
echo "voiceover ${AUDIO_DUR}s -> video ${DUR}s (whole frames @30fps)"

# 2. ambient score, exactly as long as the picture
mkdir -p build
"$PY" tools/score.py "$MUSIC" "$DUR"

mkdir -p output
FADE_OUT_ST=$(awk -v d="$DUR" 'BEGIN{printf "%.4f", d-0.80}')
MUSIC_FADE_ST=$(awk -v d="$DUR" 'BEGIN{printf "%.4f", d-4.00}')

# 3. picture + voice + score -> H.264 / AAC
"$PY" tools/render.py --out - \
| "$FF" -y -hide_banner -loglevel error \
    -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - \
    -i "$VO" -i "$MUSIC" \
    -filter_complex "\
      [1:a]aformat=sample_rates=48000:channel_layouts=stereo,\
           apad,highpass=f=75,acompressor=threshold=-16dB:ratio=2.6:attack=6:release=180,\
           alimiter=limit=0.94,volume=1.9[vo0];\
      [vo0]asplit=2[vo][vokey];\
      [2:a]aformat=sample_rates=48000:channel_layouts=stereo,\
           volume=0.34,afade=t=in:st=0:d=2.2,afade=t=out:st=${MUSIC_FADE_ST}:d=3.9[mu];\
      [mu][vokey]sidechaincompress=threshold=0.05:ratio=12:attack=40:release=700:makeup=1[duck];\
      [vo][duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,\
           loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.97[aout];\
      [0:v]fade=t=out:st=${FADE_OUT_ST}:d=0.80,format=yuv420p[vout]" \
    -map "[vout]" -map "[aout]" \
    -c:v libx264 -profile:v high -level 4.2 -preset fast -crf 21 \
    -pix_fmt yuv420p -x264-params "keyint=60:min-keyint=30:scenecut=0" \
    -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -c:a aac -b:a 192k -ar 48000 \
    -t "$DUR" -movflags +faststart \
    "$OUT"

echo "done -> $OUT"
ls -lh "$OUT"
