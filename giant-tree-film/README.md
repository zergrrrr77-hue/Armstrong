# 제너럴 셔먼 — 거목 시네마틱 (82초, 1080p/24fps)

![poster](poster.jpg)

외부 영상·음원·텍스처 없이 코드로만 만든 영상. Blender Cycles 키프레임 → 깊이 재투영 보간 → 볼류메트릭 안개/빛내림 합성.

```bash
pip install bpy numpy scipy pillow OpenEXR            # ffmpeg, gcc 필요
gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC fx.c -o fx.so -lm
export FXLIB=$PWD/fx.so FONTS=/path/to/fonts          # NanumMyeongjo-Regular/ExtraBold.ttf, CormorantGaramond[wght].ttf (Google Fonts, OFL)
python3 render.py keys all 1280x720 6 all             # 숲 7개 숏 (4코어 기준 1시간 반 안팎)
python3 seed.py keys 1280x720 12 all                  # 씨앗 숏
python3 score.py score.wav                            # 음악
bash final.sh keys score.wav out.mp4                  # 합성
```

- `shots.py` 카메라·조명·안개, `timeline.py` 편집·자막, `scene.py` 나무와 숲, `look.py` 색보정, `score.py` 음악
- 수치 출처: 미국 국립공원관리청(NPS) — 높이 83.8 m, 지면 둘레 31.1 m, 줄기 부피 1,487 m³, 나이 약 2,200년
