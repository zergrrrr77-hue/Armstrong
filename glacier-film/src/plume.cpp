// Ice powder, spray, debris chunks and foam.  Reads the rigid-body run, solves incompressible air on a MAC grid with
// two-way coupling (dust-laden air is heavier -> density currents), and carries millions of inertial particles through it.
#include "field.h"
#include <cstdio>
#include <cstring>
#include <string>
#include <random>
#include <omp.h>
#include <lz4.h>
using namespace std;
template<class T>vector<T>rd(string f,size_t mx=1e18){FILE*i=fopen(f.c_str(),"rb");fseek(i,0,2);size_t n=min(mx,ftell(i)/sizeof(T));vector<T>v(n);rewind(i);if(fread(v.data(),sizeof(T),n,i)){}fclose(i);return v;}
const float X0=-440,Y0=-580,CS=5;const int NX=176,NY=144,NZ=60;
struct Fld{int nx,ny,nz;float ox,oy,oz;vector<float>v;Fld(int a,int b,int c,float x,float y,float z):nx(a),ny(b),nz(c),ox(x),oy(y),oz(z),v(a*b*c,0.f){}
  float&at(int i,int j,int k){return v[(k*ny+j)*nx+i];}
  float s(float x,float y,float z)const{x=(x-X0)/CS-ox;y=(y-Y0)/CS-oy;z=z/CS-oz;x=min(max(x,0.f),nx-1.001f);y=min(max(y,0.f),ny-1.001f);z=min(max(z,0.f),nz-1.001f);int i=x,j=y,k=z;x-=i;y-=j;z-=k;const float*p=&v[(k*ny+j)*nx+i];int a=nx,b=nx*ny;
    return mixf(mixf(mixf(p[0],p[1],x),mixf(p[a],p[a+1],x),y),mixf(mixf(p[b],p[b+1],x),mixf(p[a+b],p[a+b+1],x),y),z);}};
