import type * as THREE from 'three';

/**
 * 좌표계 (파도와 함께 움직이는 틀, 단위 m)
 * +X: 파도가 무너져 가는 방향이자 서퍼의 진행 방향, +Y: 위, +Z: 해변 쪽
 * 파도 벽은 서퍼의 왼쪽(-Z)에 서고 입술은 머리 위를 지나 +Z로 떨어진다.
 * 서퍼는 구피 스탠스(오른발 앞)라서 가슴이 파도 벽(-Z)을 향한다.
 */
export type RideState = 'paddle' | 'popup' | 'ride' | 'air' | 'wipeout' | 'done';

/** 매 프레임 시뮬레이션이 채워 주는 서퍼의 자세 재료. 모든 값은 이미 부드럽게 이어진다. */
export interface RiderPose {
  state: RideState;
  /** 상태에 들어온 뒤 지난 시간(초) */
  t: number;
  /** 보드 중심의 위치와 방향. 보드의 로컬 +X가 노즈, +Y가 데크 위, +Z가 오른쪽 레일 */
  position: THREE.Vector3;
  quaternion: THREE.Quaternion;
  /** 물에 대한 속력(m/s), 대략 0~16 */
  speed: number;
  /** 레일 기울기 -1(파도 벽 쪽, 위로 오르는 턴) ~ +1(바깥쪽, 내려가는 턴) */
  lean: number;
  /** 웅크림 0(선 자세) ~ 1(완전히 웅크림). 펌핑, 배럴, 착지 압축에 쓰인다 */
  crouch: number;
  /** 상체 비틀림 -1~1. 턴보다 조금 먼저 돌아간다 */
  twist: number;
  /** 배럴 안에 있는 정도 0~1 */
  tube: number;
  /** 손을 벽에 대는 정도 0~1과 그 지점(월드) */
  touch: number;
  wall: THREE.Vector3;
  /** 공중 잡기 0~1 */
  grab: number;
  /** 균형이 흔들리는 정도 0~1. 1에 가까우면 팔을 휘젓는다 */
  wobble: number;
  /** 노즈까지 걸어간 정도 0~1. 발걸음이 이 값을 따라간다 */
  nose: number;
  /** 두 발을 모두 노즈에 거는 정도 0~1 */
  ten: number;
}

export interface RiderView {
  /** 다음 장면부터 자세를 새로 잡는다 */
  reset?(): void;
  /** 이 점을 바라본다. null이면 앞을 본다 */
  lookAt?(point: THREE.Vector3 | null): void;
  readonly root: THREE.Object3D;
  /** 물보라를 낼 자리: 보드 뒤쪽 레일의 월드 좌표 */
  readonly tail: THREE.Vector3;
  update(pose: RiderPose, dtSeconds: number): void;
  /** 장소마다 빛이 달라 환경 반사와 색을 맞춘다 */
  setLight(environment: THREE.Texture | null, intensity: number): void;
  dispose(): void;
}
export type Progress = (loaded: number, total: number) => void;
/** src/view/rider.ts 가 내보낸다 */
export type LoadRider = (renderer: THREE.WebGLRenderer, progress?: Progress) => Promise<RiderView>;

/** src/audio.ts 의 Sound 클래스가 구현한다. 파일이 없거나 소리가 막혀도 예외를 던지지 않는다. */
export type Spot = 'dawn' | 'noon' | 'night';
export interface SurfMix {
  speed: number;   // 0~16 m/s
  carve: number;   // 레일이 물을 긁는 세기 0~1
  /** 무너지는 지점까지의 거리(m). 가까울수록 굉음 */
  curl: number;
  tube: number;    // 배럴 안 0~1. 울림과 먹먹함
  air: number;     // 공중 0~1. 물소리가 사라지고 바람만
  under: number;   // 물속 0~1. 와이프아웃 직후 먹먹함
}
export type Cue = 'ui' | 'start' | 'popup' | 'carve' | 'spray' | 'lip' | 'launch' | 'grab' | 'land' | 'landHard' | 'tubeIn' | 'tubeOut' | 'close' | 'wobble' | 'wipeout' | 'score' | 'best' | 'result';
export interface SurfSound {
  load(progress?: Progress): Promise<void>;
  /** 첫 손가락 입력에서 부른다 */
  unlock(): void;
  setSpot(spot: Spot): void;
  setMusic(state: 'title' | 'ride' | 'flow' | 'result' | 'off'): void;
  /** 매 프레임. 연속음의 세기를 정한다 */
  mix(m: SurfMix): void;
  /** power 0~1, step은 콤보 단계(음이 올라간다) */
  play(cue: Cue, power?: number, step?: number): void;
  setVolume(effects: number, music: number): void;
  /** 화면이 가려지면 멈춘다 */
  suspend(on: boolean): void;
}
