# Melee combat & game feel 리서치 노트

대상: desktop browser용 3인칭 sword-combat action (parry, dodge, boss fight), keyboard/mouse + gamepad.
조사일: 2026-12-29.

## 0. 읽는 법과 신뢰도

| 표시 | 뜻 |
|---|---|
| **[공식]** | platform holder 문서나 spec 계열 |
| **[개발자]** | 개발자 talk/interview/column (번역, 2차 보도 포함) |
| **[커뮤니티]** | wiki, forum, datamine. **community-measured, 공식 수치 아님** |
| **[추론]** | 이 노트 작성자의 해석 또는 제안 |
| **[미확인]** | 확인하지 못함 |

**중요한 한계**
- 조사 환경의 network 제한으로 `media.gdcvault.com`, `blog.playstation.com`, `eldenring.wiki.fextralife.com` 원문 접근이 막혔고, 이후 원문 fetch를 중단했다. **Xbox Accessibility Guideline 103/108/117 세 건만 원문을 읽었고, 나머지는 모두 search 결과의 요약/발췌 수준**이다. 수치를 확정값으로 쓰기 전에 원문을 다시 확인해야 한다.
- frame을 ms로 환산한 값은 따로 적지 않으면 작성자의 계산이다. 30fps 1f = 33.3 ms, 60fps 1f = 16.7 ms.

---

## 1. Frame data (startup / active / recovery, parry, i-frame, buffer, cancel, hitstop)

### Sekiro
- [커뮤니티] deflect active 기본 12f (60fps 기준, 200 ms). Guard를 연타하면 4f 이하, 아주 빠른 연타는 0까지 줄어든다고 서술. https://sekiroshadowsdietwice.wiki.fextralife.com/Deflection
- [커뮤니티] DSAnimStudio 분석으로 frame 1-12 deflect, 13-36 block (60fps)이라는 보고가 검색 요약에 있었으나 해당 분석의 원 URL은 분리하지 못했다. [미확인]
- **상충**: 예전 wiki를 인용한 글은 기본 30f(약 500 ms), 최소 7f라고 한다. https://steamcommunity.com/app/814380/discussions/0/1745645926459743476/ 200 ms와 500 ms 중 어느 것이 맞는지는 원 데이터 확인이 필요하다.

### Souls series / Elden Ring
- [커뮤니티] Dark Souls 1: 일반 roll i-frame 11f, ninja flip 13f, mid roll 전체 33f (30fps 원판 기준으로 보이나 page의 fps 표기는 미확인). https://darksouls.fandom.com/wiki/Rolling
- [커뮤니티] Dark Souls 3: roll i-frame 12f = 0.4초 (30fps 환산과 일치). https://github.com/gastevens/dark-souls-3-mechanics-cheat-sheet/blob/master/ds3mechanicscheatsheet.md
- [커뮤니티] Dark Souls 2: i-frame이 Agility에 따라 5-16f, 1f = 1/30초. https://darksouls2.wikidot.com/agility
- [커뮤니티] Dark Souls 3 parry table (**60fps 표기**): 예) Small Shield startup 10f / active 10f, Bare Fist 8f / 8f. https://darksouls3.wikidot.com/parry
- [커뮤니티] Elden Ring dodge 수치는 30fps 기준 wiki에 정리되어 있으나 값은 읽지 못했다. https://eldenring.wiki.fextralife.com/Dodging [미확인]
- [커뮤니티] input buffer: 긴 buffer 때문에 의도치 않은 roll이 나간다는 불만이 많다 (1-2초라는 체감 주장은 측정값 아님). https://steamcommunity.com/app/1245620/discussions/0/3183488149023495553/ , https://www.resetera.com/threads/the-input-buffer-in-elden-ring-is-the-worst-ive-ever-experienced.564406/page-3
- [추론] 교훈: buffer는 짧게, 그리고 **가장 최근 입력이 이전 입력을 덮어쓰게** 만든다.

