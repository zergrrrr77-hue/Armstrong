"""제목/엔딩 글자를 부드러운 알파 마스크로 만든다. 사용: python3 titles.py <작업폴더>"""
import sys,numpy as np
from PIL import Image,ImageDraw,ImageFont
D='/usr/share/fonts/truetype/nanum/NanumMyeongjo'
W,H=1920,804
def line(d,txt,y,size,sp,bold=False):
    f=ImageFont.truetype(D+('Bold' if bold else '')+'.ttf',size); w=sum(f.getlength(c)+sp for c in txt)-sp; x=(W-w)/2
    for c in txt: d.text((x,y),c,font=f,fill=255); x+=f.getlength(c)+sp
for i,ls in enumerate([[('별을 건너는 고래',250,76,20,True),('T H E   W H A L E   T H A T   C R O S S E D   T H E   S T A R S',362,19,3,False)],
                       [('당신의 밤에도, 고래가 지나가기를',486,40,9,False)]]):
    im=Image.new('L',(W,H));d=ImageDraw.Draw(im)
    for t,y,s,sp,b in ls: line(d,t,y,s,sp,b)
    (np.asarray(im,'f4')/255).tofile(f'{sys.argv[1]}/title{i}.bin')
