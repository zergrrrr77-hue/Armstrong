#!/bin/bash
# 사용: ./render.sh [작업폴더]   완성본: ./whale.mp4
set -euo pipefail
cd "$(dirname "$0")"; W=${1:-$(mktemp -d)}; mkdir -p "$W/f"; J=$(nproc)
python3 models.py "$W"; python3 titles.py "$W"; python3 music.py "$W/music.wav"
g++ -O3 -march=native -ffast-math -fopenmp -std=c++20 film.cpp -o "$W/film"
"$W/film" "$W" "$W/f" -1 0 1 1   # 하늘 캐시
pids=(); for ((i=0;i<J;i++)); do OMP_NUM_THREADS=1 "$W/film" "$W" "$W/f" $i 1536 $J 1 & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done
ffmpeg -y -loglevel error -framerate 24 -i "$W/f/%05d.ppm" -i "$W/music.wav" -c:v libx264 -preset slow -crf 21.5 -pix_fmt yuv420p \
  -vf "scale=out_color_matrix=bt709:out_range=tv" -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -movflags +faststart -shortest whale.mp4
echo "완성: $PWD/whale.mp4"
