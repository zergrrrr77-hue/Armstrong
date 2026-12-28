// Lat-long HDR sky with ray-marched cloud decks, upper hemisphere.  sky out.bin W H(quarter)   direction: u -> azimuth(0..2pi from +x), v -> elevation 0..pi/2
#include "field.h"
#include <cstdio>
#include <cstdlib>
using namespace std;
int main(int c,char**a){int W=atoi(a[2]),H=atoi(a[3]);vector<V3>o(W*H);V3 S{-.74f,-.42f,.50f};S=S*(1/len(S));
  auto dens=[&](V3 p){float h=(p.z-1900)/1500;if(h<0||h>1)return 0.f;float cov=n01(p.x/9000,p.y/9000,0,3,501);float b=.5f+fbm(p.x/2600,p.y/2600,p.z/1700,3,502)*1.25f;float pr=sstep(0,.16f,h)*sstep(1,.35f,h);
    float d=b-(1.02f-.62f*cov)+.16f*(pr-1);if(d<=-.12f)return 0.f;d-=.17f*(.5f-fbm(p.x/520,p.y/520,p.z/420,5,503)*1.2f);return sat(d*4.5f)*pr*.011f;};
  auto hg=[](float m,float g){return (1-g*g)/(12.566f*powf(1+g*g-2*g*m,1.5f));};
  #pragma omp parallel for schedule(dynamic,4)
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){float el=(j+.5f)/H*1.5708f,az=(i+.5f)/W*6.2832f;V3 d{cosf(el)*cosf(az),cosf(el)*sinf(az),sinf(el)};float m=dot(d,S);
    float am=1/(d.z+.09f);V3 zen{.115f,.26f,.60f},hor{.62f,.74f,.88f};V3 sky=mix3(zen,hor,sat(1-expf(-.20f*(am-.9f))));sky=sky+V3{1,.86f,.66f}*(.22f*powf(sat(m),6)+.9f*powf(sat(m),90));
    float ci=n01(d.x/(d.z+.12f)*1.1f+3,d.y/(d.z+.12f)*3.0f,0,7,510);sky=mix3(sky,{.93f,.95f,.98f},.62f*sstep(.50f,.80f,ci)*sstep(.02f,.25f,d.z));
    float T=1;V3 L{0,0,0};if(d.z>.008f){float t0=1900/d.z,t1=min(3400/d.z,75000.f);int n=min(260.f,48+(t1-t0)/70);float dt=(t1-t0)/n;float jit=rnd(i,j,1,7);
      float ph=.75f*hg(m,.62f)+.25f*hg(m,-.2f);
      for(int s=0;s<n&&T>.01f;s++){float t=t0+(s+jit)*dt;V3 p=d*t;float de=dens(p);if(de<=0)continue;float od=0;float q=45;V3 r=p;for(int k=0;k<6;k++){r=r+S*q;od+=dens(r)*q;q*=1.7f;}
        float sun=0,aa=1;for(int k=0;k<4;k++){sun+=aa*expf(-od*aa)*(k?mixf(ph,.0796f,k/3.f):ph);aa*=.42f;}float h=(p.z-1900)/1500;
        V3 li=V3{1,.93f,.82f}*(sun*17.f)+mix3({.30f,.38f,.48f},{.60f,.72f,.90f},h);float st=expf(-de*dt);float hz=expf(-t/42000);V3 cc=mix3({.66f,.76f,.88f},li,hz);L=L+cc*(T*(1-st));T*=st;}}
    o[j*W+i]=L+sky*T;}
  FILE*f=fopen(a[1],"wb");fwrite(o.data(),12,o.size(),f);fclose(f);}
