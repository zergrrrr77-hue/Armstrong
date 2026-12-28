// Shared procedural fields: noise + glacier signed distance function.  Units: metres, z up, water at z=0.
// The glacier occupies y > front(x); the fjord and the camera are on the y < 0 side.
#pragma once
#include <cmath>
#include <cstdint>
#include <vector>
#include <algorithm>
struct V3{float x,y,z;};
inline V3 operator+(V3 a,V3 b){return{a.x+b.x,a.y+b.y,a.z+b.z};}
inline V3 operator-(V3 a,V3 b){return{a.x-b.x,a.y-b.y,a.z-b.z};}
inline V3 operator*(V3 a,float s){return{a.x*s,a.y*s,a.z*s};}
inline float dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V3 cross(V3 a,V3 b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline float len(V3 a){return std::sqrt(dot(a,a));}
inline float sat(float x){return x<0?0:x>1?1:x;}
inline float sstep(float a,float b,float x){x=sat((x-a)/(b-a));return x*x*(3-2*x);}
inline float mixf(float a,float b,float t){return a+(b-a)*t;}
inline uint32_t hsh(int x,int y,int z,uint32_t s=0){
  uint32_t h=(uint32_t)x*0x8da6b343u^(uint32_t)y*0xd8163841u^(uint32_t)z*0xcb1ab31fu^s*0x9e3779b9u;
  h^=h>>15;h*=0x2c1b3c6du;h^=h>>12;h*=0x297a2d39u;h^=h>>15;return h;}
inline float h01(uint32_t h){return (h>>8)*(1.f/16777216.f);}
inline float rnd(int x,int y,int z,uint32_t s){return h01(hsh(x,y,z,s));}
inline float grad(uint32_t h,float x,float y,float z){
  h&=15;float u=h<8?x:y,v=h<4?y:(h==12||h==14?x:z);return((h&1)?-u:u)+((h&2)?-v:v);}
inline float noise(float x,float y,float z,uint32_t s=0){
  int X=(int)std::floor(x),Y=(int)std::floor(y),Z=(int)std::floor(z);x-=X;y-=Y;z-=Z;
  auto f=[](float t){return t*t*t*(t*(t*6-15)+10);};float u=f(x),v=f(y),w=f(z);
  #define G(i,j,k) grad(hsh(X+i,Y+j,Z+k,s),x-i,y-j,z-k)
  float r=mixf(mixf(mixf(G(0,0,0),G(1,0,0),u),mixf(G(0,1,0),G(1,1,0),u),v),
               mixf(mixf(G(0,0,1),G(1,0,1),u),mixf(G(0,1,1),G(1,1,1),u),v),w);
  #undef G
  return r;}
inline float fbm(float x,float y,float z,int o,uint32_t s=0){float a=.5f,r=0;for(int i=0;i<o;i++){r+=a*noise(x,y,z,s+i);a*=.5f;x*=2.03f;y*=2.03f;z*=2.03f;}return r;}
inline float ridged(float x,float y,float z,int o,uint32_t s=0){float a=.5f,r=0;for(int i=0;i<o;i++){float n=1-std::fabs(noise(x,y,z,s+i))*1.6f;r+=a*n*n;a*=.5f;x*=2.07f;y*=2.07f;z*=2.07f;}return r;}
inline float smax(float a,float b,float k){float h=std::max(k-std::fabs(a-b),0.f)/k;return std::max(a,b)+h*h*k*.25f;}
// distance to nearest 3D worley point
inline float worley(float x,float y,float z,uint32_t s){int X=floorf(x),Y=floorf(y),Z=floorf(z);float b=9;
  for(int i=-1;i<2;i++)for(int j=-1;j<2;j++)for(int k=-1;k<2;k++){uint32_t h=hsh(X+i,Y+j,Z+k,s);
    float dx=X+i+(h&1023)/1023.f-x,dy=Y+j+((h>>10)&1023)/1023.f-y,dz=Z+k+((h>>20)&1023)/1023.f-z;b=std::min(b,dx*dx+dy*dy+dz*dz);}
  return std::sqrt(b);}

// Worley with randomly rotated box metric: gives planar chips with sharp creases, like cleaved ice
inline float facet(float x,float y,float z,uint32_t s){int X=floorf(x),Y=floorf(y),Z=floorf(z);float b=9;
  for(int i=-1;i<2;i++)for(int j=-1;j<2;j++)for(int k=-1;k<2;k++){uint32_t h=hsh(X+i,Y+j,Z+k,s);
    float dx=X+i+(h&1023)/1023.f-x,dy=Y+j+((h>>10)&1023)/1023.f-y,dz=Z+k+((h>>20)&1023)/1023.f-z;
    if(dx*dx+dy*dy+dz*dz>2.2f)continue;uint32_t g=h*2654435761u;float t=(g&1023)*.00614f,c=1-t*t*.5f+t*t*t*t*.0417f;c=std::cos(t);float q=std::sin(t),e=((g>>10)&1023)/1023.f-.5f;
    float u=c*dx+q*dy,v=-q*dx+c*dy,w=dz+e*u;u-=e*dz;
    float m=std::max(std::max(std::fabs(u),std::fabs(v)),std::fabs(w));b=std::min(b,.8f*m+.12f*(std::fabs(u)+std::fabs(v)+std::fabs(w)));}
  return b;}
// ---- glacier ----
inline float frontLine(float x){return 26*noise(x/210,3.1f,0,11)+13*noise(x/71,1.7f,0,12)+.00006f*x*x*(x<0?1.1f:.8f);}
inline float topBase(float x,float y){return 122+20*noise(x/190,y/190,0,21)+10*noise(x/70,y/90,0,22)+.055f*std::min(y,1500.f)
   -16*sstep(60,0,y-frontLine(x));}
const float CX=21,CY=15;                         // serac column spacing: long along the front, thin across it
struct Col{float x,y;uint32_t h;};
inline Col colAt(int i,int j){uint32_t h=hsh(i,j,7,99);Col c;c.h=h;c.x=(i+.08f+.84f*h01(h))*CX+(j&1)*CX*.5f;c.y=(j+.1f+.8f*h01(h*2654435761u))*CY;return c;}
// detail=0 gives the smooth hull, 1 adds the fine relief
inline float glacier(V3 p,int detail=1){
  float zz=p.z*.13f;
  float qx=p.x+9*noise(p.x/46,p.y/46,zz/46,31)+3.2f*noise(p.x/15,p.y/15,zz/15,32);
  float qy=p.y+8*noise(p.x/46,p.y/46,zz/46,33)+3.0f*noise(p.x/15,p.y/15,zz/15,34);
  int J=(int)std::floor(qy/CY);
  Col c[25];int n=0;float d[25];
  for(int j=J-2;j<=J+2;j++){int I=(int)std::floor((qx-(j&1)*CX*.5f)/CX);
    for(int i=I-1;i<=I+1;i++){c[n]=colAt(i,j);float dx=(qx-c[n].x),dy=(qy-c[n].y)*1.5f;d[n]=dx*dx+dy*dy;n++;}}
  int o[4];for(int k=0;k<4;k++){int b=-1;for(int i=0;i<n;i++){bool u=0;for(int m=0;m<k;m++)u|=o[m]==i;if(!u&&(b<0||d[i]<d[b]))b=i;}o[k]=b;}
  float fl=frontLine(p.x);
  float best=1e9;
  for(int k=0;k<3;k++){int a=o[k];float s=-1e9;
    for(int m=0;m<4;m++)if(m!=k){int b=o[m];float ex=c[b].x-c[a].x,ey=(c[b].y-c[a].y)*1.5f;s=std::max(s,(d[a]-d[b])/(2*std::sqrt(ex*ex+ey*ey)+1e-3f));}
    uint32_t h=c[a].h;float r1=h01(hsh(h,1,0)),r2=h01(hsh(h,2,0)),r3=h01(hsh(h,3,0)),r4=h01(hsh(h,4,0)),r5=h01(hsh(h,5,0));
    float edge=sstep(110,10,c[a].y-fl);          // columns loosen toward the front
    float H=topBase(c[a].x,c[a].y)+6+(r1-.55f)*mixf(20,40,edge)+(r2-.5f)*1.7f*(qx-c[a].x)+(r3-.5f)*2.0f*(qy-c[a].y);
    float dep=mixf(26,62,r4)*mixf(.75f,1.15f,edge);
    float t=(p.z-(H-dep))/dep;float gap=t<0?-9+3*std::max(t,-1.f):-9+15.5f*std::pow(t,.62f+.5f*r5)+3.f*t*t;
    float jit=(r5-.5f)*15+(r3-.5f)*7;
    float lean=(r2-.5f)*.09f*(p.z-40);
    float df=fl+jit+lean-qy+ 5.5f*sstep(7,0,p.z)*(.4f+r4)*(p.z>-8?1.f:.5f);  // waterline melt notch
    float g=smax(smax(s+gap,p.z-H,1.6f),df,.8f);
    best=k?-smax(-best,-g,2.4f):g;}   // smooth union keeps joints wider than a voxel
  if(detail&&best>-14&&best<9){
    float x=p.x,y=p.y,z=p.z,w1=noise(x/9,y/9,z/9,50),w2=noise(x/31,y/31,z/37,51),dd=0;
    float hi=sstep(35,105,z);                                                 // upper wall is fluted, lower wall is spalled
    dd+=mixf(2.0f,4.6f,hi)*(ridged(x/15+.45f*w2,y/15,z/120,2,41)-.46f);       // tall vertical flutes
    float rough=sstep(-.22f,.30f,noise(x/38,y/38,z/30,52)+.10f-.12f*hi);      // broken patches next to smooth panels
    dd+=mixf(1.8f,6.0f,rough)*(.40f-facet(x/13+.25f*w1,y/13,z/21+.2f*w2,42));
    dd+=mixf(.9f,3.6f,rough)*(.40f-facet(x/5.3f+.2f*w1,y/5.3f,z/7.5f,48));
    dd+=mixf(.5f,1.9f,rough)*(.40f-facet(x/2.1f,y/2.1f,z/2.6f,49));
    float cr=std::fabs(noise(x/19+.12f*w1+z*.004f,y/19,z/190,45));dd+=(1.0f+3.4f*hi)*sstep(.085f,.01f,cr); // long thin vertical cracks
    best+=dd>0?dd*sstep(-9,-3.5f,best):dd;                                    // never hollow out the interior
  }
  return best;}
// ---- calving section ----
const float XC0=-205,XC1=215;
inline float calveDepth(float x){float u=(2*x-XC0-XC1)/(XC1-XC0);float e=1-u*u;return e<=0?-30:92*std::pow(e,.42f)+11*noise(x/38,9.2f,0,61)+4*noise(x/13,2.f,0,62);}
inline bool calving(V3 s){return s.y<frontLine(s.x)+calveDepth(s.x)-(s.z-60)*.10f;}
inline V3 warp(V3 p){ // roughens every fracture face identically on both sides
  return{p.x+3.2f*noise(p.x/13,p.y/13,p.z/13,71)+1.1f*noise(p.x/4.1f,p.y/4.1f,p.z/4.1f,72)+.45f*noise(p.x/1.9f,p.y/1.9f,p.z/1.9f,77),
         p.y+3.2f*noise(p.x/13,p.y/13,p.z/13,73)+1.1f*noise(p.x/4.1f,p.y/4.1f,p.z/4.1f,74)+.45f*noise(p.x/1.9f,p.y/1.9f,p.z/1.9f,78),
         p.z+3.2f*noise(p.x/13,p.y/13,p.z/13,75)+1.1f*noise(p.x/4.1f,p.y/4.1f,p.z/4.1f,76)};}

// ---- colour (linear RGB), matched to photographs of calving fronts ----
inline V3 mix3(V3 a,V3 b,float t){return a+(b-a)*t;}
inline float n01(float x,float y,float z,int o,uint32_t s){return .5f+fbm(x,y,z,o,s)*1.1f;}
inline V3 iceColor(V3 p,V3 n,float fresh,float opn){
  float x=p.x,y=p.y,z=p.z;
  float mid=n01(x/5,y/5,z/5,4,101),fine=n01(x/1.7f,y/1.7f,z/1.7f,2,102),big=n01(x/34,y/34,z/34,2,103);
  float st=n01(x/80,y/80,z/3.2f,3,104),streak=n01(x/3.6f,y/3.6f,z/55,4,105),patch=n01(x/60,y/60,z/40,2,106);
  V3 pale{.66f,.80f,.86f},body{.42f,.65f,.78f},blue{.095f,.38f,.64f},deep{.010f,.12f,.40f},crust{.77f,.85f,.89f};
  float b=.85f*sstep(.86f,.12f,opn)+.34f*sstep(.50f,.70f,streak)+.34f*sstep(.46f,.70f,big)+.07f*sstep(.55f,.72f,st)+.12f*(patch-.4f);
  V3 c=mix3(pale,body,sstep(0,.36f,b));c=mix3(c,blue,sstep(.36f,.82f,b));c=mix3(c,deep,sstep(.82f,1.15f,b));
  c=mix3(c,crust,.85f*sstep(.42f,1.0f,n.z+.45f*mid));
  c=mix3(c,crust,.5f*sstep(.56f,.74f,mid)*sstep(.4f,.8f,opn));                       // crushed white scars
  float u=.55f*x-z+38*(n01(x/24,y/24,z/24,4,107)-.5f);u=u/97;u-=std::floor(u);float saw=std::fabs(u-.5f);   // sheared debris bands
  float wh=sstep(.47f,.60f,n01(x/70,y/70,z/70,2,108));
  float d=sstep(.0105f,.002f,saw)*wh*sstep(.30f,.55f,fine)*.95f+sstep(.055f,0,saw)*wh*.22f*sstep(.3f,.7f,streak);
  c=mix3(c,{.075f,.07f,.065f},sat(d)*.85f);
  V3 fb=mix3({.028f,.23f,.54f},{.13f,.46f,.72f},sstep(.36f,.62f,mid));fb=mix3(fb,{.54f,.78f,.88f},sstep(.5f,.72f,fine));fb=mix3(fb,pale,.55f*sstep(.46f,.66f,big));
  return mix3(c,fb,.92f*fresh);}
