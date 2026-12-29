# Ashen Edge 소리

효과음과 음악을 모두 Python으로 합성한다. 외부 녹음이나 샘플은 쓰지 않는다. 사람이 들어 보고 고른 것이 아니라 측정값으로 맞춘 결과이므로, 최종 판단은 귀로 해야 한다.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt    # ffmpeg도 필요하다
.venv/bin/python build.py              # 전부 (약 2분)
.venv/bin/python build.py sfx          # 효과음만, 이름을 적으면 그 소리만 (예: hurt fight1)
node mixtest.mjs /tmp/mix 5331         # 게임 엔진으로 장면을 렌더한다
.venv/bin/python measure.py /tmp/mix   # 음량, 최고점, 음악과의 간섭, 반복 이음매를 잰다
```

결과는 `games/ashen-edge/public/assets/audio/`의 MP3와 `games/ashen-edge/src/audio-manifest.json`이다. 이름마다 seed가 정해져 있어 같은 결과가 다시 나온다.

- `dsp.py` 필터, 금속 공명기, 돌 마당과 수도원 잔향, 음량 측정
- `sfx.py` 효과음. 맨 아래 `SOUNDS` 표가 변주 수, 음량, 잔향을 정한다. 소리의 우선순위는 여기서 고친다.
- `instruments.py` 현악, 금관, 합창, 하프, 북, 종
- `music.py` 라단조 주제 하나로 만든 다섯 곡. 음악에는 쇳소리를 쓰지 않는다. 쇳소리는 패링의 몫이다.
- 듣기: 개발 서버의 `/dev/audio.html`

반복 곡은 앞뒤에 0.25초씩 이어지는 내용을 덧붙여 MP3로 만든다. 디코더가 앞에 넣는 빈 구간의 길이가 달라도 반복 시작과 끝이 똑같이 밀리므로 이음매가 생기지 않는다.
