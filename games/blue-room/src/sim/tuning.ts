import type { Spot } from '../view/contracts.ts';
import type { SectionKind, WaveSpec } from './wave.ts';

export const STEP = 1 / 120;
export const G = 9.81;
/** 조작과 속도. 각도는 라디안, 속력은 m/s */
export const RIDE = {
  minSpeed: 3.2, maxSpeed: 15.5,
  /** 파도의 힘이 밀어 주는 속력. 무너지는 자리에 가까울수록 빠르다 */
  pocket: 11.4, shoulder: 6.4, drive: .62, tuck: 1.18, stall: .50,
  gravity: .72, drag: .012,
  /** 방향 전환 속도: 느리면 둔하고 빠르면 날카롭다 */
  turn: 4.6, turnFast: 3.3,
  up: 1.32, down: 1.30, cutback: 2.45,
  launch: 5.2,
  /** 이 거리보다 뒤로 밀리면 물거품에 삼켜진다 */
  foam: -5.4, foamSoft: -2.6,
};
export const AIR = { gravity: 11, spin: 7.6, clean: .70, ok: 1.45 };
/** 파도 한 번의 점수: 10 * (1 - exp(-합계 / scale)) */
export const JUDGE = { scale: 27, tube: 13, repeat: .62 };
export type Move = 'bottom' | 'snap' | 'cutback' | 'barrel' | 'air' | 'exit';

const S = (list: string): [SectionKind, number][] => list.split(' ').map(q => { const [k, n] = q.split(':'); return [k as SectionKind, +n]; });
export interface SpotSpec { id: Spot; name: string; line: string; goal: number; waves: WaveSpec[] }
export const SPOTS: SpotSpec[] = [
  { id: 'dawn', name: '새벽 암초', line: '길고 정직한 벽. 턴을 익히기 좋습니다.', goal: 0, waves: [
    { height: 2.7, pace: .90, hollow: .85, sections: S('takeoff:22 wall:70 fat:28 wall:50 barrel:44 wall:40 close:40') },
    { height: 2.9, pace: .92, hollow: .9, sections: S('takeoff:20 wall:50 ramp:34 fat:26 barrel:52 wall:46 ramp:30 close:40') },
    { height: 3.1, pace: .95, hollow: 1, sections: S('takeoff:20 wall:44 barrel:50 fat:26 ramp:40 barrel:62 wall:30 close:40') },
  ] },
  { id: 'noon', name: '한낮 산호초', line: '빠르고 가파른 파도. 날아오를 자리가 많습니다.', goal: 10, waves: [
    { height: 3.0, pace: .97, hollow: .95, sections: S('takeoff:18 ramp:44 wall:40 ramp:34 fat:22 barrel:46 ramp:36 close:40') },
    { height: 3.2, pace: 1.0, hollow: 1, sections: S('takeoff:18 fast:30 ramp:40 barrel:54 fat:24 ramp:40 fast:26 ramp:30 close:40') },
    { height: 3.4, pace: 1.02, hollow: 1, sections: S('takeoff:16 barrel:54 ramp:36 fast:30 barrel:48 fat:20 ramp:44 close:40') },
  ] },
  { id: 'night', name: '빛나는 밤', line: '속이 텅 빈 거대한 파도. 물결마다 빛이 피어납니다.', goal: 13, waves: [
    { height: 3.5, pace: 1.0, hollow: 1, sections: S('takeoff:18 barrel:60 wall:34 ramp:34 barrel:56 fat:20 ramp:30 close:40') },
    { height: 3.8, pace: 1.04, hollow: 1, sections: S('takeoff:16 fast:26 barrel:70 ramp:36 fat:22 fast:24 barrel:58 close:40') },
    { height: 4.1, pace: 1.06, hollow: 1, sections: S('takeoff:16 barrel:84 ramp:40 fast:26 barrel:80 ramp:30 close:40') },
  ] },
];
