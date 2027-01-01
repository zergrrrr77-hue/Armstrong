#!/bin/sh
# 전체 제작: 에셋(assets/)이 준비된 상태에서 프레임 렌더 -> 음향 -> MP4
# 사용: sh make.sh <작업폴더>
set -e
cd "$(dirname "$0")"; W=${1:-build}; mkdir -p "$W"
python3 film.py frames "$W/frames" 0 1440
[ "$(ls "$W/frames" | grep -c '^[0-9]*\.png$')" = 1440 ] || { echo "프레임 누락" >&2; exit 1; }
python3 audio.py "$W/audio.wav"
ffmpeg -v error -y -framerate 24 -i "$W/frames/%05d.png" -i "$W/audio.wav" -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 17 -maxrate 24M -bufsize 48M \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 256k -movflags +faststart -t 60 "$W/saturn-voyage.mp4"
echo DONE
