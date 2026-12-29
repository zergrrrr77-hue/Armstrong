# Blue Room 소리

파도, 효과음, 음악을 모두 Python으로 합성한다. 외부 녹음이나 샘플은 쓰지 않는다. **사람이 들어 보고 고른 것이 아니라 측정값으로 맞춘 결과이므로 최종 판단은 귀로 해야 한다.**

`../audio`의 `dsp.py`와 가상환경을 함께 쓴다. ffmpeg와 `games/blue-room`의 `npm install`이 필요하다.

```sh
(cd ../audio && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt)   # 처음 한 번
P=../audio/.venv/bin/python
$P build.py                    # 전부 (약 1분 30초)
$P build.py beds lip dawn      # 묶음(beds, cues, music)이나 이름을 골라서
$P tune.py                     # 악기 음정 검사
node render.mjs /tmp/surf      # 게임 엔진으로 장면을 렌더 (포트 5362)
$P measure.py /tmp/surf --plot # 음량, 최고점, 스펙트럼, 이음매. 그림도 같은 폴더에 남는다
```

결과는 `games/blue-room/public/assets/audio/`의 MP3와 `games/blue-room/src/audio-manifest.json`이다. 이름마다 seed가 정해져 있어 같은 결과가 다시 나온다.

- `water.py` 연속음과 효과음. 맨 아래 `BEDS`, `CUES` 표의 숫자가 섞였을 때의 음량(LUFS)이다. 균형은 여기서 고친다.
- `band.py` 악기, 드럼, 공간과 메아리
- `score.py` 선율 하나로 만든 세 장소의 곡. 각 곡의 끝에 있는 `T.mix`가 악기별 음량과 잔향을 정한다.
- 듣기: `games/blue-room`에서 `npx vite --port 5362`를 켜고 `/dev/audio.html`

## 약속

- 반복 곡과 연속음은 원형 버퍼에 렌더하고 앞뒤에 0.25초를 덧붙인다. 디코더가 앞에 넣는 빈 구간이 달라도 반복 시작과 끝이 똑같이 밀린다.
- `flow`는 8마디로 `ride`(16마디)의 앞뒤 절반에 모두 얹힌다. 그래서 5음 음계와 리듬만 쓴다. 두 길이의 비가 정확히 2여야 박자가 어긋나지 않는다.
- 음이 있는 효과음(`start`, `score`, `best`, `result`)은 F장조로 만들고 엔진이 곡의 조로 옮긴다.
- 지금 장소의 곡 가운데 세 개까지만 풀어 둔다. 곡을 늘리면 `render.mjs`가 찍는 메모리가 45MB를 넘지 않는지 확인한다.
