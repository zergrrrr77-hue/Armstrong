#!/bin/bash
# 필요: pip install bpy numpy scipy pillow, ffmpeg, 나눔명조 글꼴.  중단돼도 다시 실행하면 이어서 그립니다.
set -e; cd "$(dirname "$0")"; O=${1:-out}; mkdir -p "$O"
python3 scene.py "$O/png" 720 1280 20 0-360
python3 post.py "$O/png" "$O/ppm" 0-360
python3 music.py "$O/music.wav"
ffmpeg -y -loglevel error -framerate 24 -i "$O/ppm/%05d.ppm" -i "$O/music.wav" -c:v libx264 -preset slow -crf 17 -maxrate 25M -bufsize 50M -pix_fmt yuv420p -vf "scale=out_color_matrix=bt709:out_range=tv" -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -movflags +faststart -frames:v 360 clockwork.mp4
