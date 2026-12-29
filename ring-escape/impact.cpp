// Ring Escape 2, EVERY HIT GETS HARDER: hit-stop, directional camera kicks, slow-motion escape (variant of escape.cpp)
// Only the playback clock is warped; the physics itself is never altered. Exact ball-vs-rotating-arc physics, seed search and HDR renderer (1080x1920 @ 60 fps, seamless loop)
//   ./impact search N              -> best seeds
//   ./impact events SEED out.txt   -> bounce / break events for the soundtrack
//   ./impact render SEED DIR a b   -> raw rgb24 frames on stdout
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <vector>
#include <string>
#include <random>
#include <algorithm>
#include <omp.h>
using namespace std;
typedef float F; const double PI=M_PI, LIMIT=30.0, OUT=2.8; const int N=12,W=1080,H=1920,FPS=60,SUB=64;
const double G=900,RB=22,TH=13;
struct V{double x,y;}; V operator+(V a,V b){return{a.x+b.x,a.y+b.y};} V operator-(V a,V b){return{a.x-b.x,a.y-b.y};} V operator*(V a,double s){return{a.x*s,a.y*s};}
double dot(V a,V b){return a.x*b.x+a.y*b.y;} double len(V a){return sqrt(dot(a,a));} double wrap(double a){return a-2*PI*floor(a/(2*PI)+.5);}
template<class T>T cl(T x,T a,T b){return x<a?a:x>b?b:x;} double ss(double a,double b,double x){x=cl((x-a)/(b-a),0.,1.);return x*x*(3-2*x);}
inline double VT(double t){return 660+1340*pow(t/LIMIT,1.1);} inline double power(double t){double q=VT(t)/VT(0);return q*q;}   // impact energy relative to the start
struct Ev{double t;int type,ring;V p;double ang,near;};             // type 0 bounce, 1 break
struct Fr{V p;double R[N],A[N];int k;};
struct Sim{ double om[N],hg[N],R0[N],A0[N]; V p0,v0; vector<Ev> ev; vector<Fr> fr; vector<V> path; double te=-1; V pe,ve; int k=0;
  static double target(int i,int k){return 190+14.*k+(i-k)*26.;}
  void run(uint32_t seed,bool rec){ mt19937 g(seed); auto u=[&](double a,double b){return a+(b-a)*(g()/4294967296.0);};
    double R[N],A[N]; for(int i=0;i<N;i++){R[i]=R0[i]=target(i,0);A[i]=A0[i]=u(-PI,PI);om[i]=(i&1?-1:1)*u(.7,1.5)*(i==N-1?.8:1);double f=i/(N-1.);hg[i]=(76*(1-f)+36*f)*PI/360;} hg[N-1]=25*PI/360;
    V p=p0={0,0}; double a=u(-PI,PI); V v=v0={cos(a)*360,sin(a)*360}; const double dt=1./(FPS*SUB); int steps=(LIMIT+.01)/dt; double last=-1;
    for(int s=0;s<=steps;s++){ double t=s*dt;
      if(rec){ if(s%8==0){Fr f;f.p=p;f.k=k;for(int i=0;i<N;i++){f.R[i]=R[i];f.A[i]=A[i];}fr.push_back(f);} if(s%(SUB/8)==0)path.push_back(p);}
      double rr[N]; for(int i=k;i<N;i++){rr[i]=(target(i,k)-R[i])*4.;R[i]+=rr[i]*dt;A[i]+=om[i]*dt;}
      v.y+=G*dt; p=p+v*dt; double r=len(p),th=atan2(p.y,p.x);
      if(r>R[k]-RB-TH){ double d=wrap(th-A[k]); double q=fabs(d)<hg[k]?A[k]+(d>0?hg[k]:-hg[k]):th;   // nearest point of the arc
        V c={cos(q)*R[k],sin(q)*R[k]},n=p-c; double D=len(n);
        if(D<RB+TH/2){ n=n*(1/D); V sv=V{-c.y,c.x}*om[k]+c*(rr[k]/R[k]); V rel=v-sv; double vn=dot(rel,n); if(vn<0){ v=v-n*(2*vn); v=v+V{-c.y,c.x}*(om[k]*.05);
            double vt=VT(t); double e=vt*vt+2*G*p.y; e=max(e,150.*150); v=v*(sqrt(e)/len(v));
            double nr=(fabs(wrap(th-A[k]))-hg[k])*R[k]; if(t-last>.035){ev.push_back({t,0,k,c,q,nr});last=t;} } p=c+n*(RB+TH/2); }
        else if(r>R[k]+2){ ev.push_back({t,1,k,p,th,(hg[k]-fabs(wrap(th-A[k])))*R[k]});  // near = clearance to the gap edge
          k++; if(k==N){te=t;pe=p;ve=v;return;} }
      }
      if(!rec){ if(t>2.4&&k<1)return; if(t>12&&k<4)return; if(t>23&&k<N-3)return; }
    } }
  double score(){ if(te<28.9||te>29.85)return -1e9; vector<double>b,q; double lastB=0; for(auto&e:ev)(e.type?b:q).push_back(e.t); double sc=0,ls=b[N-2]; if(ev.back().near<44||te-q.back()<.12)return -1e9; for(size_t i=1;i<ev.size();i++)if(ev[i].type&&!ev[i-1].type&&ev[i].t-ev[i-1].t<.04)sc-=1.2;  // clean exits only
   
    double g=0; for(int i=0;i<N-1;i++){double d=b[i]-(i?b[i-1]:0);g=max(g,d);} if(b[0]<.5)sc-=3; sc-=3*max(0.,g-3.4); double L=te-ls; sc-=2*fabs(L-6);
    int fast=0,nm=0; double gapq=0; for(size_t i=1;i<q.size();i++){double d=q[i]-q[i-1];if(d<.1)fast++;gapq=max(gapq,d);} sc-=.35*fast; sc-=4*max(0.,gapq-1.1);
    for(auto&e:ev)if(!e.type&&e.ring==N-1&&e.near<26)nm++; sc+=2.2*min(nm,4); for(int i=1;i<N-1;i++)sc-=(b[i]-b[i-1]<.3)*.6; int combo=0; for(int i=1;i<N-1;i++)combo+=b[i]-b[i-1]<.25; sc+=min(combo,3); sc+=1.5*(te>29.4); (void)lastB; return sc; }
};
// ---------- rendering ----------
struct C{F r,g,b;}; C operator*(C a,F s){return{a.r*s,a.g*s,a.b*s};} C operator+(C a,C b){return{a.r+b.r,a.g+b.g,a.b+b.b};} C mix(C a,C b,F t){return a*(1-t)+b*t;}
C pal(int i){ static const C k[6]={{.0f,.80f,1.f},{.01f,.16f,1.f},{.30f,.02f,1.f},{1.f,.01f,.50f},{1.f,.20f,.0f},{1.f,.005f,.02f}}; F x=i/(N-1.f)*5; int j=min(4,(int)x); return mix(k[j],k[j+1],x-j); }
struct Img{int w,h;vector<C>d;Img(int w=0,int h=0):w(w),h(h),d(w*h,C{0,0,0}){} C&at(int x,int y){return d[(size_t)y*w+x];}};
uint32_t hs(uint32_t a){a^=a>>16;a*=0x7feb352d;a^=a>>15;a*=0x846ca68b;a^=a>>16;return a;} F h01(uint32_t a,uint32_t b=0,uint32_t c=0){return hs(a*73856093u^b*19349663u^c*83492791u)/4294967296.f;}
F vn(F x,F y,int s){int i=floorf(x),j=floorf(y);x-=i;y-=j;x=x*x*(3-2*x);y=y*y*(3-2*y);return (h01(i,j,s)*(1-x)+h01(i+1,j,s)*x)*(1-y)+(h01(i,j+1,s)*(1-x)+h01(i+1,j+1,s)*x)*y;}
Img down(Img&a){Img o(a.w/2,a.h/2);
  #pragma omp parallel for
  for(int y=0;y<o.h;y++)for(int x=0;x<o.w;x++){C s{0,0,0};for(int j=-1;j<3;j++)for(int i=-1;i<3;i++){F w=((i==0||i==1)?.375f:.125f)*((j==0||j==1)?.375f:.125f);s=s+a.at(cl(2*x+i,0,a.w-1),cl(2*y+j,0,a.h-1))*w;}o.at(x,y)=s;}return o;}
