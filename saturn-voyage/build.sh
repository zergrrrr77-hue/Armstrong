#!/bin/sh
# render.ispc -> librender.so
set -e
cd "$(dirname "$0")"
ispc -O3 --opt=fast-math --target=${ISPC_TARGET:-avx512skx-x16} --pic --wno-perf render.ispc -o render.o
g++ -shared -o librender.so render.o && rm render.o
