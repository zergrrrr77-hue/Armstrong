#!/bin/sh
# 전체 다시 만들기: build.sh <작업 폴더>. BPY(파이썬), TOOLS(node_modules가 있는 폴더) 환경 변수를 쓴다.
set -e; H=$(cd "$(dirname "$0")" && pwd); W=$1; OUT=${2:-$H/../../games/ashen-edge/public/assets/arena}
python3 "$H/polyhaven.py" tex "$W/tex" 2k Diffuse,nor_gl,arm rock_boulder_dry rock_08 burned_ground_01 castle_wall_slates
python3 "$H/polyhaven.py" tex "$W/tex" 1k Diffuse,nor_gl,arm bark_brown_02 rusty_metal_02
python3 "$H/polyhaven.py" model "$W/model" 1k gothic_statue namaqualand_boulder_03 dead_tree_trunk_02 large_iron_gate
python3 "$H/polyhaven.py" hdri "$W/hdr" 4k industrial_sunset_puresky
[ -f "$W/out/sky.png" ] || { mkdir -p "$W/out"; "$BPY" "$H/build_sky.py" "$W/hdr/industrial_sunset_puresky_4k.hdr" "$W/out"; }
"$BPY" "$H/build_arena.py" "$W/model" "$W/out"
node "$H/pack.mjs" "$W" "$W/out" "$OUT"
