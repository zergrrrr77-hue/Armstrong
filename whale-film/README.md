# 별을 건너는 고래 (The Whale That Crossed the Stars)

64초 · 1920x804 · 24fps · 스테레오. 외부 영상/이미지/음원 없이 전부 코드로 만든 단편.

| 파일 | 역할 |
|---|---|
| `models.py` | 고래·배·아이를 SDF로 조각해 메시로 변환 |
| `film.cpp` | 전용 렌더러: FFT 바다, 반사/굴절, 은하수, 입자, 볼류메트릭 구름, 카메라 연출 |
| `titles.py` | 제목·엔딩 문구 (나눔명조 필요: `apt install fonts-nanum`) |
| `music.py` | 72BPM 음악과 효과음 합성 |
| `render.sh` | 위 과정을 한 번에 실행 → `whale.mp4` |

실행: `pip install numpy scipy scikit-image pillow` 후 `./render.sh` (g++, ffmpeg 필요. 4코어에서 약 20분)

문구는 `titles.py`, 장면별 카메라·타이밍은 `film.cpp`의 `setup()`에서 바꾼다.
