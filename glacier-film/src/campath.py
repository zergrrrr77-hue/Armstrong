import numpy as np
def smooth(x): x=min(max(x,0),1); return x*x*x*(x*(6*x-15)+10)
def cam_at(f):
    """slow drone push-in; a faint ground tremor reaches the camera after the main impact"""
    t=f/348.; e=.5*t+.5*smooth(t); a=np.array([74,-700,128.])*(1-e)+np.array([16,-600,104.])*e; b=np.array([8,0,92.])*(1-e)+np.array([-6,0,82.])*e
    T=f/24.; k=.05+.33*np.exp(-((T-6.3)/2.4)**2)
    n=lambda s,w: np.sin(T*w+s)+.6*np.sin(T*w*1.73+s*2.1)+.35*np.sin(T*w*3.1+s*.7)
    return a+k*.35*np.array([n(1,4.1),0,n(2,4.9)]), b+k*np.array([n(3,5.3),0,n(4,6.1)]), 52.
