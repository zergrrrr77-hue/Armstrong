#!/bin/bash
# Builds the short with one of its two scores.   usage: ./make.sh [workdir] [funk|bach]
# needs g++ (OpenMP), ffmpeg, python3 with numpy scipy pillow.   Outputs: dont_wake_the_dead.mp4 (full score), dont_wake_the_dead_sfx.mp4 (effects only)
set -euo pipefail
W=${1:-./build}; SCORE=${2:-funk}; PY=${PY:-python3}; J=4; N=1953; cd "$(dirname "$0")"; mkdir -p "$W/t"; W=$(cd "$W"; pwd)
g++ -O3 -march=native -ffast-math -fopenmp dead.cpp -o "$W/dead"; $PY text.py "$W/t"; "$W/dead" events "$W/ev.txt"; $PY sound.py "$W/ev.txt" "$W/full.wav" "$W/sfx.wav" "$SCORE" "$W/notes.txt"
if [ "$SCORE" = bach ]; then export NOTES="$W/notes.txt"; fi   # the melody plays the pipe organ
pids=(); : > "$W/list.txt"
for ((i=0;i<J;i++)); do echo "file 'seg$i.mp4'" >> "$W/list.txt"
  (set -o pipefail; OMP_NUM_THREADS=1 "$W/dead" render "$W/t" $((N*i/J)) $((N*(i+1)/J)) | ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 60 -i - -threads 1 \
    -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset fast -crf 16 -colorspace bt709 -color_primaries bt709 -color_trc bt709 "$W/seg$i.mp4") & pids+=($!); done
for p in "${pids[@]}"; do wait "$p"; done
for v in "full:dont_wake_the_dead" "sfx:dont_wake_the_dead_sfx"; do ffmpeg -y -loglevel error -f concat -safe 0 -i "$W/list.txt" -i "$W/${v%%:*}.wav" -map 0:v -map 1:a -c:v copy -af volume=-1.5dB -c:a aac -b:a 256k -movflags +faststart "$W/${v##*:}.mp4"; done
echo done
