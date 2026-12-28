// DON'T WAKE THE DEAD: beat-planned physics, 2.5D capsule zombies, HDR renderer (1080x1920 @ 60 fps, seamless 16-bar loop at 118 BPM)
//   ./dead events out.txt            bounce / break times for the soundtrack
//   ./dead render SPRITES a b [step] raw rgb24 frames on stdout
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <vector>
#include <string>
#include <functional>
#include <algorithm>
using namespace std; typedef float F; const F PI=M_PI; const int W=1080,H=1920,FPS=60,TF=1953,NR=12; const double TT=TF/60.,BEAT=TT/64,E8=BEAT/2;
template<class T>T cl(T x,T a,T b){return x<a?a:x>b?b:x;} F ss(F a,F b,F x){x=cl((x-a)/(b-a),0.f,1.f);return x*x*(3-2*x);} F lerp(F a,F b,F t){return a+(b-a)*t;} F wrap(F a){return a-2*PI*floorf(a/(2*PI)+.5f);}
struct V{F x,y;}; V operator+(V a,V b){return{a.x+b.x,a.y+b.y};} V operator-(V a,V b){return{a.x-b.x,a.y-b.y};} V operator*(V a,F s){return{a.x*s,a.y*s};} F dot(V a,V b){return a.x*b.x+a.y*b.y;} F len(V a){return sqrtf(dot(a,a));}
struct P3{F x,y,z;}; P3 operator+(P3 a,P3 b){return{a.x+b.x,a.y+b.y,a.z+b.z};} P3 operator-(P3 a,P3 b){return{a.x-b.x,a.y-b.y,a.z-b.z};} P3 operator*(P3 a,F s){return{a.x*s,a.y*s,a.z*s};} F dot(P3 a,P3 b){return a.x*b.x+a.y*b.y+a.z*b.z;} P3 nrm(P3 a){return a*(1/sqrtf(dot(a,a)+1e-12f));}
P3 crs(P3 a,P3 b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
struct C{F r,g,b;}; C operator*(C a,F s){return{a.r*s,a.g*s,a.b*s};} C operator*(C a,C b){return{a.r*b.r,a.g*b.g,a.b*b.b};} C operator+(C a,C b){return{a.r+b.r,a.g+b.g,a.b+b.b};} C mix(C a,C b,F t){return a*(1-t)+b*t;}
struct Img{int w,h;vector<C>d;Img(int w=0,int h=0):w(w),h(h),d((size_t)w*h,C{0,0,0}){} C&at(int x,int y){return d[(size_t)y*w+x];}};
uint32_t hs(uint32_t a){a^=a>>16;a*=0x7feb352d;a^=a>>15;a*=0x846ca68b;a^=a>>16;return a;} F h01(uint32_t a,uint32_t b=0,uint32_t c=0){return hs(a*73856093u^b*19349663u^c*83492791u)/4294967296.f;}
F sq(F x){return x*x;}
F vn(F x,F y,int s){int i=floorf(x),j=floorf(y);x-=i;y-=j;x=x*x*(3-2*x);y=y*y*(3-2*y);return (h01(i,j,s)*(1-x)+h01(i+1,j,s)*x)*(1-y)+(h01(i,j+1,s)*(1-x)+h01(i+1,j+1,s)*x)*y;}
F fbm(F x,F y,int s,int o=4){F a=.5,r=0;for(int i=0;i<o;i++){r+=a*vn(x,y,s+i);x=x*2.03f+1.7f;y=y*2.03f+9.2f;a*=.5;}return r;}
Img down(Img&a){Img o(a.w/2,a.h/2);
  #pragma omp parallel for
  for(int y=0;y<o.h;y++)for(int x=0;x<o.w;x++){C s{0,0,0};for(int j=-1;j<3;j++)for(int i=-1;i<3;i++){F w=((i==0||i==1)?.375f:.125f)*((j==0||j==1)?.375f:.125f);s=s+a.at(cl(2*x+i,0,a.w-1),cl(2*y+j,0,a.h-1))*w;}o.at(x,y)=s;}return o;}
void upadd(Img&o,Img&a,F g){
  #pragma omp parallel for
  for(int y=0;y<o.h;y++){F v=(y+.5f)*a.h/o.h-.5f;int j=floorf(v);v-=j;F wv[4]={(1-v)*(1-v)*(1-v)/6,(3*v*v*v-6*v*v+4)/6,(-3*v*v*v+3*v*v+3*v+1)/6,v*v*v/6};
    for(int x=0;x<o.w;x++){F u=(x+.5f)*a.w/o.w-.5f;int i=floorf(u);u-=i;F wu[4]={(1-u)*(1-u)*(1-u)/6,(3*u*u*u-6*u*u+4)/6,(-3*u*u*u+3*u*u+3*u+1)/6,u*u*u/6};
      C s{0,0,0};for(int q=0;q<4;q++)for(int p=0;p<4;p++)s=s+a.at(cl(i-1+p,0,a.w-1),cl(j-1+q,0,a.h-1))*(wu[p]*wv[q]);o.at(x,y)=o.at(x,y)+s*g;}}}
struct Spr{int w=0,h=0;vector<unsigned char>d;}; Spr load(string f){Spr s;FILE*i=fopen(f.c_str(),"rb");if(!i){fprintf(stderr,"missing %s\n",f.c_str());exit(1);}if(fread(&s.w,4,1,i)!=1||fread(&s.h,4,1,i)!=1)exit(1);s.d.resize(s.w*s.h);if(fread(s.d.data(),1,s.d.size(),i)!=s.d.size())exit(1);fclose(i);return s;}
void blit(Img&o,const Spr&s,F cx,F cy,F sc,C c,F a,F rot=0){ if(a<=0)return; F cr=cosf(rot),sr=sinf(rot),ex=(fabsf(cr)*s.w+fabsf(sr)*s.h)*sc/2,ey=(fabsf(sr)*s.w+fabsf(cr)*s.h)*sc/2; int x0=max(0.f,cx-ex),x1=min((F)W,cx+ex+1),y0=max(0.f,cy-ey),y1=min((F)H,cy+ey+1);
  for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){F dx=x+.5f-cx,dy=y+.5f-cy,u=(dx*cr+dy*sr)/sc+s.w*.5f-.5f,v=(-dx*sr+dy*cr)/sc+s.h*.5f-.5f;int i=floorf(u),j=floorf(v);if(i<0||j<0||i>=s.w-1||j>=s.h-1)continue;u-=i;v-=j;
    F m=((s.d[j*s.w+i]*(1-u)+s.d[j*s.w+i+1]*u)*(1-v)+(s.d[(j+1)*s.w+i]*(1-u)+s.d[(j+1)*s.w+i+1]*u)*v)/255*a;C&q=o.at(x,y);q=q*(1-m)+c*m;}}
void text(Img&o,const Spr&s,F cx,F cy,F sc,C c,F a,F rot=0){ blit(o,s,cx+5,cy+6,sc,C{0,0,0},a*.85f,rot); blit(o,s,cx-3,cy-2,sc,C{0,0,0},a*.5f,rot); blit(o,s,cx,cy,sc,c,a,rot); }

