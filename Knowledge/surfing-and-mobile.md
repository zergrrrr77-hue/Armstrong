# 서핑 게임(Blue Room)과 mobile web 조사

조사일: 2026-12-29 (UTC). 대상: mobile 전용 web 서핑 게임, 세로 화면, 한 손 엄지, Three.js WebGL2.

근거 표시:
- **[직접]** package 안의 원본 data를 직접 읽음
- **[검색]** 검색 요약만 확인, 원문 미확인
- **[2차]** 다른 문서가 인용한 값 (특허, 후속 논문 등)
- **[추론]** 조사자의 계산, 해석, 제안

**중요한 한계:** `data-ww3.ifremer.fr`, `icce-ojs-tamu.tdl.org`, `bioone.org`, `es.scribd.com`, `worldsurfleague.com`은 이 환경에서 접속되지 않았습니다. 이후 원문 fetch를 중단해서, 직접 읽은 것은 npm의 [@mdn/browser-compat-data](https://www.npmjs.com/package/@mdn/browser-compat-data) 8.1.14뿐입니다. 나머지 수치는 원문으로 다시 확인해야 합니다.

---

## 1. 파도가 깨지는 방식

### 1.1 Peel angle과 속도
- [검색] peel angle은 깨진 white water의 자취와 아직 안 깨진 crest 사이의 각도입니다. 0~90도이고, **작을수록 빠른 파도**입니다. [UC 보고서](https://escholarship.org/content/qt28612336/qt28612336.pdf)
- [검색] [Hutt et al. 2001](https://www.researchgate.net/publication/277019083_Classification_of_Surf_Breaks_in_Relation_to_Surfing_Skill_In_K_Black_ed_Natural_and_Artificial_Reefs_for_Surfing_and_Coastal_Protection)은 peel angle과 파고(0~4 m)로 실력 1~10 등급을 나눕니다. 높은 파도와 높은 실력일수록 더 작은 각도를 탈 수 있습니다.
- [2차] 서핑 가능한 범위는 대략 30~70도라는 [특허 서술](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10449433)이 있습니다. 논문 값으로 확인한 것은 아닙니다.
- [추론] 기하 관계상 서퍼가 내야 하는 최소 속도는 `Vs = Vw / sin(α)` (Vw = 파도 진행 속도)입니다. 파고 1.5 m, 깨지는 수심 약 1.9 m, Vw ≈ √(g·h) ≈ 4.3 m/s(16 km/h)로 두면 다음과 같습니다.

| α | 필요 속도 | 게임에서의 의미 |
|---|---|---|
| 60도 | 18 km/h | 여유 있는 shoulder, 큰 turn |
| 45도 | 22 km/h | 기본 |
| 35도 | 27 km/h | pumping 필요 |
| 30도 | 31 km/h | 빠른 section, 못 따라가면 closeout |

### 1.2 Breaker type
[검색] Iribarren number `ξ₀` 기준 ([Wikipedia](https://en.wikipedia.org/wiki/Iribarren_number), Battjes 1974):

| 종류 | ξ₀ | 모양 |
|---|---|---|
| Spilling | < 0.5 | crest가 거품으로 무너짐. barrel 없음 |
| Plunging | 0.5~3.3 | lip이 앞으로 던져져 barrel |
| Surging / collapsing | > 3.3 | 깨지지 않고 밀려 올라감 |

경계는 근사값이며, [2020년 1:10 사면 실험](https://www.doi.org/10.3390/JMSE8040296)은 ξ만으로 종류를 예측하기 부족하다고 보고합니다.

### 1.3 Barrel 모양
- [검색] Longuet-Higgins의 parametric cubic curve는 plunging breaker의 앞면(overturning face)과 잘 맞습니다. [JFM 1982](https://www.cambridge.org/core/journals/journal-of-fluid-mechanics/article/parametric-solutions-for-breaking-waves/6513918A73FA0255C3D51BA2CCDF8DBB)
- [검색] 안쪽 loop는 **축 비 √3인 타원**과도 잘 맞습니다 (New 1983, [JFM](https://www.cambridge.org/core/journals/journal-of-fluid-mechanics/article/abs/class-of-elliptical-freesurface-flows/A9F414B83321C675C69F9A86F72124DF)).
- [2차] vortex 길이/폭 비(vortex ratio)는 breaking intensity 지표로 쓰입니다. Longuet-Higgins는 2.75를 상수로 두었고, Mead & Black 2001은 해저 경사(1:X)에 대해 `ratio = 0.065X + 0.821`을 냈다고 [특허](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10207168)에 인용돼 있습니다. 급경사일수록 비가 작고(둥근 barrel) 거칩니다.
- [검색] 반론: [2014 ICCE 현장 분석](https://icce-ojs-tamu.tdl.org/icce/article/view/7290)은 vortex ratio/angle을 지표로 권장하지 않습니다.
- [검색] 같은 2차 자료에 따르면 breaking intensity는 주기가 길수록 커지고 파고가 높을수록 줄어듭니다.
- [추론] 게임에서는 정확한 유체 해 대신 cubic spline 단면을 쓰고, **vortex ratio 1.7(둥글고 두꺼움)~3.0(납작함)**과 lip 던짐 거리를 section별 parameter로 둡니다.

### 1.4 Face 위의 물 흐름
- [검색] 물 입자는 파도와 함께 이동하지 않고 원/타원 궤도를 돕니다. 깨질 때는 crest의 물이 앞으로 떨어지며 표면의 것을 같이 끌고 갑니다. [Cosmos](https://cosmosmagazine.com/earth/oceans/motions-in-the-oceans-the-science-of-surfing)
- [검색] pumping은 face를 내려오며 위치 에너지를 속도로 바꾸고 다시 올라가는 에너지 교환으로 설명됩니다. **실제로 속도를 얼마나 더하는지는 측정 근거를 찾지 못했습니다.** [토론](https://www.physicsforums.com/threads/does-pumping-for-speed-really-work.314021)
- [추론] 서퍼 좌표계에서 face의 물은 아래에서 위(barrel 쪽)로 흐릅니다. face texture와 거품 줄무늬를 위로 흘리고, 서퍼를 위로 끄는 힘을 넣으면 "가만히 있으면 빨려 올라간다"가 만들어집니다.

### 1.5 GPS 속도

| 값 | 조건 | 출처 [검색] |
|---|---|---|
| 평균 최고 33.4 ± 6.5 km/h, 최고 45 km/h | 대회 남자 선수 41명 | [Farley 2012](https://pubmed.ncbi.nlm.nih.gov/21986691/) |
| 평균 최고 24.8 km/h (한 point break, 다른 break보다 빠름) | 대회 | [Farley 2018](https://pubmed.ncbi.nlm.nih.gov/29912078/) |
| 39.1 km/h | 2011 ASP 속도 측정 | [SurferToday](https://www.surfertoday.com/surfing/how-fast-do-surfers-ride-a-wave/amp) |
| 76.2 km/h | 2020 Nazaré tow (big wave) | 같은 글/검색 요약 |

[검색] 시간 배분: 경기 시간 중 wave riding은 [8 ± 2%](https://scielo.br/j/ramb/a/9k4zNDkhr8vGvcggd4bKwnS/?lang=en) (Mendez-Villanueva), 한 포르투갈 대회 분석에서는 3.7%, ride 평균 **11.5초**였습니다.

---

## 2. Manoeuvre와 몸의 움직임

[검색] 근거는 대부분 surf school과 coaching 글입니다. biomechanics 연구는 찾지 못했습니다. 표의 "몸" 열은 검색 결과와 [추론]을 합친 것입니다.

| 기술 | 몸 | 판정 조건 제안 [추론] |
|---|---|---|
| Bottom turn | 무릎을 접어 압축, 뒷발 주도, 올라가며 신전 | face 아래에서. 모든 상단 기술의 진입 |
| Top turn | lip 근처에서 시선, 어깨, 골반 순 회전 후 다시 하강 | 상단 1/4에서 방향 반전 |
| Snap | 급격한 방향 전환, 뒷발로 tail을 밀어 spray | top turn의 빠른 입력판. 각속도로 판정 |
| Cutback | board를 먼저 눕히고 상체를 크게 비틂. 뒷발 65~70% ([coaching 값](https://www.boardcave.com.au/surf-school/how-to-cutback)) | shoulder에서 pocket으로 U-turn, 거품에 rebound하면 가점 |
| Floater | 속도를 갖고 깨지는 section 위로 올라타 미끄러진 뒤 착지 ([guide](https://m.swimoutlet.com/blogs/guides/how-to-do-a-surfing-floater)) | 속도 부족이면 거품에 걸림 |
| Barrel: stall | 뒷발 압력, face에 손(때로 엉덩이) 끌기, 낮게 웅크림 ([stall](https://www.surfertoday.com/surfing/how-to-stall-a-surfboard/amp), [Florence](https://stabmag.com/news/how-to-backside-tuberide-in-big-waves-by-john-john-florence/)) | 너무 빠를 때 lip 안으로 들어가기 |
| Barrel: pump | 상하로 압축/신전하며 가속 | foam ball이 따라붙을 때 탈출 |
| Aerial (air reverse) | 먼저 속도, lip을 발사대로, 회전, 필요하면 rail grab, 무릎으로 착지 ([guide](https://www.pacificsurf.com/how-to-land-your-first-air-reverse-a-play-by-play-for-progressing-surfers/)) | 속도 + lip 각도 + 착지 시 board 방향 |

### Wipeout 원인
- [검색] pearling(nose가 박힘: 무게가 너무 앞, 늦은 takeoff, 가파른 drop), rail catch(turn 중 잘못된 rail에 압력), 늦은 pop-up, lip에 맞음, spin out(tail 접지 상실), free fall, 파도 선택 실수. [pearling](https://www.surfertoday.com/surfing/how-to-avoid-nosediving-pearling-in-surfing/amp), [유형](https://www.redbull.com/ie-en/types-of-surfing-wipeouts)
- [추론] foam ball에 먹힘, 너무 높은 line에서 lip과 함께 넘어감(over the falls)도 넣습니다. 게임에서는 **착지 각도, rail 방향, lip과의 거리** 세 값으로 판정하면 원인을 화면에 설명할 수 있습니다.

---

## 3. 대회 채점 (WSL)

- [검색] wave당 최대 10점. **가장 높은 두 wave의 합(최대 20점)**이며 타는 wave 수 제한은 없습니다. [WSL rules](https://www.worldsurfleague.com/pages/rules-and-regulations)
- [검색] 심판 5명 중 최고/최저를 빼고 3명 평균. heat 길이는 자료에 따라 20~35분. [Red Bull guide](https://www.redbull.com/ca-en/users-guide-to-the-world-surf-league)
- [검색] 평가 요소: commitment와 difficulty, innovative/progressive manoeuvres, major manoeuvre의 결합, variety, speed/power/flow. [WSL explainer](https://worldsurfleague.com/posts/479058/surf-judging-explained)
- [검색] priority interference를 하면 보통 최고 wave 하나만 인정됩니다.
- [추론] 게임에 그대로 쓰기 좋습니다. 반복 기술 감점(variety), pocket 근접도(commitment), 기술 사이 속도 유지(flow), "Best 2"가 만드는 마지막 파도의 긴장.

---

## 4. 기존 서핑 게임

| 게임 | 잘한 점 | 불만 [검색] |
|---|---|---|
| [Kelly Slater's Pro Surfer](https://en.wikipedia.org/wiki/Kelly_Slater%27s_Pro_Surfer) (2002) | Metacritic 77~82. 연습하면 보람 있다는 [평](https://nintendoworldreport.com/review/3969/kelly-slaters-pro-surfer-gamecube) | camera가 시야를 가려 mission을 방해 ([GameZone](https://gamezone.com/?p=97792)), 정밀 조작의 진입 장벽 |
| SSX Tricky (snowboard) | trick 깊이, meter를 채워 여는 uber trick, 큰 연출 ([GameSpot](https://www.gamespot.com/reviews/ssx-tricky-review/1900-2830255/)) | 처음 익히기 번거로움, 의도치 않은 trick ([user review](https://gamespot.com/ssx/user-reviews/2200-80049/)) |
| [True Surf](https://apps.apple.com/US/app/id1177819604) (mobile) | 물리와 사실감. 양 엄지 swipe로 pumping/stall ([Inertia](https://www.theinertia.com/surf/we-played-the-wsls-new-iphone-video-game-and-its-actually-super-fun/)). App Store 3.9 | 조작이 배우기 어려움, swipe 방향이 화면과 반대라 느낌, 느린 progression, 과금 |
| [The Endless Summer Surfing Challenge](https://www.thexboxhub.com/the-endless-summer-surfing-challenge-review/) | | 조작 반응 부족, 버그, 금방 질림 (2/5) |
| [YouRiding](https://store.steampowered.com/app/1725680) | 사실적인 surf/bodyboard | mobile판: 방향키식 조작이 둔함, PC용 안내가 남아 있음 |
| [Barton Lynch Pro Surfing](https://www.surfer.com/news/barton-lynch-pro-surfing-video-game-review) | core 서퍼에게 호평, 조작 직관적이라는 평도 | camera(zoom out 부족), 긴 학습 곡선, wave 위 입력 누락 |
| [Virtual Surfing](https://store.steampowered.com/app/993340/Virtual_Surfing/) | 조절 가능한 camera mode 3종 | Steam "Mixed". 구체적 불만은 확인 못 함 |
| [Surf World Series](https://legacy.prod.metacritic.com/game/xbox-one/surf-world-series) (2017) | 그래픽과 분위기 | Metascore 59 (XB1). 직관에 어긋난 조작, trick pre-load, 서퍼를 마주 보는 camera, 반복적 콘텐츠 |

[추론] 공통 실패는 **camera가 다음 section을 못 보여 주는 것**, **조작을 배우기 전에 지치는 것**, **파도가 매번 같은 것**입니다. 세로 화면은 옆 시야가 좁으므로, 진행 방향을 비스듬히 안쪽으로 보는 camera와 속도에 따른 look-ahead/pull back이 필요합니다.

---

## 5. 한 손 엄지 조작

### 5.1 잡는 방식과 닿는 영역
- [검색] Hoober 관찰(1,333명): 한 손 49%, 받치고 다른 손 36%, 두 손 15%. 하단이 편하고 상단이 멉니다. 오른손 기준 하단 우측 모서리와 우상단은 정확도가 낮습니다. [Smashing](https://smashingmagazine.com/2016/09/the-thumb-zone-designing-for-mobile-users)
- [추론] 조작 영역은 화면 전체(HUD 제외), 상시 버튼은 하단 중앙에서 반경 안쪽에 둡니다. 최소 target 48 CSS px. 왼손잡이를 위해 좌우 대칭으로 만듭니다.

### 5.2 Relative virtual stick [추론]
- touch 시작점을 원점으로 삼는 floating 방식. dead zone 6~8 CSS px, 최대 반경 56~72 px, scaled radial dead zone ([원리](https://www.gamedeveloper.com/disciplines/doing-thumbstick-dead-zones-right)).
- 손가락이 최대 반경을 넘으면 원점을 따라오게 해 즉시 반대 방향이 먹게 합니다.
- 좌우 = rail/방향, 상하 = face를 오르내림(압축), flick = snap/air, 누른 채 정지 = stall. 확정 전에 실기에서 조정합니다.

### 5.3 Latency
- [검색] 직접 touch drag의 지연은 몇 ms 차이도 감지되고, 수행 저하는 drag 약 25 ms부터라는 연구가 있습니다. [Jota 2013](https://unpaywall.org/10.1145%2F2470654.2481317), [Ng 계열](https://webdocs.cs.ualberta.ca/%7Ewfb/publications/C-2014-GI-Latency.pdf)
- [직접] `getCoalescedEvents`/`getPredictedEvents`: iOS Safari 18.2+, Chrome Android 58+/77+.
- [추론] pointer event를 받는 즉시 상태에 저장하고 rAF에서 읽습니다. 입력 직후 첫 frame에 board 기울기와 spray가 반응해야 합니다.

### 5.4 Browser 지원 [직접] (browser-compat-data 8.1.14)

| 기능 | iOS Safari | Chrome Android |
|---|---|---|
| `navigator.vibrate` | **미지원** | 32+ (60부터 user gesture 필요) |
| `touch-action: none` | 13+ | 36+ |
| `dvh`/`svh`/`lvh` | 15.4+ | 108+ |
| `env()` (safe area) | 11.3+ | 69+ |
| `screen.orientation.lock` | **미지원** | 38+ |
| Element fullscreen | **iPhone 미지원** (iPad만, 제약 있음) | 71+ |
| Screen Wake Lock | 18.4+ (16.4~18.3은 홈 화면 web app에서 안 됨) | 84+ |

- [검색] iOS 17.4의 `<input type="checkbox" switch>` haptic 우회는 **26.5부터 script toggle로는 동작하지 않는다**는 개발자 보고가 있습니다. [flarum issue](https://github.com/flarum/framework/issues/4694). 직접 누르는 tap에만 반응합니다.
- [검색] iOS Safari에서 `overscroll-behavior`가 pull-to-refresh를 막지 못한다는 [WebKit bug](https://bugs.webkit.org/show_bug.cgi?id=275947)가 있습니다. canvas에 `touch-action: none`을 직접 지정합니다.
- [추론] `viewport-fit=cover` + `env(safe-area-inset-*)`, 높이는 `100dvh`. 가로로 돌리면 "세로로 돌려 주세요" overlay. haptic은 Android 보너스로만 쓰고, 타격감은 소리, 화면, 시간으로 만듭니다.

---

## 6. Mobile WebGL2 성능

### 확인한 조언
- [검색] tile GPU: framebuffer를 bind한 직후 `clear` 또는 `invalidateFramebuffer`, 다시 안 쓸 depth는 invalidate해서 store를 피합니다. MSAA resolve는 tile 위에서 처리합니다. 참고로 Adreno 540/650의 tile memory는 1 MB, 740은 약 2 MB입니다. [Meta](https://developers.meta.com/horizon/blog/loads-stores-passes-and-advanced-gpu-pipelines/)
- [검색] 투명체는 뒤에서 앞으로, depth test on / write off. `discard`, alpha-to-coverage, `gl_FragDepth`는 early depth 제거를 방해합니다. [Arm](https://developer.arm.com/community/arm-community-blogs/b/mobile-graphics-and-gaming-blog/posts/hidden-surface-graphics-removal-methods-in-mali-gpus)
- [검색] `getError`/`getParameter`는 동기 stall. 압축 texture를 씁니다. [MDN](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)
- [검색] pixel ratio 상한이 가장 큰 절감 수단이라는 것이 forum/blog의 공통 의견입니다(상한 1.5~2). [three.js forum](https://discourse.threejs.org/t/low-fps-on-ios-mobile-with-pixel-ration-set-as-window-devicepixelratio/4963)
- [검색] 발열: 지속 부하 성능 저하가 기기와 test에 따라 약 15~70%로 보고됩니다. 게임 조건과 직접 비교는 안 됩니다. [Notebookcheck](https://www.notebookcheck.net/Top-smartphone-throttles-to-70-performance-in-test-and-it-seems-to-make-absolutely-no-difference.1240291.0.html)
- [검색] iOS: 18.2 이후 [context lost](https://bugs.webkit.org/show_bug.cgi?id=286297) 보고가 있습니다. 메모리 상한은 Apple이 공개하지 않았고 300~500 MB라는 [추정](https://blog.solaya.ai/blog/webgl-memory-limits-mobile)은 신뢰도가 낮습니다.

### 시작 예산 [추론] (실기 측정 전 가설)

| 항목 | 값 |
|---|---|
| 목표 | 60 fps, 최저 tier는 30 fps 고정 |
| GPU frame time | 11 ms 이하 (발열 여유) |
| Render 해상도 | DPR 상한 1.5에서 시작, 1.0~2.0 dynamic resolution |
| Draw call / triangle | 100 이하 / 150k 이하 |
| Texture 메모리 | 128 MB 이하 |
| Particle | instanced 2,000 이하, 큰 반투명 겹침 2~3겹 이하 |
| Post | 합친 최종 pass 1개 + 낮은 해상도 bloom. SSAO/SSR/DOF 없음 |
| HDR target | half-float 1개. `EXT_color_buffer_float`/`half_float` 확인 후 RGBA8 fallback |
| Precision | fragment는 `mediump` 우선, 파도 좌표, UV scroll, 시간은 `highp` 또는 주기로 wrap |

`webglcontextlost` 복구, 탭이 숨으면 정지, 입력 없는 menu에서는 frame 제한을 넣습니다.

---

## 7. 바다와 거품 (mobile용)

| 효과 | 방법 |
|---|---|
| 얇은 lip의 투과광 | [검색] 두께와 view·(-light) 역광 항을 곱하는 [Frostbite translucency](https://frostbite.com/frostbite/news/approximating-translucency-for-a-fast-cheap-and-convincing-subsurface-scattering-look) 근사. [추론] 파도 mesh를 직접 만드니 두께를 vertex attribute로 bake해 청록색을 더함 |
| 거품 | [검색] wave 위상/파고에 거품 texture를 gate, crest 뒤에 생기고 빨리 사라짐 ([Game Developer](https://www.gamedeveloper.com/programming/3d-water-effects-here-s-what-s-involved-), [mobile 사례](https://bitreal.github.io/Technical-Art-Blog/2026/03/04/ocean_waves_shader.html)). [추론] packed noise 2장을 다른 속도로 scroll, threshold로 lace 무늬, 탄 자리는 작은 trail texture |
| Spray | [추론] instanced billboard, CPU 계산 없이 vertex shader에서 탄도 운동. lip 가장자리와 tail에서 방출, soft particle 대신 크기와 alpha curve |
| Caustics | [검색] 같은 texture를 두 scale/방향으로 읽어 `min`, 필요하면 RGB를 어긋나게 ([Zucconi](https://www.alanzucconi.com/2019/09/13/believable-caustics-reflections/)). [추론] 얕은 reef와 barrel 안쪽에만 |
| Sun glitter | [추론] 저각도 태양, 두 겹 normal, 높은 exponent. 멀수록 roughness를 키워 깜박임 억제 |
| Bioluminescence | [검색] dinoflagellate가 **전단 응력**에 반응해 빛남. 발광 peak 약 472 nm ([Hamburg](https://www-archiv.fdm.uni-hamburg.de/b-online/library/bioluminescence/Dino_bl.html), [UCSD](https://today.ucsd.edu/story/new-study-uses-simulations-to-reveal-bioluminescent-light-intensity-in-breaking-waves)). [추론] 야간 stage에서 lip 충돌, rail 자취, 손 끌기처럼 **휘저은 곳만** 청색 emissive + 짧은 감쇠 |

[추론] 바다 전체 simulation은 쓰지 않습니다. 타는 파도는 단면 spline을 peel 방향으로 sweep한 전용 mesh, 먼 바다는 Gerstner 2~4개.

---

## 8. 설계에 반영할 것 [추론]

- 파도가 곧 level입니다. α, 파고, vortex ratio를 section마다 바꿔 barrel, air ramp, closeout을 만듭니다.
- ride는 10~30초, 채점은 wave당 10점과 Best 2.
- iPhone에는 haptic, fullscreen, 방향 고정이 없다고 가정합니다.
- 첫 milestone은 파도 + lip + 거품 + spray 장면의 실기 benchmark입니다.

## 9. 확인하지 못한 것
- Hutt et al. 등급별 peel angle/파고 표의 실제 값
- Longuet-Higgins cubic의 parametric 식, Mead & Black의 intensity 등급표와 회귀식 원문
- WSL 2026 rule book 원문 (점수 구간 이름, 채점 단위, interference 조문)
- snap, floater, aerial의 biomechanics 연구. 회전 각속도, airtime 수치
- pumping의 속도 증가량 측정
- Virtual Surfing의 구체적 비평, True Surf/SSX 평론 원문
- mid-range phone의 실제 draw call/fill-rate 한계, half-float와 `mediump`의 비용
- iOS 저전력 모드의 rAF 제한, 최신 iOS의 WebGL 메모리 상한
- sun glitter의 specular antialiasing 자료
- virtual stick 반경과 dead zone의 근거 있는 값
