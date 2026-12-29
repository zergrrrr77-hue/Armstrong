# Rendering과 environment asset 제작 조사

조사일: 2026-12-29 (UTC). 대상: desktop browser용 3인칭 검술 액션, mid-range discrete GPU에서 60 fps, 개발 container는 GPU 없음(4 core).

근거 표시:
- **[직접]** 원문(repo, npm package, API 응답)을 직접 읽음
- **[검색]** 검색 요약만 확인, 원문 미확인
- **[실측]** 이 container에서 실행해 확인
- **[추론]** 조사자의 판단

`threejs.org`, `developer.chrome.com`은 이 환경에서 접속되지 않아, three.js 문서는 GitHub repo와 npm package로 읽었다.

---

## 1. Renderer 선택

### 1.1 버전

| Package | 최신 | 비고 |
|---|---|---|
| [three](https://www.npmjs.com/package/three) | 0.188.0 (r188, 2026-12-21) | MIT. 직전 r187 2026-10-30, r186 2026-09-08, r185 2026-06-25 |
| [@babylonjs/core](https://www.npmjs.com/package/@babylonjs/core) | 9.40.0 | Apache-2.0 |
| [playcanvas](https://www.npmjs.com/package/playcanvas) | 2.25.0 | MIT |
| [postprocessing](https://www.npmjs.com/package/postprocessing) | 6.39.6 | Zlib. peerDependency `three >=0.168.0 <0.188.0`, **r188 미지원** [직접] |
| [n8ao](https://www.npmjs.com/package/n8ao) | 2.1.2 | CC0-1.0. WebGL 계열 AO |

### 1.2 WebGPURenderer/TSL의 성숙도

[공식 manual](https://github.com/mrdoob/three.js/blob/dev/manual/pages/webgpurenderer.html) (dev branch) [직접]:
- WebGPURenderer는 "still in an experimental state"이며, 성숙도는 많이 올랐지만 scene에 따라 기능이 빠지거나 `WebGLRenderer`가 더 빠를 수 있다.
- WebGPU가 없으면 WebGL2 backend로 자동 fallback한다. `forceWebGL: true`로 강제할 수 있다.
- `ShaderMaterial`, `RawShaderMaterial`, `onBeforeCompile()`, `EffectComposer`는 지원하지 않는다. TSL로 옮겨야 한다.
- `WebGLRenderer`는 유지보수는 되지만 큰 신규 기능 계획이 없다.

[Migration Guide](https://github.com/mrdoob/three.js/wiki/Migration-Guide) [직접]:
- **r188에서 WebGL용 `GTAOPass`, `SSAOPass`, `SAOPass`, `SSRPass`, `TAARenderPass`가 삭제**됐다. AO는 `WebGPURenderer`의 `GTAONode`/`SSAONode`를 쓰라고 안내한다.
- r183에서 `PostProcessing`이 `RenderPipeline`으로 이름이 바뀌었다.
- r188에서 `SSRNode` 연결 방식, ambient light의 specular 반영, multi-bounce AO가 바뀌었다.
- 거의 매 release에 breaking change가 있다. **version을 고정**해야 한다 [추론].

성능 주의: mesh가 많은 scene에서 r183 `WebGPURenderer`의 CPU 비용이 약 2배, 첫 frame이 5~10배 느렸다는 [forum 보고](https://discourse.threejs.org/t/webgpurenderer-2x-slower-cpu-and-5-10x-slower-first-frame-than-webglrenderer-on-many-mesh-scenes-r183-same-on-both-backends/91904)가 있다 [검색, 사용자 benchmark]. r184~r188에서 해소됐는지는 미확인. [r187~r188 release note](https://github.com/mrdoob/three.js/releases)에는 병렬 pipeline compile, pipeline lookup 절감이 있다 [검색에 준함: fetch 도구의 요약].

### 1.3 Browser 지원

[gpuweb Implementation Status](https://github.com/gpuweb/gpuweb/wiki/Implementation-Status) [직접]:

| Browser | WebGPU 기본 활성 |
|---|---|
| Chrome/Edge | Windows/macOS/ChromeOS 113+. Linux는 Intel Gen12+ 144+, NVIDIA(driver 535.183.01+, Wayland) 147+. 그 외 Linux는 flag |
| Firefox | Windows 141+, macOS Apple Silicon 145+/147+. Linux와 Intel Mac은 Nightly |
| Safari | 26 |

따라서 WebGL2 fallback은 여전히 필요하다 [추론].

### 1.4 Post-processing

r188 `examples/jsm/tsl/display/`에 있는 node [직접, [source](https://github.com/mrdoob/three.js/tree/r188/examples/jsm/tsl/display)]:

| 효과 | Node | 참고 |
|---|---|---|
| AO | `GTAONode`, `SSAONode` | temporal filtering 옵션은 TRAA 필요 |
| Bloom | `BloomNode` | |
| AA | `TRAANode`, `TAAUNode`, `SMAANode`, `FXAANode` | TRAA/TAAU는 MSAA 비활성 필요, velocity MRT 필요 |
| SSR / GI | `SSRNode`, `SSGINode` | 비용 큼 [추론] |
| Volumetrics | `GodraysNode`, `VolumeNodeMaterial` | Godrays는 point/directional light + shadow 필요. [volume lighting 예제](https://github.com/mrdoob/three.js/blob/r188/examples/webgpu_volume_lighting.html) |
| DOF / blur | `DepthOfFieldNode`, `MotionBlur` | |
| 기타 | `Lut3DNode`, `FSR1Node`, `SharpenNode` | |

WebGL 쪽 `examples/jsm/postprocessing/`에는 `UnrealBloomPass`, `BokehPass`, `SMAAPass`, `FXAAPass`, `LUTPass` 등이 남아 있지만 AO/SSR/TAA pass는 없다 [직접].

### 1.5 Babylon.js, PlayCanvas 비교

- **Babylon.js**: package에 SSAO2, SSR, TAA, default rendering pipeline이 내장 [직접]. [9.0](https://blogs.windows.com/windowsdeveloper/2026/03/26/announcing-babylon-js-9-0) (2026-03-26)에서 clustered lighting, volumetric lighting, frame graph 추가 [검색]. 고수준 기능과 도구가 더 갖춰져 있다 [추론].
- **PlayCanvas**: WebGPU + WebGL2, PBR, clustered lighting, soft shadow. `scripts/esm`에 third-person controller, camera-frame 효과 포함 [직접, [repo](https://github.com/playcanvas/engine)].
- **판단** [추론]: three.js 유지. 예제와 TSL 확장성이 높고 code만으로 작업하기 좋다. 세 engine의 화질/성능을 같은 조건에서 비교한 자료는 확보하지 못했다.

---

## 2. 비용 대비 화면 품질

60 fps의 frame은 16.6 ms. browser/driver 여유를 빼면 GPU 목표는 **약 13~14 ms** [추론].

### 2.1 우선순위 [추론]

1. **HDR environment map(IBL) + 주광 1개**: `scene.environment`에 HDRI. 추가 frame 비용이 거의 없고 PBR 재질의 인상을 결정한다. r188에서 `LightProbe`는 deprecated, 국소 irradiance는 `LightProbeGrid` ([Migration Guide](https://github.com/mrdoob/three.js/wiki/Migration-Guide)) [직접].
2. **Tone mapping + color grading**: `AgXToneMapping` 또는 `NeutralToneMapping` ([constants](https://github.com/mrdoob/three.js/blob/r188/src/constants.js)) [직접] 뒤에 3D LUT([예제](https://github.com/mrdoob/three.js/blob/r188/examples/webgpu_postprocessing_3dlut.html)).
3. **Shadow (CSM)**: `WebGPURenderer`는 `CSMShadowNode` 전용 ([source](https://github.com/mrdoob/three.js/blob/r188/examples/jsm/csm/CSMShadowNode.js)) [직접]. r186에는 cascade 2개의 `SunLight`가 추가됐다는 release note가 있다 [검색에 준함]. 2~3 cascade, 2048로 시작하고 원거리는 낮은 빈도 갱신 또는 bake. 원리: [GPU Gems 3 ch.10 PSSM](https://developer.nvidia.com/gpugems/GPUGems3/gpugems3_ch10.html) [검색].
4. **Height fog + GTAO(half-res) + bloom + TRAA**: 공간감, 접지감, aliasing 해결.
5. **Instanced grass와 foliage**, 그다음 volumetrics, SSR, DOF(cutscene 한정).

### 2.2 Source가 제시한 비용 수치

| 기법 | 수치 | 출처 |
|---|---|---|
| GTAO | PS4 1080p, half-res 0.5 ms | [Activision](https://research.activision.com/publications/archives/practical-real-time-strategies-for-accurate-indirect-occlusion) [검색] |
| GPU procedural grass | PS4 약 83k blade 2.5 ms | Ghost of Tsushima, [GDC 2021](https://gdcvault.com/play/1027214/contactUs) [검색, 2차 자료] |
| Froxel volumetric fog | tile 8x8 2.95 ms, 16x16 0.83 ms (platform 불명) | [Frostbite 2015](https://www.slideshare.net/slideshow/physically-based-and-unified-volumetric-rendering-in-frostbite/51840934) [검색] |

이 값들은 native console engine의 것이라 browser에 그대로 적용할 수 없다. CSM, bloom, TRAA, SSR의 신뢰할 만한 ms 수치는 **찾지 못했다**.

### 2.3 기법별 방침 [추론]

- **Terrain**: heightmap chunk + distance LOD, height/slope 기반 material blend, triplanar는 절벽에만. 시작점: [procedural terrain 예제](https://github.com/mrdoob/three.js/blob/r188/examples/webgpu_tsl_procedural_terrain.html). 내장 terrain system은 없다.
- **Grass**: instancing, chunk culling, 거리별 blade 수 감소와 폭 증가, vertex shader wind. alpha blend는 피한다.
- **Particles**: 검격 spark, 먼지, 낙엽. [compute particles](https://github.com/mrdoob/three.js/blob/r188/examples/webgpu_compute_particles.html), [soft particles](https://github.com/mrdoob/three.js/blob/r188/examples/webgpu_particles_soft.html). overdraw 상한을 둔다.
- **Cloth**: 망토/깃발은 bone chain 또는 vertex animation이 기본. [compute cloth](https://github.com/mrdoob/three.js/blob/r188/examples/webgpu_compute_cloth.html)는 주인공에 한해 검토. **WebGL2 fallback에서 compute cloth/particles가 동작하는지는 미확인**.
- **Lights**: 동적 light가 많아지면 [clustered lighting](https://github.com/mrdoob/three.js/blob/r188/examples/webgpu_lights_clustered.html).

### 2.4 잠정 frame budget (1080p, 측정 전 가설) [추론]

| 항목 | ms |
|---|---|
| Shadow | 2.5 |
| Opaque (terrain, 캐릭터, prop) | 5.0 |
| Grass/foliage | 2.0 |
| AO | 1.0 |
| Fog/volumetric | 1.0 |
| Particles/transparent | 0.8 |
| TRAA + bloom + grading | 1.5 |
| **합계** | **13.8** |

---

## 3. CC0 / open asset source

### 3.1 Poly Haven (HDRI, texture, model)

- License: asset은 CC0 ([license](https://polyhaven.com/license)) [검색]. API는 [ToS](https://github.com/Poly-Haven/Public-API/blob/master/ToS.md) [직접]: 상업 용도 포함 무료, 고유 `User-Agent` 또는 `Referer` 필수, **서비스 안에서 live API로 asset을 보여줄 때만** 출처 표시 필요. 내려받아 self-host하는 asset에는 표시 의무 없음.
- API: `https://api.polyhaven.com` 의 `/types`, `/assets?type=hdris|textures|models`, `/info/{id}`, `/files/{id}` ([repo](https://github.com/Poly-Haven/Public-API)). 조회 시점 HDRI 1088, texture 878, model 522 [실측].
- Host: metadata `api.polyhaven.com`, 파일 `dl.polyhaven.org`, thumbnail `cdn.polyhaven.com` [실측, API 응답의 URL. `cdn`은 접속 미확인].
- **`dl.polyhaven.org`는 조사 중 허용되어 이제 받을 수 있다** (HEAD 200, 1k model 1개 다운로드 성공) [실측]. 모든 파일 다운로드에 이 host가 필요하다.

### 3.2 ambientCG (PBR material, HDRI)

- License: CC0 1.0 ([license](https://docs.ambientcg.com/license)) [검색].
- API: `https://ambientcg.com/api/v2/full_json?include=downloadData...` (응답 확인 [실측]), v3 `https://ambientcg.com/api/v3/assets` ([문서](https://docs.ambientcg.com/api/v3/assets/), HTTP 200 [실측]).
- **주의: 파일을 받을 수 없다.** `ambientcg.com/get?file=...`은 `acg-download.struffelproductions.com`으로 302 redirect하며, 이 host는 현재 proxy에서 403이다 [실측]. 쓰려면 해당 host 허용이 필요하다.

### 3.3 GitHub / npm

- [@pmndrs/assets](https://github.com/pmndrs/assets) 1.7.0: package license CC0-1.0, HDRI/normal/model을 base64 module로 제공 [직접]. 저해상도 prototype용. 개별 asset의 원출처는 미확인.
- [glTF-Sample-Assets](https://github.com/KhronosGroup/glTF-Sample-Assets): **model마다 license가 다르다**(CC BY 4.0 등). loader test용으로만 [직접].
- three.js repo의 example asset도 license가 제각각이므로 게임에 넣기 전 개별 확인 [추론].
- Kenney, Quaternius(CC0 low-poly)는 사실적 화질 목표와 맞지 않고 이 환경의 접속 여부도 미확인 [추론].

---

## 4. Asset pipeline

```
원본(Poly Haven/자작) -> bpy: 정리, LOD, bake, 비압축 glTF export
  -> gltf-transform: dedup/prune, simplify, KTX2, meshopt
  -> three: GLTFLoader + KTX2Loader + MeshoptDecoder
```

### 4.1 bpy

- [PyPI bpy](https://pypi.org/project/bpy/) 5.3.1, `requires_python ==3.13.*`, GPL-3.0. Linux wheel `manylinux_2_28_x86_64` 약 428 MB. 5.2.1~5.2.6도 cp313 [직접, PyPI metadata].
- bpy 5.3.1 + Python 3.13에서 Cycles CPU render와 glTF export가 동작한다 [실측].
- **Draco, MeshOptimizer library가 빠져 있다** [실측]. 압축은 반드시 gltf-transform 단계에서 한다.
- CPU bake/render는 느리므로 4 core에서는 sample 수와 해상도를 제한한다 [추론].

### 4.2 gltf-transform, meshopt

- [@gltf-transform/cli](https://github.com/donmccurdy/glTF-Transform) 4.5.1: `meshopt`, `simplify`, `etc1s`/`uastc`, `inspect` 등.
- [meshoptimizer](https://github.com/zeux/meshoptimizer) 1.3.0 (gltf-transform CLI는 `~1.2.0` 의존) [직접].

### 4.3 KTX2/Basis

- ETC1S: 작고 손실 큼. UASTC: normal, ORM, 고품질에 적합 ([Khronos KTX Artist Guide](https://github.com/KhronosGroup/3D-Formats-Guidelines/blob/main/KTXArtistGuide.md)) [직접]. KTX2는 GPU memory에서도 압축 상태를 유지한다.
- gltf-transform의 `etc1s`/`uastc`는 [KTX-Software](https://github.com/KhronosGroup/KTX-Software) `ktx` 4.4.0+ 필요 [직접]. 이 container에는 없다. GitHub releases 페이지 HEAD 요청은 403이었고 다른 설치 경로는 검증하지 않았다 [실측].
- npm `gltfpack` 1.3.0은 BasisU 없이 build되어 `-tc`가 실패한다 [실측].
- **대안(동작 확인)**: [ktx2-encoder](https://www.npmjs.com/package/ktx2-encoder) 0.6.0 (MIT, WASM)의 gltf-transform `ktx2` transform + `sharp` [실측].

### 4.4 실측: Poly Haven `wooden_barrels_01` (1k, 33,142 tris, JPG 9장)

| 결과물 | 크기 | 시간 |
|---|---|---|
| 원본 glTF + bin + JPG | 7.49 MB | |
| meshopt만 (gltf-transform / gltfpack `-cc`) | 6.59 / 6.50 MB | |
| KTX2 ETC1S (mesh 비압축) | 2.76 MB | 약 26초 |
| KTX2 UASTC (mesh 비압축, Zstd 미적용) | 11.98 MB | 약 85초 |

해석: download 크기는 texture가 지배한다. UASTC는 Zstd supercompression 없이는 JPG보다 크다. 용량이 중요하면 albedo는 ETC1S, normal/ORM은 UASTC+Zstd를 시험한다 [추론]. WASM encode는 느려 build cache가 필요하다. 화질 비교와 three에서의 loading 확인은 하지 않았다.

### 4.5 LOD와 budget (시작값) [추론]

LOD는 gltf-transform `simplify`로 만들고 runtime은 `LOD`/`InstancedMesh`/`BatchedMesh`를 쓴다. r188에는 LOD crossfade node가 추가됐다([release](https://github.com/mrdoob/three.js/releases)) [검색에 준함]. 아래 수치는 권위 있는 표준이 아니며 실기 측정으로 고쳐야 한다.

| 항목 | 목표 |
|---|---|
| 화면 triangle (shadow pass 제외) | 1.5~3 M |
| Draw call (전체 pass) | 1,000 이하, 가능하면 500 |
| 주인공 / 적 | 40~80k / 15~30k tris |
| 대형 prop / 소형 prop | 10~30k / 0.5~5k tris |
| LOD | 100% / 40% / 12% / impostor |
| Texture | 주인공, terrain 2k. 그 외 1k 이하 |
| GPU texture memory | 512 MB 이하 |
| 최초 download / level 전체 | 30~50 MB / 150 MB 이하 |
| HDRI | 조명용 1k~2k |

---

## 5. GPU 없이 검증하기

### 5.1 이 container에서 확인한 것 [실측]

- Headless Chromium 159: **WebGL2 동작** (ANGLE/SwiftShader).
- `navigator.gpu`는 `data:` URL(비 secure context)에서는 없지만 `http://localhost`에는 있다.
- flag 없이는 `requestAdapter()`가 `null`.
- `--enable-unsafe-webgpu`만 주면 adapter/device는 생기지만 canvas 작업에서 device가 파괴되고 screenshot이 흰색이다.
- **다음 flag 조합에서 WebGPU canvas readback과 screenshot이 정상이다**:

```
--enable-unsafe-webgpu --enable-features=Vulkan --use-vulkan=swiftshader
--use-angle=swiftshader --disable-vulkan-surface
```

- 이 조합에서 three r188 `WebGPURenderer` + `RenderPipeline`(GTAO, TRAA, bloom) 간단한 scene이 WebGPU와 `forceWebGL` 양쪽에서 render됐고, screenshot이 육안으로 동일했다. CSM, volumetrics, compute, KTX2 loading은 시험하지 않았다.
- SwiftShader adapter는 `timestamp-query`, `texture-compression-bc`를 노출한다.

### 5.2 자동화할 수 있는 것 [추론]

- shader/pipeline compile error, console error, asset loading
- 고정 camera, 고정 seed, 고정 timestep의 screenshot regression (SwiftShader끼리만 비교)
- WebGPU/WebGL2 backend 간 image diff
- draw call, triangle, texture 수와 byte, download 크기의 budget test
- `gltf-transform inspect` / `validate`, game logic test, CPU time의 상대 비교(참고용)
- Cycles CPU reference render로 asset 확인 (engine 화면과는 다름)

### 5.3 실제 hardware에서만 판단할 수 있는 것 [추론]

- fps, GPU pass별 시간, frame pacing, shader compile stutter
- fill-rate/bandwidth 병목, VRAM 압박, 발열
- NVIDIA/AMD/Intel driver별 artifact, 정밀도 차이(z-fighting, shadow acne)
- 움직임 속 TRAA ghosting, grass shimmer, LOD popping, input latency, 조작감
- Firefox, Safari 동작

**대책**: 게임에 benchmark mode를 넣는다(고정 camera 경로, `timestamp-query`로 pass 시간, frame time 분포를 JSON으로 저장). 사용자가 실기에서 실행해 결과를 돌려준다. r188에는 GPU timer 개선이 있다([release](https://github.com/mrdoob/three.js/releases)) [검색에 준함].

---

## 권장 stack [추론]

- **three 0.188.0 고정**, `WebGPURenderer` + TSL, WebGL2 자동 fallback
- `RenderPipeline`: GTAO, bloom, TRAA, AgX + LUT. SSR/volumetrics/DOF는 측정 후 추가
- `CSMShadowNode`, IBL, height fog, instanced grass
- `postprocessing`/`n8ao`는 쓰지 않음 (`WebGPURenderer`는 `EffectComposer` 계열 미지원)
- Asset: Poly Haven -> bpy 5.3.1 -> gltf-transform 4.5.1 (meshopt) + ktx2-encoder
- Quality preset(low/medium/high)과 dynamic resolution(`TAAUNode` 검토)
- 첫 milestone: 대표 scene(terrain, grass, 캐릭터, shadow, post)의 benchmark를 실기에서 실행

## Risk

| Risk | 대응 |
|---|---|
| `WebGPURenderer`가 공식적으로 experimental | 첫 실기 benchmark에서 go/no-go. 후퇴안은 `WebGLRenderer` + `postprocessing` + `n8ao`인데 **r187 이하 고정**이 필요하고 TSL material을 다시 써야 함 |
| release마다 breaking change, 외부 예제/LLM 지식이 낡음 | version 고정, r188 source를 기준으로 작성 |
| CPU overhead, 첫 frame 지연 | instancing/batching, `compileAsync()`로 선행 compile |
| WebGPU/WebGL2 두 경로 차이 | 두 backend screenshot test, compute 의존 기능에 대체 경로 |
| 실기 성능을 여기서 알 수 없음 | benchmark mode, 조기 반복 |
| KTX2 encode 도구가 소규모 package에 의존 | native `ktx` 확보를 재검토 |
| ambientCG 다운로드 차단 | Poly Haven 우선, 필요 시 host 허용 요청 |

## 미확인 목록

- mid-range GPU의 browser에서 각 효과의 실제 ms
- r188 `WebGPURenderer`의 WebGL 대비 현재 성능
- WebGL2 fallback에서 compute 기반 기능
- native `ktx` 설치 경로, UASTC+Zstd 크기, KTX2 화질
- Babylon.js/PlayCanvas와의 동일 조건 비교
- [검색] 표시 항목의 원문
- triangle/draw call/download budget (근거 있는 표준을 찾지 못함)
