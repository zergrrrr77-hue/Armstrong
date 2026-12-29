# Ashen Edge

3인칭 검술 보스전. 지금은 **관문 1(손맛 검증)용 회색 버전**이며 그래픽은 임시입니다.

```bash
npm install
npm run dev       # 개발 서버
npm test          # 전투 규칙, 판정 거리, 난이도 검사
npm run balance   # 봇 6종의 승률표
npm run single    # dist/ashen-edge.html 파일 하나로 빌드
```

- `src/sim/` 화면과 무관한 전투 시뮬레이션. 수치는 전부 `tuning.ts`에 있습니다.
- `src/view/` 포즈와 IK로 움직이는 인체, 카메라, 효과
- `src/input.ts`, `src/audio.ts` 입력과 합성 효과음
- `tests/bots.ts` 사람의 반응 오차를 흉내 낸 봇

봇 승률은 난이도의 상대적인 순서를 보는 지표입니다. 실제 사람의 승률을 뜻하지 않습니다.
