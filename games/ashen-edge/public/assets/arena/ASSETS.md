# 전투장 에셋

외부 에셋은 모두 Poly Haven의 CC0 1.0입니다 (https://polyhaven.com/license). 만드는 방법은 `asset-studio/environments/README.md`에 있습니다.

| 파일 | 원본 | URL | 변경 |
|---|---|---|---|
| `stone_*` | rock_boulder_dry | https://polyhaven.com/a/rock_boulder_dry | 채도·밝기·대비 보정, 넓은 얼룩과 노멀 기울기 제거, WebP |
| `paving_*` | rock_08 | https://polyhaven.com/a/rock_08 | 위와 같음 |
| `ground_*` | burned_ground_01 | https://polyhaven.com/a/burned_ground_01 | 위와 같음 |
| `masonry_*` | castle_wall_slates | https://polyhaven.com/a/castle_wall_slates | 위와 같음, 1K |
| `bark_*` | bark_brown_02 | https://polyhaven.com/a/bark_brown_02 | 숯빛으로 보정, 512 |
| `iron_*` | rusty_metal_02 | https://polyhaven.com/a/rusty_metal_02 | 어둡게 보정, 512 |
| `statue_*`, `arena.glb` 일부 | gothic_statue | https://polyhaven.com/a/gothic_statue | 11k/7k 삼각형으로 감량, 대비 낮춤 |
| `boulder_*`, `arena.glb` 일부 | namaqualand_boulder_03 | https://polyhaven.com/a/namaqualand_boulder_03 | 1.4k 삼각형으로 감량, 채도 낮춤 |
| `log_*`, `arena.glb` 일부 | dead_tree_trunk_02 | https://polyhaven.com/a/dead_tree_trunk_02 | 2.6k 삼각형으로 감량, 어둡게 |
| `arena.glb` 일부 | large_iron_gate | https://polyhaven.com/a/large_iron_gate | 문짝마다 4.2k 삼각형, 재질 교체 |
| `sky.jpg` | industrial_sunset_puresky | https://polyhaven.com/a/industrial_sunset_puresky | 해를 가운데로 돌리고 LDR로 압축, 색은 셰이더에서 다시 입힘 |

직접 만든 것: `arena.glb`의 건축, 판석, 지형, 나무, 화로, 잔해, `mountain.webp`(산맥), `layout.json`(화로와 깃발 위치), `height.bin`(풀 배치용 높이표). 깃발 무늬, 불꽃, 재, 풀은 코드가 만듭니다.
