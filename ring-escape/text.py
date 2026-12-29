"""Renders all on-screen text to 8-bit alpha sprites.  usage: text.py OUTDIR [2|3]"""
import sys,struct,glob
from PIL import Image,ImageDraw,ImageFont
O=sys.argv[1]; FONT=glob.glob('/usr/share/fonts/opentype/inter/InterDisplay-Black.otf')[0]
def save(n,s,size,w=None):
    f=ImageFont.truetype(FONT,size); a,d=f.getmetrics(); W=w or int(f.getlength(s))+24; im=Image.new('L',(W,a+d+8)); ImageDraw.Draw(im).text((W/2,a+4),s,255,font=f,anchor='ms')
    open(f'{O}/{n}.a','wb').write(struct.pack('ii',*im.size)+im.tobytes())
save('title','CAN IT ESCAPE?',104); save('last','LAST RING',128); save('escaped','ESCAPED!',140); save('close','SO CLOSE!',84); save('left','RINGS LEFT',60); save('left1','RING LEFT',60,int(ImageFont.truetype(FONT,60).getlength('RINGS LEFT'))+24)
for i,c in enumerate('0123456789.'): save(f'd{i}',c,120,110)
for i in range(10): save(f's{i}',str(i),60,60)
if sys.argv[2:]==['2']:                                    # part 2: EVERY HIT GETS HARDER
    save('title','EVERY HIT GETS HARDER',72); save('power','POWER',60); save('x','x',60); save('dot','.',60)
if sys.argv[2:]==['3']:                                    # part 3: WHO ESCAPES FIRST?
    save('title','WHO ESCAPES FIRST?',84); save('win0','RED WINS!',140); save('win1','BLUE WINS!',140); save('clash','CLASH!',84); save('pick','RED OR BLUE?',72); save('colon',':',110)
