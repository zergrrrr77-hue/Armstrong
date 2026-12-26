#!/bin/bash
# 사용: ./render.sh [작업폴더]   완성본: ./blackhole.mp4
set -euo pipefail
cd "$(dirname "$0")"; W=${1:-$(mktemp -d)}; mkdir -p "$W/f"; J=$(nproc)
python3 titles.py "$W"; python3 music.py "$W/music.wav"
g++ -O3 -march=native -ffast-math -std=c++20 bh.cpp -o "$W/bh"
pids=(); for ((i=0;i<J;i++)); do "$W/bh" "$W" "$W/f" $i 612 $J 1 & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done
ffmpeg -y -loglevel error -framerate 30 -i "$W/f/%05d.ppm" -i "$W/music.wav" -c:v libx264 -preset slow -crf 20 -maxrate 30M -bufsize 60M -pix_fmt yuv420p \
  -vf "scale=out_color_matrix=bt709:out_range=tv" -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -movflags +faststart -frames:v 612 blackhole.mp4
echo "완성: $PWD/blackhole.mp4"
