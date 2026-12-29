# 소리 출처와 라이선스

이 폴더의 MP3 51개는 모두 이 저장소의 `asset-studio/surf-audio/`가 Python으로 합성한 자체 제작물이다. 외부 녹음, 샘플, 음원 라이브러리, 생성 AI 음원은 쓰지 않았고 세 테마의 선율과 화성도 새로 썼다. 따라서 따로 표기할 제3자 저작권이 없다.

- `bed_*`: 게임 상태에 따라 세기가 바뀌는 연속음
- `music_<장소>_<상태>`: dawn(라장조, 96박), noon(가 믹솔리디안, 116박), night(바단조, 108박)
- 나머지: 효과음. 숫자는 변주 번호이며 `score_1`은 한 옥타브 높은 녹음이다.

제작 도구: numpy, scipy, numba(BSD), ffmpeg와 LAME(MP3 부호화). 다시 만드는 방법은 `asset-studio/surf-audio/README.md`에 있다.
