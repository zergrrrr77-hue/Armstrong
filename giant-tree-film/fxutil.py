import numpy as np, ctypes, os, OpenEXR
FP=np.ctypeslib.ndpointer(np.float32,flags='C'); L=ctypes.CDLL(os.environ.get('FXLIB','./fx.so')); I=ctypes.c_int; f=ctypes.c_float
L.fog.argtypes=[FP,I,I,FP,ctypes.c_void_p,I,FP,FP,FP,I,I]; L.interp.argtypes=[FP]*6+[I,I,FP,f,FP,FP,I,I]; L.motes.argtypes=[FP,FP,I,I,FP,ctypes.c_void_p,I,FP,FP,FP,I,FP,f,f,f]
def load(p):
    """RGBA(선형, premultiplied), 깊이"""
    with OpenEXR.File(p,separate_channels=True) as e: c={k:v.pixels for k,v in e.parts[0].channels.items()} if len(e.parts)==1 else {k:v.pixels for q in e.parts for k,v in q.channels.items()}
    g=lambda s:next(v for k,v in c.items() if k.endswith(s))
    comb=[k for k in c if 'Combined' in k]; pre=comb[0].rsplit('.',1)[0]+'.' if comb else ''
    C=np.stack([c[pre+x] for x in 'RGBA'],-1).astype(np.float32); z=next(v for k,v in c.items() if 'Depth' in k or k.endswith('.Z') or k=='Z').astype(np.float32); return np.ascontiguousarray(np.nan_to_num(C)),np.ascontiguousarray(np.minimum(np.nan_to_num(z,posinf=1e4),1e4))
def fog(dep,cam,sm,sc,p,steps=56,seed=0):
    h,w=dep.shape; o=np.empty((h,w,4),np.float32); L.fog(np.ascontiguousarray(dep),w,h,cam,None if sm is None else sm.ctypes.data,0 if sm is None else sm.shape[0],sc,np.asarray(p,np.float32),o,steps,seed); return o
def interp(A,dA,cA,B,dB,cB,C,t,W,H):
    h,w=dA.shape; o=np.empty((H,W,4),np.float32); d=np.empty((H,W),np.float32); L.interp(A,dA,cA,B,dB,cB,w,h,C,t,o,d,W,H); return o,d

L.upfog.argtypes=[FP,FP,I,I,FP,I,I,FP]
def fog_full(dep,cam,sm,sc,p,div=4,steps=56,seed=0):
    H,W=dep.shape; o=div//2; lo=np.ascontiguousarray(dep[o::div,o::div]); F=fog(lo,cam,sm,sc,p,steps,seed); O=np.empty((H,W,4),np.float32); L.upfog(F,lo,lo.shape[1],lo.shape[0],np.ascontiguousarray(dep),W,H,O); return O
