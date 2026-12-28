"""contact sheet of the simulation: simprev.py data out.png f0,f1,..."""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from scene import *
from PIL import Image
d,out,fr=sys.argv[1:4]; fr=[int(x) for x in fr.split(',')]
s=setup(640,360,6); mat=ice_material(); P,ph=load_glacier(d,mat); sun()
w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.36,.52,.75,1)
nx,ny=1024,512; X,Y=np.meshgrid(-1024+2.*np.arange(nx),-1024+2.*np.arange(ny)); i=np.arange(nx*(ny-1)).reshape(ny-1,nx)[:,:-1].ravel()
m,n=newmat('w'); n('ShaderNodeOutputMaterial',{0:n('ShaderNodeBsdfPrincipled',{'Base Color':(.02,.07,.09,1),'Roughness':.15})},out=None)
W=mesh('water',np.stack([X,Y,X*0],-1).astype('f').ravel(),np.stack([i,i+1,i+1+nx,i+nx],1).astype('i').ravel(),None,m)
C=eval(sys.argv[4]) if len(sys.argv)>4 else ((40,-640,135),(0,0,62),50); camera(*C)
mm=lambda f,*sh:(lambda a:a[:len(a)//int(np.prod(sh))*int(np.prod(sh))].reshape(-1,*sh))(np.memmap(d+f,'f',mode='r'))
pose=mm('/sim_pose.bin',len(P),10); wat=mm('/sim_water.bin',ny,nx)
ims=[]
for f in fr:
    if f>=min(len(wat),len(pose)): break
    for o,a in zip(P,pose[f]): o.location=a[:3]; o.rotation_quaternion=a[3:7]
    W.data.vertices.foreach_set('co',np.stack([X,Y,wat[f]],-1).astype('f').ravel()); W.data.update()
    s.render.filepath=out+'.tmp.png'; bpy.ops.render.render(write_still=True); ims.append(Image.open(out+'.tmp.png').convert('RGB').copy())
c=3; I=Image.new('RGB',(640*c,360*((len(ims)+c-1)//c)))
for k,im in enumerate(ims): I.paste(im,(k%c*640,k//c*360))
I.save(out)
