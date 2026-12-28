// C ABI used by comp.py: loads a sparse density frame, lights it, and ray-marches it against the Cycles depth buffer.
#include "field.h"
#include <cstdio>
#include <cstring>
#include <lz4.h>
#include <string>
using namespace std;
static int VX,VY,VZ,LX,LY,LZ,MX,MY,MZ;static float ox,oy,oz,vx,SC=1;static vector<float>d,sun,sky,mxg;static const int LS=2,MS=8;static V3 S;
static inline float tri(const vector<float>&a,int nx,int ny,int nz,float x,float y,float z){x-=.5f;y-=.5f;z-=.5f;if(x<0||y<0||z<0||x>=nx-1||y>=ny-1||z>=nz-1){x=min(max(x,0.f),nx-1.001f);y=min(max(y,0.f),ny-1.001f);z=min(max(z,0.f),nz-1.001f);}int i=x,j=y,k=z;x-=i;y-=j;z-=k;const float*p=&a[((size_t)k*ny+j)*nx+i];size_t A=nx,B=(size_t)nx*ny;
  return mixf(mixf(mixf(p[0],p[1],x),mixf(p[A],p[A+1],x),y),mixf(mixf(p[B],p[B+1],x),mixf(p[A+B],p[A+B+1],x),y),z);}
extern "C" int vload(const char*f,float scale,const float*s){S={s[0],s[1],s[2]};SC=scale;FILE*i=fopen(f,"rb");if(!i)return -1;int h[3];float g[4];if(fread(h,4,3,i)!=3||fread(g,4,4,i)!=4)return -2;VX=h[0];VY=h[1];VZ=h[2];ox=g[0];oy=g[1];oz=g[2];vx=g[3];
  d.assign((size_t)VX*VY*VZ,0.f);int BZ=(VZ+7)/8;long nb=0;for(int bz=0;bz<BZ;bz++){int r,n;if(fread(&r,4,1,i)!=1||fread(&n,4,1,i)!=1){fclose(i);return -3;}if(!r)continue;vector<char>z(n),o(r);if((int)fread(z.data(),1,n,i)!=n||LZ4_decompress_safe(z.data(),o.data(),n,r)!=r){fclose(i);return -4;}
    for(int p=0;p<r;p+=520){uint16_t b[2];float m;memcpy(b,&o[p],4);memcpy(&m,&o[p+4],4);nb++;for(int c=0;c<512;c++){int x=b[0]*8+(c&7),y=b[1]*8+((c>>3)&7),q=bz*8+(c>>6);if(x<VX&&y<VY&&q<VZ){float t=(uint8_t)o[p+8+c]/255.f;d[((size_t)q*VY+y)*VX+x]=t*t*m*scale;}}}}
  fclose(i);
  // light [1 2 1]^3 blur removes particle shot noise
  {vector<float>t(d.size());size_t st[3]={1,(size_t)VX,(size_t)VX*VY};for(int a=0;a<3;a++){size_t s=st[a];
    #pragma omp parallel for
    for(int k=1;k<VZ-1;k++)for(int j=1;j<VY-1;j++){size_t q=((size_t)k*VY+j)*VX;for(int x=1;x<VX-1;x++)t[q+x]=.15f*(d[q+x-s]+d[q+x+s])+.7f*d[q+x];}
    swap(t,d);}}
  LX=VX/LS;LY=VY/LS;LZ=VZ/LS;vector<float>c((size_t)LX*LY*LZ);
  #pragma omp parallel for
  for(int k=0;k<LZ;k++)for(int j=0;j<LY;j++)for(int x=0;x<LX;x++){float s=0;for(int a=0;a<8;a++)s+=d[((size_t)(k*2+(a>>2))*VY+j*2+((a>>1)&1))*VX+x*2+(a&1)];c[((size_t)k*LY+j)*LX+x]=s/8;}
  MX=(VX+MS-1)/MS;MY=(VY+MS-1)/MS;MZ=(VZ+MS-1)/MS;mxg.assign(MX*MY*MZ,0.f);
  for(int k=0;k<VZ;k++)for(int j=0;j<VY;j++)for(int x=0;x<VX;x++){float v=d[((size_t)k*VY+j)*VX+x];if(v>1e-5f){for(int a=0;a<8;a++){int I=min(MX-1,(x+((a&1)?1:-1))/MS),J=min(MY-1,(j+((a&2)?1:-1))/MS),K=min(MZ-1,(k+((a&4)?1:-1))/MS);float&m=mxg[(max(K,0)*MY+max(J,0))*MX+max(I,0)];m=max(m,v);}}}
  // optical depth toward the sun and toward the sky (3 slanted directions), swept top-down through z slices
  float ls=vx*LS;auto sweep=[&](V3 D,vector<float>&o){o.assign(c.size(),0.f);float dx=D.x/D.z,dy=D.y/D.z,st=ls/D.z;for(int k=LZ-2;k>=0;k--)
      #pragma omp parallel for
      for(int j=0;j<LY;j++)for(int x=0;x<LX;x++){float X=x+dx,Y=j+dy;int i0=floorf(X),j0=floorf(Y);float u=X-i0,v=Y-j0,s=0;for(int a=0;a<4;a++){int I=i0+(a&1),J=j0+(a>>1);if(I<0||J<0||I>=LX||J>=LY)continue;size_t q=((size_t)(k+1)*LY+J)*LX+I;s+=((a&1)?u:1-u)*((a>>1)?v:1-v)*(o[q]+.5f*c[q]*st);}
        o[((size_t)k*LY+j)*LX+x]=s+.5f*c[((size_t)k*LY+j)*LX+x]*st;}};
  sweep(S,sun);vector<float>o;sky.assign(c.size(),0.f);V3 dr[4]={{0,0,1},{.7f,0,.7f},{-.35f,.6f,.7f},{-.35f,-.6f,.7f}};for(int a=0;a<4;a++){sweep(dr[a],o);
    #pragma omp parallel for
    for(size_t i=0;i<o.size();i++)sky[i]+=.25f*(.55f*expf(-.55f*o[i])+.45f*expf(-.10f*o[i]));}
  return nb;}
