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

// ---- glacier ----
inline float frontLine(float x){return 26*noise(x/210,3.1f,0,11)+13*noise(x/71,1.7f,0,12)+.00006f*x*x*(x<0?1.1f:.8f);}
inline float topBase(float x,float y){return 122+20*noise(x/190,y/190,0,21)+10*noise(x/70,y/90,0,22)+.055f*std::min(y,1500.f)
   -16*sstep(60,0,y-frontLine(x));}
const float CX=25,CY=15;                         // serac column spacing: long along the front, thin across it
struct Col{float x,y;uint32_t h;};
inline Col colAt(int i,int j){uint32_t h=hsh(i,j,7,99);Col c;c.h=h;c.x=(i+.08f+.84f*h01(h))*CX+(j&1)*CX*.5f;c.y=(j+.1f+.8f*h01(h*2654435761u))*CY;return c;}
// detail=0 gives the smooth hull, 1 adds the fine relief
inline float glacier(V3 p,int detail=1){
  float zz=p.z*.42f;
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
    float H=topBase(c[a].x,c[a].y)+(r1-.6f)*mixf(15,30,edge)+(r2-.5f)*1.7f*(qx-c[a].x)+(r3-.5f)*2.0f*(qy-c[a].y);
    float dep=mixf(18,46,r4)*mixf(1.f,1.25f,edge);
    float t=sat((p.z-(H-dep))/dep);float gap=-1.6f+(3.4f+3.5f*r5)*t*t+1.0f*t;
    float jit=(r5-.5f)*13+(r3-.5f)*5;
    float lean=(r2-.5f)*.09f*(p.z-40);
    float df=fl+jit+lean-qy+ 5.5f*sstep(7,0,p.z)*(.4f+r4)*(p.z>-8?1.f:.5f);  // waterline melt notch
    float g=smax(smax(s+gap,p.z-H,1.6f),df,.8f);
    best=std::min(best,g);}
  if(detail){
    float x=p.x,y=p.y,z=p.z,w1=noise(x/9,y/9,z/9,50),w2=noise(x/31,y/31,z/31,51);
    best+=5.0f*(ridged(x/26+.5f*w2,y/26,z/75,2,41)-.44f);                    // vertical fluting
    float am=.55f+.9f*sat(.5f+1.6f*w2);
    best+=am*4.6f*(.50f-worley(x/12+.35f*w1,y/12,z/19+.3f*w2,42));           // spalled bowls with sharp arrises
    best+=am*2.6f*(.50f-worley(x/5.1f+.3f*w1,y/5.1f,z/7.3f,48));
    best+=1.25f*(.50f-worley(x/2.2f,y/2.2f,z/2.7f,49));
    best+=.9f*(ridged(x/5.5f,y/5.5f,z/9.f,3,43)-.5f);
    float t=z/5.2f+1.7f*w2+x*.012f,fr=t-std::floor(t);best+=(.25f+.9f*rnd((int)std::floor(t),3,1,44))*(fr*fr-.4f)*am; // stepped annual layers
    float cr=std::fabs(noise(x/17+.6f*w1,y/17,z/60,45));best+=3.2f*sstep(.045f,0,cr);  // deep hairline cracks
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
