# Ashen Edge

PC 웹브라우저용 3인칭 검술 보스전. 석양의 폐수도원에서 갑옷 기사와 일대일로 싸웁니다. 난이도 세 가지, 보스 2단계, 키보드와 마우스 및 게임패드를 지원합니다.

```bash
npm install
npm run dev       # 개발 서버
npm test          # 전투 규칙, 판정 거리, 난이도 검사
npm run balance   # 봇 6종의 승률표
npm run build     # dist/ 정적 파일로 빌드
```

- `src/sim/` 화면과 무관한 전투 시뮬레이션. 수치는 전부 `tuning.ts`에 있습니다.
- `src/view/` 화면. `stage` 카메라와 연출, `post` HDR 후처리, `vfx` 효과, `arena` 전투장, `warrior`/`body`/`poses`/`cloth` 전투원
- `src/input.ts`, `src/audio.ts` 입력과 소리
- `dev/` 전투원, 전투장, 소리 뷰어. 개발 서버에서 `/dev/warriors.html`처럼 엽니다
- `public/assets/*/ASSETS.md` 소재 출처와 라이선스. 다시 만드는 스크립트는 `asset-studio/`에 있습니다
- 플레이 중 F3을 누르면 프레임과 드로우콜이 보입니다
- `tests/bots.ts` 사람의 반응 오차를 흉내 낸 봇

봇 승률은 난이도의 상대적인 순서를 보는 지표입니다. 실제 사람의 승률을 뜻하지 않습니다.