static inline float sunT(V3 p){float x=(p.x-ox)/(vx*LS),y=(p.y-oy)/(vx*LS),z=(p.z-oz)/(vx*LS);if(z>=LZ-1||x<0||y<0||x>LX||y>LY){return 1;}return expf(-tri(sun,LX,LY,LZ,x,y,max(z,.5f)));}
// out: 5 floats per pixel: L rgb (sun part premultiplied), T, sky-part luminance
static void ray(V3 o,V3 r,float tmax,float jit,const float*E,const float*A,float step,float*L,float&T){
  float t0=0,t1=tmax;float lo[3]={ox,oy,oz},hi[3]={ox+VX*vx,oy+VY*vx,oz+VZ*vx},O[3]={o.x,o.y,o.z},R[3]={r.x,r.y,r.z};for(int a=0;a<3;a++){float iv=1/(fabsf(R[a])<1e-7f?1e-7f:R[a]),x=(lo[a]-O[a])*iv,y=(hi[a]-O[a])*iv;if(x>y)swap(x,y);t0=max(t0,x);t1=min(t1,y);}
  T=1;L[0]=L[1]=L[2]=0;if(t0>=t1)return;float m=dot(r,S);auto hg=[&](float g){return (1-g*g)/(12.566f*powf(1+g*g-2*g*m,1.5f));};float p0=.72f*hg(.55f)+.28f*hg(-.25f),p1=.7f*hg(.28f)+.3f*hg(-.12f),p2=.0796f;
  float t=t0+jit*step;while(t<t1&&T>.004f){V3 p=o+r*t;float x=(p.x-ox)/vx,y=(p.y-oy)/vx,z=(p.z-oz)/vx;int I=x/MS,J=y/MS,K=z/MS;if(I<0||J<0||K<0||I>=MX||J>=MY||K>=MZ){t+=step;continue;}
    if(mxg[(K*MY+J)*MX+I]<2e-5f){ // skip empty macro cell
      float te=1e9;float q[3]={x,y,z};int c[3]={I,J,K};for(int a=0;a<3;a++){float v=R[a]/vx;if(fabsf(v)<1e-7f)continue;float b=(v>0?(c[a]+1)*MS:c[a]*MS);te=min(te,(b-q[a])/v);}t+=max(te,.0f)+step*.51f;continue;}
    float s=tri(d,VX,VY,VZ,x,y,z);if(s>2e-5f){float w=1.f;{float n=noise(p.x/5.1f,p.y/5.1f,p.z/5.1f,601)+.70f*noise(p.x/2.1f,p.y/2.1f,p.z/2.1f,602)+.50f*noise(p.x/.9f,p.y/.9f,p.z/.9f,603);float th=sat(s*9);w=max(0.f,1+mixf(1.6f,.95f,th)*n);}s*=w;
      float od=tri(sun,LX,LY,LZ,x/LS,y/LS,z/LS),vis=tri(sky,LX,LY,LZ,x/LS,y/LS,z/LS);
      float g=p0*expf(-od)+.80f*p1*expf(-.36f*od)+.80f*p2*expf(-.11f*od)+.42f*p2*expf(-.030f*od); /* multiple-scattering octaves, albedo ~1 */float a=1-expf(-s*step);float w2=T*a;
      for(int c=0;c<3;c++)L[c]+=w2*(E[c]*g+A[c]*(vis*1.0f+.14f));T*=1-a;}
    t+=step;}}
