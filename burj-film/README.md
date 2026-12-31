# 부르즈 할리파 시공 타임랩스

땅파기부터 개장까지를 60초로 보여주는 세로 영상(1440×2560, 24fps, 1,440프레임). 타워가 올라가는 전경 5컷 사이에 땅파기, 말뚝, 기초판, 작업층 타설, 자재 인양, 유리 시공, 첨탑 용접 근접 7컷이 들어간다. 모델, 재질, 카메라, 조명은 블렌더 파이썬(bpy) 코드로, 음악과 효과음은 numpy로 만든다. 외부 소재는 폰트(IBM Plex Sans KR)뿐이다.

## 실행

Python 3.13, Node 18+, Playwright(Chromium), ffmpeg가 필요하다.

```sh
pip install bpy==5.3.1 numpy shapely
npm install
python timeline.py                           # timeline.json (편집표나 진행표를 바꿨을 때만)
python audio.py                              # soundtrack.wav
python render.py                             # frames/ (중단되면 같은 명령으로 이어서)
node post.mjs                                # 자막·색 보정·인코딩 → burj.mp4 (화질은 CRF=18 환경 변수로 조절)

python render.py --still 12,25 --pct 40 --out 폴더           # 정지 화면 확인
python render.py --pct 25 --spp 5 --step 4 --out 폴더        # 빠른 움직임 확인
node post.mjs 폴더 preview.mp4
python render.py --range 541,661                             # 541~660번 프레임만
```

본 렌더링은 CPU 4코어에서 프레임당 약 1~4분, 전체는 며칠이 걸린다. 이미 있는 프레임은 건너뛴다.

저장소의 `burj.mp4`는 GitHub의 100MB 한도에 맞춰 약 12.7Mbps(2패스)로 압축한 것이다. `node post.mjs`를 그대로 돌리면 약 33Mbps, 250MB짜리 원본 화질판이 나온다.

## 파일

| 파일 | 내용 |
|---|---|
| `scene.py` | 건물·크레인·현장·도시 모델, 재질, 하늘, 시공 진행표, 카메라 |
| `shots.py` | 60초 편집표, 근접 컷 세트, 전경의 작업층·첨탑 인양 연출 |
| `machines.py`, `detail.py` | 장비, 작업자, 철근·거푸집 등 세부 부품 |
| `render.py` | Cycles 프레임 렌더 |
| `post.html`, `post.mjs` | 빛 번짐, 색 보정, 자막, 인코딩 |
| `audio.py` | 음악과 현장음 |
| `timeline.py`, `timeline.json` | 프레임별 컷·시각·높이. 자막과 소리가 이 값을 쓴다 |

## 사실과 연출

- 자료로 확인: 2004년 1월 착공, 말뚝 194개, 기초판 두께 3.7m, 2007년 7월 141층에서 세계 최고 높이, 첨탑 강재 4,000톤 이상(내부 조립 후 인상), 2009년 1월 최고 높이 도달, 2010년 1월 4일 개장, 828m.
- 연출: 그 사이의 날짜와 높이는 보간한 값이다. 건물 형태, 층수(골조 160개 층), 구덩이 깊이, 장비 크기, 주변 도시는 단순화했다.
