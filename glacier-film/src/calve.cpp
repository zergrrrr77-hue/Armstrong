// Rigid-body calving simulation (Bullet).  SI units, real time, g = 9.81.
//  * blocks are bonded into clusters (compound bodies) that split where contact impulses exceed ice strength
//  * failure starts at the waterline and unzips sideways; each serac loses its footing when the crack arrives
//  * submerged blocks get Archimedes lift (rho 900 vs 1027), quadratic form drag and added mass
//  * the fjord is a linear deep-water spectral solver (w^2 = g k) forced by displaced volume, mirrored at the ice wall
#include "field.h"
#include <btBulletDynamicsCommon.h>
#include <BulletCollision/CollisionShapes/btHeightfieldTerrainShape.h>
#include <fftw3.h>
#include <cstdio>
#include <string>
#include <random>
#include <complex>
#include <map>
#include <memory>
using namespace std;
template<class T>vector<T>rd(string f){FILE*i=fopen(f.c_str(),"rb");fseek(i,0,2);vector<T>v(ftell(i)/sizeof(T));rewind(i);if(fread(v.data(),sizeof(T),v.size(),i)){}fclose(i);return v;}
const float G_=9.81f,RI=900,RW=1027;
struct Water{ // x periodic, y mirrored about the ice front so waves reflect
  static const int NX=1024,NY=1024;float d=2.f,x0=-1024,y0;vector<double>e,s;vector<complex<double>>E,P;fftw_plan f,b,fs;vector<complex<double>>SS;
  Water():y0(-1024),e(NX*NY),s(NX*NY),E(NY*(NX/2+1)),P(NY*(NX/2+1)),SS(NY*(NX/2+1)){
    fs=fftw_plan_dft_r2c_2d(NY,NX,s.data(),(fftw_complex*)SS.data(),FFTW_ESTIMATE);b=fftw_plan_dft_c2r_2d(NY,NX,(fftw_complex*)SS.data(),e.data(),FFTW_ESTIMATE);}
  void src(float x,float y,float vol,float R){ // add water volume (m^3) spread over radius R, plus mirror image
    R=max(R,24.f+.6f*max(y,0.f));if(y>-4)y=-4;for(int m=0;m<2;m++){float yy=m?-y:y;int i0=(x-R-x0)/d,i1=(x+R-x0)/d+1,j0=(yy-R-y0)/d,j1=(yy+R-y0)/d+1;float w=0;
      for(int p=0;p<2;p++)for(int j=j0;j<=j1;j++)for(int i=i0;i<=i1;i++){if(i<0||j<0||i>=NX||j>=NY)continue;float r=hypotf(x0+i*d-x,y0+j*d-yy)/R;if(r>=1)continue;float k=(1-r*r);k*=k;if(!p)w+=k;else s[j*NX+i]+=vol*k/(w*d*d);}}}
  void step(double dt){for(size_t i=0;i<e.size();i++){double a=fabs(e[i]);if(a>13)s[i]-=.22*(a-13)*(e[i]>0?1:-1);} // breaking: steep crests shed energy into foam
    fftw_execute(fs);double n=1./(NX*NY);
    for(int j=0;j<NY;j++)for(int i=0;i<=NX/2;i++){double kx=2*M_PI*i/(NX*d),ky=2*M_PI*(j<=NY/2?j:j-NY)/(NY*d),k=hypot(kx,ky),w=sqrt(G_*k*tanh(k*140));int q=j*(NX/2+1)+i;
      // eta_t = k tanh * phi, phi_t = -g eta : exact rotation
      auto e0=E[q]+SS[q]*n,p0=P[q];if(k<1e-9){E[q]=0;P[q]=0;continue;}double c=cos(w*dt),sn=sin(w*dt),Z=G_/w,damp=exp(-dt*(.02+40.*k*k*k));
      E[q]=(e0*c+p0*sn/Z)*damp;P[q]=(p0*c-e0*sn*Z)*damp;}
    SS=E;fftw_execute(b);fill(s.begin(),s.end(),0.);}
  float h(float x,float y){if(y>0)y=-y;float u=(x-x0)/d,v=(y-y0)/d;int i=u,j=v;if(i<0||j<0||i>=NX-1||j>=NY-1)return 0;u-=i;v-=j;auto g=[&](int a,int c){return(float)e[c*NX+a];};return mixf(mixf(g(i,j),g(i+1,j),u),mixf(g(i,j+1),g(i+1,j+1),u),v);}
};
struct Piece{V3 c;float vol;btConvexHullShape*sh;btVector3 I;float r;int cl;vector<int>nb;};
struct Cluster{btRigidBody*b=0;btCompoundShape*s=0;vector<int>p;float t0=0;bool live=0;btVector3 com;};
int main(int argc,char**av){
  string D=av[1];int FR=atoi(av[2]);auto ph=rd<float>(D+"/pphys.bin");auto hu=rd<V3>(D+"/phull.bin");int N=ph.size()/4;
  mt19937 R(3);auto U=[&]{return uniform_real_distribution<float>(0,1)(R);};
  btDefaultCollisionConfiguration cc;btCollisionDispatcher disp(&cc);btDbvtBroadphase bp;btSequentialImpulseConstraintSolver sol;btDiscreteDynamicsWorld W(&disp,&bp,&sol,&cc);
  W.setGravity({0,0,-G_});W.getSolverInfo().m_numIterations=14;W.getSolverInfo().m_splitImpulse=1;W.getSolverInfo().m_splitImpulsePenetrationThreshold=0;W.getSolverInfo().m_erp2=.12f; // overlaps relax slowly, never explode
  // --- static ice behind the scar, as a height field in (x,y): steep back wall, foot ramp under water ---
  int hx=151,hy=101;vector<float>H(hx*hy);float mn=1e9,mx=-1e9;const float hs=4;
  for(int j=0;j<hy;j++)for(int i=0;i<hx;i++){float x=-300+i*hs,y=-160+j*hs;float yb=frontLine(x)+max(calveDepth(x),0.f);bool side=x<XC0-6||x>XC1+6;if(side)yb=frontLine(x)-2;
    float t=y-yb;float z=t>10?118:t>-4?mixf(-140,118,(t+4)/14.f):-140;H[j*hx+i]=z;mn=min(mn,z);mx=max(mx,z);}
  btHeightfieldTerrainShape hf(hx,hy,H.data(),1,mn,mx,2,PHY_FLOAT,false);hf.setLocalScaling({hs,hs,1});
  btRigidBody floor(0,0,&hf);floor.setWorldTransform(btTransform(btQuaternion::getIdentity(),{-300+(hx-1)*hs/2,-160+(hy-1)*hs/2,(mn+mx)/2}));floor.setFriction(.12f);W.addRigidBody(&floor,1,2);
  // --- pieces and clusters ---
  vector<Piece>P(N);for(int i=0;i<N;i++){auto&p=P[i];p.c={ph[i*4],ph[i*4+1],ph[i*4+2]};p.vol=ph[i*4+3];p.sh=new btConvexHullShape();for(int k=0;k<42;k++){V3 v=hu[i*42+k];p.sh->addPoint({v.x*.93f,v.y*.93f,v.z*.93f},false);}p.sh->recalcLocalAabb();p.sh->setMargin(.12f);p.sh->calculateLocalInertia(p.vol*RI,p.I);p.r=cbrtf(p.vol*.239f);}
  map<tuple<int,int,int>,vector<int>>gr;auto key=[&](V3 c){return make_tuple((int)floorf(c.x/24),(int)floorf(c.y/24),(int)floorf(c.z/24));};for(int i=0;i<N;i++)gr[key(P[i].c)].push_back(i);
  for(int i=0;i<N;i++){auto[a,b,c]=key(P[i].c);for(int x=-1;x<2;x++)for(int y=-1;y<2;y++)for(int z=-1;z<2;z++){auto it=gr.find({a+x,b+y,c+z});if(it!=gr.end())for(int j:it->second)if(j!=i){V3 d=P[j].c-P[i].c;if(len(d)<1.35f*(P[i].r+P[j].r))P[i].nb.push_back(j);}}}
  // slabs: tall columns, ~45 m along the front, front row and back row, cut by sloping planes
  vector<unique_ptr<Cluster>>C;map<int,int>cid;
  for(int i=0;i<N;i++){V3 c=P[i].c;float dp=c.y-frontLine(c.x);int a=floorf((c.x+7*noise(c.z/40,c.y/30,0,201)+900+(dp>40?17:0))/38),b=dp+6*noise(c.x/30,c.z/40,0,202)>40?1:0;
    int l=c.z+.25f*dp+12*noise(a*1.7f,b*3.1f,0,203)>62?1:0;int k=a*4+b*2+l;if(!cid.count(k)){cid[k]=C.size();C.emplace_back(new Cluster);}C[cid[k]]->p.push_back(i);}
  // crack arrival time: nucleates at x=-35, runs both ways at ~60 m/s; the rear row lets go later
  const float T0=1.25f;
  for(auto&c:C){V3 m{0,0,0};float v=0;for(int i:c->p){m=m+P[i].c*P[i].vol;v+=P[i].vol;}m=m*(1/v);float dp=m.y-frontLine(m.x);
    c->t0=T0+pow(fabs(m.x+35)/62.f,1.15f)+(dp>40?1.15f:0)+(m.z>62?.0f:.0f)+U()*.25f;}
  auto build=[&](Cluster&c,btVector3 lv,btVector3 av,const btTransform*T){ // piece transforms are kept in rest space
    c.s=new btCompoundShape(true,c.p.size());btScalar m=0;btVector3 com(0,0,0);for(int i:c.p){float k=P[i].vol*RI;m+=k;com+=btVector3(P[i].c.x,P[i].c.y,P[i].c.z)*k;}com/=m;c.com=com;
    btMatrix3x3 J;J.setValue(0,0,0,0,0,0,0,0,0);btVector3 I(0,0,0);
    for(int i:c.p){btVector3 r=btVector3(P[i].c.x,P[i].c.y,P[i].c.z)-com;c.s->addChildShape(btTransform(btQuaternion::getIdentity(),r),P[i].sh);float k=P[i].vol*RI;I+=P[i].I+btVector3(r.y()*r.y()+r.z()*r.z(),r.x()*r.x()+r.z()*r.z(),r.x()*r.x()+r.y()*r.y())*k;}
    btTransform w=T?(*T)*btTransform(btQuaternion::getIdentity(),com):btTransform(btQuaternion::getIdentity(),com);
    btRigidBody::btRigidBodyConstructionInfo ci(m,0,c.s,I);c.b=new btRigidBody(ci);c.b->setWorldTransform(w);c.b->setInterpolationWorldTransform(w);c.b->setLinearVelocity(lv);c.b->setAngularVelocity(av);
    c.b->setFriction(.28f);c.b->setRestitution(.02f);c.b->setDamping(.002f,.01f);c.b->setActivationState(DISABLE_DEACTIVATION);c.b->setUserPointer(&c);W.addRigidBody(c.b,2,3);c.live=1;};
  Water wa;const int SUB=8;const float dt=1.f/(24*SUB);vector<char>was(N,0);vector<float>slam(N,0.f);vector<float>lastSub(N,0);vector<V3>pv(N,V3{0,0,0});
  for(int i=0;i<N;i++){float d=sat((P[i].r-P[i].c.z)/(2*P[i].r));lastSub[i]=d*d*(3-2*d);was[i]=lastSub[i]>.02f;}
  FILE*fo=fopen((D+"/sim_pose.bin").c_str(),"wb"),*fe=fopen((D+"/sim_events.bin").c_str(),"wb"),*fh=fopen((D+"/sim_water.bin").c_str(),"wb"),*fl=fopen((D+"/sim_log.txt").c_str(),"w");
  auto rest=[&](Cluster&c){return c.b->getWorldTransform()*btTransform(btQuaternion::getIdentity(),-c.com);};
  int splits=0;long ev=0;
  // event record: type(0 break,1 water entry,2 grind) t x y z vx vy vz size energy
  auto emit=[&](float ty,float t,btVector3 p,btVector3 v,float s,float e){float r[10]={ty,t,(float)p.x(),(float)p.y(),(float)p.z(),(float)v.x(),(float)v.y(),(float)v.z(),s,e};fwrite(r,4,10,fe);ev++;};
  for(int f=0;f<FR;f++){
    float brk=0,imp=0;
    for(int q=0;q<SUB;q++){float t=(f+q/(float)SUB)/24;
      for(auto&c:C)if(!c->b&&t>=c->t0){build(*c,{0,0,0},{0,0,0},0);}
      // buoyancy + drag + wave forcing, per piece
      for(auto&c:C)if(c->b){btTransform T=rest(*c);btVector3 com=c->b->getWorldTransform().getOrigin(),lv=c->b->getLinearVelocity(),aw=c->b->getAngularVelocity();btVector3 F(0,0,0),Q(0,0,0);float M=1/c->b->getInvMass();float added=0;
        for(int i:c->p){btVector3 x=T*btVector3(P[i].c.x,P[i].c.y,P[i].c.z);btVector3 r=x-com,v=lv+aw.cross(r);float R_=P[i].r;float wl=wa.h(x.x(),x.y());float d=(wl-x.z()+R_)/(2*R_);d=sat(d);float s=d*d*(3-2*d);
          if(s>0){float V=P[i].vol*s;btVector3 fo(0,0,RW*G_*V);float A=3.14159f*R_*R_*s;float sp=v.length();fo-=v*(.5f*RW*.55f*A*sp);added+=.5f*RW*V;F+=fo;Q+=r.cross(fo);}
          float d0=sat((R_-(float)x.z())/(2*R_)),s0=d0*d0*(3-2*d0);float dS=(s0-lastSub[i])*P[i].vol; // displacement relative to still water (no feedback)
          if(dS!=0)wa.src(x.x(),x.y(),dS*.85f,max(9.f,R_*1.8f));
          if(!was[i]&&s>.02f){was[i]=1;if(v.z()<-7)slam[i]=RW*v.length2()*(1.1f+1.6f*U()); // slamming pressure, Cp ~ 1.4-3.2
            if(v.z()<-4)emit(1,t,btVector3(x.x(),x.y(),wl),v,R_,.5f*P[i].vol*RI*v.length2());}else if(was[i]&&s<=0)was[i]=0;lastSub[i]=s0;pv[i]={(float)v.x(),(float)v.y(),(float)v.z()};}
        float k=M/(M+added);F*=k;Q*=k;float lim=60*M;if(F.length()>lim)F*=lim/F.length();c->b->applyCentralForce(F-btVector3(0,0,-G_*M)*(1-k));c->b->applyTorque(Q);
      }
      // toe failure: a fresh slab loses support from below, tips seaward
      for(auto&c:C)if(c->b){float a=t-c->t0;if(a<.9f){float M=1/c->b->getInvMass();c->b->applyCentralForce(btVector3(0,-1.3f,0)*M);}}
      W.stepSimulation(dt,0,dt);
      if(q%2==1)wa.step(2*dt);
      // fracture: accumulate contact impulse per child piece
      map<Cluster*,map<int,float>>hit;
      for(int m=0;m<disp.getNumManifolds();m++){auto*mf=disp.getManifoldByIndexInternal(m);for(int s=0;s<2;s++){auto*b=(const btCollisionObject*)(s?mf->getBody1():mf->getBody0());auto*c=(Cluster*)b->getUserPointer();if(!c||c->p.size()<2)continue;
        for(int k=0;k<mf->getNumContacts();k++){auto&pt=mf->getContactPoint(k);int id=s?pt.m_index1:pt.m_index0;if(id<0||id>=(int)c->p.size())continue;hit[c][id]+=pt.getAppliedImpulse();}}}
      for(auto&c:C)if(c->b&&c->p.size()>1)for(int k=0;k<(int)c->p.size();k++){int i=c->p[k];if(slam[i]>0){float&j=hit[c.get()][k];j=max(j,slam[i]*powf(P[i].vol,.667f)*dt);slam[i]=0;}}
      vector<Cluster*>sp;vector<int>seed;
      for(auto&[c,h]:hit){int b=-1;float bs=0;for(auto&[i,j]:h){float str=j/(powf(P[c->p[i]].vol,.667f)*dt);if(str>bs)bs=str,b=i;}
        float lim=2.2e6f*powf(12.f/c->p.size()+.12f,.55f)/(1+.12f*max(0.f,t-T0-1)); // damage accumulates; Pa, larger bodies are weaker (Weibull)
        if(bs>lim&&t>c->t0+.32f)sp.push_back(c),seed.push_back(b);}
      // hydrodynamic slamming also shatters blocks
      for(size_t z=0;z<sp.size();z++){Cluster*c=sp[z];if(c->p.size()<2)continue;btTransform T=rest(*c);btVector3 lv=c->b->getLinearVelocity(),aw=c->b->getAngularVelocity(),com=c->b->getWorldTransform().getOrigin();
        // split along a random plane through the struck piece / centre into 2-4 connected parts
        int ns=c->p.size()>60?4:c->p.size()>14?3:2;vector<int>sd;sd.push_back(c->p[seed[z]]);while((int)sd.size()<ns){int e=c->p[(int)(U()*c->p.size())%c->p.size()];bool u=0;for(int a:sd)u|=a==e;if(!u)sd.push_back(e);}
        vector<vector<int>>g(ns);for(int i:c->p){int b=0;float bd=1e9;for(int a=0;a<ns;a++){V3 d=P[i].c-P[sd[a]].c;d.z*=.7f;float l=len(d)*(a?1:1.5f);if(l<bd)bd=l,b=a;}g[b].push_back(i);}
        btVector3 cp=T*btVector3(P[sd[0]].c.x,P[sd[0]].c.y,P[sd[0]].c.z);emit(0,t,cp,lv,P[sd[0]].r*1.5f,c->p.size());brk+=c->p.size();splits++;
        W.removeRigidBody(c->b);delete c->b;delete c->s;c->b=0;c->t0=1e9;vector<int>old;old.swap(c->p);
        for(auto&h:g){if(h.empty())continue;C.emplace_back(new Cluster);auto&n=*C.back();n.p=h;n.t0=t;btVector3 cm(0,0,0);float m=0;for(int i:h){m+=P[i].vol;cm+=btVector3(P[i].c.x,P[i].c.y,P[i].c.z)*P[i].vol;}cm/=m;btVector3 r=T*cm-com;
          btVector3 out=r;out.setZ(0);if(out.length()>.1f)out.normalize();build(n,lv+aw.cross(r)+out*.35f*U(),aw+btVector3(U()-.5f,U()-.5f,U()-.5f)*.25f,&T);}}
      for(size_t i=0;i<C.size();)if(!C[i]->b&&C[i]->p.empty()){swap(C[i],C.back());C.pop_back();}else i++;
      for(auto&[c,h]:hit)for(auto&[i,j]:h)imp+=j;
    }
    vector<float>o(N*10);for(int i=0;i<N;i++){float*a=&o[i*10];a[0]=P[i].c.x;a[1]=P[i].c.y;a[2]=P[i].c.z;a[3]=1;a[4]=a[5]=a[6]=0;}
    int nb=0;for(auto&c:C)if(c->b){nb++;btTransform T=rest(*c);btQuaternion q=T.getRotation();for(int i:c->p){btVector3 x=T*btVector3(P[i].c.x,P[i].c.y,P[i].c.z);float*a=&o[i*10];a[0]=x.x();a[1]=x.y();a[2]=x.z();a[3]=q.w();a[4]=q.x();a[5]=q.y();a[6]=q.z();a[7]=pv[i].x;a[8]=pv[i].y;a[9]=pv[i].z;}}
    fwrite(o.data(),4,o.size(),fo);
    vector<float>h(Water::NX*Water::NY/2);float hm=0,hn=0;for(size_t i=0;i<h.size();i++)h[i]=wa.e[i],hm=max(hm,h[i]),hn=min(hn,h[i]);fwrite(h.data(),4,h.size(),fh);fflush(fh);fflush(fo);
    float vz=0,sub=0,vt=0;for(int i=0;i<N;i++){vz=min(vz,pv[i].z);sub+=lastSub[i]*P[i].vol;vt+=P[i].vol;}
    fprintf(fl,"%d %d %g %g %g %g %g\n",f,nb,brk,imp,vz,hm,hn);if(f%24==0){printf("f%d bodies %d splits %d vmin %.1f wave %.1f/%.1f sub %.0f%%\n",f,nb,splits,vz,hm,hn,100*sub/vt);fflush(stdout);}
  }
  printf("events %ld\n",ev);
}
