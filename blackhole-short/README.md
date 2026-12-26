# 오늘 밤, 하늘이 열렸다 — 블랙홀 쇼츠

20.4초 · 1080x1920(9:16) · 30fps · 무한 반복 연결. 그림과 소리를 전부 코드로 생성.

- `bh.cpp` + `common.h`: 전용 렌더러 (슈바르츠실트 광선 추적, 파괴되는 도시, 그림자, 체적광, 입자)
- `titles.py`: 자막 (나눔명조 필요: `apt install fonts-nanum`)
- `music.py`: 사운드 합성 (100BPM, 잔향이 처음으로 이어짐)
- `render.sh`: 전체 실행 → `blackhole.mp4`

실행: `pip install numpy scipy pillow` 후 `./render.sh` (g++, ffmpeg 필요)

문구는 `titles.py`, 카메라와 장면 타이밍은 `bh.cpp`의 `camAt()`과 `state()`에서 바꾼다.
