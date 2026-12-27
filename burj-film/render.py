"""사용법: python render.py [--still 1,12.5] [--pct 50] [--spp 16] [--out 폴더]
이미 있는 프레임은 건너뛰므로 중단돼도 같은 명령으로 이어서 렌더한다."""
import sys, os, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, scene as S
p = argparse.ArgumentParser(); p.add_argument('--still'); p.add_argument('--pct', type=int, default=100); p.add_argument('--spp', type=int, default=8); p.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frames')); p.add_argument('--limit', type=float, default=1e9); p.add_argument('--step', type=int, default=1); a = p.parse_args()
os.makedirs(a.out, exist_ok=True); t0 = time.time(); film = S.Film(); S.setup(spp=a.spp, pct=a.pct); print('장면 구성', round(time.time()-t0, 1), '초', flush=True)
fr = [round(float(x)*S.FPS) for x in a.still.split(',')] if a.still else range(0, S.FRAMES, a.step)
for f in fr:
    fn = os.path.join(a.out, f'{f:05d}.png')
    if os.path.exists(fn) and not a.still: continue
    if time.time() - t0 > a.limit: break
    t = f / S.FPS; film.set(t); sc = bpy.context.scene; el = film.sky.el; sc.view_settings.exposure = S.lerp(1.5, .12, S.smooth(-.12, .25, el)); sc.cycles.seed = f
    sc.render.filepath = fn[:-4] + '.part.png'; t1 = time.time(); bpy.ops.render.render(write_still=True); os.replace(sc.render.filepath, fn); print(f'{f}/{S.FRAMES} {time.time()-t1:.1f}s', flush=True)