// ---------------- beat-planned trajectory: true parabolas whose landing time is always an eighth note ----------------
const F RB=36,TH=9,G=1900; const V MC={540,770};
F target(int i,int k){return 232+13.f*k+(i-k)*18.f;}
struct Hit{int e8;double t;V p,n;int ring;bool brk;V v;}; vector<Hit> hit;       // positions relative to the moon centre
double brkT(int i){return (2+i-1)*4*BEAT;} int active(double t){int k=0;while(k<NR&&t>=brkT(k)-1e-6)k++;return k;}
F ringR(int i,double t){ int k=min(active(t),i); if(!k)return target(i,0); F e=1-powf(1-cl((F)((t-brkT(k-1))/.24),0.f,1.f),3); return lerp(target(i,k-1),target(i,k),e); }
void plan(){ vector<int> es; for(int b=0;b<12;b++){ vector<int> r=b<1?vector<int>{0,2,4,6}:b<4?vector<int>{0,2,4,6}:b<8?vector<int>{0,2,3,4,6}:b<10?vector<int>{0,2,3,4,6,7}:vector<int>{0,1,2,3,4,5,6,7}; for(int q:r)es.push_back(b*8+q);} es.push_back(96);
  int M=es.size(); struct St{F c;V p,vin;int par;F th;}; vector<vector<St>> B(M); const int NA=120; F th0=-2.1f; auto rad=[&](int j){double t=es[j]*E8;int k=0;while(k<NR&&t>brkT(k)+1e-6)k++;return ringR(min(k,NR-1),t-1e-4)-RB-TH/2;};
  B[0].push_back({0,V{cosf(th0),sinf(th0)}*rad(0),V{-250,-900},-1,th0});
  for(int j=1;j<M;j++){ F T=(es[j]-es[j-1])*E8,R=rad(j),R0=rad(j-1); vector<St> c; for(int s=0;s<(int)B[j-1].size();s++){St&q=B[j-1][s];V n=q.p*(-1/len(q.p));V rf=q.vin-n*(2*dot(q.vin,n));
      for(int a=0;a<NA;a++){ F th=2*PI*a/NA+j*.37f; V p={cosf(th)*R,sinf(th)*R}; if(j==M-1&&fabsf(wrap(th+PI/2+.15f))>.12f)continue; V v=(p-q.p)*(1/T)-V{0,.5f*G*T}; F vv=len(v); if(dot(v,n)<.15f*vv)continue; bool ok=true; for(int m=1;m<10&&ok;m++){F u=T*m/10;V x=q.p+v*u+V{0,.5f*G*u*u};F lim=min(R,R0)+(es[j-1]%8==0?0:6);ok=len(x)<lim;} if(!ok)continue;
        F ca=dot(v,rf)/(vv*len(rf)+1e-6f),dv=logf(vv/(len(rf)+1)); F rep=0; int w=s;for(int k=j-1,m=0;k>=0&&m<4;k--,m++){F d=fabsf(wrap(B[k][w].th-th));rep+=expf(-d*d*18);w=B[k][w].par;if(w<0)break;} V vi=v+V{0,G*T}; F gr=fabsf(dot(vi,p*(1/R)))/len(vi);
        c.push_back({q.c+(1-ca)*2.2f+dv*dv*.9f+rep*.9f+max(0.f,.45f-gr)*2,p,vi,s,th}); } }
    sort(c.begin(),c.end(),[](const St&a,const St&b){return a.c<b.c;}); if(c.empty()){fprintf(stderr,"plan failed %d\n",j);exit(1);} vector<int> cnt(NA,0); for(auto&x:c){int b=((int)floorf((x.th+20*PI)/(2*PI)*24))%24;if(cnt[b]++<14)B[j].push_back(x);} }
  int s=0; hit.resize(M); for(int j=M-1;j>=0;j--){St&q=B[j][s];double t=es[j]*E8;int k=active(t);bool br=j&&es[j]%8==0;hit[j]={es[j],t,q.p,q.p*(-1/len(q.p)),br?k-1:min(k,NR-1),br,{0,0}};s=q.par;}
  for(int j=0;j+1<M;j++){F T=hit[j+1].t-hit[j].t;hit[j].v=(hit[j+1].p-hit[j].p)*(1/T)-V{0,.5f*G*T};} fprintf(stderr,"plan cost %.2f over %d hits\n",B[M-1][0].c,M); }
const double tEsc=48*BEAT,tErupt=52*BEAT,tGrab=54*BEAT,tGone=56*BEAT,tSpit=62.5*BEAT;   // beats of the finale
F handY(double t){ F a=1-powf(1-cl((F)((t-tErupt)/(1.7*BEAT)),0.f,1.f),3),d=cl((F)((t-tGrab-.35*BEAT)/(1.45*BEAT)),0.f,1.f); return lerp(2190,672,a)+1700*d*d*(1.3f-.3f*d); }   // wrist, screen px
V ball(double t){ t=fmod(t+4*TT,TT); if(t<tEsc){int j=upper_bound(hit.begin(),hit.end(),t,[](double a,const Hit&h){return a<h.t;})-hit.begin()-1;j=cl(j,0,(int)hit.size()-2);F u=t-hit[j].t;return hit[j].p+hit[j].v*u+V{0,.5f*G*u*u};}
  V ap={0,-320}; if(t<tGrab){F u=t-tEsc,e=1-expf(-3.4f*u);V p=hit.back().p;F bob=14*sinf(u*5)*ss(.3,1,u);return V{lerp(p.x,ap.x,e)-60*sinf(PI*cl(u/1.2f,0.f,1.f)),lerp(p.y,ap.y,e)-70*sinf(PI*cl(u/.8f,0.f,1.f))+bob};}
  if(t<tSpit){return V{0,handY(t)-672-320+0.f};} F T=TT-tSpit,u=t-tSpit;V a={120,900},b=hit[0].p;V v=(b-a)*(1/T)-V{0,.5f*G*2.2f*T};return a+v*u+V{0,.5f*G*2.2f*u*u}; }

// ---------------- zombies: 3D capsules, orthographic, per-pixel normals ----------------
typedef vector<F> K; // 0 hx 1 hy 2 lean 3 pitch 4 yaw 5 htilt 6 hnod | 7 LU 10 LF 13 RU 16 RF | 19 Lfoot 22 Rfoot
K base(){return{0,0,0,0,0,0,0, -.25f,-1,.1f, -.1f,-1,.35f, .25f,-1,.1f, .1f,-1,.35f, -.09f,0,0, .09f,0,0};}
void arm(K&k,int side,P3 u,P3 f){int o=side<0?7:13;k[o]=side*u.x;k[o+1]=u.y;k[o+2]=u.z;k[o+3]=side*f.x;k[o+4]=f.y;k[o+5]=f.z;}
K key(int m,int i){ K k=base(); i&=7; int o=i&1; F s=o?-1:1; switch(m){
  case 0: arm(k,-1,{.15f,o?.35f:-.45f,1},{0,o?.5f:-.1f,1});arm(k,1,{.15f,o?-.45f:.35f,1},{0,o?-.1f:.5f,1});k[0]=.045f*s;k[2]=-.10f*s;k[5]=.28f*s;k[1]=-.015f;if(o){k[20]=.13f;k[21]=.09f;}else{k[23]=.13f;k[24]=.09f;}break;
  case 1:{F q=(i>>1)&1?-1:1;F z=o?1.25f:.8f;arm(k,-1,{.45f-q*.55f*z,1,.15f},{-q*.8f*z,1,.1f});arm(k,1,{.45f+q*.55f*z,1,.15f},{q*.8f*z,1,.1f});k[0]=.075f*q*z;k[2]=-.20f*q*z;k[5]=-.30f*q;k[1]=o?-.045f:-.01f;break;}
  case 2: arm(k,-1,{1,.05f,.25f},{.05f,o?-1.f:1.f,.35f});arm(k,1,{1,.05f,.25f},{.05f,o?1.f:-1.f,.35f});k[1]=o?-.02f:-.09f;k[19]=-.15f;k[22]=.15f;k[4]=.45f*s;k[5]=-.18f*s;break;
  case 3: if(i==0){k[1]=-.12f;k[3]=.3f;arm(k,-1,{.4f,-1,-.6f},{.2f,-1,-.4f});arm(k,1,{.4f,-1,-.6f},{.2f,-1,-.4f});}
          else if(i==1){k[1]=.17f;k[20]=k[23]=.17f;k[19]=-.15f;k[22]=.15f;arm(k,-1,{.6f,1,0},{.3f,1,0});arm(k,1,{.6f,1,0},{.3f,1,0});}
          else if(i==2||i==3){k[1]=-.11f;k[19]=-.16f;k[22]=.16f;arm(k,-1,{1,.0f,.3f},{.8f,i==2?.5f:-.5f,.4f});arm(k,1,{1,.0f,.3f},{.8f,i==2?-.5f:.5f,.4f});k[5]=i==2?.35f:-.35f;}
          else if(i<7){k[4]=i==4?0:i==5?PI:2*PI;arm(k,-1,{.9f,.3f,.2f},{.3f,.6f,.8f});arm(k,1,{.9f,.3f,.2f},{.3f,.6f,.8f});}
          else{k[4]=2*PI;arm(k,1,{.35f,1,.2f},{.15f,1,.1f});arm(k,-1,{.7f,-.7f,.3f},{-.6f,-.3f,.7f});k[0]=.05f;k[2]=.14f;k[5]=-.25f;}break;
  case 4: arm(k,-1,{.25f+.1f*o,1,.3f},{-.05f,1,.25f});arm(k,1,{.25f+.1f*o,1,.3f},{-.05f,1,.25f});k[6]=-.35f;k[1]=o?-.03f:.0f;k[0]=.02f*s;break; } return k; }
