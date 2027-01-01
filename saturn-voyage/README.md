# 토성 항해 — 홀로 떠난 여행자의 기록

60초, 1920x1080, 24fps 1인칭 우주 영상. 화면과 소리를 모두 코드로 만듭니다.

| 파일 | 역할 |
|---|---|
| `render.ispc` / `build.sh` | 토성·고리·구름·엔셀라두스 CPU 렌더러 |
| `scenes.py` | 장면 구성과 카메라 |
| `cockpit.py` | 조종석과 착륙선 모델 (Blender Cycles) |
| `film.py` | 합성, 계기 화면, HUD, 색보정 |
| `audio.py` | 음악과 효과음 합성 |

필요 도구: ispc, g++, Blender 4.0, ffmpeg, Noto CJK 글꼴, Python(numpy, scipy, opencv-python-headless, pillow, OpenEXR).
기본 빌드 대상은 AVX-512이며, 다른 CPU에서는 `ISPC_TARGET=avx2-i32x8 sh build.sh`를 사용합니다.