struct Pt{V3 p,v;float m,tau,age;uint8_t type;}; // type 0 powder, 1 spray
struct Ch{V3 p,v;float s;V3 ax;float w,ph;int st;};
int main(int c,char**av){
  string D=av[1],O=av[2];int FR=atoi(av[3]);size_t MAXP=(size_t)(atof(av[4])*1e6);float vox=atof(av[5]);
  auto pose=rd<float>(D+"/sim_pose.bin");auto ph=rd<float>(D+"/pphys.bin");int N=ph.size()/4;FR=min(FR,(int)(pose.size()/N/10));
  auto ev=rd<float>(D+"/sim_events.bin");size_t ne=ev.size()/10,ec=0;
  FILE*fw=fopen((D+"/sim_water.bin").c_str(),"rb");const int WX=1024,WY=512;vector<float>eta(WX*WY),ux(WX*WY,0.f),uy(WX*WY,0.f),foam(WX*WY,0.f),tmp(WX*WY);
  auto wh=[&](const vector<float>&a,float x,float y){float u=(x+1024)/2,v=(min(y,-3.f)+1024)/2;int i=u,j=v;if(i<0||j<0||i>=WX-1||j>=WY-1)return 0.f;u-=i;v-=j;return mixf(mixf(a[j*WX+i],a[j*WX+i+1],u),mixf(a[j*WX+WX+i],a[j*WX+WX+i+1],u),v);};
  vector<float>R(N);vector<vector<int>>nb(N);for(int i=0;i<N;i++)R[i]=cbrtf(ph[i*4+3]*.239f);
  #pragma omp parallel for
  for(int i=0;i<N;i++){vector<pair<float,int>>d;for(int j=0;j<N;j++)if(j!=i){V3 e{ph[i*4]-ph[j*4],ph[i*4+1]-ph[j*4+1],ph[i*4+2]-ph[j*4+2]};d.push_back({dot(e,e),j});}partial_sort(d.begin(),d.begin()+6,d.end());for(int k=0;k<6;k++)nb[i].push_back(d[k].second);}
  vector<float>loose(N,0.f);
  Fld U(NX+1,NY,NZ,0,.5,.5),V(NX,NY+1,NZ,.5,0,.5),W(NX,NY,NZ+1,.5,.5,0),U2=U,V2=V,W2=W,P(NX,NY,NZ,.5,.5,.5),Q=P,B=P;
  auto ic=[&](int i,int j,int k){return(k*NY+j)*NX+i;};vector<uint8_t>so(NX*NY*NZ,0);
  for(int k=0;k<NZ;k++)for(int j=0;j<NY;j++)for(int i=0;i<NX;i++){V3 p{X0+(i+.5f)*CS,Y0+(j+.5f)*CS,(k+.5f)*CS};bool sc=calving(p)&&p.x>XC0&&p.x<XC1;so[ic(i,j,k)]=glacier(p,0)<0&&!sc;}
  auto air=[&](V3 p){return V3{U.s(p.x,p.y,p.z),V.s(p.x,p.y,p.z),W.s(p.x,p.y,p.z)};};
  // tileable curl noise for the scales the grid cannot hold
  const int TN=48;vector<V3>curl(TN*TN*TN);{auto pn=[&](int i,int j,int k,int s){float r=0,a=1;for(int o=0,p=6;o<3;o++,p*=2){float f=(float)p/TN;auto g=[&](float x,float y,float z){int X=floorf(x),Y=floorf(y),Z=floorf(z);x-=X;y-=Y;z-=Z;auto q=[](float t){return t*t*t*(t*(t*6-15)+10);};float u=q(x),v=q(y),w=q(z);
        auto H=[&](int a,int b,int c){return grad(hsh(((X+a)%p+p)%p,((Y+b)%p+p)%p,((Z+c)%p+p)%p,s*7+o),x-a,y-b,z-c);};
        return mixf(mixf(mixf(H(0,0,0),H(1,0,0),u),mixf(H(0,1,0),H(1,1,0),u),v),mixf(mixf(H(0,0,1),H(1,0,1),u),mixf(H(0,1,1),H(1,1,1),u),v),w);};r+=a*g(i*f,j*f,k*f);a*=.42f;}return r;};
    vector<V3>A(TN*TN*TN);for(int k=0;k<TN;k++)for(int j=0;j<TN;j++)for(int i=0;i<TN;i++)A[(k*TN+j)*TN+i]={pn(i,j,k,1),pn(i,j,k,2),pn(i,j,k,3)};
    auto a=[&](int i,int j,int k){return A[(((k+TN)%TN)*TN+(j+TN)%TN)*TN+(i+TN)%TN];};double s=0;
    for(int k=0;k<TN;k++)for(int j=0;j<TN;j++)for(int i=0;i<TN;i++){V3 dx=a(i+1,j,k)-a(i-1,j,k),dy=a(i,j+1,k)-a(i,j-1,k),dz=a(i,j,k+1)-a(i,j,k-1);V3 r{dy.z-dz.y,dz.x-dx.z,dx.y-dy.x};curl[(k*TN+j)*TN+i]=r;s+=dot(r,r);}
    float q=1/sqrt(s/curl.size());for(auto&r:curl)r=r*q;}
  auto cn=[&](V3 p,float L){p=p*(TN/L);int i=floorf(p.x),j=floorf(p.y),k=floorf(p.z);float x=p.x-i,y=p.y-j,z=p.z-k;auto a=[&](int I,int J,int K){return curl[((((k+K)%TN+TN)%TN)*TN+((j+J)%TN+TN)%TN)*TN+((i+I)%TN+TN)%TN];};
    return mix3(mix3(mix3(a(0,0,0),a(1,0,0),x),mix3(a(0,1,0),a(1,1,0),x),y),mix3(mix3(a(0,0,1),a(1,0,1),x),mix3(a(0,1,1),a(1,1,1),x),y),z);};
  vector<Pt>pt;pt.reserve(MAXP);vector<Ch>ch;mt19937 G(9);uniform_real_distribution<float>u01(0,1);normal_distribution<float>g1(0,1);auto rv=[&]{return V3{g1(G),g1(G),g1(G)};};auto un=[&]{V3 r=rv();return r*(1/(len(r)+1e-6f));};
  float sc=MAXP/6.e6f; // particle budget scale; optical weight compensates
  auto add=[&](V3 p,V3 v,float m,float tau,int ty){if(pt.size()<MAXP)pt.push_back({p,v,m/sc,tau,0,(uint8_t)ty});};
  // resident brash ice on the fjord
  for(int i=0;i<26000;i++){float y=-6-900*powf(u01(G),1.35f),x=(u01(G)-.5f)*(700-1.1f*y);if(noise(x/120,y/70,0,301)+.35f*noise(x/30,y/22,0,302)<mixf(-.10f,.20f,sat(-y/420)))continue;float s=.38f*powf(1-u01(G)*.9992f,-.44f);ch.push_back({{x,y,0},{0,0,0},min(s,7.f),un(),0,u01(G)*6.28f,2});}
  int resident=ch.size();printf("brash %d\n",resident);
  const int VX=ceil(736/vox),VY=ceil(600/vox),VZ=ceil(240/vox);const float gx=-368,gy=-500,gz=-3;vector<float>den((size_t)VX*VY*VZ);
  FILE*fc=fopen((O+"/chunks.bin").c_str(),"wb"),*ff=fopen((O+"/foam.bin").c_str(),"wb");
  const int S=2;const float dt=1/24.f/S;
  for(int f=0;f<FR;f++){double t0=omp_get_wtime();if(fread(eta.data(),4,eta.size(),fw)){}
    const float*A=&pose[(size_t)f*N*10],*A0=&pose[(size_t)max(f-1,0)*N*10];
    auto dis=[&](int i){return V3{A[i*10]-ph[i*4],A[i*10+1]-ph[i*4+1],A[i*10+2]-ph[i*4+2]};};
    for(int i=0;i<N;i++){V3 d=dis(i),m{0,0,0};float w=0;for(int j:nb[i]){V3 e=dis(j)-d;w=max(w,min(len(e),6.f));m=m+e;}float l=sstep(.6f,4.f,w);
      V3 p{A[i*10],A[i*10+1],A[i*10+2]},v{A[i*10+7],A[i*10+8],A[i*10+9]};float sp=len(v);bool act=len(d)>.05f;
      if(act&&loose[i]<.5f&&l>=.5f){ // newly separated: burst of powder and rubble
        int n=26*R[i]*sc;for(int k=0;k<n;k++){V3 q=un();add(p+q*R[i]*u01(G),v*.8f+q*2.5f*u01(G),1.f,.12f+.3f*u01(G)*u01(G),0);}
        int m2=R[i]*2.6f;for(int k=0;k<m2;k++){V3 q=un();float s=.30f*powf(1-u01(G)*.998f,-.45f);ch.push_back({p+q*R[i],v+q*3.f*u01(G)+V3{0,-1.5f,0},min(s,4.5f),un(),g1(G)*2.2f,u01(G)*6,1});}}
      loose[i]=max(loose[i],l);
      if(act&&sp>2.5f&&p.z>-R[i]){float e=(.045f+.95f*loose[i])*R[i]*R[i]*min(sp,30.f)*.0105f*sc;int n=e+u01(G);for(int k=0;k<n;k++){V3 q=un();V3 x=p+q*(R[i]*(.8f+.4f*u01(G)));if(x.z<0)continue;add(x,v*(.45f+.5f*u01(G))+rv()*1.2f,.8f,.10f+.35f*u01(G)*u01(G),0);}}}
    // seaward edge of the collapsing mass near the waterline, per 8 m of front
    vector<float>fy(80,1e9f);for(int i=0;i<N;i++){float z=A[i*10+2];if(z<-R[i]*1.2f||z>40)continue;int b=(A[i*10]+320)/8;for(int k=b-1;k<=b+1;k++)if(k>=0&&k<80)fy[k]=min(fy[k],A[i*10+1]-R[i]);}
    for(int it=0;it<3;it++){auto g=fy;for(int k=1;k<79;k++)fy[k]=(min(g[k-1],60.f)+2*min(g[k],60.f)+min(g[k+1],60.f))/4;}
    auto edge=[&](float x){float u=min(max((x+320)/8-.5f,0.f),78.f);int b=u;return min(mixf(fy[b],fy[b+1],u-b),frontLine(x)+3);};
    for(int i=0;i<N;i++){V3 p{A[i*10],A[i*10+1],A[i*10+2]},v{A[i*10+7],A[i*10+8],A[i*10+9]};if(v.z>-6||fabs(p.z)>R[i]*1.1f)continue;float e=edge(p.x);if(p.y-R[i]>e+14)continue; // plunging face squeezes water out as a jet sheet
      float sp=min(-v.z,40.f);int n=.60f*R[i]*R[i]*sp*sc;
      // the sheet breaks into fingers: each jet lives ~1/3 s with its own direction and reach
      for(int k=0;k<n;k++){float x0=p.x+g1(G)*R[i]*.8f;const float JW=13;int c=floorf(x0/JW+.35f*(u01(G)-.5f));int ph=hsh(c,1,2)%11,tw=(f+ph)/11;uint32_t h=hsh(c,tw,3,55);float a1=h01(h),a2=h01(hsh(h,1,0)),a3=h01(hsh(h,2,0)),a4=h01(hsh(h,3,0));
        float reach=.30f+1.75f*powf(a1,2.0f),q=sp*reach*(.35f+.72f*sqrtf(u01(G))),th=.95f+.55f*a2+.045f*g1(G),az=(a3-.5f)*1.1f+.045f*g1(G);float x=(c+.2f+.6f*a4)*JW+g1(G)*(1.f+1.2f*a2);
        bool fine=u01(G)<.20f;if(fine){q=sp*(.15f+.6f*u01(G));th=.3f+1.2f*u01(G);az=g1(G)*.7f;x=x0;}
        float ot=u01(G)/24;V3 V{sinf(az)*cosf(th)*q,-cosf(az)*cosf(th)*q,sinf(th)*q};add(V3{x,edge(x)+1.2f*g1(G),wh(eta,x,e)-1.f+7.f*u01(G)*u01(G)}+V*ot,V+rv()*.4f,fine?.7f:1.1f,fine?.8f+1.5f*u01(G):2.f+4.5f*u01(G),1);}}
    for(;ec<ne&&ev[ec*10+1]<(f+1)/24.f;ec++){float*e=&ev[ec*10];V3 p{e[2],e[3],e[4]},v{e[5],e[6],e[7]};float s=e[8];
      if(e[0]==1){float sp=min(len(v),42.f);int n=1.6f*s*s*sp*sc;p.y=min(p.y,edge(p.x)+4);for(int k=0;k<n;k++){float a=u01(G)*6.2832f,r=s*(.7f+.6f*u01(G));V3 o{cosf(a),sinf(a),0};if(o.y>0&&p.y>-25)o.y*=-.8f;
          float th=mixf(.62f,1.45f,sqrtf(u01(G))),q=sp*(.25f+1.75f*powf(u01(G),1.9f));V3 w=o*(cosf(th)*q)+V3{0,0,sinf(th)*q};w=w+V3{v.x*.25f,v.y*.25f-1.5f,0}+rv()*.9f;add({p.x+o.x*r,p.y+o.y*r,p.z+1+2*u01(G)},w,1.15f,.6f+3.6f*u01(G)*u01(G),1);}
        int i=(p.x+1024)/2,j=(min(p.y,-3.f)+1024)/2,rr=s/2+3;for(int b=-rr;b<=rr;b++)for(int a=-rr;a<=rr;a++){int I=i+a,J=j+b;if(I<0||J<0||I>=WX||J>=WY)continue;foam[J*WX+I]+=.9f*sat(1.3f-hypotf(a,b)/rr);}}
      else{int n=26*powf(e[9],.8f)*sc;for(int k=0;k<n;k++){V3 q=un();add(p+q*s*(.5f+u01(G)),v*.8f+q*7.f*u01(G),1.f,.12f+.4f*u01(G)*u01(G),0);}}}
    // water surface kinematics: du/dt = -g grad(eta)
    #pragma omp parallel for
    for(int j=1;j<WY-1;j++)for(int i=1;i<WX-1;i++){int q=j*WX+i;ux[q]=(ux[q]-9.81f*(eta[q+1]-eta[q-1])/4/24)*.998f;uy[q]=(uy[q]-9.81f*(eta[q+WX]-eta[q-WX])/4/24)*.998f;}
    for(int i=0;i<WX;i++){uy[(WY-1)*WX+i]=0;ux[(WY-1)*WX+i]=ux[(WY-2)*WX+i];}
    #pragma omp parallel for
    for(int j=0;j<WY;j++)for(int i=0;i<WX;i++){int q=j*WX+i;float x=-1024+2*i-ux[q]/24,y=-1024+2*j-uy[q]/24;float sl=(i>0&&j>0&&i<WX-1&&j<WY-1)?hypotf(eta[q+1]-eta[q-1],eta[q+WX]-eta[q-WX])/4:0;tmp[q]=min(wh(foam,x,y),2.5f)*.9975f+.10f*sstep(.26f,.62f,sl);}
    swap(foam,tmp);
    for(int s=0;s<S;s++){
      // particle mass -> dust loading
      fill(B.v.begin(),B.v.end(),0.f);long np=pt.size();
      #pragma omp parallel for
      for(long a=0;a<np;a++){auto&p=pt[a];int i=(p.p.x-X0)/CS,j=(p.p.y-Y0)/CS,k=p.p.z/CS;if(i<0||j<0||k<0||i>=NX||j>=NY||k>=NZ)continue;
        #pragma omp atomic
        B.v[ic(i,j,k)]+=p.m;}
      // blocks drag the air with them
      fill(Q.v.begin(),Q.v.end(),0.f);vector<V3>bv(NX*NY*NZ,V3{0,0,0});
      for(int a=0;a<N;a++){V3 p{A[a*10],A[a*10+1],A[a*10+2]},v{A[a*10+7],A[a*10+8],A[a*10+9]};if(len(v)<.3f)continue;float r=R[a]+2.5f;for(int k=max(0.f,(p.z-r)/CS);k<=(p.z+r)/CS&&k<NZ;k++)for(int j=max(0.f,(p.y-r-Y0)/CS);j<=(p.y+r-Y0)/CS&&j<NY;j++)for(int i=max(0.f,(p.x-r-X0)/CS);i<=(p.x+r-X0)/CS&&i<NX;i++){V3 e{X0+(i+.5f)*CS-p.x,Y0+(j+.5f)*CS-p.y,(k+.5f)*CS-p.z};float w=sat(1.2f-len(e)/r);Q.v[ic(i,j,k)]+=w;bv[ic(i,j,k)]=bv[ic(i,j,k)]+v*w;}}
      auto drag=[&](float&u,int q0,int q1,int ax){float w=Q.v[q0]+Q.v[q1];if(w<=0)return;V3 b=(bv[q0]+bv[q1])*(1/w);float t=ax==0?b.x:ax==1?b.y:b.z;u+=(t-u)*sat(w*.35f)*.8f;};
      #pragma omp parallel for
      for(int k=0;k<NZ;k++)for(int j=0;j<NY;j++)for(int i=1;i<NX;i++)drag(U.at(i,j,k),ic(i-1,j,k),ic(i,j,k),0);
      #pragma omp parallel for
      for(int k=0;k<NZ;k++)for(int j=1;j<NY;j++)for(int i=0;i<NX;i++)drag(V.at(i,j,k),ic(i,j-1,k),ic(i,j,k),1);
      #pragma omp parallel for
      for(int k=1;k<NZ;k++)for(int j=0;j<NY;j++)for(int i=0;i<NX;i++){int a=ic(i,j,k-1),b=ic(i,j,k);float l=min((B.v[a]+B.v[b])*.5f*sc*.0011f,.55f);W.at(i,j,k)-=9.81f*l*dt;drag(W.at(i,j,k),a,b,2);}
      // vorticity confinement
      {vector<V3>w(NX*NY*NZ);auto cv=[&](int i,int j,int k){return V3{.5f*(U.at(i,j,k)+U.at(i+1,j,k)),.5f*(V.at(i,j,k)+V.at(i,j+1,k)),.5f*(W.at(i,j,k)+W.at(i,j,k+1))};};
       #pragma omp parallel for
       for(int k=1;k<NZ-1;k++)for(int j=1;j<NY-1;j++)for(int i=1;i<NX-1;i++){V3 a=cv(i+1,j,k)-cv(i-1,j,k),b=cv(i,j+1,k)-cv(i,j-1,k),c=cv(i,j,k+1)-cv(i,j,k-1);w[ic(i,j,k)]=V3{b.z-c.y,c.x-a.z,a.y-b.x}*(.5f/CS);}
       #pragma omp parallel for
       for(int k=2;k<NZ-2;k++)for(int j=2;j<NY-2;j++)for(int i=2;i<NX-2;i++){int q=ic(i,j,k);if(len(w[q])<.02f)continue;V3 g{len(w[q+1])-len(w[q-1]),len(w[q+NX])-len(w[q-NX]),len(w[q+NX*NY])-len(w[q-NX*NY])};g=g*(1/(len(g)+1e-5f));V3 fc=cross(g,w[q])*(.42f*CS*dt);U.at(i,j,k)+=fc.x;V.at(i,j,k)+=fc.y;W.at(i,j,k)+=fc.z;}}
      // boundaries + projection (red-black SOR, warm started)
      #pragma omp parallel for
      for(int k=0;k<NZ;k++)for(int j=0;j<NY;j++)for(int i=0;i<NX;i++)if(so[ic(i,j,k)]){U.at(i,j,k)=U.at(i+1,j,k)=V.at(i,j,k)=V.at(i,j+1,k)=W.at(i,j,k)=W.at(i,j,k+1)=0;}
      for(int j=0;j<NY;j++)for(int i=0;i<NX;i++){float x=X0+(i+.5f)*CS,y=Y0+(j+.5f)*CS;W.at(i,j,0)=y<-3?.5f*(wh(eta,x,y)-0)*0:0;}
      for(int it=0;it<46;it++)for(int c=0;c<2;c++){
        #pragma omp parallel for
        for(int k=0;k<NZ;k++)for(int j=0;j<NY;j++)for(int i=(j+k+c)&1;i<NX;i+=2){int q=ic(i,j,k);if(so[q])continue;float d=U.at(i+1,j,k)-U.at(i,j,k)+V.at(i,j+1,k)-V.at(i,j,k)+W.at(i,j,k+1)-W.at(i,j,k);float n=0,a=0;
          auto nbp=[&](bool in,int r,bool open){if(in){if(!so[r]){n++;a+=P.v[r];}}else if(open)n++;};
          nbp(i>0,q-1,1);nbp(i<NX-1,q+1,1);nbp(j>0,q-NX,1);nbp(j<NY-1,q+NX,1);nbp(k>0,q-NX*NY,0);nbp(k<NZ-1,q+NX*NY,1);if(n>0)P.v[q]+=1.72f*((a-d)/n-P.v[q]);}}
      #pragma omp parallel for
      for(int k=0;k<NZ;k++)for(int j=0;j<NY;j++)for(int i=0;i<=NX;i++){bool l=i>0&&so[ic(i-1,j,k)],r=i<NX&&so[ic(i,j,k)];if(l||r)continue;U.at(i,j,k)-=(i<NX?P.v[ic(i,j,k)]:0)-(i>0?P.v[ic(i-1,j,k)]:0);}
      #pragma omp parallel for
      for(int k=0;k<NZ;k++)for(int j=0;j<=NY;j++)for(int i=0;i<NX;i++){bool l=j>0&&so[ic(i,j-1,k)],r=j<NY&&so[ic(i,j,k)];if(l||r)continue;V.at(i,j,k)-=(j<NY?P.v[ic(i,j,k)]:0)-(j>0?P.v[ic(i,j-1,k)]:0);}
      #pragma omp parallel for
      for(int k=1;k<=NZ;k++)for(int j=0;j<NY;j++)for(int i=0;i<NX;i++){bool l=so[ic(i,j,k-1)],r=k<NZ&&so[ic(i,j,k)];if(l||r)continue;W.at(i,j,k)-=(k<NZ?P.v[ic(i,j,k)]:0)-P.v[ic(i,j,k-1)];}
      // RK2 semi-Lagrangian advection
      auto adv=[&](Fld&a,Fld&o){
        #pragma omp parallel for
        for(int k=0;k<a.nz;k++)for(int j=0;j<a.ny;j++)for(int i=0;i<a.nx;i++){V3 p{X0+(i+a.ox)*CS,Y0+(j+a.oy)*CS,(k+a.oz)*CS};V3 v=air(p);v=air(p-v*(dt*.5f));V3 b=p-v*dt;o.at(i,j,k)=a.s(b.x,b.y,b.z)*.9992f;}};
      adv(U,U2);adv(V,V2);adv(W,W2);swap(U.v,U2.v);swap(V.v,V2.v);swap(W.v,W2.v);
      float T=(f+s*.5f)/24.f;
      #pragma omp parallel for schedule(static,65536)
      for(long a=0;a<np;a++){auto&p=pt[a];if(p.m<=0)continue;V3 u=air(p.p);float sp=len(u);V3 q=p.p+V3{T*.7f,T*.4f,-T*.9f};float am=.30f*sp*sstep(0,.5f,p.age)+.25f;u=u+cn(q,85)*am+cn(q,31)*(am*.55f)+cn(q,13)*(am*.30f);
        float e=exp(-dt/p.tau);V3 g{0,0,-9.81f};V3 vt=u+g*p.tau;p.v=vt+(p.v-vt)*e;p.p=p.p+p.v*dt;p.age+=dt;p.m*=p.type?.9955f:.9955f;if(p.type==1)p.tau=max(p.tau*(1-.42f*dt),.30f+.55f*h01((uint32_t)a*2654435761u));if(p.type==0)p.tau=max(p.tau*(1-.4f*dt),.06f);
        float w=wh(eta,p.p.x,p.p.y);if(p.p.z<w&&p.p.y<frontLine(p.p.x)+2){if(p.type==1&&p.age>.3f){int i=(p.p.x+1024)/2,j=(min(p.p.y,-3.f)+1024)/2;if(i>=0&&j>=0&&i<WX&&j<WY){
              #pragma omp atomic
              foam[j*WX+i]+=.012f/sc;}p.m=0;}else{p.p.z=w+.2f+5.f*h01((uint32_t)a*7919u+f)*sat(len(p.v)*.12f);p.v.z=fabs(p.v.z)*.1f;p.m*=.985f;}}
        if(p.p.z<-6||p.p.z>300||p.p.x<X0||p.p.x>-X0||p.p.y<Y0||p.p.y>135)p.m=0;}
      size_t w=0;for(size_t a=0;a<pt.size();a++)if(pt[a].m>1e-5f)pt[w++]=pt[a];pt.resize(w,Pt{});
      for(auto&h:ch){if(h.st==0)continue;if(h.st==1){float k=.5f*1.25f*1.f/(900*h.s*.9f);V3 r=h.v-air(h.p);h.v=h.v-r*min(.5f,k*len(r)*dt*4);h.v.z-=9.81f*dt;h.p=h.p+h.v*dt;h.ph+=h.w*dt;
          float e=wh(eta,h.p.x,h.p.y);if(h.p.y<frontLine(h.p.x)+4){if(h.p.z<e){int n=30*h.s*h.s*sc;float sp=min(len(h.v),30.f);for(int q=0;q<n;q++)add({h.p.x,h.p.y,e+.5f},rv()*(sp*.10f)+V3{0,0,sp*(.15f+.5f*u01(G))},.8f,.4f+1.f*u01(G),1);h.st=3;h.v=h.v*.25f;}}
          else if(h.p.z<0||(!calving(h.p)&&glacier(h.p,0)<-2))h.st=0;}
        else{float e=wh(eta,h.p.x,h.p.y);float zt=e-h.s*.18f;h.v.x+=(wh(ux,h.p.x,h.p.y)*.9f-h.v.x)*min(1.f,1.6f*dt);h.v.y+=(wh(uy,h.p.x,h.p.y)*.9f-h.v.y)*min(1.f,1.6f*dt);h.v.z+=((zt-h.p.z)*9.f-h.v.z*3.f)*dt;if(h.st==2){h.p.z=zt;h.v.z=0;}h.p=h.p+h.v*dt;if(h.p.y>-3)h.p.y=-3;h.w*=1-1.2f*dt;h.ph+=h.w*dt;}}
    }
    // splat to render grid
    fill(den.begin(),den.end(),0.f);long np=pt.size();float iv=1/(vox*vox*vox);
    #pragma omp parallel for schedule(static,65536)
    for(long a=0;a<np;a++){auto&p=pt[a];float x=(p.p.x-gx)/vox-.5f,y=(p.p.y-gy)/vox-.5f,z=(p.p.z-gz)/vox-.5f;int i=floorf(x),j=floorf(y),k=floorf(z);if(i<0||j<0||k<0||i>=VX-1||j>=VY-1||k>=VZ-1)continue;x-=i;y-=j;z-=k;float m=p.m*iv;
      for(int c=0;c<8;c++){float w=m*((c&1)?x:1-x)*((c&2)?y:1-y)*((c&4)?z:1-z);size_t q=((size_t)(k+(c>>2))*VY+j+((c>>1)&1))*VX+i+(c&1);
        #pragma omp atomic
        den[q]+=w;}}
    // coarse droplets / ice crumbs drawn individually by the compositor
    {vector<float>o;for(size_t a=0;a<pt.size();a++){auto&p=pt[a];if(hsh(a,f/400,5)%(p.type?7:16))continue;if(p.type?p.age>5.5f:p.age>2.2f)continue;float w=p.m*sc*(p.type?sat(1.25f-p.age/5.5f):.6f*sat(1.2f-p.age/2.2f));o.insert(o.end(),{p.p.x,p.p.y,p.p.z,p.v.x,p.v.y,p.v.z,w});}
      char nm[64];sprintf(nm,"/p%04d.pts",f);FILE*q=fopen((O+nm).c_str(),"wb");fwrite(o.data(),4,o.size(),q);fclose(q);}
    // sparse 8^3 blocks, sqrt-quantised to 8 bit against the block maximum
    {const int BX=(VX+7)/8,BY=(VY+7)/8,BZ=(VZ+7)/8;vector<vector<uint8_t>>sl(BZ);
      #pragma omp parallel for schedule(dynamic)
      for(int bz=0;bz<BZ;bz++){vector<uint8_t>raw;for(int by=0;by<BY;by++)for(int bx=0;bx<BX;bx++){float b[512],m=0;for(int c=0;c<512;c++){int i=bx*8+(c&7),j=by*8+((c>>3)&7),k=bz*8+(c>>6);b[c]=(i<VX&&j<VY&&k<VZ)?den[((size_t)k*VY+j)*VX+i]:0;m=max(m,b[c]);}
          if(m<2e-4f)continue;uint8_t o[520];uint16_t h[2]={(uint16_t)bx,(uint16_t)by};memcpy(o,h,4);memcpy(o+4,&m,4);for(int c=0;c<512;c++)o[8+c]=(uint8_t)(255*sqrtf(b[c]/m)+.5f);raw.insert(raw.end(),o,o+520);}
        vector<uint8_t>&z=sl[bz];int r=raw.size();z.resize(8+LZ4_compressBound(r));int n=r?LZ4_compress_default((char*)raw.data(),(char*)z.data()+8,r,z.size()-8):0;memcpy(z.data(),&r,4);memcpy(z.data()+4,&n,4);z.resize(8+n);}
      char nm[64];sprintf(nm,"/d%04d.vol",f);FILE*o=fopen((O+nm).c_str(),"wb");int hd[3]={VX,VY,VZ};float hf[4]={gx,gy,gz,vox};fwrite(hd,4,3,o);fwrite(hf,4,4,o);for(auto&z:sl)fwrite(z.data(),1,z.size(),o);fclose(o);}
    {vector<uint8_t>o(WX*WY);for(size_t i=0;i<o.size();i++)o[i]=255*sat(foam[i]*.5f);fwrite(o.data(),1,o.size(),ff);}
    int nc=ch.size();fwrite(&nc,4,1,fc);for(auto&h:ch){float o[8]={h.p.x,h.p.y,h.p.z,h.st?h.s:0,h.ax.x,h.ax.y,h.ax.z,h.ph};fwrite(o,4,8,fc);}
    if(f%12==0){float mz=0;double m=0;for(auto&p:pt)mz=max(mz,p.p.z),m+=p.m;printf("f%d parts %.2fM mass %.0f top %.0f chunks %d %.1fs\n",f,pt.size()/1e6,m,mz,nc,omp_get_wtime()-t0);fflush(stdout);}
  }
}