int moveAt(int beat){int bar=((beat%64)+64)%64/4; if(bar==13)return 4; if(bar>=14)return 0; static const int q[7]={0,0,1,2,0,1,3}; return q[bar/2];}
K pose(double t,int z){ double b=t/BEAT-.05*(z%3)-.02; int i=floor(b); F f=b-i; auto at=[&](int j){int m=moveAt(j);return key(m,(j%8+8)+(m==0&&(j/8)%2?1:0));}; K a=at(i),c=at(i+1); if(a[4]-c[4]>4)a[4]-=2*PI; F s=ss(.45f,1,f);s=s+.12f*sinf(PI*s)*s; K r(25);for(int j=0;j<25;j++)r[j]=lerp(a[j],c[j],s); r[1]-=.022f*expf(-5*f); r[2]+=.05f*(h01(z,1)-.5f);r[5]+=.35f*(h01(z,2)-.5f); return r; }
struct Cap{P3 a,b;F ra,rb;int kind;int id;}; // kind 0 skin 1 shirt 2 trousers 3 hair 4 shoe 5 socket 6 eye 7 mouth 8 bone
void ik(P3 h,P3 f,F l,P3 pole,P3&k){P3 d=f-h;F D=sqrtf(dot(d,d));if(D>2*l*.999f){k=(h+f)*.5f;return;}P3 u=d*(1/D);P3 q=nrm(pole-u*dot(pole,u));k=h+u*(D/2)+q*sqrtf(max(0.f,l*l-D*D/4));}
vector<Cap> body(const K&k,int z){ vector<Cap> o; F yw=k[4],cy=cosf(yw),sy=sinf(yw); auto ry=[&](P3 p){return P3{p.x*cy+p.z*sy,p.y,-p.x*sy+p.z*cy};};
  F thin=.9f+.25f*h01(z,3); P3 hip={k[0],.445f+k[1],0}; P3 up=nrm(ry({sinf(k[2]),1,sinf(k[3])})); P3 rt=nrm(ry({1,-k[2]*.8f,0})); rt=nrm(rt-up*dot(rt,up)); P3 fw=crs(rt,up); auto lo=[&](P3 p){return rt*p.x+up*p.y+fw*p.z;};
  P3 ch=hip+up*.25f, nk=hip+up*.335f; for(int s=-1;s<=1;s+=2){ P3 h=hip+rt*(.052f*s),ft=ry({k[s<0?19:22],0,k[s<0?21:24]}); ft.x+=k[0]*.25f; ft.y+=k[s<0?20:23]+.035f; P3 kn;ik(h,ft,.215f,ry({.25f*s,0,1}),kn); o.push_back({h,kn,.052f*thin,.040f*thin,2,s});o.push_back({kn,lerp(0,1,.0f)?kn:kn+(ft-kn)*.78f,.041f*thin,.036f*thin,2,s+4});o.push_back({kn,ft,.026f,.020f,0,s});o.push_back({ft,ft+ry({.015f*s,-.012f,.065f}),.026f,.021f,4,s});
    P3 sh=hip+up*.30f+rt*(.105f*s*thin); int q=s<0?7:13; P3 u=nrm(lo({k[q],k[q+1],k[q+2]})),f=nrm(lo({k[q+3],k[q+4],k[q+5]})); P3 el=sh+u*.155f,wr=el+f*.145f; o.push_back({sh,el,.038f*thin,.031f*thin,1,10+s});o.push_back({sh,el,.024f,.021f,0,s});o.push_back({el,wr,.0225f,.0165f,0,10+s}); if(h01(z,4+s)>.4f)o.push_back({el,el+f*.07f,.031f*thin,.030f*thin,1,20+s});
    P3 sd=nrm(crs(f,fw)+rt*.01f); o.push_back({wr,wr+f*.03f,.021f,.022f,0,s}); for(int g=0;g<4;g++){P3 r=wr+f*.035f+sd*((g-1.5f)*.0125f);P3 d=nrm(f+sd*((g-1.5f)*.16f)+fw*.25f);o.push_back({r,r+d*.040f,.0078f,.0058f,0,30+g});} o.push_back({wr+f*.012f,wr+f*.030f+sd*(-s*.036f),.0085f,.006f,0,40}); }
  o.push_back({hip+up*.02f,ch,.074f*thin,.088f*thin,1,0});o.push_back({ch,ch+up*.035f,.092f*thin,.070f*thin,1,1});o.push_back({hip+up*.03f,ch,.055f*thin,.070f*thin,0,50}); o.push_back({ch-rt*.055f*thin+up*.03f,ch+rt*.055f*thin+up*.03f,.056f,.056f,1,2}); for(int r=0;r<4;r++){P3 q=hip+up*(.09f+.045f*r)+fw*.052f;o.push_back({q-rt*(.050f*thin),q+rt*(.050f*thin),.0095f,.0095f,8,r});} o.push_back({hip-rt*.03f,hip+rt*.03f,.066f*thin,.066f*thin,2,3});
  F ct=cosf(k[5]),st=sinf(k[5]),cn=cosf(k[6]),sn=sinf(k[6]); P3 hu=nrm(up*(ct*cn)+rt*st+fw*(-sn*-1)*(k[6]<0?-1.f:1.f)*1.f*-1.f*0.f+fw*(k[6]<0?-.35f:.08f)),hr=nrm(rt-hu*dot(rt,hu)),hf=crs(hr,hu); o.push_back({ch+up*.04f,nk+up*.03f,.034f,.030f,0,60}); P3 hc=nk+hu*.092f+hf*.012f; auto H=[&](P3 p){return hc+hr*p.x+hu*p.y+hf*p.z;};
  o.push_back({H({0,.012f,0}),H({0,-.012f,.004f}),.066f,.058f,0,61}); F jw=.012f+.018f*h01(z,9); o.push_back({H({-.012f,-.052f-jw,.014f}),H({.012f,-.052f-jw,.014f}),.036f,.036f,0,62}); o.push_back({H({-.013f,-.048f,.040f}),H({.013f,-.048f,.040f}),.019f+jw*.3f,.019f+jw*.3f,7,0}); o.push_back({H({0,.004f,.056f}),H({0,-.018f,.064f}),.009f,.012f,0,63});
  for(int s=-1;s<=1;s+=2){o.push_back({H({.027f*s,.012f,.043f}),H({.027f*s,.010f,.043f}),.0215f,.0215f,5,s});o.push_back({H({.026f*s,.011f,.058f}),H({.026f*s,.011f,.0581f}),.0105f,.0105f,6,s});o.push_back({H({.064f*s,.0f,-.005f}),H({.066f*s,-.014f,-.005f}),.013f,.010f,0,64});}
  int ht=z%4; if(ht!=3)for(int i=0;i<(ht==1?16:10);i++){F a=(i+.5f)/(ht==1?16:10)*2*PI;P3 r=H({.046f*cosf(a),.045f+.012f*h01(z,i,1),.040f*sinf(a)-.012f});F L=ht==1&&sinf(a)<.25f?.13f:.030f;P3 e=ht==1&&sinf(a)<.25f?H({.075f*cosf(a),.045f-L,.05f*sinf(a)-.02f}):r+nrm(hu*(ht==2?1.f:.4f)+hr*cosf(a)+hf*sinf(a))*(L*(.7f+.8f*h01(z,i,2)));o.push_back({r,e,.022f,ht==1?.012f:.006f,3,i});}
  return o; }
