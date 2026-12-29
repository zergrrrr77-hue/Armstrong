# 환경 제작

Ashen Edge 전투장(`games/ashen-edge/public/assets/arena/`)을 다시 만드는 스크립트입니다.

| 파일 | 하는 일 |
|---|---|
| `polyhaven.py` | Poly Haven(CC0) 텍스처, 모델, HDRI 다운로드 |
| `kit.py` | 돌 블록, 벽, 첨두아치, 기둥, 주두, 창살, 고목을 만드는 numpy 키트 |
| `build_arena.py` | 지형, 판석, 폐허 배치, 스캔 모델 감량, 정점 AO → `arena_raw.glb`, `layout.json`, `height.bin` |
| `build_sky.py` | HDRI를 LDR 하늘로 접고 산맥 파노라마를 그림 |
| `pack.mjs` | 텍스처 보정(WebP), GLB 양자화와 meshopt 압축 |
| `build.sh` | 위 단계를 차례로 실행 |

준비: Python 3.13에 `bpy`(5.3.1)와 numpy, Node에 `sharp @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer`.

```sh
BPY=/경로/python TOOLS=/node_modules가/있는/폴더 ./build.sh /작업/폴더
```

- 다운로드를 빼면 약 3분 걸립니다. 하늘은 작업 폴더의 `out/sky.png`가 있으면 건너뜁니다.
- 좌표는 three.js 기준(Y 위, m)이고 난수 씨앗이 고정돼 있습니다. 부재를 추가하면 그 뒤의 난수가 밀려 돌 모양이 조금 달라집니다.
- 메시 이름은 `재질_구역_cast|flat`입니다. 게임은 이 이름으로 재질과 그림자 여부를 정합니다.
- 해 방향은 `build_sky.py`(고도 10도)와 게임의 `src/view/arena/atmosphere.ts` `SUN`을 함께 바꿔야 합니다.