### Devil May Cry
- [커뮤니티] Royal Guard perfect guard 6f, 이전작과 동일하다는 서술 (60fps 가정 시 100 ms; page의 fps 표기 미확인). https://devilmaycry.fandom.com/wiki/Royalguard_Style
- [커뮤니티] jump cancel(Enemy Step)은 타격 순간에 입력해 attack을 끊는 방식으로 설명된다. https://www.resetera.com/threads/did-you-ever-get-into-jump-cancelling-in-devil-may-cry.109314/
- DMC의 startup/recovery, hitstop 수치: [미확인]

### Bayonetta
- [커뮤니티] Witch Time dodge window가 약 3f라는 forum 추정. 측정 방법이 없어 신뢰도 낮음, fps 미확인. https://www.resetera.com/threads/rttp-lttp-bayonetta-witch-may-cry.304151/
- [커뮤니티] Dodge Offset: attack button을 누른 채 dodge하면 combo string이 유지된다. https://gamefaqs.gamespot.com/boards/228833-bayonetta/76344232 , https://screenrant.com/dodge-offset-bayonetta-nier-metal-gear-rising-platniumgames/
- [개발자] Kamiya는 Dodge Offset이 직접 플레이하며 생긴 mechanic이라고 설명 (fan transcript). https://lparchive.org/Bayonetta/Update%2050

### God of War (2018)
- startup/active/recovery, parry frame: [미확인]
- [개발자] 가까운 camera에 맞춰 combat을 다시 설계했고, hit reaction의 큰 뒤로 밀림, 콤보 중 대상이 밀려나는 문제를 돕는 Strike Assist 등을 다룬다. https://gdcvault.com/play/1026423/ , slides: https://media.gdcvault.com/gdc2019/presentations/Sheth_Mihir_EvolvingCombat.pdf
- [개발자] hit 순간 대상을 hit pose로 바로 전환하고 공격자와 대상을 그 첫 frame에 잠깐 멈추는 기법. https://blog.playstation.com/2022/10/04/game-developers-explain-what-makes-god-of-war-2018s-combat-tick/

