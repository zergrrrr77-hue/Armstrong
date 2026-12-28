"""Denoise light groups, light + march the plume, composite, grade: comp.py DATA SIM EXR OUT frames [keep]"""
import sys,os,ctypes,time,json,numpy as np,OpenImageIO as oiio
from PIL import Image
d,sim,ex,out,fr=sys.argv[1:6]; keep=len(sys.argv)>6
frames=list(range(*[int(x) for x in fr.split(':')])) if ':' in fr else [int(x) for x in fr.split(',')]
os.makedirs(out,exist_ok=True)
lib=ctypes.CDLL(os.environ['VOL']); fp=np.ctypeslib.ndpointer('f',flags='C'); up=np.ctypeslib.ndpointer('u1',flags='C')
lib.vload.argtypes=[ctypes.c_char_p,ctypes.c_float,fp]; lib.vmarch.argtypes=[ctypes.c_int,ctypes.c_int,fp,fp,fp,up,fp,fp,ctypes.c_float,ctypes.c_int,fp,fp,fp]
from campath import cam_at
from pyoidn import denoise as _dn
SUN=np.array([-.74,-.42,.50],'f'); SUN/=np.linalg.norm(SUN); E=np.array([1,.90,.77],'f')*4.2; AMB=np.array([.40,.50,.64],'f')*.80
Es=np.ascontiguousarray(E*np.array([.88,1.03,1.11],'f'),dtype='f'); As=np.ascontiguousarray(AMB*np.array([.98,1.08,1.06],'f'),dtype='f')
lib.vpoints.argtypes=[ctypes.c_char_p,ctypes.c_int,ctypes.c_int,fp,fp,fp,fp,ctypes.c_float,fp]
DS=float(os.environ.get('DS','.55')); HAZE=np.array([.50,.62,.76],'f')
def denoise(c,a,n): return np.asarray(_dn(c,albedo=a,normal=n,hdr=True))
def agx(c):
    """AgX-style display transform (Troy Sobotka's matrices, Benjamin Wrensch's fit)"""
    m=np.array([[.842479062253094,.0784335999999992,.0792237451477643],[.0423282422610123,.878468636469772,.0791661274605434],[.0423756549057051,.0784336,.879142973793104]],'f')
    v=np.clip((np.log2(np.maximum(c@m.T,1e-10))+12.47393)/16.5,0,1); v2=v*v; v4=v2*v2
    v=15.5*v4*v2-40.14*v4*v+31.96*v4-6.868*v2*v+.4298*v2+.1191*v-.00232
    lum=(v@np.array([.2126,.7152,.0722],'f'))[...,None]; v=np.maximum(v,0)**1.36; lum=(v@np.array([.2126,.7152,.0722],'f'))[...,None]; v=lum+1.18*(v-lum)
    mi=np.array([[1.19687900512017,-.0980208811401368,-.0990297440797205],[-.0528968517574562,1.15190312990417,-.0989611768448433],[-.0529716355144438,-.0980434501171241,1.15107367264116]],'f')
    return np.clip(v@mi.T,0,1)
def blur(a,s):
    from scipy.ndimage import gaussian_filter
    return np.stack([gaussian_filter(a[...,i],s,mode='nearest') for i in range(3)],-1)
