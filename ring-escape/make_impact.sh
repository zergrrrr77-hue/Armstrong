#!/bin/bash
# Part 2, EVERY HIT GETS HARDER: builds everything and writes every_hit_gets_harder.mp4.   usage: ./make_impact.sh [seed] [workdir]
# needs g++ (OpenMP), ffmpeg, python3 with numpy scipy pillow, and the Inter Display font
set -euo pipefail
SEED=${1:-101057}; W=${2:-./build2}; PY=${PY:-python3}; J=4; cd "$(dirname "$0")"; mkdir -p "$W/t"; W=$(cd "$W"; pwd)
g++ -O3 -march=native -ffast-math -fopenmp impact.cpp -o "$W/impact"; $PY text.py "$W/t" 2; "$W/impact" events "$SEED" "$W/ev.txt"; $PY impact_sound.py "$W/ev.txt" "$W/a.wav"
N=$("$W/impact" info "$SEED" | cut -d' ' -f1); pids=(); : > "$W/list.txt"
for ((i=0;i<J;i++)); do echo "file 'seg$i.mp4'" >> "$W/list.txt"
  (set -o pipefail; OMP_NUM_THREADS=1 "$W/impact" render "$SEED" "$W/t" $((N*i/J)) $((N*(i+1)/J)) | ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 60 -i - -threads 1 \
    -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset fast -crf 16 -colorspace bt709 -color_primaries bt709 -color_trc bt709 "$W/seg$i.mp4") & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done
ffmpeg -y -loglevel error -f concat -safe 0 -i "$W/list.txt" -i "$W/a.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -movflags +faststart "$W/every_hit_gets_harder.mp4"
echo "done: $W/every_hit_gets_harder.mp4"
