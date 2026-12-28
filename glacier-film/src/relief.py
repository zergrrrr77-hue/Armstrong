"""Tileable 48 m relief map for ice: R=height, G=albedo grit. Cleaved chips next to smooth melted panels."""
import numpy as np,sys
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter as G
from PIL import Image
n=2048; L=48.; r=np.random.default_rng(4)
kx=np.fft.fftfreq(n)[None,:]*n; ky=np.fft.fftfreq(n)[:,None]*n
def spec(b,lo,hi,ax=1.,ay=1.):
    k=np.hypot(kx*ax,ky*ay)+1e-6; f=np.where((k>lo)&(k<hi),k**-b,0)
    a=np.fft.ifft2(np.fft.fft2(r.standard_normal((n,n)))*f).real; return a/a.std()
yy,xx=np.mgrid[0:n,0:n]/n
def chips(m,warp,p):
    q=np.stack([xx+warp*spec(1.8,2,60)/n*20,yy+warp*spec(1.8,2,60)/n*20],-1)%1.
    pts=r.random((m,2)); d,i=cKDTree(pts,boxsize=1.).query(q.reshape(-1,2),k=1,p=p,workers=4)
    d=(d*np.sqrt(m)).reshape(n,n); i=i.reshape(n,n)
    t=r.normal(size=(m,2))*.55; dx=(q[...,0]-pts[i,0]+.5)%1-.5; dy=(q[...,1]-pts[i,1]+.5)%1-.5
    return d*.7+(dx*t[i,0]+dy*t[i,1])*np.sqrt(m)*.6
s=lambda a,lo,hi:(lambda x:x*x*(3-2*x))(np.clip((a-lo)/(hi-lo),0,1))
mask=s(spec(2.,1,12),-.3,1.1)
h=mask*(1.25*chips(130,1.,np.inf)+.55*chips(900,1.,np.inf)+.22*chips(7000,.6,2))*.55
h+=.20*spec(1.7,3,300,.12,1.)*(1-.6*mask)          # vertical melt runnels
h+=.018*spec(1.6,6,400,1.,.15)                      # faint layering
h+=.035*spec(1.1,40,900)*(.4+.9*mask)
cr=np.abs(spec(2.1,2,70,.25,1.))+.12*(1-mask); h-=.4*s(cr,.03,.0)
h=(h-h.min())/(np.ptp(h)); a=np.clip(.5+.17*spec(1.5,4,700)+.16*(G(h,1.5,mode='wrap')-G(h,30,mode='wrap'))*6-.12*s(cr,.05,0),0,1)
Image.fromarray(np.stack([h*255,a*255,mask*255],-1).round().astype('u1')).save(sys.argv[1])
