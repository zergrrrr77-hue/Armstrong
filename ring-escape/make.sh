#!/bin/bash
# Ring Escape: builds everything and writes ring_escape.mp4.   usage: ./make.sh [seed] [workdir]
# needs g++ (OpenMP), ffmpeg, python3 with numpy scipy pillow, and the Inter Display font
set -euo pipefail
SEED=${1:-337078}; W=${2:-./build}; PY=${PY:-python3}; cd "$(dirname "$0")"; mkdir -p "$W/t"
g++ -O3 -march=native -ffast-math -fopenmp escape.cpp -o "$W/escape"
$PY text.py "$W/t"; "$W/escape" events "$SEED" "$W/ev.txt"; $PY sound.py "$W/ev.txt" "$W/a.wav"
"$W/escape" render "$SEED" "$W/t" 0 99999 | ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 60 -i - -i "$W/a.wav" \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset fast -crf 15 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 256k -movflags +faststart "$W/ring_escape.mp4"
echo "done: $W/ring_escape.mp4"
