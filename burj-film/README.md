# 부르즈 할리파 시공 타임랩스

땅파기부터 개장까지를 30초로 보여주는 세로 영상(1080×1920, 24fps). 모델, 재질, 카메라, 조명은 블렌더 파이썬(bpy) 코드로, 음악과 효과음은 numpy로 만든다. 외부 소재는 폰트(IBM Plex Sans KR)뿐이다.

## 실행

Python 3.13, Node 18+, Playwright(Chromium), ffmpeg가 필요하다.

```sh
pip install bpy==5.3.1 numpy shapely
npm install
python audio.py                              # soundtrack.wav
python render.py                             # frames/ (중단되면 같은 명령으로 이어서)
node post.mjs                                # 자막·색 보정·인코딩 → burj.mp4

python render.py --still 12,25 --pct 40 --out 폴더           # 정지 화면 확인
python render.py --pct 25 --spp 5 --step 4 --out 폴더        # 빠른 움직임 확인
node post.mjs 폴더 preview.mp4
```

## 파일

| 파일 | 내용 |
|---|---|
| `scene.py` | 건물·크레인·현장·도시 모델, 재질, 하늘, 시공 진행표, 카메라 |
| `render.py` | Cycles 프레임 렌더 |
| `post.html`, `post.mjs` | 빛 번짐, 색 보정, 자막, 인코딩 |
| `audio.py` | 음악과 현장음 |
| `heights.json` | 자막에 쓰는 프레임별 높이. 진행표(`floors`, `height`)를 바꾸면 다시 만든다 |

## 사실과 연출

- 자료로 확인: 2004년 1월 착공, 말뚝 194개, 기초판 두께 3.7m, 2007년 7월 141층에서 세계 최고 높이, 첨탑 강재 4,000톤 이상(내부 조립 후 인상), 2009년 1월 최고 높이 도달, 2010년 1월 4일 개장, 828m.
- 연출: 그 사이의 날짜와 높이는 보간한 값이다. 건물 형태, 층수(골조 160개 층), 구덩이 깊이, 장비 크기, 주변 도시는 단순화했다.
