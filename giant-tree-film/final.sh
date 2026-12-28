#!/bin/bash
# bash final.sh KEYS SCORE.wav OUT.mp4   (환경변수 FXLIB, FONTS)
set -e; K=$1; W=$2; O=$3; T=$(mktemp -d "${TMPDIR:-/tmp}/seg.XXXX"); N=$(python3 -c "from timeline import *;print(int(TOTAL*24))")
for a in $(seq 0 82 $((N-1))); do b=$((a+82)); [ $b -gt $N ] && b=$N; printf '%s %s\n' $a $b; done | OMP_NUM_THREADS=1 xargs -P 4 -L 1 bash -c 'python3 compose.py '"$K $T"'/$(printf %05d $0).mp4 $0 $1 1920 1080 >/dev/null'
for f in $T/*.mp4; do echo "file '$f'"; done > $T/list.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $T/list.txt -i $W -map 0:v -map 1:a -c:v libx264 -preset slow -crf 17 -maxrate 24M -bufsize 48M -pix_fmt yuv420p -af "volume=2.5dB,alimiter=limit=0.89:level=false" -c:a aac -b:a 256k -movflags +faststart -shortest $O; echo "$T"; echo FINALDONE
