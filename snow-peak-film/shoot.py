"""python3 shoot.py OUT 숏 WxH spp [all|0/0.5/1]"""
import sys,os,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)
from world import *; import cuts
O,names,res,spp,ks=sys.argv[1:6]; W_,H_=map(int,res.split('x')); os.makedirs(O,exist_ok=True); build(); setup(W_,H_,int(spp)); sc=bpy.context.scene; sc.view_layers[0].use_pass_material_index=True; sc.cycles.max_bounces=4; sc.cycles.diffuse_bounces=2; sc.cycles.glossy_bounces=2
P=[f(u)[0] for f in (cuts.forest,cuts.shore) for u in np.linspace(0,1,30)]; print('ground',[float(hz(np.array([p[0]]),np.array([p[1]]))[0]) for p in P[::29]])
for o in list(sc.objects):
    if o.name.startswith('fir') and any((o.location.x-p[0])**2+(o.location.y-p[1])**2<7.5**2 for p in P): bpy.data.objects.remove(o)
near=[(o,o.rotation_euler.copy(),o.location.copy()) for o in sc.objects if o.name.startswith('fir') and (o.location.x-840)**2+(o.location.y+5050)**2<420**2]; print('near',len(near))
def sway(T):
    """바람 방향(-x)으로 휘청이는 나무: 돌풍이 위치에 따라 파도처럼 지나간다"""
    for o,r,l in near:
        ph=T+(l.x-840)*.012+(l.y+5050)*.004; H=max(o.scale.z*20,8); a=(.020+.050*cuts.gust(ph))*(22/H)**.5+.012*math.sin(T*5.1+l.x*1.7)+.007*math.sin(T*9.3+l.y*2.3); R_=Matrix.Rotation(-a,3,'Y')@Matrix.Rotation(.35*a*math.sin(T*2+l.y),3,'X')@r.to_matrix(); o.rotation_euler=R_.to_euler()
for n in names.split(','):
    s=cuts.C[n]; N_=cuts.nkeys(n)
    for k in (range(N_) if ks=='all' else [int(round(float(x)*(N_-1))) for x in ks.split('/')]):
        p=f'{O}/{n}_{k:03d}'
        if os.path.exists(p+'.npy'): continue
        T_=time.time(); t=cuts.key_t(n,k); S=s['sun']; light(S,s['sc'],s['se'],s['amb'],s['low']); s['sway'] and sway(cuts.START[n]+t*s['dur']); [setattr(l,'angle',.35) for l in bpy.data.lights] 
        c=camera(*s['f'](t)); sc.camera.data.clip_end=30000; sc.cycles.seed=k; render(p+'.exr')
        np.save(p+'.npy',c); print('KEY',n,k,round(time.time()-T_,1),flush=True)
