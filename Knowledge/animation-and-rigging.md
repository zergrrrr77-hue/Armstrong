# Character, Rigging, Animation 리서치

- 작성 기준일: 2026-12-29 (UTC). License 문구는 바뀔 수 있으므로 배포 전에 원문을 다시 확인한다.
- 대상: Three.js 기반 desktop browser 3인칭 검술 액션 게임 (parry, dodge, boss fight). 비상업/연구 용도.
- 표기
  - **[출처]**: 링크의 원문(또는 원문 파일)을 직접 읽고 확인
  - **[2차]**: web search 요약이나 제3자 페이지로만 확인. 원문 대조 필요
  - **[추론]**: 작성자의 판단이나 제안
  - **[미확인]**: 확인하지 못함
- 이 문서는 법률 자문이 아니다.

## 0. 요약

1. **SMPL-X model file(`.npz`/`.pkl`)은 public repo commit도, 게임 탑재 배포도 불가.** [출처] ([Model License](https://smpl-x.is.tue.mpg.de/modellicense.html))
2. **Shape blendshape를 뺀 "SMPL-X Body"(mesh + rig + pose blendshape)는 CC BY 4.0**으로 OBJ/animated FBX 등으로 공유 가능. [출처] ([Body License](https://smpl-x.is.tue.mpg.de/bodylicense.html))
3. 권장 route: **KayKit (CC0)** 로 combat prototype 시작, 사실적 인체가 필요해지면 **MPFB (output CC0)** + Blender(bpy) retargeting. SMPL-X는 local 연구 실험용으로만 둔다. [추론]

## 1. SMPL-X v1.1

### 1.1 Download 구성

- 다운로드는 [공식 사이트](https://smpl-x.is.tue.mpg.de/)의 Download 탭이며 **가입(email/password) + Model License와 Body License 각각 동의**가 필요하다. 가입 화면에는 "noncommercial research purposes"로만 제공한다고 적혀 있다. [출처] ([register.php](https://smpl-x.is.tue.mpg.de/register.php))
- Model archive 이름은 `models_smplx_v1_1.zip`이고 `SMPLX_{NEUTRAL,MALE,FEMALE}.{npz,pkl}`이 들어 있다. [2차] ([CLIP-Actor DOWNLOAD.md](https://github.com/kaist-ami/CLIP-Actor/blob/main/datasets/DOWNLOAD.md), [smplx README의 폴더 구조](https://github.com/vchoutas/smplx)). 크기는 약 830MB [2차]. **로그인 뒤의 실제 목록은 [미확인].**
- 사이트 News에 있는 부가 자료: UV map (UV2021/UV2023 OBJ), FLAME 2020 expression 버전, Blender extension add-on, Unity integration. 모두 Download 영역에 있고 Unreal plugin은 GitHub에 있다. [출처] ([사이트](https://smpl-x.is.tue.mpg.de/), [smpl-unreal](https://github.com/PerceivingSystems/smpl-unreal)). Add-on들의 개별 license는 [미확인].
- Python loader `smplx`는 PyPI에 있다 (0.1.28). **Model file은 포함되지 않는다.** [출처] ([PyPI](https://pypi.org/project/smplx/), [README](https://github.com/vchoutas/smplx))

### 1.2 Joint / shape / expression parameter

| 항목 | 값 | 근거 |
|---|---|---|
| Vertex | 10,475 | [출처] [README](https://github.com/vchoutas/smplx) |
| Joint `K` | 54 (body 21 + hand 15×2 + jaw, 양 눈 3) | [출처] [body_models.py](https://github.com/vchoutas/smplx/blob/main/smplx/body_models.py) |
| Root(pelvis) 포함 skeleton | 55 bone | [추론] `NUM_JOINTS`에는 global orient가 빠져 있음 |
| 함수 | `M(θ, β, ψ)`: θ pose, β shape, ψ expression | [출처] [README](https://github.com/vchoutas/smplx) |
| Shape space | 최대 300 (loader에서 `num_betas`로 선택) | [출처] body_models.py `SHAPE_SPACE_DIM` |
| Expression space | 최대 100 (`num_expression_coeffs` 기본 10) | [출처] body_models.py |
| Hand pose | 기본 PCA (`use_pca=True`, `num_pca_comps=6`), `flat_hand_mean=False` | [출처] body_models.py |
| Pose corrective | 486개 (눈 제외 시 468) | [출처] [smpl-unreal README](https://github.com/PerceivingSystems/smpl-unreal) |

주의: SMPL / SMPL+H / SMPL-X의 shape space는 호환되지 않는다. Parameter를 그대로 복사하지 말고 `transfer_model`을 써야 한다. [출처] ([transfer_model](https://github.com/vchoutas/smplx/tree/main/transfer_model))

### 1.3 License 원문 핵심 (Model License)

출처: [modellicense.html](https://smpl-x.is.tue.mpg.de/modellicense.html) [출처]

- 대상: "model, data and software ... including 3D meshes, blend weights, blend shapes, textures, software, scripts, and animations"
- 부여: personal, single-user, non-exclusive, non-transferable, free of charge
- 허용: 자기 컴퓨터에 설치, **non-commercial scientific research / education / artistic projects** 용도 사용, modify와 derivative works 작성
- 금지: commercial, pornographic, military, surveillance 용도. "incorporation in a commercial product, use in a commercial service, or production of other artifacts for commercial purposes". Fake/misleading/defamatory content. 위 용도의 neural network 학습. Reverse engineering
- 제3자 제공: "may not be reproduced, modified and/or made available in any form to any third party without Max-Planck's prior written permission"
- No Distribution: "shall not be copied, shared, distributed, re-sold, ... transferred or sub-licensed in whole or in part" (archive용 copy 1개만 예외)
- 논문에 쓰면 SMPL-X 논문 인용. 독일법 준거
- 상업 문의: 사이트에는 `smpl@max-planck-innovation.de` (Meshcapade 언급 병기), [GitHub LICENSE](https://github.com/vchoutas/smplx/blob/main/LICENSE)에는 `ps-license@tue.mpg.de`. GitHub 사본에는 사이트에 있는 "modify ... derivative works" 허용 항목이 **없다**. 사이트 문구를 우선 확인한다.

### 1.4 SMPL-X Body License (별도)

출처: [bodylicense.html](https://smpl-x.is.tue.mpg.de/bodylicense.html) [출처]

- "SMPL-X Body" = SMPL-X Model에서 **shape blendshape와 그것으로 body를 만드는 도구를 제외**한 부분. 3D mesh, skeleton rig, pose blendshape, dynamic blendshape를 포함
- "can be shared in the form of OBJ file(s), animated FBX file(s), or ... other appropriate 3D file formats"
- **CC BY 4.0**: 적절한 credit, license link, 변경 여부 표시. 승인/보증을 암시하면 안 됨
- Media project credit 예: "SMPL-X Body was used for character animation courtesy of the Max Planck Institute for Intelligent Systems." 논문이면 인용도 필요

### 1.5 질문별 답: commit / ship 가능한가

| 대상 | Public repo | 게임 탑재 | 근거 |
|---|---|---|---|
| `SMPLX_*.npz/.pkl`, add-on에 든 model data | 불가 | 불가 | [출처] Model License "No Distribution" |
| Shape blendshape를 morph target으로 넣은 glTF | 불가 | 불가 | [추론] Body 정의에서 명시적으로 제외 |
| 고정 shape로 bake한 mesh + rig (+ pose blendshape) glTF | 가능해 보임 (CC BY 4.0 표기) | 가능해 보임 | [추론] Body License가 FBX/OBJ/"other appropriate 3D file formats" 공유를 명시. glTF 언급은 없음 |
| 위 mesh의 texture, UV | 별도 확인 | 별도 확인 | [미확인] Model License 대상에 textures 포함. [Meshcapade texture sample](https://github.com/Meshcapade/SMPL_texture_samples)은 CC BY 4.0이라고 [add-on 문서](https://github.com/Meshcapade/SMPL_blender_addon/blob/main/models_license.md)에 적혀 있음 |

- 남는 모호함 [추론]: Model License는 derivative의 제3자 제공을 금지하고, Body License는 Body 공유를 허용한다. 학술 license로 받은 model에서 직접 뽑은 mesh가 Body License에 해당하는지 명시한 문장은 두 페이지에 없다. **public commit 전에 Max Planck에 email로 확인**하는 것이 안전하다. 그 전까지는 local에만 두고 `.gitignore` 처리한다.
- Body License로 공유해도 게임의 상업화 문제와 model 사용 자체의 비상업 조건은 별개다. [추론]

### 1.6 glTF 변환 route

Local에서만 수행한다. 가입과 license 동의는 사람이 직접 해야 한다.

1. 사용자가 가입 후 `models_smplx_v1_1.zip`을 받아 repo 밖에 둔다.
2. 방법 A: 공식 Blender add-on으로 body 생성 → Blender glTF export. 방법 B: `smplx`(PyPI)로 `v_template`, `faces`, joint, `lbs_weights`를 읽어 `bpy` script로 armature와 mesh 구성 → export. 이 환경에서 bpy 5.3.1 (Python 3.13)의 glTF export는 동작 확인됨(coordinator 확인). SMPL-X 변환 자체는 실행하지 않았다 [미확인].
3. Shape는 bake하고 shape key로 내보내지 않는다 (1.5 참조). [추론]
4. Skin weight: glTF는 `JOINTS_0/WEIGHTS_0`당 4 influence이며 `_1` set 추가가 가능하다 ([glTF 2.0 spec](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc)) [출처]. three.js `GLTFLoader`는 `JOINTS_0/WEIGHTS_0`만 `skinIndex/skinWeight`로 매핑하므로 ([GLTFLoader.js](https://github.com/mrdoob/three.js/blob/dev/examples/jsm/loaders/GLTFLoader.js)) [출처] **4개로 prune + renormalize** 한다.
5. Pose corrective 486개는 매 frame joint rotation에서 weight를 계산해야 한다. Browser 게임에서는 처음에 생략하고, elbow/shoulder 왜곡이 거슬릴 때 일부만 넣는다. [추론]
6. 검 socket용 bone을 오른손에 추가하고, 필요 없으면 face/eye bone은 제거한다. [추론]

## 2. 대안 asset

"GH/npm" 열은 **이 환경에서 접근 가능한 host에 파일이 있는지**다. 파일을 내려받지는 않았고 HTTP HEAD나 page 확인만 했다.

| Asset | License | Rigged | 검 전투 animation | 공식 배포처 | GH/npm/PyPI |
|---|---|---|---|---|---|
| [KayKit Adventurers 1.0](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0) | CC0 [출처] | O (GLB/FBX) | O. README "75 animations", 검/방패 포함 | GitHub(공식), [itch.io](https://kaylousberg.itch.io/kaykit-adventurers) | **GH 공식** (`Knight.glb` 3.66MB, HEAD 200) |
| [KayKit Skeletons 1.0](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Skeletons-1.0) | CC0 [출처] (LICENSE.txt) | O | 포함 여부 [2차] | GitHub(공식), itch.io | **GH 공식** |
| [KayKit Character Animations 1.1](https://kaylousberg.com/game-assets/character-animations) | CC0 [2차] | Rig_Medium / Rig_Large | O. 1H/2H/dualwield, block, dodge [2차] | kaylousberg.com, itch.io | **GH 제3자 mirror만** ([NoLimitNexus/game-models](https://github.com/NoLimitNexus/game-models), `library/animations/`) |
| [Quaternius Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) | CC0 [출처: mirror README] | O (humanoid rig + mannequin) | 일부: `Sword_Idle`, `Sword_Attack` 등 [2차]. 전용 block/parry clip은 [미확인] | quaternius.com, [itch.io](https://quaternius.itch.io/universal-animation-library) | **GH 제3자 mirror** ([J-Ponzo](https://github.com/J-Ponzo/gltf-universal-animation-library), 2025-06-10 free판, 약 45 clip [2차]) |
| Quaternius UAL 2 | CC0 [2차] | O | melee combo 포함 [2차] | itch.io | 비공식 GH 사본 존재 [2차], 내용 [미확인] |
| [MPFB2](https://github.com/makehumancommunity/mpfb2) / MakeHuman | Code GPLv3, asset CC0, **output 제한 없음** [출처] ([LICENSE.md](https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md)) | O (game engine용 rig 포함, 선택 가능 [2차]) | X | GitHub, [extensions.blender.org](https://extensions.blender.org/add-ons/mpfb/) | **GH 공식** (source와 asset 일부. 전체 asset pack 위치는 [미확인]) |
| npm `dramatis`, `humanforge` | package Apache-2.0 / MIT, MakeHuman CC0 data 주장 [2차] | O | X (`dramatis`는 UAL clip 재생 지원) | npm | npm (제3자, 품질 [미확인]) |
| npm `@nice2dev/assets-3d-games` | Code MIT, content CC0 (README 주장) | O (KayKit 재포장) | O로 추정 | npm | npm (제3자. 원본 대조 필요) |
| [Mixamo](https://www.mixamo.com) | Royalty-free 사용. **Raw character/animation file 재배포 금지**, ML 학습 금지 [2차] ([Adobe community FAQ](https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400)) | O (auto-rigger) | O (sword & shield 등 [추론: 일반 지식]) | mixamo.com (Adobe 계정) | X. Public repo commit 금지 |
| SMPL / SMPL+H | 학술용 비상업 [2차] ([SMPL license](https://smpl.is.tue.mpg.de/modellicense.html)), SMPL-Body는 CC BY 4.0 ([bodylicense](https://smpl.is.tue.mpg.de/bodylicense.html)) [2차] | O | X | 각 MPI 사이트 (가입) | Loader만 PyPI |
| [SMPL Blender add-on (Meshcapade)](https://github.com/Meshcapade/SMPL_blender_addon) | Code GPL-3.0, model은 별도 license, output mesh는 SMPL-Body CC BY 4.0 [출처] | - | X | GitHub | GH (model data는 license 필요) |

### 2.1 확인된 KayKit clip 이름

Character Animations 1.1 `Rig_Medium` 기준. **제3자 mirror에서 뽑은 목록** [2차] ([Chakapif/mon-jeu PR #36](https://github.com/Chakapif/mon-jeu/pull/36)).

- CombatMelee (21): `Melee_1H_Attack_{Chop,Jump_Chop,Slice_Diagonal,Slice_Horizontal,Stab}`, `Melee_2H_Attack_{Chop,Slice,Spin,Spinning,Stab}`, `Melee_2H_Idle`, `Melee_{Block,Block_Attack,Block_Hit,Blocking}`, `Melee_Dualwield_Attack_{Chop,Slice,Stab}`, `Melee_Unarmed_{Attack_Kick,Attack_Punch_A,Idle}`
- MovementAdvanced: `Dodge_{Forward,Backward,Left,Right}`, `Running_Strafe_{Left,Right}`, `Walking_Backwards` 등
- General: `Idle_A/B`, `Hit_A/B`, `Death_A/B` 등

**주의**: Adventurers **1.0**의 `Knight.glb`는 자체 embedded clip을 쓰며 이름이 다를 수 있다(`1H_Melee_Attack_Chop` 형식 [2차]). 1.0 rig와 1.1 `Rig_Medium` clip의 호환성은 [미확인]. 처음에는 1.0 GLB의 embedded clip만 쓰고, load 후 `gltf.animations.map(a => a.name)`으로 실제 이름을 확인한다.

## 3. Motion data source

| Source | License | Format | 검 전투 | 접근 | Retargeting route |
|---|---|---|---|---|---|
| [AMASS](https://amass.is.tue.mpg.de/license.html) | 비상업 연구/교육/예술. **재배포 금지**, derivative를 제3자 제공 금지, 상업용 학습 금지 [출처] ([LICENSE.txt](https://github.com/nghorbani/amass/blob/master/LICENSE.txt)) | SMPL 계열 parameter `.npz` [추론: 일반 지식] | 원 dataset에 따라 다름 [미확인] | 가입 필요, GH에는 loader만 | SMPL-X/H → `bpy` armature에 axis-angle key → target rig retarget. 결과 clip commit 불가 |
| [CMU mocap](http://mocap.cs.cmu.edu) | 사용/상업제품 포함 가능, data 자체 재판매 금지 [2차] | 원본 ASF/AMC, BVH 변환본 | sword 관련 trial 소수 존재 [추론, 미확인] | **GH mirror** [una-dinosauria/cmu-mocap](https://github.com/una-dinosauria/cmu-mocap) (BVH, cgspeed 변환) [출처: README] | BVH → Blender import → bone mapping → bake → glTF |
| [LaFAN1](https://github.com/ubisoft/ubisoft-laforge-animation-dataset) | **CC BY-NC-ND 4.0** [출처] | BVH 30fps, 5명, 77 sequence | 검 category 없음. Fight 3, Fight and sports 2 [출처] | **GH (Git LFS)**, `media.githubusercontent.com` HEAD 200 (144MB) | 연구/검증용. **ND라서 retarget한 clip의 배포는 피한다** [추론] |
| [100STYLE](https://ianxmason.github.io/100style) | CC BY 4.0 [2차] | BVH 60fps, 4M+ frame, 100 style | X (locomotion) | [Zenodo](https://zenodo.org/record/8127870) (현재 차단) | BVH → Blender. Boss의 걷기 style 참고용 |
| Mixamo | 위 2절 | FBX | O | Adobe 계정 | FBX → Blender → glTF. three.js 계열 retarget 도구 (npm `vrm-mixamo-retarget` 등, VRM 전용) |
| KayKit / Quaternius | CC0 | glTF | O / 일부 | 위 2절 | 같은 rig면 retarget 불필요 |

Retargeting 방법:

- **Offline (권장)**: `bpy`에서 source armature와 target armature의 bone map 작성 → rest pose 정렬(T-pose/A-pose 차이 보정) → constraint 또는 rotation delta로 key bake → hip translation은 다리 길이 비율로 scale → glTF export. [추론]
- **Runtime**: three.js [`SkeletonUtils.retargetClip`](https://github.com/mrdoob/three.js/blob/dev/examples/jsm/utils/SkeletonUtils.js) (`names`, `hip`, `scale`, `hipInfluence`, `localOffsets` option 존재) [출처]. Offline bake보다 debugging이 어려우므로 보조 수단. [추론]
- 검 animation은 retarget 후 **weapon socket 궤적**을 반드시 눈으로 확인한다. 팔 길이가 다르면 칼날이 몸을 관통한다. [추론]

## 4. Runtime animation 기법 (responsive melee)

### 4.1 State machine + blend tree

- Locomotion: 속도/방향 2D blend (idle, walk, run, strafe 4방향). Lock-on 시 strafe set. [추론]
- Attack/dodge/hit은 blend tree가 아니라 **명시적 state machine**으로 두고, clip마다 `startup / active / recovery / cancel window`를 data(JSON)로 정의한다. [추론]
- three.js: `AnimationMixer`, `crossFadeTo`, additive action. Blend tree, root motion, inertialization은 기본 제공이 아니라 직접 구현한다. [추론]
- 참고 이동 속도 (Holden demo): run 전/옆/뒤 4.0/3.0/2.5 m/s, walk 1.75/1.5/1.25 m/s. [출처] ([controller.cpp](https://github.com/orangeduck/Motion-Matching/blob/main/controller.cpp))

### 4.2 Root motion vs code-driven

- Holden demo는 simulation(code) 위치를 주도로 두고 animation을 맞춘다: position adjustment halflife 0.1s, rotation 0.2s, 최대 비율 0.5, clamp 거리 0.15m, clamp 각 90°. [출처] (같은 파일)
- 권장 [추론]: **locomotion과 dodge는 code-driven** (input 반응, 거리 tuning이 data로 가능), **attack의 전진은 clip의 root curve를 추출해 code에서 적용** (collision 처리 가능, foot sliding 감소). KayKit clip은 in-place일 가능성이 있으니 확인하고, 그렇다면 attack별 이동 curve를 직접 정의한다.

### 4.3 Inertialization

- Transition 때 두 animation을 blend하지 않고, 새 clip만 평가하면서 이전 pose와의 offset을 post-process로 감쇠시킨다. Gears of War에서 도입. [2차] ([Bollo GDC 2018](https://www.gdcvault.com/play/1025331/Inertialization-High-Performance-Animation-Transitions), [slides](https://cdn.gearsofwar.com/thecoalition/publications/GDC%202018%20-%20Inertialization%20-%20High%20Performance%20Animation%20Transitions%20in%20Gears%20of%20War.pdf))
- Holden demo 기본값: inertialization **halflife 0.1s**. [출처] ([controller.cpp](https://github.com/orangeduck/Motion-Matching/blob/main/controller.cpp))
- 일반 blend time은 약 0.2s 수준이라고 언급. [2차] ([Dead Blending](https://theorangeduck.com/page/dead-blending)). Spring 기반 감쇠는 고정 종료 시점이 없다. [2차] ([Spring-It-On](https://theorangeduck.com/page/spring-roll-call))
- 시작값 [추론]: attack/dodge 진입 halflife 0.05~0.08s, locomotion 0.1s. Quaternion은 offset의 axis-angle에 spring 적용. Hitbox 판정은 blend된 pose가 아니라 clip 시간 기준으로 한다.

### 4.4 Foot IK

- Two-bone IK + foot lock. three.js에는 [`CCDIKSolver`](https://github.com/mrdoob/three.js/blob/dev/examples/jsm/animation/CCDIKSolver.js)가 있으나 [출처], 다리에는 analytic two-bone solver를 직접 쓰는 편이 안정적이다. [추론]
- Holden demo 값 [출처]: foot height 0.02m, toe length 0.15m, unlock radius 0.2m, max length buffer 0.015m, blending halflife 0.1s.
- Pelvis는 낮은 발에 맞춰 내리고 spring으로 보간, 최대 변위 제한. [2차] ([UE Pose Warping](https://dev.epicgames.com/documentation/en-us/unreal-engine/pose-warping-in-unreal-engine))
- 첫 milestone의 arena가 평지라면 foot IK는 뒤로 미룬다. [추론]

### 4.5 Additive hit reaction

- three.js [`AnimationUtils.makeClipAdditive(clip, referenceFrame, referenceClip, fps=30)`](https://github.com/mrdoob/three.js/blob/dev/src/animation/AnimationUtils.js)로 reference pose 대비 delta clip 생성. [출처]
- 시작값 [추론]: spine/head/shoulder만, 0.2~0.35s, attack-in 2~3 frame, fade-out 0.15~0.2s, weight는 damage 비례. 방향별(front/back/left/right) 4개. Stagger/knockdown은 additive가 아니라 full-body state.

### 4.6 Spring bone (머리카락, 천, 장식)

- [VRMC_springBone 1.0](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_springBone-1.0/README.md) [출처]: `inertia = (current - prev) * (1 - dragForce)`, 여기에 `dt * stiffness` 방향 복원력과 `dt * gravityDir * gravityPower`를 더하고 bone 길이를 유지. 예시 값: `stiffness 0.5`, `dragForce 0.5`, `gravityPower 1.0`, `hitRadius 0.1m` (권장값이 아니라 spec의 예시).
- 구현: npm [`@pixiv/three-vrm`](https://www.npmjs.com/package/@pixiv/three-vrm) (MIT) [출처] 또는 100줄 안팎의 자체 구현 [추론]. 고정 timestep으로 돌린다.

### 4.7 Motion warping

- Root motion의 특정 구간을 늘리거나 돌려 target에 맞춘다. [2차] ([UE Motion Warping](https://dev.epicgames.com/documentation/en-us/unreal-engine/motion-warping-in-unreal-engine))
- Three.js 시작값 [추론]: warp window는 startup 구간만. Active 시작 후에는 고정. 회전 최대 360~540°/s, 추가 전진 최대 1.0~1.5m. Boss는 active 직전 6~10 frame에 tracking을 멈춰야 dodge가 가능하다.

### 4.8 Hit stop, 참고 talk

- Hit stop은 공격자와 피격자에 적용하고 damage에 따라 늘리며 상한을 둔다. [2차] ([Sakurai column 번역](https://sourcegaming.info/2015/11/11/thoughts-on-hitstop-sakurais-famitsu-column-vol-490-1/))
- 시작값 [추론]: light 3~4 frame, heavy 6~8, parry 성공 8~10 (60fps), 상한 12. Hit stop 중에도 input buffer는 받는다.
- 적은 keyframe + procedural blending: [David Rosen GDC 2014](https://gdcvault.com/play/1020049/Animation-Bootcamp-An-Indie-Approach) (talk 존재만 확인, 내용은 [미확인]).

## 5. Disney 12 principles → game parameter

원칙은 Thomas/Johnston의 것이고, game에서는 player의 anticipation을 짧게, enemy의 wind-up을 길게 하며, follow-through 중 control을 돌려주는 frame을 정한다. [2차] ([Game Anim](https://www.gameanim.com/2019/05/15/the-12-principles-of-animation-in-video-games/))

**아래 수치는 전부 [추론]인 초기 tuning 값(60fps)이며, 출처가 있는 표준이 아니다.**

| Principle | Parameter | Player | Boss |
|---|---|---|---|
| Anticipation | `startupFrames` | light 8~12, heavy 18~24 | 일반 30~45, 강공격 45~70. 24f(0.4s) 미만 공격은 예고 없이 쓰지 않음 |
| Follow-through / Overlapping | `recoveryFrames`, `cancelFrame`, spring bone | recovery 18~30, dodge cancel은 active 종료 +6 | recovery 40~70 (punish window) |
| Timing | `active`, `parryWindow`, `iframes` | active 4~8. Parry window 8~12f (133~200ms). Dodge 30f 중 i-frame 4~18 | combo 간 delay를 2~3종으로 |
| Slow in / slow out | `timeScale` curve | wind-up 끝은 느리게, swing은 급가속 | 동일, hold pose 6~15f |
| Arcs | weapon trail, tip 궤적 | frame 사이 sweep 판정 (tip+base 선분 보간) | 동일. 궤적으로 방향 읽기 |
| Squash & stretch | bone scale (절제) | 착지/피격에 ±3~5% | 거대 boss만 |
| Smear | trail mesh, blade stretch | active 첫 2~3f trail, stretch 최대 1.3배 | trail 색으로 parry 가능/불가 구분 |
| Exaggeration | pose 진폭, camera shake | silhouette가 camera 뒤에서도 읽히게 | wind-up pose를 크게, 공격별로 다르게 |
| Staging | camera, lock-on | 검이 몸에 가리지 않게 over-shoulder offset | 화면 밖 공격 금지 또는 audio cue |
| Secondary action | cape, breathing, additive | 이동 중 상체 lean 3~8° | phase 전환 시 idle 변화 |
| Straight ahead / pose to pose | 제작 방식 | combat은 pose-to-pose (contact pose 먼저) | 동일 |
| Solid drawing | weight balance, COM | COM이 support 발 위, twin pose 회피 | 동일 |
| Appeal | silhouette, 개성 | 검 길이와 색 대비 | 고유 idle과 signature move |

- Input buffer 6~10f, coyote 성격의 parry 판정 여유 2f를 시작값으로 둔다. [추론]
- Parry window의 상용 게임 수치는 믿을 만한 1차 출처를 찾지 못했다. [미확인]

## 6. 권장 route와 risk

### 6.1 Route [추론]

1. **Phase 1 (gameplay 검증)**: KayKit Adventurers `Knight.glb`(player)와 Skeletons pack 또는 scale-up한 Barbarian(boss). 공식 GitHub, CC0, 가입 불필요, rig와 clip이 한 파일. Attack timing data, hitbox, parry, dodge, hit stop, inertialization을 먼저 만든다.
2. **Phase 2 (animation 확장)**: 부족한 clip은 `bpy`로 직접 keyframe 또는 Rig_Medium용 1.1 clip 사용. 가능하면 사람이 itch.io에서 공식판을 받아 mirror와 대조한다.
3. **Phase 3 (art 향상, 선택)**: MPFB로 사실적 인체(CC0) 제작 → game engine rig → `bpy`로 UAL/CMU motion retarget → 핵심 attack은 수작업 polish.
4. **SMPL-X**: repo 밖 local 연구 실험(body shape, motion 연구)에만 사용. 게임 asset으로 쓰려면 Body License 범위의 bake mesh만, Max Planck 확인 후.
5. `Knowledge`나 asset 폴더에 asset별 `LICENSE`, source URL, 받은 날짜를 기록한다.

### 6.2 Risk

| Risk | 대응 |
|---|---|
| KayKit의 chibi/low-poly 비율은 사실적 검술 느낌과 거리가 있고, 짧은 팔다리로 wind-up이 잘 안 읽힐 수 있음 | pose/timing 과장, weapon 크기와 trail 강화. 초기에 camera 거리에서 가독성 test |
| Parry 전용 animation이 없음 (`Melee_Block*`만 확인) | block clip 재활용 + 수작업 parry clip |
| Clip의 startup/active 구분이 gameplay 요구와 다름 | 구간별 `timeScale` 재조정, contact frame을 data로 지정 |
| 제3자 mirror의 진위/버전 | 공식 배포본과 checksum/clip 목록 대조 |
| Rig를 바꾸면 clip 재작업 | 처음부터 code는 bone 이름 mapping과 clip data table을 거치게 작성 |
| SMPL-X/AMASS/LaFAN1/Mixamo 파일이 실수로 commit됨 | repo 밖 보관, `.gitignore`, commit 전 확인 |
| 비상업 전제가 바뀜 | CC0 asset만 ship하면 영향 최소 |

## 7. 확인하지 못한 것

- SMPL-X 로그인 후 download 목록, archive 실제 구성, add-on들의 license
- 학술 license model에서 bake한 mesh를 Body License로 공개해도 되는지에 대한 명시적 답
- KayKit 1.0 embedded clip의 정확한 이름, 1.0 rig와 1.1 clip의 호환성, Character Animations 공식 배포본의 license 문구
- Mixamo 공식 FAQ 원문, CMU 공식 사용 조건 원문, 100STYLE Zenodo license field, quaternius.com/itch.io 원문 (network 차단 또는 미접속)
- Bollo slides, David Rosen talk의 상세 내용
- Parry window, hit reaction, motion warping의 업계 표준 수치 (본문 수치는 추론)
