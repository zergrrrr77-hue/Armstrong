"""자막 마스크 생성 (양수=글자, 음수=그림자). 사용: python3 titles.py <작업폴더>"""
import sys,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
B='/usr/share/fonts/truetype/nanum/NanumMyeongjoBold.ttf';W,H=1080,1920
def make(i,lines):
    im=Image.new('L',(W,H));d=ImageDraw.Draw(im)
    for t,y,s,sp in lines:
        f=ImageFont.truetype(B,s);w=sum(f.getlength(c)+sp for c in t)-sp;x=(W-w)/2
        for c in t:d.text((x,y),c,font=f,fill=255);x+=f.getlength(c)+sp
    a=np.asarray(im,'f4')/255;sh=np.asarray(im.filter(ImageFilter.GaussianBlur(16)),'f4')/255
    np.where(a>0,a,-np.clip(sh*1.8,0,1)).astype('f4').tofile(f'{sys.argv[1]}/cap{i}.bin')
make(0,[('오늘 밤,',130,78,8),('하늘이 열렸다',232,108,8)])
make(1,[('중력이 뒤집힌다',1270,104,10)])
