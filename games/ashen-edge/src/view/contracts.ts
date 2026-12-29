// 환경, 캐릭터, 무대가 만나는 규격. 이 파일을 바꾸려면 양쪽을 함께 고친다.
import type * as THREE from 'three';
import type { Fighter } from '../sim/world.ts';

export type Quality = 'low' | 'medium' | 'high';
export type Progress = (loaded: number, total: number) => void;

/** 전투장. 원점이 중심이고 반지름 ARENA_RADIUS 안쪽 바닥은 y=0으로 평평하다. */
export interface Arena {
  readonly group: THREE.Group;
  /** group 안에 있는 주광. 그림자를 만든다. */
  readonly sun: THREE.DirectionalLight;
  /** PMREM 처리된 환경광 */
  readonly environment: THREE.Texture;
  readonly fog: THREE.FogExp2;
  update(dt: number, now: number, camera: THREE.Camera): void;
  /** 보스 2단계에서 분위기를 바꾼다. */
  setPhase(phase: 1 | 2): void;
  setQuality(quality: Quality): void;
}

/** 화면에 보이는 전투원. 시뮬레이션 상태를 읽기만 한다. */
export interface ActorView {
  readonly root: THREE.Group;
  /** 칼끝과 칼 밑동의 월드 좌표. update 뒤에 유효하다. */
  readonly tip: THREE.Vector3;
  readonly hilt: THREE.Vector3;
  /** dt가 아주 작으면 역경직 중이다. now는 ms 단위 실제 시각 */
  update(fighter: Fighter, dt: number, now: number): void;
  hurt(): void;
  /** 상대 공격을 쳐냈다 */
  deflect(perfect: boolean): void;
  /** 내 공격이 튕겼다 */
  repelled(perfect: boolean): void;
  /** 막을 수 없는 공격 경고 */
  danger(on: boolean): void;
  dispose(): void;
}
// src/view/arena.ts    export async function loadArena(renderer: THREE.WebGLRenderer, progress?: Progress): Promise<Arena>
// src/view/warrior.ts  export async function loadWarriors(renderer: THREE.WebGLRenderer, progress?: Progress): Promise<(kind: 'player' | 'boss') => ActorView>