void upadd(Img&o,Img&a,F g){
  #pragma omp parallel for
  for(int y=0;y<o.h;y++){F v=(y+.5f)*a.h/o.h-.5f;int j=floorf(v);v-=j;F wv[4]={(1-v)*(1-v)*(1-v)/6,(3*v*v*v-6*v*v+4)/6,(-3*v*v*v+3*v*v+3*v+1)/6,v*v*v/6};
    for(int x=0;x<o.w;x++){F u=(x+.5f)*a.w/o.w-.5f;int i=floorf(u);u-=i;F wu[4]={(1-u)*(1-u)*(1-u)/6,(3*u*u*u-6*u*u+4)/6,(-3*u*u*u+3*u*u+3*u+1)/6,u*u*u/6};
      C s{0,0,0};for(int q=0;q<4;q++)for(int p=0;p<4;p++)s=s+a.at(cl(i-1+p,0,a.w-1),cl(j-1+q,0,a.h-1))*(wu[p]*wv[q]);o.at(x,y)=o.at(x,y)+s*g;}}}
struct Spr{int w=0,h=0;vector<unsigned char>d;}; Spr load(string f){Spr s;FILE*i=fopen(f.c_str(),"rb");if(!i){fprintf(stderr,"missing %s\n",f.c_str());exit(1);}if(fread(&s.w,4,1,i)!=1||fread(&s.h,4,1,i)!=1)exit(1);s.d.resize(s.w*s.h);if(fread(s.d.data(),1,s.d.size(),i)!=s.d.size())exit(1);fclose(i);return s;}
void blit(Img&o,const Spr&s,F cx,F cy,F sc,C c,F a){ if(a<=0)return; int x0=max(0.f,cx-s.w*sc/2),x1=min((F)W,cx+s.w*sc/2+1),y0=max(0.f,cy-s.h*sc/2),y1=min((F)H,cy+s.h*sc/2+1);
  for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){F u=(x+.5f-cx)/sc+s.w*.5f-.5f,v=(y+.5f-cy)/sc+s.h*.5f-.5f;int i=floorf(u),j=floorf(v);if(i<0||j<0||i>=s.w-1||j>=s.h-1)continue;u-=i;v-=j;
    F m=((s.d[j*s.w+i]*(1-u)+s.d[j*s.w+i+1]*u)*(1-v)+(s.d[(j+1)*s.w+i]*(1-u)+s.d[(j+1)*s.w+i+1]*u)*v)/255*a;C&q=o.at(x,y);q=q*(1-m)+c*m;}}
