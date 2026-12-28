import sys,glob; from look import *; from PIL import Image
o=sys.argv[1]; fs=[f for n in shots.S for f in sorted(glob.glob(f'{o}/{n}_[0-9][0-9][0-9].exr'))]; ims=[]
for f in fs:
    n,k=os.path.basename(f)[:-4].rsplit('_',1); s=shots.S[n]; c,z=load(f); cam=np.load(f[:-4]+'.npy'); _,sm=load(f'{o}/{n}_sm.exr'); x=shade(c,z,cam,s,n,shots.key_t(n,int(k))*s['dur'],sm,np.load(f'{o}/{n}_sc.npy')); ims.append(Image.fromarray((grade(x,s['expo'],s.get('night'))*255).astype('uint8')))
c=int(sys.argv[3]) if len(sys.argv)>3 else 3; w,h=ims[0].size; S=Image.new('RGB',(w*c,h*-(-len(ims)//c)))
for i,m in enumerate(ims): S.paste(m,((i%c)*w,(i//c)*h))
S.save(sys.argv[2]); print([os.path.basename(f) for f in fs])
