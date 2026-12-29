# Knowledge

| 문서 | 내용 |
|---|---|
| [combat-and-game-feel.md](combat-and-game-feel.md) | 전투 수치, 카메라, 보스 설계, 품질 체크리스트 |
| [animation-and-rigging.md](animation-and-rigging.md) | SMPL-X와 대안의 라이선스, 모션 데이터, 애니메이션 기법 |
| [rendering-and-assets.md](rendering-and-assets.md) | 웹 렌더링, CC0 에셋, 압축 파이프라인 |

각 문서는 원문에서 확인한 것과 추론을 구분해 적었고, 확인하지 못한 항목을 따로 두었습니다.

## 결정 기록

- **엔진:** Three.js 0.188. 관문 1은 WebGLRenderer로 만들었고, 관문 3에서 WebGPURenderer(미지원 시 WebGL2)로 옮깁니다. 매뉴얼이 아직 실험적이라고 표기하므로 옮길 때 실제 GPU에서 비교합니다.
- **전투 로직 분리:** 시뮬레이션은 화면을 모르며 120Hz 고정 간격으로 돕니다. 덕분에 봇으로 수백 판을 몇 초 만에 검사합니다.
- **판정 거리:** 화면의 칼끝 거리와 맞춥니다. 첫 버전은 보스 판정이 칼보다 0.5~1m 길었고 이를 테스트로 막았습니다.
- **SMPL-X:** 모델 파일(.npz/.pkl)은 공개하거나 게임에 넣을 수 없습니다. 별도의 "SMPL-X Body"는 CC BY 4.0입니다. 기본 경로는 결과물이 CC0인 MPFB이고, SMPL-X는 연구용 폴더에만 둡니다.
