"""Renders surface passes per frame: shot.py DATA SIM OUT W H SPP frames(a:b:step or list)"""
import sys,time; sys.path.insert(0,__file__.rsplit('/',1)[0])
from scene import *
d,sim,out,W,H,SPP,fr=sys.argv[1:8]; W,H,SPP=int(W),int(H),int(SPP)
frames=list(range(*[int(x) for x in fr.split(':')])) if ':' in fr else [int(x) for x in fr.split(',')]
os.makedirs(out,exist_ok=True)
from campath import cam_at
if __name__=='__main__':
    s=setup(W,H,SPP); s.cycles.use_denoising=False; s.cycles.max_bounces=3; s.cycles.diffuse_bounces=2; s.render.film_transparent=False
    ice=ice_material(); P,ph=load_glacier(d,ice)
    # ---- sky ----
    sk=np.fromfile(d+'/sky.bin','f').reshape(-1,int(round((os.path.getsize(d+'/sky.bin')/12*4)**.5)),3); h,w=sk.shape[:2]
    up=sk[:,::-1]; up=np.roll(up,w//2,1); full=np.zeros((2*h,w,4),'f'); full[...,3]=1; full[h:,:,:3]=up; full[:h,:,:3]=(.10,.17,.20)
    im=bpy.data.images.new('sky',w,2*h,float_buffer=True); im.colorspace_settings.name='Linear Rec.709'; im.pixels.foreach_set(full.ravel()); im.pack()
    wd=bpy.data.worlds.new('w'); s.world=wd; wd.use_nodes=True; n=N(wd.node_tree); bg=wd.node_tree.nodes['Background']
    wd.node_tree.links.new(n('ShaderNodeTexEnvironment',out=0,image=im),bg.inputs[0]); bg.inputs[1].default_value=.80
    sun(); vl=s.view_layers[0]; vl.lightgroups.add(name='sun'); vl.lightgroups.add(name='sky'); bpy.data.objects['sun'].lightgroup='sun'; wd.lightgroup='sky'
    # ---- valley ----
    L=np.fromfile(d+'/land.bin','f'); n_=int((len(L)//2)**.5); hz,icem=L[:n_*n_].reshape(n_,n_),L[n_*n_:].reshape(n_,n_); dx=9000/n_
    X,Y=np.meshgrid(-4500+dx*np.arange(n_),60+dx*np.arange(n_)); gy,gx=np.gradient(hz,dx); nz=1/np.sqrt(1+gx**2+gy**2)
    from scipy.ndimage import gaussian_filter as G
    r=np.random.default_rng(2); fb=sum(a*G(r.standard_normal((n_,n_)).astype('f'),k)*k*3.5 for a,k in((.4,2),(.35,7),(.35,28)))
    curv=np.clip((G(hz,5)-hz)/9,-1,1); S_=lambda a,lo,hi:(lambda x:x*x*(3-2*x))(np.clip((a-lo)/(hi-lo),0,1))
    snow=S_(nz+.10*fb+.16*curv+(hz-500)/4200,.66,.80); rock=np.stack([.105+.03*fb,.10+.027*fb,.098+.024*fb],-1)+(S_(np.sin(hz/17+2.2*fb),.2,1)*.035)[...,None]
    col=rock*(1-snow[...,None])+np.array([.80,.85,.90])*snow[...,None]; cav=S_(G(hz,3)-hz,.4,5)[...,None]
    flow=X-(-140*np.sin(Y/2300)); mor=sum(w*np.exp(-((flow-c0-60*np.sin(Y/900+c0))/(s0*(1+.25*fb)))**2) for c0,s0,w in((-620,26,.75),(-560,14,.5),(330,20,.7),(780,34,.8),(840,12,.5),(-1010,40,.8)))*S_(Y,300,1100)
    icol=np.array([.70,.81,.87])*(1-cav)+np.array([.10,.36,.60])*cav; icol=icol*(1-.8*np.clip(mor*(.7+.5*fb),0,1)[...,None])+np.array([.10,.095,.09])*.8*np.clip(mor*(.7+.5*fb),0,1)[...,None]; col=np.clip(col*(1-icem[...,None])+icol*icem[...,None],0.01,.95)
    sr=np.where(col<.0031308,12.92*col,1.055*col**(1/2.4)-.055); at=(np.concatenate([sr,icem[...,None]],-1)*255).astype('u1')
    i=np.arange(n_*(n_-1)).reshape(n_-1,n_)[:,:-1].ravel(); m,n=newmat('land')
    vc=n('ShaderNodeVertexColor',out=None,layer_name='ice'); p=n('ShaderNodeTexCoord',out=None).outputs['Object']
    t=n('ShaderNodeSeparateColor',{0:n('ShaderNodeTexImage',{0:n('ShaderNodeVectorMath',{0:p,1:(1/310.,)*3},operation='MULTIPLY')},image=bpy.data.images['relief.png'],projection='BOX',projection_blend=.3)},out=None)
    n('ShaderNodeOutputMaterial',{0:n('ShaderNodeBsdfDiffuse',{'Color':n('ShaderNodeMix',{0:.7,6:vc.outputs[0],7:n.rng(t.outputs[1],0,1,.55,1.4)},out=2,data_type='RGBA',blend_type='MULTIPLY'),'Normal':n('ShaderNodeBump',{'Distance':15.,'Strength':.9,'Height':t.outputs[0]})})},out=None)
    mesh('land',np.stack([X,Y,hz],-1).astype('f').ravel(),np.stack([i,i+1,i+1+n_,i+n_],1).astype('i').ravel(),at,m); del L,X,Y,col,icol,at,sr
    # ---- fjord ----
    nx,ny=1024,570; ys=-1024+2.*np.arange(ny); X,Y=np.meshgrid(-1024+2.*np.arange(nx),ys); row=np.where(ys<=-2,np.arange(ny),np.clip(1022-np.arange(ny),0,511)); row=np.minimum(row,511)
    i=np.arange(nx*(ny-1)).reshape(ny-1,nx)[:,:-1].ravel(); m,n=newmat('water')
    TN=1024; r=np.random.default_rng(8); kx=np.fft.fftfreq(TN)[None]*TN; ky=np.fft.fftfreq(TN)[:,None]*TN; TL=70.; k=2*np.pi/TL*np.hypot(kx,ky)+1e-9
    ang=np.arctan2(ky,kx); amp=k**-1.95*np.exp(-(.55/k)**2)*(k<2*np.pi/TL*300)*(.25+np.cos(ang-.5)**2); amp[0,0]=0; ph0=np.exp(2j*np.pi*r.random((TN,TN)))*r.rayleigh(size=(TN,TN)); om=np.sqrt(9.81*k)
    def ripple(t): a=np.fft.ifft2(amp*ph0*np.exp(-1j*om*t)).real; return (a*rs).astype('f')
    rs=1; rs=.11/ripple(0).std()     # rms wave height 11 cm: light katabatic breeze
    rip=bpy.data.images.new('rip',TN,TN,float_buffer=True); rip.colorspace_settings.name='Non-Color'; buf=np.ones((TN,TN,4),'f')
    kk=np.hypot(kx,ky)+1e-9; ff=lambda b,lo,hi:(lambda a:a/a.std())(np.fft.ifft2(np.fft.fft2(r.standard_normal((TN,TN)))*np.where((kk>lo)&(kk<hi),kk**-b,0)).real)
    fo=np.clip(.5+.15*(ff(1.4,4,400)-1.1*np.abs(ff(1.5,5,200))+.45),0,1).astype('f'); ft=bpy.data.images.new('foamtex',TN,TN,float_buffer=True); ft.colorspace_settings.name='Non-Color'; ft.pixels.foreach_set(np.stack([fo,fo,fo,fo*0+1],-1).ravel()); ft.pack()
    p=n('ShaderNodeTexCoord',out=None).outputs['Object']; mp=lambda sc,ro:n('ShaderNodeMapping',{'Vector':p,'Scale':(1/sc,)*3,'Rotation':(0,0,ro)})
    h=n.m('ADD',n('ShaderNodeTexImage',{0:mp(TL,0)},image=rip),n.m('MULTIPLY',n('ShaderNodeTexImage',{0:mp(TL*.37,1.1)},image=rip),.42)); bump=n('ShaderNodeBump',{'Distance':1.,'Strength':1.,'Height':h})
    fa=n('ShaderNodeAttribute',out=None,attribute_name='foam').outputs['Fac']; pat=n.m('ADD',n.m('MULTIPLY',n('ShaderNodeTexImage',{0:mp(46.,.3)},image=ft),.62),n.m('MULTIPLY',n('ShaderNodeTexImage',{0:mp(13.,1.9)},image=ft),.38))
    fm=n.rng(n.m('ADD',pat,fa),.82,1.20); fm=n.m('MULTIPLY',fm,n.rng(fa,.0,.12))
    aer=n.mix(n.rng(fa,.05,.7),(.022,.088,.105,1),(.16,.36,.40,1))      # silt-laden meltwater, turquoise where aerated
    wat=n('ShaderNodeBsdfPrincipled',{'Base Color':aer,'Roughness':.11,'IOR':1.333,'Normal':bump}); fmt=n('ShaderNodeBsdfDiffuse',{'Color':(.80,.86,.88,1),'Normal':bump})
    n('ShaderNodeOutputMaterial',{0:n('ShaderNodeMixShader',{0:n.m('MULTIPLY',fm,.93),1:wat,2:fmt})},out=None)
    WM=mesh('water',np.stack([X,Y,X*0],-1).astype('f').ravel(),np.stack([i,i+1,i+1+nx,i+nx],1).astype('i').ravel(),None,m); WM.pass_index=1; WM.data.attributes.new('foam','FLOAT','POINT')
    # ---- drifting and flying ice: instanced fragments ----
    cc=bpy.data.collections.new('frag'); vols=ph[:,3]; nv=np.array([len(o.data.vertices) for o in P]); cand=np.argsort(np.abs(np.log(vols/260))); 
    for c in cand[:16]:
        me=P[c].data.copy(); v=np.empty(len(me.vertices)*3,'f'); me.vertices.foreach_get('co',v); me.vertices.foreach_set('co',v/(np.abs(v.reshape(-1,3)).max()*.8)); me.update(); cc.objects.link(bpy.data.objects.new('frag%02d'%c,me))
    CM=bpy.data.meshes.new('chunks'); CO=bpy.data.objects.new('chunks',CM); s.collection.objects.link(CO)
    ng=bpy.data.node_groups.new('inst','GeometryNodeTree'); ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry'); g=N(ng)
    na=lambda nm,ty:g('GeometryNodeInputNamedAttribute',{'Name':nm},data_type=ty)
    gi=g('NodeGroupInput'); ci=g('GeometryNodeCollectionInfo',{'Collection':cc,'Separate Children':True}); ro=g('FunctionNodeAxisAngleToRotation',{'Axis':na('axis','FLOAT_VECTOR'),'Angle':na('ang','FLOAT')})
    io=g('GeometryNodeInstanceOnPoints',{'Points':g('GeometryNodeMeshToPoints',{0:gi}),'Instance':ci,'Pick Instance':True,'Instance Index':na('pick','INT'),'Rotation':ro,'Scale':na('scl','FLOAT_VECTOR')}); g('NodeGroupOutput',{0:io},out=None)
    md=CO.modifiers.new('i','NODES'); md.node_group=ng
    co=[]; F=open(sim+'/chunks.bin','rb'); off=0; cs=os.path.getsize(sim+'/chunks.bin')
    while off+4<=cs: F.seek(off); k_=int(np.frombuffer(F.read(4),'i')[0]); co.append((off+4,k_)); off+=4+32*k_
    # ---- passes ----
    vl.use_pass_z=True; vl.use_pass_normal=True; vl.use_pass_object_index=True; vl.cycles.denoising_store_passes=True
    ims=s.render.image_settings
    if hasattr(ims,'media_type'): ims.media_type='MULTI_LAYER_IMAGE'
    ims.file_format='OPEN_EXR_MULTILAYER'; ims.color_depth='32'; ims.exr_codec='ZIP'
    pose=np.memmap(d+'/sim_pose.bin','f',mode='r').reshape(-1,len(P),10); wv=np.memmap(d+'/sim_water.bin','f',mode='r').reshape(-1,512,1024); fmf=np.memmap(sim+'/foam.bin','u1',mode='r').reshape(-1,512,1024)
    cam=camera((0,0,0),(0,1,0),50); prev=None
    for f in frames:
        fn=f'{out}/f{f:04d}.exr'
        if os.path.exists(fn) or os.path.exists(fn.replace('.exr','.done')): continue
        t0=time.time(); po,tg,fv=cam_at(f); cam.location=po; cam.rotation_euler=(mathutils.Vector(tg)-mathutils.Vector(po)).to_track_quat('-Z','Y').to_euler(); cam.data.angle=math.radians(fv)
        for j,(o,a) in enumerate(zip(P,pose[f])):
            if prev is None or not np.array_equal(prev[j],a[:7]): o.location=a[:3]; o.rotation_quaternion=a[3:7]; o.hide_render=bool(a[2]<-45)
        prev=np.array(pose[f][:,:7])
        WM.data.vertices.foreach_set('co',np.stack([X,Y,wv[f][row]],-1).astype('f').ravel()); WM.data.attributes['foam'].data.foreach_set('value',(fmf[f][row].astype('f')/255*2).clip(0,.74).ravel()); WM.data.update()
        q=ripple(f/24.); buf[...,0]=buf[...,1]=buf[...,2]=q; rip.pixels.foreach_set(buf.ravel()); rip.update()
        F.seek(co[f][0]); a=np.frombuffer(F.read(32*co[f][1]),'f').reshape(-1,8); idx=np.arange(len(a)); k_=a[:,3]>0; a=a[k_]; idx=idx[k_]
        CM.clear_geometry(); CM.vertices.add(len(a)); CM.vertices.foreach_set('co',a[:,:3].ravel())
        hsh=(idx*2654435761%4294967296)/4294967296.
        for nm,ty,ke,v in(('axis','FLOAT_VECTOR','vector',a[:,4:7]),('ang','FLOAT','value',a[:,7]),('pick','INT','value',(idx%16).astype('i')),('scl','FLOAT_VECTOR','vector',a[:,3:4]*np.stack([.75+.6*hsh,1.2-.4*hsh,.7+.5*((hsh*7)%1)],-1))):
            at=CM.attributes.new(nm,ty,'POINT'); at.data.foreach_set(ke,np.ascontiguousarray(v,dtype='i' if ty=='INT' else 'f').ravel())
        CM.materials.clear(); CM.update(); s.cycles.seed=f; s.render.filepath=fn.replace('.exr','_tmp.exr'); bpy.ops.render.render(write_still=True); os.replace(s.render.filepath,fn); print('FRAME',f,round(time.time()-t0,1),flush=True)