int main(int n,char**a){ string m=a[1];
  if(m=="search"){ int M=atoi(a[2]); vector<pair<double,int>>r;
    #pragma omp parallel for schedule(dynamic,64)
    for(int s=1;s<=M;s++){Sim q;q.run(s,false);if(q.te>0){double c=q.score();if(c>-1e8){
      #pragma omp critical
      r.push_back({c,s});}}}
    sort(r.rbegin(),r.rend());for(int i=0;i<8&&i<(int)r.size();i++){Sim q;q.run(r[i].second,true);printf("seed %d score %.2f escape %.3f bounces %zu breaks",r[i].second,r[i].first,q.te,q.ev.size()-N);for(auto&e:q.ev)if(e.type)printf(" %.1f",e.t);puts("");}printf("%zu candidates\n",r.size());return 0;}
  Sim S;S.run(atoi(a[2]),true); if(S.te<0){fprintf(stderr,"seed does not escape\n");return 1;}
  // playback clock: every impact holds the picture for a moment, longer as the power grows; the escape runs into slow motion and a dead stop
  const double PM=power(LIMIT),SLOW=.34; auto heat=[&](double t){return (power(min(t,LIMIT))-1)/(PM-1);}; vector<double> tp(S.ev.size()),simAt; double play=0,ts=0,next=0,tpSlow=0; size_t ne=0;
  { const double h=1./3840; auto emit=[&](){while(next<=play+1e-9){simAt.push_back(ts);next+=1./FPS;}};
    while(ts<S.te){ emit(); double x=(ts-(S.te-SLOW))/SLOW,rate=x>0?1-.86*ss(0,.55,x):1; if(x>0&&!tpSlow)tpSlow=play; ts=min(ts+h*rate,S.te);play+=h;
      while(ne<S.ev.size()&&S.ev[ne].t<=ts){tp[ne]=play;auto&e=S.ev[ne];double E=heat(e.t),hold=e.type?(e.ring==N-1?.20:.055+.055*E):.004+.034*E,end=play+hold;while(play<end){play+=h;emit();}ne++;} } }
  const double tpGo=play; const int TF=lround((play+OUT)*FPS); const double To=TF/(double)FPS-tpGo,Ttot=S.te+To; while((int)simAt.size()<TF){double q=S.te+simAt.size()/(double)FPS-tpGo;simAt.push_back(q);}
  if(m=="events"){FILE*o=fopen(a[3],"w");fprintf(o,"%f %f %f %f\n",tp.back(),tpGo,TF/(double)FPS,tpSlow);for(size_t i=0;i<S.ev.size();i++){auto&e=S.ev[i];fprintf(o,"%f %d %d %f %f %f %f\n",tp[i],e.type,e.ring,e.p.x,e.near,heat(e.t),e.t);}fclose(o);return 0;}
  if(m=="info"){printf("%d frames, simulated escape %.3f s, playback escape %.3f s, final power x%.1f\n",TF,S.te,tpGo,power(S.te));return 0;}
  string D=a[3]; int fa=atoi(a[4]),fb=min(TF,atoi(a[5]));
  Spr title=load(D+"/title.a"),last=load(D+"/last.a"),esc=load(D+"/escaped.a"),close=load(D+"/close.a"),pw=load(D+"/power.a"),mul=load(D+"/x.a"),dot_=load(D+"/dot.a"),dig[11],sm[10];for(int i=0;i<11;i++)dig[i]=load(D+"/d"+to_string(i)+".a");for(int i=0;i<10;i++)sm[i]=load(D+"/s"+to_string(i)+".a");
  auto ball=[&](double t)->V{ t=fmod(t+Ttot,Ttot); if(t<S.te){double x=t*FPS*8;int i=x;if(i+1>=(int)S.path.size())return S.pe;return S.path[i]*(1-(x-i))+S.path[i+1]*(x-i);} double s=(t-S.te)/To,s2=s*s,s3=s2*s; return S.pe*(2*s3-3*s2+1)+S.ve*(.42*To*(s3-2*s2+s))+S.p0*(-2*s3+3*s2)+S.v0*(To*(s3-s2)); };
  Img bg(W/4,H/4);
  vector<unsigned char> out(W*H*3);
  for(int f=fa;f<fb;f++){ double t=simAt[f],T0=f/(double)FPS,o=t-S.te; bool fin=T0>=tpGo,stop=!fin&&T0>=tp.back(); if(!fin)o=min(o,-1e-6); Fr fr; if(!fin)fr=S.fr[min((int)(t*FPS*8+.5),(int)S.fr.size()-1)]; fr.p=ball(t); double al[N];
    for(int i=0;i<N;i++)al[i]=1; if(fin){ fr.k=0; for(int i=0;i<N;i++){double st=To-1.25-.45*(N-1-i)/(N-1.)*0+.0,x=cl((o-st-.022*i)/(1.25-.022*N),0.,1.),e=1-pow(1-x,4);fr.R[i]=S.R0[i]+(1-e)*(620);double back=Ttot-t;fr.A[i]=S.A0[i]-S.om[i]*back*(1+2.5*(1-e));al[i]=ss(0,.25,x);} }
    // camera
    double sh=0,pz=0,zb=0,rot=0,lit=0; V kick={0,0}; for(size_t i=0;i<S.ev.size();i++){auto&e=S.ev[i];bool big=e.type&&e.ring==N-1;double d=T0-(big?tpGo:tp[i]);if(d<0||d>1.4)continue;double E=heat(e.t),A=big?3.2:e.type?1.1+1.3*E:.22+.95*E;V u=e.p*(1/len(e.p));
      kick=kick+u*(A*17*exp(-11*d)*cos(d*46));sh+=A*(e.type?6:1.6)*exp(-8.5*d);pz+=A*.017*exp(-9*d);zb+=A*(e.type?.020:.006)*exp(-13*d);rot+=(i&1?-1:1)*A*.008*exp(-9*d)*cos(d*38);lit+=A*.8*exp(-15*d);}
    double lr=0;for(auto&e:S.ev)if(e.type&&e.ring==N-2)lr=ss(e.t,S.te,t)*(fin?1-ss(0,1.2,o):1); double sl=fin?1-ss(0,.35,o):ss(S.te-SLOW,S.te-SLOW*.2,t),Z=1+pz+.10*lr+.10*sl; V ct={W*.5+kick.x+sh*.5*sin(T0*97),945+kick.y+sh*.5*cos(T0*113)};
    const double cr=cos(rot),sr=sin(rot); auto scr=[&](V p){return V{ct.x+(p.x*cr-p.y*sr)*Z,ct.y+(p.x*sr+p.y*cr)*Z};}; auto inv=[&](double x,double y){x=(x-ct.x)/Z;y=(y-ct.y)/Z;return V{x*cr+y*sr,-x*sr+y*cr};};
    C cur=pal(fin?0:min(fr.k,N-1)); if(fin){F q=(N-1)*(1-ss(.35,1.9,o));int j=min(N-2,(int)q);cur=mix(pal(j),pal(j+1),q-j);} C bc=mix(cur,C{1,1,1},.45f);
    // light carried by the ball: escapes only through the gaps
    #pragma omp parallel for schedule(dynamic,8)
    for(int y=0;y<bg.h;y++)for(int x=0;x<bg.w;x++){ V p=inv((x+.5)*4,(y+.5)*4); V d=p-fr.p; double L=len(d)+1e-6; V u=d*(1/L); double T=1,rp=len(p),B=dot(fr.p,u),b2=dot(fr.p,fr.p);
      for(int i=fr.k;i<N&&T>.002;i++){double R=fr.R[i];if(rp<R)continue;double q=B*B-b2+R*R;if(q<0)continue;double s=-B+sqrt(q);if(s<0||s>L)continue;V h=fr.p+u*s;double g=(S.hg[i]-fabs(wrap(atan2(h.y,h.x)-fr.A[i])))*R,w=2.5+.07*(L-s);T*=max(1-al[i],ss(-w,w,g));}
      F I=T*(1+(F)lit)*(1+.8f*(F)(fin?0:heat(t)))*(.42/(1+L*L/(95.*95))+.085/(1+L/420)); F ds=.55f+.9f*vn(p.x*.012f+t*.12f,p.y*.012f-t*.2f,3)*vn(p.x*.03f,p.y*.03f+t*.3f,4)+.25f*vn(p.x*.09f,p.y*.09f,5);
      F v=1-.55f*cl((F)(hypot(p.x,p.y*.75)/1000),0.f,1.f); bg.at(x,y)=mix(cur,C{1,1,1},.10f)*(I*ds)+C{.0016f,.0018f,.006f}*v+cur*(.0022f*v); }
    Img im(W,H); upadd(im,bg,1);
    // rings
    vector<Ev> hit; for(size_t i=0;i<S.ev.size();i++){Ev q=S.ev[i];double z=T0-tp[i];if(!q.type&&z>=0&&z<.9&&!fin){q.t=z;q.p.x=.6+1.9*heat(S.ev[i].t);hit.push_back(q);}}   // t = age, p.x = strength
    #pragma omp parallel for schedule(dynamic,16)
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){ V ip=inv(x+.5,y+.5);double px=ip.x,py=ip.y,r=sqrt(px*px+py*py); if(r>1150||r<fr.R[fr.k]-70)continue; double th=1e9; C&q=im.at(x,y);
      for(int i=fr.k;i<N;i++){ double R=fr.R[i]; if(fabs(r-R)>50)continue; if(th>1e8)th=atan2(py,px); double d=wrap(th-fr.A[i]),fl=0; for(auto&e:hit)if(e.ring==i){double z=e.t,w=wrap(th-e.ang);double ee=exp(-5.5*z);fl+=(ee*exp(-w*w*6)*2.2+ee*.35)*e.p.x*.8;R+=9*e.p.x*ee*exp(-w*w*3.5/(1+z*6))*cos(w*7)*cos(z*48);}
        double D; if(fabs(d)>S.hg[i])D=fabs(r-R);else{double qx=fr.A[i]+(d>0?S.hg[i]:-S.hg[i]);D=hypot(px-cos(qx)*R,py-sin(qx)*R);}
        F cov=cl((F)((TH/2-D)*Z+.5),0.f,1.f); double dl=hypot(px-fr.p.x,py-fr.p.y); F prox=1/(1+dl*dl/(110*110)); bool act=i==fr.k; F hot=expf(-D*D/3.5f); C c=pal(i); F pu=(i==N-1&&act)?1.25f+.5f*sin(t*11):1; F br=(act?2.0f:.62f)*pu+prox*1.3f+fl; C cc=c*br+C{1,1,1}*(hot*((act?.16f:.012f)*br+.35f*fl));
        F al_=al[i]; q=q*(1-cov*al_)+cc*(cov*al_); q=q+c*(expf(-D*.22f)*.16f*br*al_*(1-cov)); } }
    // capsules: trail, shards, sparks
    Img*mx=nullptr; auto cap=[&](V A,V B,F r0,F r1,C c){ A=scr(A);B=scr(B);r0*=Z;r1*=Z;F R=max(r0,r1)+1.5f;int x0=max(0.,min(A.x,B.x)-R),x1=min(W-1.,max(A.x,B.x)+R),y0=max(0.,min(A.y,B.y)-R),y1=min(H-1.,max(A.y,B.y)+R);V d=B-A;double l=dot(d,d)+1e-9;for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){V p={x+.5-A.x,y+.5-A.y};double s=cl(dot(p,d)/l,0.,1.);F D=len(p-d*s),rr=r0+(r1-r0)*s,k=min(1.f,rr/.5f)*cl(rr-D+.5f,0.f,1.f);if(k>0){if(mx){C&q=mx->at(x,y);q={max(q.r,c.r*k),max(q.g,c.g*k),max(q.b,c.b*k)};}else{C&q=im.at(x,y);q=q+c*k;}}} };
    static Img tb(W,H);fill(tb.d.begin(),tb.d.end(),C{0,0,0});mx=&tb; const int TR=60; for(int i=0;i<TR;i++){double s0=i*.0065,s1=(i+1)*.0065;F u=1-i/(F)TR;cap(ball(t-s0),ball(t-s1),RB*.92f*u,RB*.92f*(1-(i+1)/(F)TR),mix(cur,C{1,1,1},.25f)*(.95f*u*u));} mx=nullptr;
    #pragma omp parallel for
    for(size_t i=0;i<im.d.size();i++)im.d[i]=im.d[i]+tb.d[i];
    for(size_t e=0;e<S.ev.size();e++){ auto&E=S.ev[e]; double z=t-E.t; if(z<0||z>2.6)continue; bool big=E.type&&E.ring==N-1; if(big)z=z<.0?0:.38*z+.10*(1-exp(-6*z)); if(z>1.25)continue; C c=pal(E.ring);
      if(E.type){ Fr&q=S.fr[min((int)(E.t*FPS*8),(int)S.fr.size()-1)]; double R=q.R[E.ring],A=q.A[E.ring]; int M=big?96:34+E.ring*2; double arc=2*PI-2*S.hg[E.ring];
        for(int i=0;i<M;i++){double th=A+S.hg[E.ring]+arc*(i+.5)/M; V n={cos(th),sin(th)},tn={-n.y,n.x}; double sp=(big?420:150)+(420+45*E.ring)*pow(h01(e,i,1),2.),st=S.om[E.ring]*R*.8+160*(h01(e,i,2)-.5),dr=(1-exp(-2.2*z))/2.2; V p=n*R+(n*sp+tn*st)*dr; p.y+=.5*G*.9*z*z; double an=th+PI/2+(h01(e,i,3)-.5)*16*z,hl=arc*R/M*.5*(1-.35*z/1.25); F fa=pow(max(0.,1-z/1.25),1.4)*(z<.04?1:.75+.5*h01(e,i,f/2)); V d={cos(an)*hl,sin(an)*hl}; cap(p-d,p+d,TH*.5f,TH*.5f,(c*2.0f+C{1,1,1}*(1.6f*expf(-9*z)))*fa);} }
      const F EE=heat(E.t); int M=E.type?(big?620:120+90*EE):12+46*EE; for(int i=0;i<M;i++){ double lf=(E.type?.9:.4)*(.4+.6*h01(e,i,14)); if(z>lf)continue; double sp=(E.type?(big?1500:850+350*EE):420+460*EE)*pow(h01(e,i,11),.7)+60,an=E.type&&i%3?2*PI*h01(e,i,12):atan2(-E.p.y,-E.p.x)+(h01(e,i,12)-.5)*2.4+(E.type?PI:0); V d={cos(an),sin(an)}; auto P=[&](double q){double g=(1-exp(-3.2*q))/3.2;V p=E.p+d*(sp*g);p.y+=.5*G*.7*q*q;return p;}; F fa=1-z/lf; cap(P(z),P(max(0.,z-.022)),(2.1f+1.1f*EE)*fa+.6f,.5f,mix(c,C{1,.95f,.85f},.45f)*(3.2f*fa)); }
      if(E.type||EE>.12f){ double z2=big?z*2.4:z*1.3; if(z2<.8){F w=z2/.8,I=(1-w)*(1-w)*(big?1.5f:E.type?.20f+.30f*EE:.05f+.16f*EE);double R=(E.type?(big?340:len(E.p)):0)+(big?1100:E.type?260+160*EE:60+190*EE)*(1-pow(1-w,2.5));V sc=scr(E.type?V{0,0}:E.p);
        #pragma omp parallel for
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){F r=hypotf(x-sc.x,y-sc.y)/Z,d=(r-R)/(10+50*w);if(fabsf(d)<3)im.at(x,y)=im.at(x,y)+c*(I*expf(-d*d));}}} }
    // ball: squash on impact, stretch in flight, hotter with speed
    { V c=scr(fr.p); double E=fin?1-ss(0,1.8,o):heat(t),q=0; V ax={0,1}; for(size_t i=0;i<S.ev.size();i++){double d=T0-tp[i];if(d>=0&&d<.25&&!S.ev[i].type){q=-(.16+.24*E)*exp(-15*d)*cos(d*42);V m=S.ev[i].p;ax=m*(1/(len(m)+1e-9));}} if(fabs(q)<.02){V v=ball(t+.002)-ball(t-.002);double L=len(v);if(L>1e-6){ax=v*(1/L);q=min(.22,L/.004/9000);}}
      ax={ax.x*cr-ax.y*sr,ax.x*sr+ax.y*cr}; F R=RB*Z,a1=1+q,a2=1/sqrt(1+q); C hc=mix(C{3.4f,3.4f,3.4f},C{4.8f,3.6f,2.2f},(F)E); for(int y=max(0.,c.y-R*1.6);y<min((double)H,c.y+R*1.6);y++)for(int x=max(0.,c.x-R*1.6);x<min((double)W,c.x+R*1.6);x++){double dx=x+.5-c.x,dy=y+.5-c.y,u=(dx*ax.x+dy*ax.y)/a1,v=(-dx*ax.y+dy*ax.x)/a2;F d=hypot(u,v),k=cl(R-d+.5f,0.f,1.f),e=d/R;C col=mix(hc,bc*2.8f,min(1.f,e*e*e));im.at(x,y)=im.at(x,y)*(1-k)+col*k;}
      // impact stars
      for(size_t i=0;i<S.ev.size();i++){double d=T0-tp[i];if(d<0||d>.13)continue;auto&e=S.ev[i];F EE=heat(e.t),A=(e.type?1.25f:.45f+.75f*EE)*(F)pow(1-d/.13,1.5),L=(e.type?300:130+230*EE)*(.55f+.45f*A);V p=scr(e.p);double an=i*1.3;
        #pragma omp parallel for
        for(int y=(int)max(0.,p.y-L);y<(int)min((double)H,p.y+L);y++)for(int x=max(0.,p.x-L);x<min((double)W,p.x+L);x++){double dx=x+.5-p.x,dy=y+.5-p.y;F st=0;for(int k=0;k<4;k++){double b=an+k*PI/4,u=dx*cos(b)+dy*sin(b),v=-dx*sin(b)+dy*cos(b),w=1-fabs(u)/(L*(k&1?.55:1));if(w>0)st+=exp(-v*v/(w*w*14+.05))*w;}F g=expf(-(dx*dx+dy*dy)/(L*L*.03f));im.at(x,y)=im.at(x,y)+mix(pal(e.ring),C{1,1,1},.6f)*(A*(st*1.5f+g*1.6f));}} }
    // text
    double rem=fin?LIMIT-S.te:LIMIT-t; if(fin)rem+=(LIMIT-rem)*ss(To-1.1,To-.02,o); F sw=fin?ss(To-1.0,To-.55,o):0; double tl=0;for(auto&e:S.ev)if(e.type&&e.ring==N-2)tl=e.t; F ls=fin?0:ss(tl,tl+.25,t);
    auto pop=[&](double z){return (F)(1+.35*exp(-9*z)*cos(z*22));};
    C wh{1.05f,1.05f,1.08f},rd{1.5f,.06f,.06f}; F fy=250; if(!fin){blit(im,title,W/2,fy,1,wh,1-ls);if(t>tl)blit(im,last,W/2,fy,pop(t-tl),rd,ls);}else{blit(im,esc,W/2,fy,pop(o),C{.35f,1.9f,.75f},1-ss(0,.45,sw));blit(im,title,W/2,fy,1,wh,ss(.55,1,sw));}
    { int c=max(0,(int)floor(rem*100+1e-6)); int g[5]={c/1000,c/100%10,10,c/10%10,c%10}; bool u10=g[0]==0; F low=fin?0:ss(5.4,4.6,rem); F be=low*expf(-7*(F)(ceil(rem)-rem)); C tc=fin?mix(C{.35f,1.9f,.75f},wh,sw):mix(wh,rd,low); F s=1+.16f*be,x=0,wd=0; auto adv=[&](int q){return q==10?34.f:78.f;}; for(int i=u10;i<5;i++)wd+=adv(g[i]); x=-wd/2; for(int i=u10;i<5;i++){F q=adv(g[i]);blit(im,dig[g[i]],W/2+(x+q/2)*s,372,s,tc,1);x+=q;} }
    // power meter: energy of the latest hit relative to the first second
    { double PW=1,z=9,nz=9;F EE=0; for(size_t i=0;i<S.ev.size();i++)if(T0>=tp[i]){auto&e=S.ev[i];PW=power(e.t);z=T0-tp[i];EE=heat(e.t);nz=!e.type&&e.ring==N-1&&e.near<26?z:9;} F back=fin?ss(To-1.0,To-.05,o):0; PW=PW+(1-PW)*back;EE*=1-back; C c=mix(cur,C{1,1,1},.45f)*(1.05f+.6f*EE); F y=1530,sc=(.92f+.42f*EE)*(1+(.16f+.22f*EE)*expf(-10*z)*cosf(z*24));
      if(nz<.75&&!fin)blit(im,close,W/2,y,pop(nz),C{1.7f,1.25f,.2f},1-ss(.55,.75,nz)); else { int v=lround(PW*10),g[4]={v/100,v/10%10,10,v%10};F wd=pw.w+14+mul.w,adv[4];for(int i=0;i<4;i++){adv[i]=i==0&&!g[0]?0:g[i]==10?20:44;wd+=adv[i];}F x=-wd/2;auto put=[&](const Spr&q,F w){blit(im,q,W/2+(x+w/2)*sc,y,sc,c,1);x+=w;};put(pw,pw.w+14);put(mul,mul.w);for(int i=0;i<4;i++)if(adv[i]>0)put(g[i]==10?dot_:sm[g[i]],adv[i]);} }
    // one inverted impact frame at the escape
    if(stop&&T0-tp.back()<.10){
      #pragma omp parallel for
      for(size_t i=0;i<im.d.size();i++){C&q=im.d[i];F k=1-min(1.f,max(q.r,max(q.g,q.b))*1.1f);q=mix(C{.01f,.0f,.0f},C{1.5f,.15f,.10f},k*k);} }
    // refraction by the shock front + zoom blur
    { double fx=0,rad=0; for(size_t i=0;i<S.ev.size();i++)if(S.ev[i].type){bool b=S.ev[i].ring==N-1;double d=T0-(b?tpGo:tp[i]);if(d>=0&&d<.45){fx=(b?34:9+13*heat(S.ev[i].t))*pow(1-d/.45,2);rad=len(S.ev[i].p)+1500*d;}} if(zb>.002||fx>.5){ static Img src; src=im; V c0=scr({0,0});
      #pragma omp parallel for
      for(int y=0;y<H;y++)for(int x=0;x<W;x++){F dx=x-c0.x,dy=y-c0.y,rr=hypotf(dx,dy)+1e-3f,q=(rr-rad)/60,D=fx*q*expf(-q*q)*2;C sm_{0,0,0};const int K=7;for(int k=0;k<K;k++){F mm=1-zb*(k+h01(x,y,f))/K-D/rr,u=cl((F)(c0.x+dx*mm),0.f,W-1.001f),v=cl((F)(c0.y+dy*mm),0.f,H-1.001f);int i=u,j=v;u-=i;v-=j;sm_=sm_+(src.at(i,j)*(1-u)+src.at(i+1,j)*u)*(1-v)+(src.at(i,j+1)*(1-u)+src.at(i+1,j+1)*u)*v;}im.at(x,y)=sm_*(1.f/K);} } }
    // bloom
    vector<Img> P;P.push_back(down(im));for(int i=0;i<5;i++)P.push_back(down(P.back())); for(int i=5;i>0;i--)upadd(P[i-1],P[i],.85f); upadd(im,P[0],.075f+(fin?.10f*expf(-5*o):0));
    F ca=min(9.,sh*.42);
    #pragma omp parallel for
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){ C c=im.at(x,y); if(ca>.15f){int s=lroundf(ca*(x-W/2)/(W/2.f));c.r=im.at(cl(x+s,0,W-1),y).r;c.b=im.at(cl(x-s,0,W-1),y).b;} F m=max(c.r,max(c.g,c.b)); if(m>1){F k=cl((m-1.3f)*.13f,0.f,.75f);c=mix(c,C{m,m,m},k);} F v[3]={c.r,c.g,c.b};
      for(int k=0;k<3;k++){F q=1-expf(-v[k]*1.25f);q=q<.0031308f?12.92f*q:1.055f*powf(q,1/2.4f)-.055f;F dn=(h01(x+y*W,f,k)+h01(x+y*W,f,k+9)-1);out[(y*W+x)*3+k]=cl(q*255+.5f+dn*.9f,0.f,255.f);} }
    fwrite(out.data(),1,out.size(),stdout);
  } }
