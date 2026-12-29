import * as THREE from 'three';
import { SKY } from './look.ts';
import type { Uniforms } from './look.ts';

/** 물거품에 삼켜졌을 때의 물속. 화면 전체를 덮는 판 한 장 */
export function under(shared: Uniforms): THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial> {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
    uniforms: { ...shared, uSunk: { value: 0 }, uNow: { value: 0 }, uAspect: { value: .5 } }, transparent: true, depthTest: false, depthWrite: false,
    vertexShader: 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: `precision highp float; varying vec2 u; ${SKY} uniform vec3 uDeep, uMid, uLip, uFoam; uniform float uSunk, uNow, uAspect;
    vec3 hash(vec2 p){ return fract(sin(vec3(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)), dot(p, vec2(419.2, 371.9)))) * 43758.5453); }
    void main(){
      vec2 q = vec2((u.x - .5) * uAspect, u.y); float t = uNow;
      // 휘돌며 가라앉는 거품 구름
      vec2 swirl = vec2(texture2D(tNoise, q * .55 + vec2(t * .05, -t * .11)).r, texture2D(tNoise, q * .55 + vec2(.4 - t * .06, .3 - t * .09)).r) - .5;
      float a = texture2D(tNoise, q * .62 + swirl * .55 + vec2(0., -t * .10)).r, b = texture2D(tNoise, q * 1.7 + swirl * .9 + vec2(t * .04, -t * .24)).r;
      float cloud = smoothstep(.46, .78, a * .66 + b * .34 + (u.y - .55) * .34);
      // 수면에서 내려오는 빛줄기
      vec2 s = q - vec2(.12, 1.35); float angle = atan(s.x, -s.y), shaft = texture2D(tNoise, vec2(angle * .9 + t * .012, t * .03)).r * .6 + texture2D(tNoise, vec2(angle * 2.6 - t * .02, .5)).r * .4; shaft = smoothstep(.42, .75, shaft) * smoothstep(-.1, 1.05, u.y);
      vec3 c = mix(uDeep * .7, uMid * .9, smoothstep(0., 1., u.y)); c += (uLip * .30 + uHorizon * .10) * shaft * (1. - cloud * .5) + uHorizon * .22 * smoothstep(.62, 1.15, u.y);
      vec3 puff = mix(uMid * 1.3 + uDeep, uFoam * .62 + uHorizon * .1, smoothstep(.2, 1., cloud) * (.35 + .65 * u.y)); c = mix(c, puff, cloud * .82);
      // 떠오르는 물방울 세 겹
      for (int k = 0; k < 3; k++) { float f = float(k), n = 7. + f * 6.; vec2 g = (q + swirl * .10) * n + vec2(f * 3.7, -t * (2.6 + f * 1.4)); vec2 i = floor(g); vec3 r = hash(i + f * 17.); vec2 o = g - i - (.25 + .5 * r.xy); float size = .05 + .15 * r.z * r.z, d = length(o) / size, on = step(.45, hash(i + 5.3).x);
        c += (uFoam * .5 + uHorizon * .2) * on * (smoothstep(1., .75, d) * smoothstep(.35, .95, d) * .75 + smoothstep(.35, .0, length(o / size - vec2(-.3, .35))) * .9) * (.35 + .65 * u.y) * (1. - f * .22); }
      if (uNight > .5) c += vec3(.0, .30, .62) * cloud * b * b * 1.5;
      c *= 1. - .45 * length(u - vec2(.5, .6)); gl_FragColor = vec4(c, smoothstep(0., 1., uSunk * 1.7 - 1. + cloud * .9 + (1. - uSunk) * b * .4));
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }` }));
  m.frustumCulled = false; m.renderOrder = 30; m.visible = false; return m;
}