for f in frames:
    fn=f'{ex}/f{f:04d}.exr'; o=f'{out}/f{f:04d}.png'
    if os.path.exists(o): continue
    while not os.path.exists(fn): time.sleep(1)
    t0=time.time(); im=oiio.ImageInput.open(fn); ch={}; parts=[]; i=0
    while im.seek_subimage(i,0):
        for x in im.spec().channelnames: ch[x.split('.',1)[1]]=len(ch)
        parts.append(np.asarray(im.read_image(i,0,0,im.spec().nchannels,'float')).reshape(im.spec().height,im.spec().width,-1)); i+=1
    im.close(); px=np.concatenate(parts,-1); del parts
    if os.environ.get('LS'): print(list(ch))
    H,W=px.shape[:2]; g=lambda *n:np.ascontiguousarray(px[...,[ch[x] for x in n]],dtype='f')
    pick=lambda b:g(*[b+'.'+c for c in 'RGB']); sun,sky=pick('Combined_sun'),pick('Combined_sky'); al=pick('Denoising Albedo'); nr=g('Denoising Normal.X','Denoising Normal.Y','Denoising Normal.Z'); n=g('Normal.X','Normal.Y','Normal.Z')
    z=px[...,ch[[k for k in ch if k.startswith('Depth')][0]]].copy(); ix=px[...,ch[[k for k in ch if 'Index' in k][0]]]; wm=(np.abs(ix-1)<.01).astype('u1')
    sun=denoise(sun,al,nr); sky=denoise(sky,al,nr)
    
    p,t,fv=cam_at(f); F=t-p; F/=np.linalg.norm(F); R=np.cross(F,[0,0,1]); R/=np.linalg.norm(R); U=np.cross(R,F); tx=np.tan(np.radians(fv)/2); cam=np.array([*p,*R,*U,*F,tx,tx*H/W],'f')
    u=((np.arange(W)+.5)/W*2-1)*tx; v=(1-(np.arange(H)+.5)/H*2)*tx*H/W; k=np.sqrt(1+u[None]**2+v[:,None]**2); dist=(np.minimum(z,1e6)*1.0).astype('f')
    dist=(dist*k).astype('f')    # Z pass is planar depth
    nb=lib.vload(f'{sim}/d{f:04d}.vol'.encode(),DS*float(np.exp(-max(f-205,0)/95.)),SUN); assert nb>=0,nb
    V=np.zeros((H,W,4),'f'); V[...,3]=1; sh=np.ones((H,W,2),'f'); RF=np.zeros((H,W,4),'f'); RF[...,3]=1; tv=time.time()
    lib.vmarch(W,H,cam,np.ascontiguousarray(dist),n,wm,Es,As,1.5,f,V,sh,RF)
    from scipy.ndimage import gaussian_filter as gf, maximum_filter as mx, minimum_filter as mn, uniform_filter as uf
    # Depth has one sample per pixel but colour is antialiased: feather the plume and use the brighter shadow term along silhouettes
    dd=np.minimum(dist,9e3); eg=np.clip((mx(dd,3)-mn(dd,3)-4)/6,0,1); eg=np.clip(gf(mx(eg,3),.8),0,1)[...,None]
    V=V*(1-eg)+np.stack([gf(V[...,i],1.3) for i in range(4)],-1)*eg; sh=sh*(1-eg)+np.stack([gf(mx(sh[...,i],5),1.) for i in range(2)],-1)*eg
    ww=gf(wm.astype('f'),(W/900,W/500))+1e-4; RF=np.stack([gf(np.where(wm>0,RF[...,i],0),(W/900,W/500))/ww for i in range(4)],-1); RF=np.where(wm[...,None]>0,RF,np.array([0,0,0,1],'f'))
    c=sun*sh[...,:1]+sky*(.25+.75*sh[...,1:])
    # plume mirrored in the water
    vd=(F[None,None]+R*u[None,:,None]+U*v[:,None,None])/k[...,None]; cs=np.clip(-(vd*n).sum(-1),0.02,1); fr_=(.02+.98*(1-cs)**5)*wm; fr_=np.minimum(fr_,.75)[...,None]; c=c*(1-fr_*(1-RF[...,3:])*.8)+.7*fr_*RF[...,:3]
    ob=(z<9e4)[...,None]; ha=np.exp(-np.maximum(dist-150,0)/30000.)[...,None]; c=np.where(ob,c*ha+HAZE*(1-ha),c)
    c=c*V[...,3:]+V[...,:3]
    pa=np.zeros((H,W,4),'f'); lib.vpoints(f'{sim}/p{f:04d}.pts'.encode(),W,H,cam,np.ascontiguousarray(dist),Es,As,float(os.environ.get('PT','.085')),pa); cv=1-np.exp(-pa[...,3:]); c=np.maximum(c,c*(1-cv)+pa[...,:3]/np.maximum(pa[...,3:],1e-6)*cv)   # droplets only ever add sparkle
    c=c+.045*(blur(np.minimum(c,6),W/170)-c)+.02*(blur(np.minimum(c,6),W/40)-c)   # lens veiling glare
    yy,xx=np.mgrid[0:H,0:W]; c=c*(1-.20*(((xx/W-.5)*1.0)**2+((yy/H-.5)*.7)**2)*1.9)[...,None]
    q=(lambda a:(lambda b:b*.25+.75*b*b*(3-2*b))(np.clip(a-.022,0,1)/.978))(agx(c*float(os.environ.get('EXP','1.5')))); r=np.random.default_rng(f); q=q+r.normal(0,.0055,(H,W,1))*(1.1-q)
    Image.fromarray((np.clip(q,0,1)*255+r.random(q.shape)-.5).round().clip(0,255).astype('u1')).save(o+'.tmp','PNG',compress_level=2); os.replace(o+'.tmp',o)
    if not keep: open(fn.replace('.exr','.done'),'w').close(); os.remove(fn)
    print('COMP',f,round(time.time()-t0,1),'march',round(time.time()-tv,1),flush=True)
