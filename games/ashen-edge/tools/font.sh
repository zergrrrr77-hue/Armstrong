#!/bin/sh
# 화면에 쓰는 글자만 담아 제목 글꼴을 줄인다. 문구를 바꾸면 다시 실행한다.
# 사용: tools/font.sh <GowunBatang-Bold.ttf> [pyftsubset 경로]
set -e
cd "$(dirname "$0")/.."
cat index.html src/main.ts | "${2:-pyftsubset}" "$1" --text-file=/dev/stdin --unicodes=U+0020-007E --flavor=woff2 --layout-features='*' --output-file=src/font/title.woff2
