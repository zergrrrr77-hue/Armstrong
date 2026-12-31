# 700만 년의 걸음

초기 인류에서 현대인까지, 멈추지 않는 한 사람의 걸음으로 보여주는 44초 세로 영상(1080×1920, 30fps).
그림과 소리를 모두 코드로 만든다. 외부 소재는 오픈소스 폰트(Hahmlet, Noto Sans KR)뿐이다.

## 실행

Node 18+, Playwright(Chromium), Python 3 + numpy, ffmpeg가 필요하다.

```sh
npm install
npm run build                        # 음악 합성 → 전체 렌더 → evolution.mp4
node render.mjs --still 6,20,42      # 해당 초의 정지 화면만 stills/에 저장
```

## 파일

| 파일 | 내용 |
|---|---|
| `figure.js` | 뼈대, 걸음걸이, 종별 골격 치수(`SPECIES`)와 두개골 옆모습(`HEAD`) |
| `art.js` | 구름, 산, 나무, 동물, 건물 |
| `film.js` | 장면 8개, 타임라인, 자막(`CAP`, `titles`), 후처리 |
| `audio.py` | 음악, 발소리, 환경음 합성 |
| `render.mjs` | 프레임 렌더와 MP4 인코딩 |

`START`(장면 시작)와 `BAR`(마디)는 `film.js`와 `audio.py`에 같은 값으로 들어 있으니 함께 바꾼다.

## 내용에 대해

연대와 뇌 용량은 널리 쓰이는 대표값이며 학설에 따라 차이가 있다. 사헬란트로푸스의 직립보행은 논쟁 중이라 단정하지 않았다.
인물의 체형, 털, 옷차림은 화석 비율을 참고한 상상 복원이다.
