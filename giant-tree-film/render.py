"""python3 render.py OUT [숏,..] [WxH] [spp] [k목록|all]  — 이미 있는 키프레임은 건너뛴다"""
import sys,os,time,pickle; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)
from scene import *; import shots
out,names,res,spp,ks=(sys.argv[1:]+[None]*5)[:5]; W,H=map(int,(res or '1280x720').split('x')); os.makedirs(out,exist_ok=True)
build_world(); setup(W,H,int(spp or 8)); bk=bpy.data.materials['bark']
h=human([mat_simple('jk',(.62,.07,.02)),mat_simple('pt',(.03,.035,.05)),mat_simple('sk',(.4,.22,.15)),mat_simple('bp',(.07,.065,.05))]); hx,hy=shots.HUMAN; h.location=(hx,hy,float(gz(np.float32([hx]),np.float32([hy]))[0])+.02)
pa=patch(bk)
for n in (names if names and names!='all' else ','.join(shots.S)).split(','):
    s=shots.S[n]; h.hide_render=not s.get('human'); pa.hide_render=not s.get('patch'); light(s['sun'],s['sc'],s['se'],s['amb'],s['low'])
    clear_trees([s['f'](u)[0] for u in np.linspace(0,1,60)],s['sun'],s.get('keep',.12))
    smf=f'{out}/{n}_sm.exr'; camera(*s['f'](0)); sc=shadowmap(s['sun'],(0,0,35),s.get('half',115),smf); np.save(f'{out}/{n}_sc.npy',sc)
    for k in (range(shots.nkeys(n)) if ks in(None,'all') else [int(round(float(x)*(shots.nkeys(n)-1))) for x in ks.split('/')]):
        p=f'{out}/{n}_{k:03d}'
        if os.path.exists(p+'.npy'): continue
        t=time.time(); c=camera(*s['f'](shots.key_t(n,k))); bpy.context.scene.cycles.seed=k; render(p+'.exr'); np.save(p+'.npy',c); print('KEY',n,k,round(time.time()-t,1),flush=True)
