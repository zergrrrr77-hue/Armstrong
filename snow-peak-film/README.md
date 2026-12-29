# 눈보라 치는 설산 (약 14.6초 · 1920×1080 · 24fps)

사진이나 외부 영상 없이 지형·숲·눈보라·소리를 모두 코드로 만든 단편입니다. `../giant-tree-film` 의 장면·보간·음악 함수를 함께 씁니다.

| 컷 | 시간 | 내용 |
|---|---|---|
| shore | 0–4.8초 | 눈보라 한가운데의 숲 가장자리, 바람에 휘청이는 전나무 |
| forest | 4.4–9.2초 | 나무 위로 떠오르며 폭풍이 갈라지고 거대한 봉우리가 드러남 |
| summit | 8.8–14.6초 | 능선에서 눈이 찢겨 날리는 정상, 흰빛 속으로 사라짐 |

```bash
export SP=/tmp/snow FXLIB=$SP/fx.so ERODE=$SP/erode.so STORM=$SP/storm.so PLUME=$SP/plume.so TERRAIN=$SP/terrain.npz KEYS=$SP/ks OMP_WAIT_POLICY=passive
mkdir -p $SP; F="gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC"
$F ../giant-tree-film/fx.c -o $FXLIB -lm; for n in erode storm plume; do $F $n.c -o $SP/$n.so -lm; done
python3 terrain.py $TERRAIN                                  # 침식 지형
python3 shoot.py $KEYS shore,forest,summit 1280x720 5 all    # 키프레임 (bpy 필요)
python3 sound.py $SP/snow.wav && python3 film.py $SP/v.mp4   # 소리, 1080p 합성
ffmpeg -i $SP/v.mp4 -i $SP/snow.wav -c:v libx264 -crf 17 -c:a aac -b:a 256k -shortest out.mp4
```

`cuts.py` 의 `gust()` 돌풍 곡선 하나가 눈의 속도·안개·나무의 흔들림·카메라 떨림·바람 소리를 함께 움직입니다.