### Ghost of Tsushima
- [개발자] 사람이 visual cue에 반응하는 데 약 0.3초 걸린다는 전제로, 연속 공격의 첫 타는 읽기 쉽게, 뒤는 빠른 후속타로 구성. https://blog.playstation.com/?p=332432 , 요약 보도: https://www.pushsquare.com/news/2020/06/ghost_of_tsushimas_katana_combat_influenced_by_real_world_reaction_speeds
- [개발자] 직전 타이밍의 block은 perfect parry가 되어 적을 stun, 강공격은 cancel 가능. https://www.destructoid.com/ghost-of-tsushima-has-a-perfect-parry-and-attack-canceling/
- ms 단위 window: [미확인] (guide의 "0.25-0.5초"는 신뢰도 낮음 https://www.gameskinny.com/3y772/ghost-of-tsushima-parry-guide )

### Monster Hunter
- [커뮤니티] World 기본 evade i-frame 9f(약 0.25초라고 서술), Evade Window +4에서 15f. 6f, 0.2초라는 글도 있어 **상충**하며 9f와 0.25초의 fps 기준도 맞지 않는다. https://steamcommunity.com/app/582010/discussions/0/3393916911756914595
- [커뮤니티] Rise의 normal roll 약 4f라는 주장. https://gamefaqs.gamespot.com/boards/300976-monster-hunter-rise/79995810
- [개발자] Wilds beta에서 hitstop을 World보다 약하게 했다가 "약하다"는 반발을 받아 다시 강화. https://www.gamesradar.com/games/monster-hunter/putting-beta-feedback-into-action-monster-hunter-wilds-devs-show-off-improved-hitstop-and-reworked-weapons-that-feel-how-you-remember-them/ , https://www.thegamer.com/monster-hunter-wilds-will-have-hitstop-at-launch/

### Cancel rules 정리 [추론]
좋은 parry 중심 action의 공통분모로 다음을 제안한다.
- startup 초반은 dodge/parry로 cancel 가능 (feint 허용, 반응성).
- active 구간은 cancel 불가 (commitment).
- recovery는 dodge/parry cancel이 일찍, 다음 attack cancel은 combo window에서.
- hit가 맞았을 때(on-hit)는 whiff보다 cancel을 더 일찍 허용.
- dodge 뒤에도 combo 단계가 유지되면(Dodge Offset 방식) 공격 흐름이 끊기지 않는다.

---

## 2. Camera

### 확인한 것
- [개발자] John Nesky "50 Game Camera Mistakes": collision에는 단순한 sphere check를 쓰고, avatar collision radius를 visual model보다 크게 해 near plane 관통을 막으며, occlusion은 camera를 당겨서 해결하고, 서로 독립된 힘들이 camera를 두고 싸우게 하지 말라는 취지 (요약본 기준). https://gdcvault.com/play/1020460/50-Camera , https://www.gameanim.com/2016/04/09/50-game-camera-mistakes/
- [개발자] shake는 `trauma`(0-1, 시간에 따라 감소)를 두고 `shake = trauma^2` 또는 `^3`, random 대신 Perlin noise 사용. 3D에서는 translation 말고 rotation 위주. http://www.mathforgameprogrammers.com/gdc2016/GDC2016_Eiserloh_Squirrel_JuicingYourCameras.pdf
- [개발자] GoW 2018은 off-screen 공격을 빨간 indicator, 주변의 대기 중인 적을 흰 화살표로 알렸다. radar/minimap은 피했다. https://media.gdcvault.com/gdc2019/presentations/Sheth_Mihir_EvolvingCombat.pdf
- [공식] camera shake, bobbing, motion blur는 피하거나 끌 수 있게, FOV 조절, camera 감도(가로/세로), 자동 camera 이동 끄기 제공. https://learn.microsoft.com/xbox/accessibility/xbox-accessibility-guidelines/117

### 제안 [추론]
- **Lock-on**: toggle(middle click / R3). 대상 선택은 화면 중심과의 각도 우선, 거리 보조. 전환은 stick flick 또는 mouse wheel(mouse 이동으로 전환하면 오작동 위험). 해제 거리 약 20 m, 가림이 1.5초 이상 지속되면 해제. 대상 사망 시 다음 대상으로 부드럽게 이동.
- **Framing**: boss와 player를 함께 담는다. 거대한 boss는 lock point를 상체에 두고 가까워지면 pitch/distance를 조금 늘린다.
- **Collision**: sphere cast, 당길 때는 빠르게(약 50 ms), 복귀는 느리게(약 300 ms). arena는 camera에 친화적으로(넓은 원형, 가느다란 기둥 금지).
- **FOV**: vertical 45-55도에서 시작(16:9 가로 약 73-85도), slider 제공. ultrawide 확인. 업계 표준값을 확인한 것은 아니다.
- **Shake**: parry/heavy/boss slam에만 크게. light hit는 거의 없음. 0-100% slider. telegraph를 읽어야 하는 순간에는 억제.

---

## 3. Enemy & boss design

### Telegraph / fairness
- [개발자] 반응 시간 약 0.3초를 전제로 첫 타를 읽기 쉽게 (Ghost of Tsushima, 위 1절).
- [커뮤니티] 피해가 큰 공격일수록 길고 분명한 telegraph, animation + VFX + audio를 겹쳐서. https://scottfinegamedesign.com/sfgd-notes/2026/8/10/sf-game-design-notes-16-a-look-at-telegraphs (hobby/2차 자료)
- [추론] 공정함의 조건: (1) 공격마다 고유한 silhouette과 sound, (2) telegraph 시작에서 hit까지 반응 시간 + 입력 여유, (3) 후반 tracking 중단(active 직전 100-150 ms부터 회전 금지), (4) hitbox와 VFX 일치, (5) 같은 pose에서 갈라지는 delayed variation은 분기점에서 다시 읽을 cue 제공, (6) 화면 밖 공격은 예고 필수.

### Attack tokens (multi-enemy)
- [개발자] GoW 2018: on/off screen, camera 기준 각도, 거리로 순위를 매기고 고정 pool의 aggression token을 순서대로 배분. https://media.gdcvault.com/gdc2019/presentations/Sheth_Mihir_EvolvingCombat.pdf
- [개발자/2차] DOOM(2016): 공격 종류별 제한된 token. https://www.gamedeveloper.com/design/cyber-demons-the-ai-of-doom-2016-
- [개발자] Kingdoms of Amalur "Kung-Fu circle": player 주변 slot과 attack capacity. https://www.gameaipro.com/GameAIPro/GameAIPro_Chapter28_Beyond_the_Kung-Fu_Circle_A_Flexible_System_for_Managing_NPC_Attacks.pdf
- [추론] 우리: 동시 melee token 1(어려움 2), off-screen 적은 우선순위 낮춤.

### Posture / stagger
- [개발자] Sekiro: perfect deflect 같은 행동이 상대 posture를 깎고, 무너지면 finishing blow 기회. https://www.redbull.com/gb-en/sekiro-shadows-die-twice-interview , https://bagoum.medium.com/sekiro-dengeki-interview-with-miyazaki-translated-7fb6c54b531c
- [추론] posture는 "방어를 잘하는 것이 곧 공격"이 되게 한다. 짧은 게임의 핵심 loop로 적합. posture 회복은 지연 후 시작하고, HP가 낮을수록 느리게 해서 HP 공격에도 의미를 준다.

### Phase 구조 [추론]
- boss 1체, 2-3 phase. phase 1: 기본 3-5 pattern(가르치기). phase 2(HP 약 50%): 짧은 transition, 기존 pattern 변주 + 신규 1-2개. 처음 보는 공격을 즉사급으로 두지 않는다.
- 사망 후 retry는 3초 이내, intro cutscene은 skip. phase 2 checkpoint는 option.
- 참고(hobby 자료): 50% HP에서 transformation 후 telegraph 단축 + 신규 move. https://pixelohm.itch.io/boss-game-starter-kit/devlog/1862415/how-to-make-a-boss-fight-feel-fair-telegraph-attack-recover-godot-4

### Difficulty & accessibility
- [공식] XAG 108: difficulty preset은 이상적으로 4개 이상, 진행을 잃지 않고 언제든 변경, ultra-low 난이도, mechanic별 개별 조절, 비하하지 않는 이름, single player는 언제든 pause. https://learn.microsoft.com/xbox/accessibility/xbox-accessibility-guidelines/108
- [공식] XAG 103: 중요한 cue는 두 개 이상의 감각으로, 색만으로 구분 금지, haptic은 다른 cue와 함께. https://learn.microsoft.com/xbox/accessibility/xbox-accessibility-guidelines/103
- [공식] XAG 107: 대체 input과 remap, 연타/길게 누르기의 대안. https://learn.microsoft.com/xbox/accessibility/xbox-accessibility-guidelines/107
- [공식] XAG 110: haptic on/off와 강도 조절. https://learn.microsoft.com/xbox/accessibility/xbox-accessibility-guidelines/110
- [추론] 우리 option: preset 4개(Story/Easy/Normal/Hard), assist(parry window x1.5, game speed 70-100%, damage 배율), hold-to-block, shake/flash/rumble slider, FOV, key remap, unblockable은 색 + icon + 전용 sound.

---

## 4. Hit feedback

### 확인한 것
- [개발자/fan 번역] Sakurai: hitstop 중 맞은 쪽을 흔든다(지상은 좌우, 공중은 상하), 공격자 쪽 움직임은 거의 안 보일 정도, 속성에 따라 길이 차등, 다수를 베는 게임은 hitstop을 적게 쓴다. https://sourcegaming.info/2015/11/11/thoughts-on-hitstop-sakurais-famitsu-column-vol-490-1/
- [커뮤니티] Smash는 damage에 비례하고 상한이 있는 공식을 사용. https://www.ssbwiki.com/Hitlag
- [2차 자료] impact는 sharp transient + mid body + low weight + 짧은 tail로 layer하고 같은 순간에 정렬. body만 있으면 먹먹하고 transient만 있으면 가볍다. https://splice.com/blog/design-weapon-sound-video-games/ , https://exputer.com/features/what-makes-combat-hits-feel-heavy-action-games/
- [개발자] haptic intensity를 SFX와 같은 parameter로 동기화한 사례 (VR, Meta). https://developers.meta.com/horizon/blog/asgards-wrath2-and-haptics-studio/

### 제안 [추론]: 타격 1회의 event stack (모두 같은 frame에 시작)
1. hitstop (공격자/대상의 animation과 VFX만 정지. **input 수집, camera, UI는 정지 금지**; hitstop 중 입력은 buffer)
2. 대상 hit pose 즉시 전환 + 진동 + 1-2 frame flash (photosensitivity 고려해 낮은 대비)
3. slash 방향과 일치하는 spark/trail, 방어/parry/살 타격은 서로 다른 색과 모양
4. sound: whoosh(startup 끝) + transient/body/low, pitch +-5% random, parry는 고유한 고음 "clang"
5. rumble (아래 표), camera kick
6. knockback/stagger animation. boss는 일반 hit에는 additive flinch만, posture break에서 큰 reaction

Rumble 시작값 (`dual-rumble`): light 40 ms / weak 0.4, heavy 90 ms / strong 0.6, parry 80 ms / 0.7, perfect 120 ms / 0.9, 피격 160 ms / strong 1.0. 근거 수치를 찾지 못한 순수 제안값.

---

## 5. Browser input

- **Latency**: [공식] Chrome은 mousemove/pointermove 같은 continuous event를 rAF 직전에 정렬해 전달하고, keydown/mousedown 같은 discrete event는 즉시 전달한다. https://developer.chrome.com/blog/aligning-input-events [연구] latency 영향의 threshold는 game과 조건에 따라 크게 다르다. https://epub.uni-regensburg.de/55325/1/3611070.pdf , https://epub.uni-regensburg.de/78952/1/varying-latency-chi26.pdf
  [추론] event에서 state만 기록하고 rAF에서 처리. parry/dodge 판정은 `event.timeStamp` 기준. fixed timestep simulation(120 Hz) + render interpolation. GPU 무거운 post effect는 frame queue를 늘릴 수 있으니 측정.
- **Pointer Lock**: [공식] `unadjustedMovement`(mouse acceleration 제거)는 지원하지 않으면 실패할 수 있어 fallback 필요. 사용자가 기본 unlock 제스처로 빠져나오면 새 user gesture 전에는 재lock이 실패한다. https://www.w3.org/TR/pointerlock-2/ , https://developer.mozilla.org/en-US/docs/Web/API/Element/requestPointerLock
  [추론] `pointerlockchange`에서 자동 pause, "클릭해서 계속" 화면.
- **Gamepad API**: [공식] user가 controller를 조작하기 전에는 `getGamepads()`가 비어 있고, 지원 layout은 `mapping === "standard"`. https://w3c.github.io/gamepad/
  [추론] rAF마다 poll, edge detect 직접 구현, standard가 아니면 remap 화면, disconnect 시 pause. secure context 요건은 자료가 상충하므로 HTTPS로 배포. [미확인]
- **Rumble**: [공식] `vibrationActuator.playEffect("dual-rumble", ...)`는 Baseline이 아니며 새 호출이 이전 effect를 덮어쓴다. https://developer.mozilla.org/en-US/docs/Web/API/GamepadHapticActuator/playEffect
  [추론] feature detect, 우선순위 queue(피격 > perfect parry > 그 외). browser별 지원 version은 [미확인].
- **Audio unlock**: [공식] user gesture 밖에서 만든 AudioContext는 `suspended`; click에서 `resume()`. `latencyHint: "interactive"`, `baseLatency`/`outputLatency`로 확인(지원 편차). https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API/Best_practices , https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/AudioContext
  [추론] title의 "Start" 클릭 하나에서 audio resume + fullscreen + pointer lock + SFX decode를 처리(permission prompt 순서는 실기 확인). Safari/Chrome의 `interrupted` state도 resume 대상.
- **Key conflicts (Ctrl+W 등)**: [공식] Keyboard Lock API는 **fullscreen에서** `KeyW`를 lock하면 Ctrl+W도 app에 전달한다. Chrome/Edge 지원, Firefox/Safari 미지원. 2초 Esc 길게 누르기로 탈출. https://developer.mozilla.org/en-US/docs/Web/API/Keyboard/lock , https://developer.chrome.com/docs/capabilities/web-apis/keyboard-lock , permission 변경: https://developer.chrome.com/blog/better-full-screen-mode
  [추론] **Ctrl과 Alt에는 action을 배정하지 않는다** (lock은 보조 수단). 기본안: WASD 이동, LMB light, F 또는 LMB 길게 heavy, RMB parry/block, Space dodge, Shift sprint, MMB/Tab lock-on. `contextmenu`, Space, Tab의 기본 동작 `preventDefault`. 전투 중 `beforeunload` 경고(동작 조건은 [미확인]). `blur`/`visibilitychange` 때 눌린 key state 초기화 + pause.

---

## 6. 20-40분 짧은 action game: 칭찬과 비판

표본이 작고 2차 자료가 섞여 있다. 정확히 20-40분 길이 작품의 review 모음은 찾지 못했다. 가장 가까운 비교군은 boss rush(Furi, 수 시간), Titan Souls다.

칭찬
- boss 전투 자체에 집중한 밀도, 짧지만 다양한 boss. https://www.useapotion.com/2016/07/review-furi/ , https://bp-reviews.blogspot.com/2026/04/titan-souls.html
- 어렵지만 공정하다는 느낌, sound로 parry timing을 읽을 수 있음. https://gamefaqs.gamespot.com/boards/182190-furi/74015723 [커뮤니티]

비판
- dodge 반응성 부족, mid-fight checkpoint 부재로 인한 retry 피로. https://www.destructoid.com/reviews/review-furi/
- 전투 사이의 느린 걷기 구간 (호불호), 처음 보면 반응으로 못 막는 parry rhythm. https://gamefaqs.gamespot.com/ps4/366839-furi-onnamusha/reviews/162906 [커뮤니티]
- 한 가지 idea가 반복되면 후반에 지루해짐. https://www.gamespot.com/reviews/titan-souls-review/1900-6416098/
- input delay는 평가를 크게 깎는다. https://indieinsights.org/s-tier-visuals-f-tier-hitboxes-princess-of-the-water-lilies-review/

[추론] 30분 게임의 우선순위: 반응성 > telegraph 가독성 > 타격감 > boss 1체의 완성도 > 분량. 이동 filler는 없애고, 첫 3분 안에 parry의 쾌감을 경험하게 한다.

---

## 7. Starting tuning table (모두 제안값, playtest 필요) [추론]

frame이 아니라 ms로 구현한다. 위 작품의 수치를 복제한 것이 아니라 그 범위를 참고한 시작점이다.

| 항목 | 시작값 (ms) | 시험 범위 | 비고 |
|---|---|---|---|
| Light attack startup / active / recovery | 180 / 100 / 320 | 150-250 / 80-130 / 250-400 | 3타 chain, 총 600 |
| Light: 다음 타 cancel 시점 | recovery 시작 +120 | 80-200 | whiff면 +220 |
| Light: dodge/parry cancel | startup 처음 100, recovery +60부터 | | active 중 불가 |
| Heavy attack startup / active / recovery | 450 / 130 / 520 | 380-600 / 100-160 / 420-650 | startup 처음 200만 cancel, dodge cancel은 recovery +200 |
| Parry startup | 0 (같은 simulation tick) | 0-33 | |
| Perfect parry window | 0-100 | 66-130 | 피해/posture 반사 최대 |
| Parry window (normal) | 0-200 | 150-250 | 100-200 구간, 이후 hold는 block |
| Parry 연타 penalty | 400 안에 재입력 시 window 50% | 최소 60 | 성공하면 즉시 초기화 |
| Parry whiff recovery | 250 | 200-350 | dodge cancel 가능 |
| Dodge i-frame | 30-330 (300) | 250-360 | |
| Dodge total | 550 | 450-650 | 이동 약 3.5 m, 400부터 attack cancel |
| Input buffer: attack | 150 | 100-250 | 최신 입력이 덮어씀 |
| Input buffer: dodge/parry | 120 | 80-200 | parry가 늦게 발동하지 않게 짧게 |
| Coyote: parry 늦은 입력 허용 | 0 | 0-50 (assist) | |
| Hitstop: light | 60 | 40-80 | |
| Hitstop: heavy | 110 | 90-140 | |
| Hitstop: parry / perfect | 90 / 140 | 70-110 / 110-180 | |
| Hitstop: 피격 | 80 | 60-110 | |
| Hitstop: posture break / finisher | 220 | 160-300 | 이후 slow-mo 선택 |
| Boss telegraph: 빠른 첫 타 | 500 | 400-600 | telegraph 시작부터 hit까지 |
| Boss telegraph: heavy / unblockable | 900 | 700-1200 | 전용 sound + icon |
| Boss combo 후속타 간격 | 350 | 300-600 | parry 연타 penalty와 충돌 확인 |
| Boss punish window (combo 후) | 800 | 600-1200 | |

| Posture (최대 100) | Boss가 받는 양 | Player가 받는 양 |
|---|---|---|
| Light hit | 5 | 15 (boss light를 block) |
| Heavy hit | 14 | 30 (boss heavy를 block) |
| Parry | 10 | 8 |
| Perfect parry | 22 | 0 |
| 회복 시작 지연 | 1500 ms | 800 ms |
| 회복 속도 | 8/s x (남은 HP 비율, 하한 0.35) | 20/s (block 유지 중 x1.5) |
| Break | stagger 2500 ms, finisher 가능 | stagger 1200 ms |

---

## 8. 품질 checklist (계속 만들 가치가 있는가) [추론]

testers: 해당 장르 경험자 3명 + 비경험자 3명 이상. 기준값은 제안이며 첫 playtest 전에 확정하고, 사후에 낮추지 않는다.

**Technical (자동 측정, 하나라도 실패하면 수정)**
- [ ] 기준 PC에서 frame time p95 <= 16.7 ms, p99 <= 25 ms, 전투 중 50 ms 초과 hitch 0회/10분
- [ ] input event timestamp에서 반영 frame 제출까지 p95 <= 33 ms; 고속 촬영(240fps) button-to-photon 중앙값 <= 100 ms
- [ ] 30 / 60 / 144 Hz에서 판정 window 오차 <= 1 simulation tick
- [ ] 입력 유실 0 (100회 scripted parry/dodge)
- [ ] camera 관통 0 (arena 전체 sweep), lock-on 비의도 전환 0
- [ ] Chrome/Edge/Firefox에서 완주, gamepad만으로 menu 포함 완주
- [ ] Ctrl+W 등으로 인한 비의도 이탈 0, focus 상실 후 stuck key 0

**Feel / fairness**
- [ ] 사망 직후 "왜 죽었는지" 설명 가능 >= 80%
- [ ] 화면 밖 무예고 피격 0
- [ ] "입력이 씹혔다/늦다" 보고: tester당 평균 <= 1회
- [ ] perfect parry 성공률이 첫 10분에서 마지막 10분으로 상승 (학습 확인)
- [ ] parry 타격감, 조작 반응성, camera 7점 척도 평균 각각 >= 5.5
- [ ] sound off에서도, 화면 shake 0%에서도 telegraph 판독 가능

**Fun / keep gate**
- [ ] 첫 boss clear >= 70% (Normal, 40분 이내), 시도 횟수 중앙값 3-10회
- [ ] retry까지 <= 3초
- [ ] 중도 포기 <= 1/6
- [ ] 6명 중 4명 이상이 요청 없이 retry/재도전하거나 "한 번 더" 의사
- [ ] 2회 iteration 후에도 반응성/타격감 < 4.5면 combat 핵심을 재설계하거나 중단

---

## 9. 확인하지 못한 것
- GoW 2018, Ghost of Tsushima, DMC, Bayonetta의 신뢰할 만한 startup/active/recovery 표
- Sekiro deflect window (200 ms vs 500 ms 상충)
- Elden Ring dodge/i-frame 값, Monster Hunter i-frame 값(상충), Monster Hunter hitstop frame
- GDC slides/PlayStation Blog 원문 (요약만 확인)
- lock-on 전용 1차 자료, FOV 업계 표준값, rumble duration 기준
- browser별 rumble/Keyboard Lock/`unadjustedMovement`의 현재 지원 version
- 20-40분 분량에 특화된 reviewer 평가 데이터
