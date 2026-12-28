"""On-screen text as 8-bit alpha sprites (Creepster, SIL OFL).  usage: text.py OUTDIR"""
import sys,struct,os
from PIL import Image,ImageDraw,ImageFont
O=sys.argv[1]; FONT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Creepster.ttf')
def save(n,s,size,wmax=None):
    f=ImageFont.truetype(FONT,size)
    while wmax and f.getlength(s)>wmax: size-=1; f=ImageFont.truetype(FONT,size)
    a,d=f.getmetrics(); im=Image.new('L',(int(f.getlength(s))+24,a+d+8)); ImageDraw.Draw(im).text((im.width/2,im.height/2),s,255,font=f,anchor='mm')
    open(f'{O}/{n}.a','wb').write(struct.pack('ii',*im.size)+im.tobytes())
save('title',"DON'T WAKE THE DEAD",200,960); save('escaped','ESCAPED!',165); save('nope','NOPE.',185); save('awake','ZOMBIES AWAKE',74); save('rip','RIP',62)
for i,c in enumerate('0123456789/'): save(f'd{i}',c,84)
