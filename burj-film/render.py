"""사용법: python render.py [--still 프레임,...] [--pct 50] [--spp 24] [--out 폴더] [--part 0/2]
이미 있는 프레임은 건너뛰므로 중단돼도 같은 명령으로 이어서 렌더한다."""
import sys, os, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, scene as S, shots as X
p = argparse.ArgumentParser(); p.add_argument('--still'); p.add_argument('--pct', type=int, default=100); p.add_argument('--spp', type=int, default=24); p.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frames')); p.add_argument('--limit', type=float, default=1e9); p.add_argument('--step', type=int, default=1); p.add_argument('--range'); p.add_argument('--threads', type=int, default=0); a = p.parse_args()
os.makedirs(a.out, exist_ok=True); t0 = time.time(); fr = [int(x) for x in a.still.split(',')] if a.still else range(*([int(x) for x in a.range.split(',')] if a.range else (0, X.FRAMES)), a.step)
mv = X.Movie(any(X.locate(i)[1] == 'wide' for i in fr)); S.setup(1440, 2560, a.spp, a.pct); sc = bpy.context.scene; sc.cycles.transparent_max_bounces = 48; sc.cycles.adaptive_threshold = .02
if a.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = a.threads
print('장면 구성', round(time.time()-t0, 1), '초', flush=True)
for i in fr:
    fn = os.path.join(a.out, f'{i:05d}.png')
    if os.path.exists(fn) and not a.still: continue
    if time.time() - t0 > a.limit: break
    name, ex = mv.frame(i); sc.view_settings.exposure = ex; sc.cycles.seed = i; sc.render.filepath = fn[:-4] + '.part.png'; t1 = time.time(); bpy.ops.render.render(write_still=True); os.replace(sc.render.filepath, fn); print(f'{i}/{X.FRAMES} {name} {time.time()-t1:.1f}s', flush=True)