extern "C" void vmarch(int W,int H,const float*cam /*pos, right, up, fwd, tanx, tany*/,const float*depth,const float*nrm,const uint8_t*water,const float*E,const float*A,float step,int seed,float*out,float*shade,float*refl){
  V3 o{cam[0],cam[1],cam[2]},X{cam[3],cam[4],cam[5]},Y{cam[6],cam[7],cam[8]},Z{cam[9],cam[10],cam[11]};
  #pragma omp parallel for schedule(dynamic,4)
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){size_t q=(size_t)j*W+i;float u=((i+.5f)/W*2-1)*cam[12],v=(1-(j+.5f)/H*2)*cam[13];V3 r=Z+X*u+Y*v;float rl=len(r);r=r*(1/rl);float t=min(depth[q],1e6f);
    float jt=fmodf(.06711056f*i+.00583715f*j,1.f);jt=fmodf(52.9829189f*jt+seed*.618034f,1.f);ray(o,r,t,jt,E,A,step,out+q*4,out[q*4+3]);
    if(t<5e3f){V3 p=o+r*t;shade[q*2]=sunT(p+V3{0,0,1.5f});float x=(p.x-ox)/(vx*LS),y=(p.y-oy)/(vx*LS),z=(p.z-oz)/(vx*LS);shade[q*2+1]=(x>0&&y>0&&x<LX&&y<LY&&z<LZ-1)?tri(sky,LX,LY,LZ,x,y,max(z,.5f)):1;
      if(water[q]){V3 n{nrm[q*3],nrm[q*3+1],nrm[q*3+2]};V3 R=r-n*(2*dot(r,n));if(R.z<.02f)R.z=.02f;R=R*(1/len(R));ray(p,R,700,jt,E,A,step*2.2f,refl+q*4,refl[q*4+3]);}}
    else shade[q*2]=shade[q*2+1]=1;}}

// individually visible droplets: motion-blurred, depth tested, lit by the same light volumes
extern "C" int vpoints(const char*f,int W,int H,const float*cam,const float*depth,const float*E,const float*A,float gain,float*acc /*rgb + coverage*/){
  FILE*i=fopen(f,"rb");if(!i)return -1;fseek(i,0,2);size_t n=ftell(i)/28;rewind(i);vector<float>b(n*7);if(fread(b.data(),28,n,i)!=n){fclose(i);return -2;}fclose(i);
  V3 o{cam[0],cam[1],cam[2]},X{cam[3],cam[4],cam[5]},Y{cam[6],cam[7],cam[8]},Z{cam[9],cam[10],cam[11]};float px=W/(2*cam[12]);
  #pragma omp parallel for schedule(static,4096)
  for(size_t a=0;a<n;a++){float*q=&b[a*7];V3 p{q[0],q[1],q[2]},v{q[3],q[4],q[5]};float x=(p.x-ox)/(vx*LS),y=(p.y-oy)/(vx*LS),z=(p.z-oz)/(vx*LS);if(x<0||y<0||z<0||x>=LX||y>=LY||z>=LZ)continue;
    V3 D=p-o;float dz=dot(D,Z);if(dz<20)continue;float dl=len(D);V3 r=D*(1/dl);
    // fade by the fog in front of it
    float od=0;for(int s=1;s<=14;s++){V3 e=p-r*(s*2.2f);float X_=(e.x-ox)/vx,Y_=(e.y-oy)/vx,Z_=(e.z-oz)/vx;if(X_<1||Y_<1||Z_<1||X_>VX-2||Y_>VY-2||Z_>VZ-2)break;od+=2.2f*d[((size_t)Z_*VY+(size_t)Y_)*VX+(size_t)X_];}
    float T=expf(-od);if(T<.02f)continue;float m=dot(r,S),ph=.10f+.10f*powf(sat(.5f+.5f*m),3);float so=tri(sun,LX,LY,LZ,x,y,z),vs=tri(sky,LX,LY,LZ,x,y,z);float w=q[6]*gain*T*px*px/(dz*dz);
    float L[3];for(int c=0;c<3;c++)L[c]=E[c]*(ph*expf(-so)+.055f*expf(-.15f*so))*1.6f+A[c]*vs;
    const int K=5;for(int k=0;k<K;k++){V3 e=D-v*((k+rnd(a,k,1,9))/K/48.f);float zz=dot(e,Z);float u=dot(e,X)/zz*px+W*.5f,t=H*.5f-dot(e,Y)/zz*px;int I=floorf(u-.5f),J=floorf(t-.5f);if(I<0||J<0||I>=W-1||J>=H-1||depth[(size_t)J*W+I]<dl)continue;float fu=u-.5f-I,fv=t-.5f-J;
      for(int c=0;c<4;c++){float g=w/K*((c&1)?fu:1-fu)*((c>>1)?fv:1-fv);float*o4=acc+4*((size_t)(J+(c>>1))*W+I+(c&1));for(int h=0;h<4;h++){float ad=h<3?L[h]*g:g;
        #pragma omp atomic
        o4[h]+=ad;}}}}
  return n;}