struct Light{V p;C c;F r;}; struct Env{C rim,amb,key;V kp;F flash;C grd;F ns=60;};
const C SK[4]={{.15f,.31f,.10f},{.20f,.33f,.17f},{.12f,.27f,.19f},{.23f,.30f,.10f}},SH[6]={{.21f,.030f,.035f},{.055f,.055f,.15f},{.16f,.095f,.035f},{.10f,.035f,.14f},{.035f,.095f,.095f},{.15f,.14f,.12f}};
// draws capsules given in units of height; origin (ox,oy) = feet centre, y up; 2x2 supersampled with a private z-buffer
void draw(Img&im,const vector<Cap>&cs,F ox,F oy,F sc,int z,const Env&E,F clipY,F sx=1){ F x0=1e9,x1=-1e9,y0=1e9,y1=-1e9; for(auto&c:cs)for(int e=0;e<2;e++){P3 p=e?c.b:c.a;F r=max(c.ra,c.rb)*sc+2;F X=ox+p.x*sc,Y=oy-p.y*sc;x0=min(x0,X-r);x1=max(x1,X+r);y0=min(y0,Y-r);y1=max(y1,Y+r);}
  int X0=max(0.f,floorf(x0)),X1=min((F)W,ceilf(x1)),Y0=max(0.f,floorf(y0)),Y1=min(min((F)H,clipY),ceilf(y1)); int w=(X1-X0)*2,h=(Y1-Y0)*2; if(w<=0||h<=0)return; vector<F> zb((size_t)w*h,-1e9f); vector<C> cb((size_t)w*h); 
  for(auto&c:cs){ F ax=(ox+c.a.x*sc-X0)*2,ay=(oy-c.a.y*sc-Y0)*2,bx=(ox+c.b.x*sc-X0)*2,by=(oy-c.b.y*sc-Y0)*2,az=c.a.z*sc*2,bz=c.b.z*sc*2,ra=c.ra*sc*2,rb=c.rb*sc*2,R=max(ra,rb); int u0=max(0.f,min(ax,bx)-R),u1=min(w-1.f,max(ax,bx)+R),v0=max(0.f,min(ay,by)-R),v1=min(h-1.f,max(ay,by)+R); F dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy+1e-6f; F sl=sqrtf(l);
    for(int v=v0;v<=v1;v++)for(int u=u0;u<=u1;u++){ F px=u+.5f-ax,py=v+.5f-ay,s=cl((px*dx+py*dy)/l,0.f,1.f),r=ra+(rb-ra)*s,ex=px-dx*s,ey=py-dy*s,d2=ex*ex+ey*ey; if(d2>r*r)continue; F nz=sqrtf(1-d2/(r*r)),Z=az+(bz-az)*s+nz*r; size_t q=(size_t)v*w+u; if(Z<=zb[q])continue; P3 n={ex/r,-ey/r,nz}; F side=(ex*dy-ey*dx)/(sl*r); F ta=(px*dx+py*dy)/sl/(sc*2)*E.ns,tb=asinf(cl(side,-1.f,1.f))*r/(sc*2)*E.ns; int sd=z*17+c.id*5+c.kind*131;
      if(c.kind==1||c.kind==2){ F no=vn(ta*.55f+3,tb*.55f+7,sd)*.65f+vn(ta*1.6f,tb*1.6f,sd+1)*.35f; F hem=(c.kind==1&&c.id>=9&&c.id<=11)||c.id>=19||(c.kind==2&&abs(c.id)>=3&&c.id!=3)?ss(.62f,1,s)*.55f:0; if(no<.27f+hem*.8f)continue; }
      F g=vn(ta*1.3f+11,tb*1.3f,sd+2),g2=vn(ta*4,tb*4,sd+3); C al; F em=0; switch(c.kind){case 0:al=SK[z%4]*(.55f+.65f*g+.25f*g2);if(g>.74f)al=mix(al,C{.30f,.05f,.05f},.7f);break;case 1:al=mix(SH[z%6]*(.45f+.9f*g),C{.035f,.028f,.02f},ss(.50f,.80f,g2)*.7f);break;case 2:al=SH[(z+2)%6]*(.35f+.45f*g);break;case 3:al=C{.05f,.045f,.05f};break;case 4:al={.06f,.045f,.04f};break;case 5:al={.012f,.012f,.01f};break;case 6:al={.6f,.9f,.2f};em=1;break;case 7:al={.05f,.004f,.006f};break;default:al={.50f,.47f,.36f};}
      n.x+=(g2-.5f)*.35f;n.y+=(g-.5f)*.35f;n=nrm(n); F X=X0+u*.5f,Y=Y0+v*.5f; P3 L=P3{E.kp.x-X,Y-E.kp.y,260};F ld=sqrtf(dot(L,L));L=L*(1/ld); F kd=max(0.f,dot(n,L)*.8f+.2f)/(1+ld*ld/(420.f*420)); F rim=powf(1-nz,1.7f)*cl(.55f+n.y*.8f,0.f,1.f); F top=max(0.f,n.y); F bot=max(0.f,-n.y*.7f+.3f)*expf(-(clipY-Y)/(sc*.35f));
      C o=al*(E.amb*(.5f+.5f*nz)+E.key*(kd*2.6f)+E.rim*(top*.28f)+E.grd*bot+C{1,1,1}*(E.flash*(.35f+.65f*top)))+E.rim*(rim*(c.kind==5||c.kind==7?.05f:.75f)*(1+2*E.flash)); if(em>0)o=mix(C{.9f,3.2f,.25f},C{3.2f,3.6f,1.8f},nz*nz)*.95f; zb[q]=Z; cb[q]=o; } }
  (void)sx; for(int y=0;y<Y1-Y0;y++)for(int x=0;x<X1-X0;x++){C s{0,0,0};int n=0;for(int j=0;j<2;j++)for(int i=0;i<2;i++){size_t q=(size_t)(2*y+j)*w+2*x+i;if(zb[q]>-1e8f){s=s+cb[q];n++;}} if(n){C&o=im.at(X0+x,Y0+y);o=o*(1-n*.25f)+s*.25f;}} }
vector<Cap> giant(double t,F wy,int part){ vector<Cap> o; F c=ss(tGrab-.16*BEAT,tGrab+.02,t),wob=(t<tGrab?.05f*sinf(t*23):.02f*sinf(t*50)); auto P=[&](F x,F y,F z){return P3{x+wob*(y+300)*.25f,y-wy,z};}; // screen px, y measured upward from 0
  if(part==0){o.push_back({P(30,-1500,-60),P(0,-40,-40),92,58,0,0});o.push_back({P(40,-1500,-60),P(12,-430,-50),150,128,1,10});o.push_back({P(0,-30,-40),P(-34,70,-46),60,50,0,1});o.push_back({P(0,-30,-40),P(34,70,-46),60,50,0,2});o.push_back({P(-45,60,-46),P(45,60,-46),46,46,0,3});}
  for(int g=0;g<4;g++){ F bx=(g-1.5f)*42,L=g==1||g==2?88:74; P3 p=P(bx,96+(g==1||g==2?12:0),-40); F a=lerp(.10f,-.25f,c),spr=(g-1.5f)*lerp(.26f,.02f,c); F bend[3]={lerp(.12f,.75f,c),lerp(.25f,1.05f,c),lerp(.25f,.95f,c)}; F r=24; for(int s=0;s<3;s++){a+=bend[s];P3 d={sinf(spr)*cosf(a),cosf(a)*cosf(spr),sinf(a)};P3 q=p+d*(L*(s==0?1:s==1?.8f:.62f)*1.05f);if(part==0?s==0:s>0)o.push_back({p,q,r,r*.86f,0,20+g*3+s});p=q;r*=.88f;if(s==2&&part==1)o.push_back({q,q+d*20,12,3,8,g});} }
  { P3 p=P(-52,-5,-20);P3 q=p+P3{lerp(-95.f,-40.f,c),lerp(62,78,c),lerp(20,70,c)};P3 r=q+P3{lerp(-30.f,42.f,c),lerp(78,52,c),lerp(10,44,c)}; if(part==1){o.push_back({p,q,34,27,0,40});o.push_back({q,r,26,20,0,41});o.push_back({r,r+(r-q)*.22f,11,3,8,9});} }
  return o; }
