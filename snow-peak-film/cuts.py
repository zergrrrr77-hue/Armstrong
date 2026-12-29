"""눈보라 치는 설산 3컷 (총 14.6초)"""
import numpy as np
FPS=24; LAKE=140.
def e(t): t=np.clip(t,0,1); return t*t*(3-2*t)
def sun(az,el): a,b=np.radians(az),np.radians(el); return (np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b))
def shore(t): return ((850-5*t,-5120+15*t,GZ+5.4+.2*np.sin(t*5)),(610,-4560,GZ+44+5*t),66)
def forest(t): q=e(t)*.75+.25*t; return ((852-60*q,-5085+75*q,GZ+15+70*q),(-40,0,1250+330*q),60)
def summit(t): q=e(t)*.6+.4*t; a=np.radians(222-10*q); r=1750-190*q; return ((r*np.cos(a),r*np.sin(a),2700+150*q),(-60+80*q,60-40*q,2790-10*q),56)
GZ=158.
SKY=dict(amb=(.52,.62,.80),low=(.40,.48,.62))
C={'shore':dict(f=shore,dur=4.8,step=3,sun=sun(-30,38),sc=(.85,.93,1),se=.7,**SKY,sway=1.),
 'forest':dict(f=forest,dur=4.8,step=3,sun=sun(-28,30),sc=(.86,.94,1),se=2.6,**SKY,sway=1.),
 'summit':dict(f=summit,dur=5.8,step=4,sun=sun(-5,24),sc=(.88,.95,1),se=3.4,**SKY,sway=0)}
ORDER=['shore','forest','summit']; XF=.4
START={}; _t=0
for n in ORDER: START[n]=_t; _t+=C[n]['dur']-XF
TOTAL=_t+XF
def nkeys(n): return int(np.ceil(C[n]['dur']*FPS/C[n]['step']))+1
def key_t(n,k): return k*C[n]['step']/(C[n]['dur']*FPS)
def gust(T):
    """공통 돌풍 곡선(영상·소리 공용) 0..1"""
    return float(np.clip(.5+.30*np.sin(T*1.15+.4)+.20*np.sin(T*2.7+1)+.10*np.sin(T*5.3),0,1))
