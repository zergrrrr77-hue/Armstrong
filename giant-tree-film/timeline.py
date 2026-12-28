"""편집표: (숏, 시작초, 길이) 와 자막"""
XF=.9; PRE=1.2; OUT=3.2
ORDER=[('seed',9),('stars',8),('approach',11),('bark',7),('look',8),('ascent',14),('aerial',16),('ending',10)]
START={}; t=PRE
for n,d in ORDER: START[n]=t; t+=d-(XF if n not in('ascent',) else 0)
END=t+XF; TOTAL=END+OUT
s=START
# (시작,끝,글,크기,종류)
TEXT=[(s['seed']+.5,s['seed']+3.6,'약 2,200년 전',46),(s['seed']+4.2,s['seed']+8.2,'씨앗 하나가 땅에 내려앉았다',46),
 (s['stars']+1.2,s['stars']+4.0,'제국이 일어서고, 무너지는 동안',46),(s['stars']+4.4,s['stars']+7.3,'팔십만 번의 밤을 견디며',46),
 (s['approach']+1.6,s['approach']+4.8,'그것은 단 하루도',46),(s['approach']+5.4,s['approach']+9.6,'멈추지 않았다',46),
 (s['bark']+1.2,s['bark']+5.9,'산불이 남긴 흉터마저 껍질로 덮으며',46),
 (s['look']+1.2,s['look']+6.6,'하늘을 향해',46),
 (s['ending']+1.3,s['ending']+5.0,'우리는 잠시 스쳐 가고',46),(s['ending']+5.6,s['ending']+9.8,'나무는, 지금도 자라고 있다',46)]
TITLE=(s['aerial']+4.2,s['aerial']+15.0)
if __name__=='__main__': print(START,END,TOTAL)