F ground(int row,F x){ F b=row==0?1452:row==1?1606:1742; return b+18*sinf(x*.006f+row*2)+9*sinf(x*.017f+row)+5*(vn(x*.05f,row,5)-.5f); }
struct Z{F x;int row;F h;}; vector<Z> zs(){vector<Z> v; F xs[11]={540,282,798,454,626,110,970,196,884,368,712};int rw[11]={1,0,0,0,0,0,0,1,1,1,1}; for(int i=0;i<11;i++)v.push_back({xs[i],rw[i],(rw[i]?345.f:275.f)*(.93f+.14f*h01(i,77))}); return v;}
int main(int n,char**a){ string m=a[1]; plan(); if(m=="events"){FILE*o=fopen(a[2],"w");fprintf(o,"%f %f\n",TT,BEAT);for(auto&h:hit)fprintf(o,"%f %d %d %f %f\n",h.t,h.brk?1:0,h.ring,h.p.x,len(h.v));fclose(o);return 0;}
  string D=a[2]; int fa=atoi(a[3]),fb=min(TF,atoi(a[4])),st=n>5?atoi(a[5]):1; Spr sT=load(D+"/title.a"),sE=load(D+"/escaped.a"),sN=load(D+"/nope.a"),sA=load(D+"/awake.a"),sR=load(D+"/rip.a"),dg[11];for(int i=0;i<11;i++)dg[i]=load(D+"/d"+to_string(i)+".a"); auto zz=zs();
  // static layers: moon albedo + tree coverage
  Img moon(W,H); vector<F> tree((size_t)W*H,0); const F MR=462; struct Cr{F x,y,r;};vector<Cr> cr;for(int i=0;i<90;i++){F r=.02f+.13f*powf(h01(i,1,8),4),q=sqrtf(h01(i,2,8))*.97f,t=2*PI*h01(i,3,8);cr.push_back({q*cosf(t),q*sinf(t),r});}
  #pragma omp parallel for schedule(dynamic,16)
  for(int y=0;y<H;y++)for(int x=0;x<W;x++){F u=(x+.5f-MC.x)/MR,v=(y+.5f-MC.y)/MR,r2=u*u+v*v;if(r2>1.02f)continue;F z=sqrtf(max(0.f,1-r2));F s=1/(.35f+.65f*z);F mu=fbm(u*2.1f*s+5,v*2.1f*s+3,21,5),q=.78f-.42f*ss(.44f,.60f,mu)+.22f*(fbm(u*9*s,v*9*s,31,4)-.47f);for(auto&c:cr){F d=hypotf((u-c.x),(v-c.y))/(c.r*(.55f+.45f*z));if(d<2.4f){F dir=(-(u-c.x)*.6f-(v-c.y)*.8f)/c.r;q+=(d<1?-.10f*(1-d*d*.6f)-.16f*dir*d:0)+.20f*expf(-sq((d-1)*6.f))*(1-.5f*dir);if(c.r>.07f)q+=.10f*expf(-(d-1)*2.5f)*(d>1)*vn(atan2f(v-c.y,u-c.x)*5,c.r*99,3);}}
    F lim=.42f+.58f*z; F cov=cl((1-sqrtf(r2))*MR+.5f,0.f,1.f); moon.at(x,y)=C{.92f,.95f,.80f}*(max(.05f,q)*lim*cov);}
  { function<void(V,F,F,F,int,int)> br=[&](V p,F an,F L,F r,int dpt,int sd){ if(dpt==0||L<8)return; V q=p;F A=an;int S=5;for(int s=0;s<S;s++){A+=(h01(sd,s,dpt)-.5f)*.42f;V e=q+V{cosf(A),sinf(A)}*(L/S);F r0=r*(1-.35f*s/S),r1=r*(1-.35f*(s+1)/S);V d=e-q;F l=dot(d,d)+1e-6f;for(int y=max(0.f,min(q.y,e.y)-r0-2);y<=min(H-1.f,max(q.y,e.y)+r0+2);y++)for(int x=max(0.f,min(q.x,e.x)-r0-2);x<=min(W-1.f,max(q.x,e.x)+r0+2);x++){V w={x+.5f-q.x,y+.5f-q.y};F u=cl(dot(w,d)/l,0.f,1.f);F k=cl(lerp(r0,r1,u)-len(w-d*u)+.5f,0.f,1.f);F&o=tree[(size_t)y*W+x];o=max(o,k);}q=e;if(s>0&&h01(sd,s,99)<.55f)br(q,A+(h01(sd,s,98)>.5f?1:-1)*(.5f+.6f*h01(sd,s,97)),L*.55f,r1*.55f,dpt-1,sd*7+s);} br(q,A+.35f+.3f*h01(sd,1),L*.72f,r*.6f,dpt-1,sd*7+11);br(q,A-.35f-.3f*h01(sd,2),L*.72f,r*.6f,dpt-1,sd*7+13); };
    br({-8,1500},-PI/2+.02f,400,46,6,21); br({1092,1500},-PI/2-.02f,430,50,6,34); }
  vector<unsigned char> out((size_t)W*H*3); static const C RC[5]={{.10f,1.f,.12f},{.0f,.85f,.55f},{.45f,.08f,1.f},{1.f,.22f,.0f},{1.f,.01f,.02f}}; auto pal=[&](int i){F x=i/(NR-1.f)*4;int j=min(3,(int)x);return mix(RC[j],RC[j+1],x-j);};
  for(int f=fa;f<fb;f+=st){ double t=f/(double)FPS; F bt=t/BEAT,bf=bt-floorf(bt),pulse=expf(-4*bf); int k=active(t); bool fin=t>=tEsc; 
    F shk=0,zm=1+.008f*pulse,fl=0; for(auto&h:hit){F d=t-h.t;if(d>=0&&d<1){shk+=(h.brk?11:1.6f)*expf(-9*d);if(h.brk){zm+=.025f*expf(-6*d);if(h.ring%4==3)fl+=.55f*expf(-7*d);}}} auto kick=[&](double t0,F A,F r){F d=t-t0;if(d>=0&&d<1.5f)shk+=A*expf(-r*d);}; kick(tErupt,16,2.2f);kick(tGrab,30,6);kick(tGone,24,5);kick(tSpit,12,6); if(t>=tGrab&&t<tGrab+.6)fl+=.5f*expf(-8*(t-tGrab)); V sh={shk*sinf(t*73),shk*cosf(t*89)};
    F red=ss(36*BEAT,46*BEAT,t)*(1-ss(57*BEAT,61*BEAT,t)); V b=ball(t),bs=MC+b; auto tf=[&](V p){V q=(p-V{540,1000})*zm;return V{540,1000}+q+sh;}; 
    Img im(W,H); C mt=mix(C{.62f,.80f,.86f},C{1.05f,.34f,.20f},red); F mb=.40f+.06f*pulse; 
    // sky, clouds (cross-faded so that they loop)
    Img lo(W/4,H/4); F tw=t/TT;
    #pragma omp parallel for schedule(dynamic,8)
    for(int y=0;y<lo.h;y++)for(int x=0;x<lo.w;x++){F X=x*4+2-sh.x*.4f,Y=y*4+2-sh.y*.4f,d=hypotf(X-MC.x,Y-MC.y);auto cn=[&](F s){return fbm(X*.0026f-s*1.2f,Y*.0062f,51,5);};F c=lerp(cn(tw),cn(tw-1),tw);C s=mix(C{.010f,.012f,.040f},C{.050f,.018f,.075f},ss(200,1500,Y));s=mix(s,C{.075f,.010f,.018f},red*.6f);F cl_=ss(.44f,.72f,c);F gl=expf(-max(0.f,d-440)/170)*.16f+.03f*expf(-d/900);lo.at(x,y)=s*(.42f+.85f*cl_)+mt*(gl*(.55f+1.3f*cl_)*(1+.5f*pulse))+C{.5f,.6f,1.f}*(fl*.16f*(.3f+cl_));}
    upadd(im,lo,1);
    #pragma omp parallel for schedule(dynamic,16)
    for(int y=0;y<1560;y++)for(int x=0;x<W;x++){ V p={(x+.5f-540-sh.x*.4f)/(1+(zm-1)*.5f)+540,(y+.5f-1000-sh.y*.4f)/(1+(zm-1)*.5f)+1000};int i=p.x,j=p.y;if(i<0||j<0||i>=W||j>=H)continue;C&q=im.at(x,y);C mo=moon.at(i,j);F r=hypotf(p.x-MC.x,p.y-MC.y);
      if(r<MR+1){F cv=cl(MR-r+.5f,0.f,1.f);F bl=1/(1+powf(hypotf(p.x-bs.x,p.y-bs.y)/120,2));F in=.62f+.38f*ss(250,MR,r);q=q*(1-.92f*cv)+mo*mt*(mb*in*(1+1.4f*fl))+mo*C{1.f,.36f,.06f}*(bl*.55f);} else {uint32_t h=hs(i*7919u^j*104729u);if(h%2600==0)q=q+C{.8f,.85f,1.f}*(.5f+.5f*sinf(t*2*PI/TT*(8+h%9)+h%7))*.7f;} }
    // trees, distant hill
    #pragma omp parallel for
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){int i=x-lroundf(sh.x*.7f),j=y-lroundf(sh.y*.7f);if(i<0||j<0||i>=W||j>=H)continue;F k=tree[(size_t)j*W+i];if(k>0)im.at(x,y)=im.at(x,y)*(1-k)+mix(C{.004f,.004f,.010f},mt*.05f,.3f)*k;}
    // rings with cracks
    F reform=fin?ss(59.5f*BEAT,63.6f*BEAT,t):1; struct RI{F R,al;int k;vector<F> cr;F hp;}; vector<RI> ri; for(int i=0;i<NR;i++){RI r;if(!fin){if(i<k)continue;r.R=ringR(i,t);r.al=1;}else{F x=cl((reform*(1+.05f*NR)-.05f*(NR-1-i)),0.f,1.f);if(x<=0)continue;r.R=target(i,0)+(1-x)*(1-x)*520;r.al=x;}r.k=i;r.hp=0;if(!fin&&i==k)for(auto&h:hit)if(!h.brk&&h.ring==i&&t>=h.t)r.cr.push_back(atan2f(h.p.y,h.p.x));ri.push_back(r);}
    vector<Hit> hh;for(auto&h:hit)if(!h.brk&&t>=h.t&&t-h.t<.8)hh.push_back(h);
    #pragma omp parallel for schedule(dynamic,16)
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){V p={(x+.5f-540-sh.x)/zm+540-MC.x,(y+.5f-1000-sh.y)/zm+1000-MC.y};F r=len(p),th=9e9;C&q=im.at(x,y);for(auto&R:ri){F Rr=R.R;if(fabsf(r-Rr)>30)continue;if(th>1e9)th=atan2f(p.y,p.x);bool act=!fin&&R.k==k;F fx=0;if(act)for(auto&h:hh){F z=t-h.t,w=wrap(th-atan2f(h.p.y,h.p.x)),e=expf(-6*z);fx+=e*(.4f+2.4f*expf(-w*w*7));Rr+=8*e*expf(-w*w*4)*cosf(w*8)*cosf(z*50);}
        F jag=0,cr=1;if(act){int ci=0;for(F c:R.cr){F w=wrap(th-c)*Rr;ci++;F nn=(vn(r*.35f,ci*9.f,7)-.5f)*16;F wd=2.2f+R.cr.size()*.5f;F dd=fabsf(w-nn);cr=min(cr,ss(wd*.6f,wd+1.2f,dd));for(int j=0;j<4;j++){F o=(h01(ci,j,3)-.5f)*150;cr=min(cr,ss(1.0f,2.4f,fabsf(w-o-(vn(r*.4f,ci*7.f+j,9)-.5f)*18)));}jag+=expf(-dd*dd/900);}}
        F dr=fabsf(r-Rr)+.9f*(vn(th*14+R.k*7,t*2,8)-.5f),cov=cl(TH/2-dr+.5f,0.f,1.f)*cr;C c=pal(R.k);F br=(act?2.1f:.60f)+fx+jag*.5f+(act?.5f*pulse:.10f*pulse);q=q*(1-cov*R.al*.95f)+(c*br+C{1,1,1}*(expf(-dr*dr/4)*(act?.16f*br:.01f)))*(cov*R.al);q=q+c*(expf(-dr*.2f)*.13f*br*R.al*(1-cov)); } }
    auto cap=[&](V A,V B,F r0,F r1,C c,bool blk=false){A=tf(A);B=tf(B);F R=max(r0,r1)+1.5f;int x0=max(0.f,min(A.x,B.x)-R),x1=min(W-1.f,max(A.x,B.x)+R),y0=max(0.f,min(A.y,B.y)-R),y1=min(H-1.f,max(A.y,B.y)+R);V d=B-A;F l=dot(d,d)+1e-6f;for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){V p={x+.5f-A.x,y+.5f-A.y};F s=cl(dot(p,d)/l,0.f,1.f),D=len(p-d*s),rr=r0+(r1-r0)*s,u=cl(rr-D+.5f,0.f,1.f)*min(1.f,rr*2);if(u>0){C&q=im.at(x,y);q=blk?q*(1-u)+c*u:q+c*u;}}};
    // bats
    for(int g=0;g<4;g++){double t0=(double[]){4,20,36,48}[g]*BEAT;F u=t-t0;if(u<0||u>2.6f)continue;for(int i=0;i<9;i++){F s=(g&1)?-1:1,q=u-.09f*i;if(q<0)continue;V p={540-s*760+s*q*(620+90*h01(g,i)),620+300*(h01(g,i,2)-.5f)+60*sinf(q*4+i)-90*q};F z=13+13*h01(g,i,3),w=sinf(t*24+i*2)*.8f;for(int d=-1;d<=1;d+=2){V e=p+V{d*z*1.1f,-z*w},g2=p+V{d*z*2.1f,-z*w*.3f+z*.35f};cap(p,e,z*.30f,z*.17f,{.004f,.003f,.008f},true);cap(e,g2,z*.17f,1,{.004f,.003f,.008f},true);cap(p+V{0,z*.1f},(e+g2)*.5f,z*.3f,z*.1f,{.004f,.003f,.008f},true);}}}
    // flame trail, shards, sparks
    bool held=t>=tGrab&&t<tSpit; if(!held){static Img tb(W,H);for(int i=44;i>=0;i--){double q=t-(i+1)*.0075;if(fin&&t>=tSpit&&q<tSpit)continue;V p=MC+ball(q);F u=1-i/45.f;p.x+=9*(1-u)*sinf(i*.7f+t*30);p.y-=26*(1-u)*(1-u);cap(p,p,RB*.95f*u,RB*.95f*u,mix(C{1,.06f,.0f},C{1.f,.50f,.06f},u)*(.050f+.045f*u));}}
    for(size_t e=0;e<hit.size();e++){auto&h=hit[e];F z=t-h.t;if(z<0||z>1.4f)continue;C c=pal(h.ring);bool last=h.ring==NR-1&&h.brk;if(h.brk){F R=ringR(h.ring,h.t-1e-3);int M=last?130:80;F fa=powf(1-z/1.4f,1.4f);for(int i=0;i<M;i++){F th=2*PI*(i+.5f)/M;V nn={cosf(th),sinf(th)},tn={-nn.y,nn.x};F dr=(1-expf(-2.4f*z))/2.4f;V p=MC+nn*R+(nn*(110+560*powf(h01(e,i,1),2))+tn*(260*(h01(e,i,2)-.5f)))*dr+V{0,.5f*1100*z*z};F an=th+PI/2+(h01(e,i,3)-.5f)*18*z,hl=PI*R/M*(1-.4f*z);V d={cosf(an)*hl,sinf(an)*hl};cap(p-d,p+d,TH*.5f,TH*.5f,(c*2.1f+C{1,1,1}*(1.6f*expf(-10*z)))*fa);}}
      int M=h.brk?120:16;for(int i=0;i<M;i++){F lf=(h.brk?1.f:.42f)*(.4f+.6f*h01(e,i,14));if(z>lf)continue;F sp=(h.brk?900:480)*powf(h01(e,i,11),.7f)+60,an=atan2f(h.n.y,h.n.x)+(h01(e,i,12)-.5f)*2.6f;V d={cosf(an),sinf(an)};auto P=[&](F q){q=max(q,0.f);F g=(1-expf(-3.2f*q))/3.2f;return MC+h.p-h.n*RB+d*(sp*g)+V{0,.5f*900*q*q};};F fa=1-z/lf;cap(P(z),P(z-.022f),2.3f*fa+.6f,.5f,C{1.f,.55f,.12f}*(2.6f*fa));}
      if(h.brk&&z<.6f){F w=z/.6f,I=(1-w)*(1-w)*.5f,R=ringR(h.ring,h.t-1e-3)+420*(1-powf(1-w,2.5f));V s=tf(MC);
        #pragma omp parallel for
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){F d=(hypotf(x-s.x,y-s.y)-R)/(8+40*w);if(fabsf(d)<3)im.at(x,y)=im.at(x,y)+c*(I*expf(-d*d));}} }
    F awake=0; Env E; E.rim=mix(C{.55f,.85f,1.f},C{1.f,.30f,.16f},red)*(1.0f+.35f*pulse);E.amb=mix(C{.26f,.24f,.55f},C{.55f,.14f,.22f},red)*.62f;E.key=C{1.f,.42f,.10f}*1.3f;E.kp=bs;E.flash=fl*1.5f;E.grd=mix(C{.12f,.9f,.25f},C{1.f,.16f,.06f},red)*.8f; if(held&&t>tGone)E.key=E.key*.0f;
    auto pump=[&](){ if(t>=tGone&&t<tSpit)return; V c=tf(bs);F R=RB*zm*(1+.55f*ss(tEsc,tEsc+.4,t)*(1-ss(tSpit-.01,tSpit,t))); F sq=0;V sn={0,1};for(auto&h:hit){F d=fabs(t-h.t);if(t>=h.t-.02&&d<.3f&&!(h.ring==NR-1&&h.brk&&d>.2f)){F q=.30f*expf(-13*d)*cosf(d*34);if(fabsf(q)>fabsf(sq)){sq=q;sn=h.n;}}} F rot=held?.0f:fin?sinf(t*2.2f)*.35f:0;if(!fin){int j=upper_bound(hit.begin(),hit.end(),t,[](double a,const Hit&h){return a<h.t;})-hit.begin()-1;j=max(j,0);F ph=0;for(int i=0;i<j;i++)ph+=(hit[i].v.x>0?1:-1)*(hit[i+1].t-hit[i].t)*2.6f;rot=ph+(hit[j].v.x>0?1:-1)*(t-hit[j].t)*2.6f;}
      F fear=fin&&t>=tErupt&&t<tGone?1:0; for(int y=max(0.f,c.y-R*2);y<min((F)H,c.y+R*2);y++)for(int x=max(0.f,c.x-R*2);x<min((F)W,c.x+R*2);x++){C acc{0,0,0};F ca=0;for(int s=0;s<4;s++){V p={x+.25f+.5f*(s&1)-c.x,y+.25f+.5f*(s>>1)-c.y};F dn=dot(p,sn);p=p+sn*(dn*(1/(1-sq)-1));V tp=p-sn*dot(p,sn);p=p-tp*(sq*.45f);V q={(p.x*cosf(rot)+p.y*sinf(rot))/R,(-p.x*sinf(rot)+p.y*cosf(rot))/R};
          F r2=q.x*q.x/1.10f+q.y*q.y*1.12f; if(fabsf(q.x-.10f*(q.y+1)*-1)<.13f&&q.y<-.80f&&q.y>-1.32f){acc=acc+C{.10f,.22f,.03f};ca++;continue;} if(r2>1)continue;ca++;F z=sqrtf(1-r2);F rib=fabsf(sinf(asinf(cl(q.x/(1.05f*sqrtf(max(.02f,1-q.y*q.y*1.12f))),-1.f,1.f))*3.f));C o=C{1.f,.23f,.015f}*((.30f+.75f*powf(rib,.6f))*(.25f+.75f*z)*(1.0f-.35f*q.y));
          auto tri=[&](F cx,F cy,F w,F h){F yy=(q.y-cy)/h;return yy>0&&yy<1&&fabsf(q.x-cx)<w*yy;};bool face=fear>0?(hypotf(fabsf(q.x)-.38f,q.y+.18f)<.23f||hypotf(q.x*.8f,q.y-.42f)<.23f):(tri(-.38f,-.42f,.26f,.40f)||tri(.38f,-.42f,.26f,.40f)||tri(0,-.02f,.11f,.18f)||(q.y>.24f+.10f*-cosf(q.x*2.2f)+.10f&&q.y<.66f-.55f*q.x*q.x&&fabsf(q.x)<.66f&&!(fabsf(fabsf(q.x)-.22f)<.085f&&q.y<.40f)));if(face)o=C{3.6f,2.0f,.35f}*(1+.4f*pulse);acc=acc+o;}
        if(ca>0){C&q=im.at(x,y);q=q*(1-ca*.25f)+acc*.25f;} } };
    // graveyard rows: fog, stones, zombies, soil
    if(!held&&!(fin&&t>=tErupt))pump();
    for(int row=0;row<3;row++){ F par=.8f+.15f*row;V so=sh*par;
      if(row<2){ for(int i=0;i<11;i++)if(zz[i].row==row){ F gx=zz[i].x+(row?38:30)*(i&1?1:-1),gy=ground(row,gx)+12,w=row?58:46,h=row?132:104;double t0=brkT(i);F wb=0;if(t>=t0-.0&&t<t0+1.2)wb=.13f*expf(-4*(t-t0))*sinf((t-t0)*38);wb+=.10f*(h01(i,5)-.5f);int ty=i%3;
            for(int y=max(0.f,gy-h-50);y<min((F)H,gy);y++)for(int x=max(0.f,gx-w-40);x<min((F)W,gx+w+40);x++){F u=x+.5f-gx-so.x,v=gy-(y+.5f)+so.y;u-=v*wb;F d;if(ty==2){d=min(max(fabsf(u)-13,fabsf(v-h*.55f)-h*.55f),max(fabsf(u)-w*.72f,fabsf(v-h*.74f)-12));}else if(ty==1)d=max(fabsf(u)-w*.8f,max(v-h+fabsf(u)*.5f,-v));else{F cv=h-w*.8f;d=v>cv?hypotf(u,v-cv)-w*.8f:fabsf(u)-w*.8f;} d+=4*(vn(u*.12f+i*9,v*.12f,6)-.5f);F cov=cl(.5f-d,0.f,1.f);if(cov<=0)continue;F nn=fbm(u*.05f+i*5,v*.05f,61,4);F edge=ss(-9,-1,d);C c=C{.050f,.052f,.068f}*(.5f+1.2f*nn)+E.rim*(edge*.10f*ss(0,h*.6f,v))+E.grd*(.05f*expf(-v/40))+C{1,1,1}*(fl*.10f);C&q=im.at(x,y);q=q*(1-cov)+c*cov;} if(ty==0)blit(im,sR,gx+so.x+h*.6f*wb,gy+so.y-h*.62f,row?.62f:.48f,C{.006f,.006f,.010f},.9f,wb); }
        for(int i=0;i<11;i++)if(zz[i].row==row){double t0=brkT(i);if(t<t0-.02)continue;F gy=ground(row,zz[i].x)+16,up=1-powf(1-cl((F)((t-t0)/(1.6*BEAT)),0.f,1.f),2.6f);F sink=ss(58.5f+.18f*i,60.6f+.18f*i,bt);if(sink>=1)continue;K p=pose(t,i);F rise=1-ss(1.5f,2.6f,(t-t0)/BEAT);if(rise>0){K r=base();arm(r,-1,{.25f,1,.3f},{.15f*sinf(t*17),1,.3f});arm(r,1,{.3f,1,.2f},{.2f*cosf(t*15),1,.5f});r[2]=.10f*sinf(t*13);r[5]=.3f*sinf(t*11);for(int j=0;j<25;j++)p[j]=lerp(p[j],r[j],rise);}if(p[4]>7)p[4]-=2*PI;if(rise>0)p[4]*=1-rise;
          F off=(1-up)*1.30f+sink*sink*1.35f; Env Q=E;Q.flash+=.5f*expf(-7*(t-t0));draw(im,body(p,i),zz[i].x+so.x,gy+so.y+off*zz[i].h,zz[i].h,i,Q,gy+so.y+20);} }
      if(row==1&&t>=tErupt&&t<tGone+.25){ F wy=handY(t); vector<Cap> A=giant(t,wy,0),B=giant(t,wy,1); Env Q=E;Q.ns=.075f;Q.amb=E.amb*.9f;Q.key=E.key*.35f;Q.rim=E.rim*1.3f; draw(im,A,540+sh.x,sh.y,1,3,Q,1660); if(t<tGrab-.02||t<tGone)pump(); draw(im,B,540+sh.x,sh.y,1,3,Q,1660); }
      #pragma omp parallel for
      for(int y=1380;y<H;y++)for(int x=0;x<W;x++){F X=x+.5f-so.x,gy=ground(row,X)+so.y;F gr=16*powf(vn(X*.35f,row*7,71),3)*(1+.3f*sinf(t*2*PI/TT*16+X*.02f));F d=y+.5f-gy+gr;F cov=cl(d+.5f,0.f,1.f);if(cov<=0)continue;F nn=fbm(X*.03f,(y-gy)*.09f,81+row,4);F dp=y-gy;C c=C{.016f,.019f,.022f}*(.4f+1.3f*nn)*(row==2?.45f:1)+E.rim*(.045f*expf(-max(0.f,d)/7)*(.4f+nn))+E.grd*(.030f*expf(-max(0.f,dp)/60)*nn)+E.key*(.035f*nn/(1+powf(hypotf(x-bs.x,y-bs.y)/330,2)))+C{1,1,1}*(fl*.03f*nn);C&q=im.at(x,y);q=q*(1-cov)+c*cov;}
      // mounds and flying dirt
      auto dirt=[&](F gx,double t0,F A,int sd,int M){F z=t-t0;if(z<0||z>1.3f)return;for(int i=0;i<M;i++){F vx=(h01(sd,i,1)-.5f)*620*A,vy=-(260+760*h01(sd,i,2))*A;V p={gx+(h01(sd,i,3)-.5f)*90*A+vx*z,ground(row,gx)+vy*z+.5f*1900*z*z};if(p.y>ground(row,p.x)+30)continue;F r=(2+6*powf(h01(sd,i,4),2))*A;cap(p,p+V{vx,vy+1900*z}*.008f,r,r*.7f,C{.030f,.022f,.018f}+E.rim*.03f,true);}};
      for(int i=0;i<11;i++)if(zz[i].row==row)dirt(zz[i].x,brkT(i),row?1:.8f,i+1,60); if(row==1){dirt(540,tErupt,1.9f,50,150);dirt(540,tGone-.1,1.6f,51,110);dirt(660,tSpit,1.3f,52,70);}
      if(row<2){ Img fg(W/8,60); // low fog
        for(int y=0;y<fg.h;y++)for(int x=0;x<fg.w;x++){F X=x*8,Y=y*8;auto c=[&](F s){return fbm(X*.0045f+s*(row?2.f:-2.f),Y*.012f,91+row,4);};F v=lerp(c(tw),c(tw-1),tw);fg.at(x,y).r=ss(.34f,.70f,v)*expf(-powf((Y-250)/120,2))*(row?.42f:.50f);}
        C fc=mix(C{.035f,.13f,.10f},C{.22f,.035f,.035f},red)*(1+.6f*pulse); int y0=ground(row,540)-300;
        #pragma omp parallel for
        for(int y=0;y<479;y++)for(int x=0;x<W;x++){F u=(x+.5f)/8-.5f,v=(y+.5f)/8-.5f;int i=cl((int)floorf(u),0,fg.w-2),j=cl((int)floorf(v),0,fg.h-2);u=cl(u-i,0.f,1.f);v=cl(v-j,0.f,1.f);F A=(fg.at(i,j).r*(1-u)+fg.at(i+1,j).r*u)*(1-v)+(fg.at(i,j+1).r*(1-u)+fg.at(i+1,j+1).r*u)*v;if(y0+y<H){C&q=im.at(x,y0+y);q=q*(1-A)+fc*A;}}} }
    if(t>=tSpit)pump();
    // text
    auto pop=[&](F z){return z<0?1.f:1+.4f*expf(-8*z)*cosf(z*20);}; int cnt=0;F lz=9;for(int i=0;i<11;i++)if(t>=brkT(i)){cnt=i+1;lz=t-brkT(i);}if(t>=tErupt){cnt=12;lz=t-tErupt;} F rs=ss(59.5f,62,bt); if(t>60*BEAT)cnt=lroundf(12*(1-ss(60,63.3f,bt)));
    C ol={1.7f,.32f,.02f},gn={.35f,1.9f,.25f},rd={1.9f,.03f,.02f}; F sw=.012f*sinf(t*2*PI/TT*16); if(!fin)text(im,sT,540,205,1+.02f*pulse,ol,1,sw); else if(t<tGrab)text(im,sE,540,205,pop(t-tEsc),gn,1,sw); else {F A=1-ss(58.5f,59.4f,bt);if(A>0)text(im,sN,540,205,pop(t-tGrab),rd,A,-.05f);text(im,sT,540,205,1+.02f*pulse,ol,ss(59.6f,60.6f,bt),sw);} (void)rs;(void)awake;
    { F s=pop(lz)*1.f;C c=cnt==12?rd:C{.60f,1.5f,.35f};F y=318,x=540; vector<int> g; if(cnt>9)g.push_back(1);g.push_back(cnt%10);g.push_back(10);g.push_back(1);g.push_back(2);F wd=0;for(int q:g)wd+=dg[q].w-14;F tot=wd+18+sA.w;F X=x-tot/2;for(size_t q=0;q<g.size();q++){F w=dg[g[q]].w-14;bool nu=q+3<g.size();text(im,dg[g[q]],X+w/2,y,nu?s:1,c,1);X+=w;}text(im,sA,X+18+sA.w/2.f,y,1,c,1); }
    vector<Img> P;P.push_back(down(im));for(int i=0;i<5;i++)P.push_back(down(P.back()));for(int i=5;i>0;i--)upadd(P[i-1],P[i],.85f);upadd(im,P[0],.062f);
    #pragma omp parallel for
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){C c=im.at(x,y);F vg=1-.35f*powf(hypotf((x-540)/760.f,(y-960)/1250.f),3);c=c*vg;F m=max(c.r,max(c.g,c.b));if(m>1.3f)c=mix(c,C{m,m,m},cl((m-1.3f)*.10f,0.f,.6f));F v[3]={c.r,c.g,c.b};for(int k=0;k<3;k++){F q=1-expf(-1.75f*powf(max(0.f,v[k]),1.30f));q=q<.0031308f?12.92f*q:1.055f*powf(q,1/2.4f)-.055f;F dn=h01(x+y*W,f,k)+h01(x+y*W,f,k+9)-1;out[((size_t)y*W+x)*3+k]=cl(q*255+.5f+dn*1.1f,0.f,255.f);}}
    fwrite(out.data(),1,out.size(),stdout); } }
