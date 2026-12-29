#!/bin/sh
# 화면에 쓰는 글자만 담아 글꼴을 줄인다. 문구를 바꾸면 다시 실행한다.
# 사용: tools/font.sh <Unbounded.ttf와 GothicA1-*.ttf가 있는 폴더> [pyftsubset 경로]
set -e
cd "$(dirname "$0")/.."
P="${2:-pyftsubset}"
"$P" "$1/Unbounded.ttf" --unicodes=U+0020-007E,U+2013 --flavor=woff2 --layout-features='*' --output-file=src/font/display.woff2
for f in Medium:body ExtraBold:bold; do cat index.html src/main.ts src/sim/ride.ts src/sim/tuning.ts | "$P" "$1/GothicA1-${f%:*}.ttf" --text-file=/dev/stdin --unicodes=U+0020-007E,U+2013 --flavor=woff2 --output-file="src/font/${f#*:}.woff2"; done
