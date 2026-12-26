"""후반 작업: 확대, 빛번짐, 비네트, 입자, 자막.  python3 post.py <png폴더> <출력폴더> <프레임...|시작-끝[:간격]>"""
import sys,os,subprocess,numpy as np
from multiprocessing import Pool
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy.ndimage import gaussian_filter,zoom
W,H=1080,1920;I,O=sys.argv[1:3]
yy,xx=np.mgrid[0:H,0:W];VG=(1-.42*np.clip(np.hypot((xx-W/2)/W*1.05,(yy-H/2)/H*1.0)*1.35-.25,0,1)**1.5)[...,None].astype('f4')
def text(s,size,y,sp=6):
    f=ImageFont.truetype('/usr/share/fonts/truetype/nanum/NanumMyeongjoBold.ttf',size);m=Image.new('L',(W,H));d=ImageDraw.Draw(m);w=sum(f.getlength(c)+sp for c in s)-sp;x=(W-w)/2
    for c in s:d.text((x,y),c,font=f,fill=255);x+=f.getlength(c)+sp
    return np.asarray(m,'f4')/255,np.asarray(m.filter(ImageFilter.GaussianBlur(16)),'f4')/255
A=text('천 년에 단 한 번,',58,190);Bt=text('열리는 시계',104,268,10)
ss=lambda a,b,x:(lambda k:k*k*(3-2*k))(min(1,max(0,(x-a)/(b-a))))
def one(n):
    raw=subprocess.run(['ffmpeg','-loglevel','error','-i',f'{I}/{n:05d}.png','-vf',f'scale={W}:{H}:flags=lanczos','-pix_fmt','rgb48le','-f','rawvideo','-'],capture_output=True,check=True).stdout
    x=np.frombuffer(raw,'<u2').reshape(H,W,3).astype('f4')/65535;lin=x**2.2
    b=np.clip(lin-.45,0,None);s=b.reshape(H//4,4,W//4,4,3).mean((1,3));g=0
    for r,k in((3,.55),(9,.40),(28,.38)):g=g+k*gaussian_filter(s,(r,r,0))
    g=zoom(g,(4,4,1),order=1)*np.array([1.,.80,.55],'f4');y=np.clip(lin+g*.55,0,None)*VG
    y=np.clip(y,0,1)**(1/2.2);y=y+.05*(y-gaussian_filter(y,(1.2,1.2,0)))*6
    t=n/24
    for (m,sh),a in((A,ss(.15,.5,t)*(1-ss(2.05,2.4,t))),(Bt,ss(.35,.75,t)*(1-ss(2.05,2.4,t)))):
        if a>0:y=y*(1-.6*a*sh[...,None]);y=y+(np.array([1,.90,.70],'f4')-y)*(m*a)[...,None]
    y+=np.random.default_rng(n).normal(0,.0085,(H,W,1)).astype('f4')
    Image.fromarray((np.clip(y,0,1)*255+.5).astype('u1')).save(f'{O}/{n:05d}.ppm')
if __name__=='__main__':
    os.makedirs(O,exist_ok=True);F=[]
    for a in sys.argv[3:]:
        if '-' in a:r,_,s=a.partition(':');p,q=map(int,r.split('-'));F+=range(p,q,int(s or 1))
        else:F.append(int(a))
    with Pool(4) as p:list(p.imap_unordered(one,F))
