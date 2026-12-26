#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <complex>
#include <algorithm>
#include <string>
#include <cstring>
#include <cstdint>
using namespace std; typedef float F;
const F PI=3.14159265f;
struct V{F x=0,y=0,z=0;};
V operator+(V a,V b){return{a.x+b.x,a.y+b.y,a.z+b.z};} V operator-(V a,V b){return{a.x-b.x,a.y-b.y,a.z-b.z};}
V operator*(V a,V b){return{a.x*b.x,a.y*b.y,a.z*b.z};} V operator*(V a,F s){return{a.x*s,a.y*s,a.z*s};} V operator*(F s,V a){return a*s;}
V& operator+=(V&a,V b){a=a+b;return a;}
F dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;} V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
F len(V a){return sqrtf(dot(a,a));} V norm(V a){return a*(1/(len(a)+1e-12f));}
F cl(F x,F a=0,F b=1){return x<a?a:x>b?b:x;} F ss(F a,F b,F x){x=cl((x-a)/(b-a));return x*x*(3-2*x);}
F mix(F a,F b,F t){return a+(b-a)*t;} V mix(V a,V b,F t){return a+(b-a)*t;}
F sq(F x){return x*x;}
uint32_t hs(uint32_t x){x^=x>>16;x*=0x7feb352d;x^=x>>15;x*=0x846ca68b;x^=x>>16;return x;}
struct Rng{uint32_t s;F u(){s+=0x9e3779b9;return hs(s)*(1/4294967296.f);}F g(){return sqrtf(-2*logf(u()+1e-9f))*cosf(2*PI*u());}V sph(){F z=2*u()-1,a=2*PI*u(),r=sqrtf(1-z*z);return{r*cosf(a),z,r*sinf(a)};}};
// ---------- 노이즈 ----------
F gr(uint32_t h,F x,F y,F z){h&=15;F u=h<8?x:y,v=h<4?y:(h==12||h==14)?x:z;return((h&1)?-u:u)+((h&2)?-v:v);}
F noise(V p,int per=0){int X=floorf(p.x),Y=floorf(p.y),Z=floorf(p.z);F x=p.x-X,y=p.y-Y,z=p.z-Z;
 auto f=[](F t){return t*t*t*(t*(t*6-15)+10);};F u=f(x),v=f(y),w=f(z),r[8];
 for(int i=0;i<8;i++){int a=X+(i&1),b=Y+(i>>1&1),c=Z+(i>>2);if(per){a=((a%per)+per)%per;b=((b%per)+per)%per;c=((c%per)+per)%per;}
  r[i]=gr(hs(a*73856093u^b*19349663u^c*83492791u),x-(i&1),y-(i>>1&1),z-(i>>2));}
 return mix(mix(mix(r[0],r[1],u),mix(r[2],r[3],u),v),mix(mix(r[4],r[5],u),mix(r[6],r[7],u),v),w);}
F fbm(V p,int o){F s=0,a=.5;for(int i=0;i<o;i++){s+=a*noise(p);p=p*2.03f+V{17.1f,3.7f,9.2f};a*=.5f;}return s;}
F ridge(V p,int o){F s=0,a=.5;for(int i=0;i<o;i++){s+=a*(1-2*fabsf(noise(p)));p=p*2.1f+V{7.1f,13.7f,5.2f};a*=.5f;}return s;}
// ---------- 이미지 ----------
struct Img{int w=0,h=0;vector<V>d;vector<F>a;void init(int W,int H,bool al=false){w=W;h=H;d.assign(W*H,V{});if(al)a.assign(W*H,0);}
 V bil(F x,F y)const{x=cl(x-.5f,0,w-1.001f);y=cl(y-.5f,0,h-1.001f);int i=x,j=y;F u=x-i,v=y-j;int i1=min(i+1,w-1),j1=min(j+1,h-1);return mix(mix(d[j*w+i],d[j*w+i1],u),mix(d[j1*w+i],d[j1*w+i1],u),v);}
 F bila(F x,F y)const{x=cl(x-.5f,0,w-1.001f);y=cl(y-.5f,0,h-1.001f);int i=x,j=y;F u=x-i,v=y-j;int i1=min(i+1,w-1),j1=min(j+1,h-1);return mix(mix(a[j*w+i],a[j*w+i1],u),mix(a[j1*w+i],a[j1*w+i1],u),v);}};
struct Pyr{vector<Img>m;void build(const Img&s,int n){m.resize(n);m[0]=s;for(int k=1;k<n;k++){Img&p=m[k-1];Img&q=m[k];q.init(max(1,p.w/2),max(1,p.h/2),!p.a.empty());
   for(int j=0;j<q.h;j++)for(int i=0;i<q.w;i++){int a=min(2*i,p.w-1),b=min(2*i+1,p.w-1),c=min(2*j,p.h-1),e=min(2*j+1,p.h-1);q.d[j*q.w+i]=(p.d[c*p.w+a]+p.d[c*p.w+b]+p.d[e*p.w+a]+p.d[e*p.w+b])*.25f;
    if(!p.a.empty())q.a[j*q.w+i]=(p.a[c*p.w+a]+p.a[c*p.w+b]+p.a[e*p.w+a]+p.a[e*p.w+b])*.25f;}}}
 V s(F x,F y,F l,F*al=0)const{l=cl(l,0,m.size()-1.001f);int k=l;F t=l-k,s0=1.f/(1<<k);if(al)*al=mix(m[k].bila(x*s0,y*s0),m[k+1].bila(x*s0*.5f,y*s0*.5f),t);return mix(m[k].bil(x*s0,y*s0),m[k+1].bil(x*s0*.5f,y*s0*.5f),t);}};
