import numpy as np
from fxutil import L,FP
import ctypes
L.fbm.argtypes=[FP]*4+[ctypes.c_long,ctypes.c_int]
def fbm(x,y,z,o=4):
    s=np.shape(x); a=[np.ascontiguousarray(np.broadcast_to(v,s),np.float32).ravel() for v in(x,y,z)]; r=np.empty(a[0].size,np.float32); L.fbm(*a,r,r.size,o); return r.reshape(s)
