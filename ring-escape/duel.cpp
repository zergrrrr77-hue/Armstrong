// Ring Escape 3, WHO ESCAPES FIRST?: two balls share the rings, bounce off each other, and every ring broken scores a point (1080x1920 @ 60 fps, seamless loop)
//   ./duel search N              -> best seeds (5:5 before the last ring)
//   ./duel events SEED out.txt   -> events for the soundtrack
//   ./duel info SEED
//   ./duel render SEED DIR a b   -> raw rgb24 frames on stdout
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
typedef float F; const double PI=M_PI, LIMIT=26.0, OUT=3.0; const int N=11,W=1080,H=1920,FPS=60,SUB=64;
const double G=900,RB=22,TH=13;
struct V{double x,y;}; V operator+(V a,V b){return{a.x+b.x,a.y+b.y};} V operator-(V a,V b){return{a.x-b.x,a.y-b.y};} V operator*(V a,double s){return{a.x*s,a.y*s};}
double dot(V a,V b){return a.x*b.x+a.y*b.y;} double len(V a){return sqrt(dot(a,a));} double wrap(double a){return a-2*PI*floor(a/(2*PI)+.5);}
template<class T>T cl(T x,T a,T b){return x<a?a:x>b?b:x;} double ss(double a,double b,double x){x=cl((x-a)/(b-a),0.,1.);return x*x*(3-2*x);}
inline double VT(double t){return 640+1060*pow(t/LIMIT,1.1);} inline double power(double t){double q=VT(t)/VT(0);return q*q;}
struct Ev{double t;int type,ring;V p;double ang,near;int who;};      // type 0 bounce, 1 break, 2 ball against ball
struct Fr{V p[2];double R[N],A[N];int k;};
struct Sim{ double om[N],hg[N],R0[N],A0[N]; V p0[2],v0[2],pe[2],ve[2]; vector<Ev> ev; vector<Fr> fr; vector<V> path[2]; double te=-1; int k=0,pt[2]={0,0},win=0;
  static double target(int i,int k){return 198+14.*k+(i-k)*26.;}
  void run(uint32_t seed,bool rec){ mt19937 g(seed); auto u=[&](double a,double b){return a+(b-a)*(g()/4294967296.0);};
    double R[N],A[N]; for(int i=0;i<N;i++){R[i]=R0[i]=target(i,0);A[i]=A0[i]=u(-PI,PI);om[i]=(i&1?-1:1)*u(.7,1.5)*(i==N-1?.8:1);double f=i/(N-1.);hg[i]=(62*(1-f)+31*f)*PI/360;} hg[N-1]=23*PI/360;
    V p[2],v[2]; double last[2]={-1,-1},lc=-1; for(int w=0;w<2;w++){p[w]=p0[w]={w?75.:-75.,0};double a=u(-PI,PI);v[w]=v0[w]={cos(a)*340,sin(a)*340};} const double dt=1./(FPS*SUB); int steps=(LIMIT+.01)/dt;
    for(int s=0;s<=steps;s++){ double t=s*dt;
      if(rec&&s%8==0){Fr f;f.k=k;for(int w=0;w<2;w++){f.p[w]=p[w];path[w].push_back(p[w]);}for(int i=0;i<N;i++){f.R[i]=R[i];f.A[i]=A[i];}fr.push_back(f);}
      double rr[N]; for(int i=k;i<N;i++){rr[i]=(target(i,k)-R[i])*4.;R[i]+=rr[i]*dt;A[i]+=om[i]*dt;}
      for(int w=0;w<2;w++){v[w].y+=G*dt;p[w]=p[w]+v[w]*dt;}
      { V d=p[1]-p[0]; double D=len(d); if(D<2*RB){ V n=d*(1/(D+1e-12)); double vn=dot(v[1]-v[0],n); if(vn<0){v[0]=v[0]+n*vn;v[1]=v[1]-n*vn;if(t-lc>.05){ev.push_back({t,2,k,(p[0]+p[1])*.5,atan2(n.y,n.x),-vn,0});lc=t;}} V c=n*((2*RB-D)*.5);p[0]=p[0]-c;p[1]=p[1]+c; } }   // equal masses, elastic
      for(int w=0;w<2;w++){ V&P=p[w],&Q=v[w]; double r=len(P); if(r<=R[k]-RB-TH)continue; double th=atan2(P.y,P.x),d=wrap(th-A[k]),q=fabs(d)<hg[k]?A[k]+(d>0?hg[k]:-hg[k]):th;
        V c={cos(q)*R[k],sin(q)*R[k]},n=P-c; double D=len(n);
        if(D<RB+TH/2){ n=n*(1/D); V sv=V{-c.y,c.x}*om[k]+c*(rr[k]/R[k]); double vn=dot(Q-sv,n); if(vn<0){ Q=Q-n*(2*vn)+V{-c.y,c.x}*(om[k]*.05); double vt=VT(t),e=max(vt*vt+2*G*P.y,150.*150); Q=Q*(sqrt(e)/len(Q));
            if(t-last[w]>.035){ev.push_back({t,0,k,c,q,(fabs(d)-hg[k])*R[k],w});last[w]=t;} } P=c+n*(RB+TH/2); }
        else if(r>R[k]+2){ ev.push_back({t,1,k,P,th,(hg[k]-fabs(d))*R[k],w}); pt[w]++; k++; if(k==N){te=t;win=w;for(int z=0;z<2;z++){pe[z]=p[z];ve[z]=v[z];}return;} if(pt[w]>N/2)return; } }
      if(!rec&&((t>3&&k<1)||(t>12&&k<4)||(t>20&&k<N-2)))return;
    } }
  double score(){ if(te<21||te>25.7)return -1e9; vector<double> b,q[2]; double sc=0,lead=0,mx=0,lastq=0; int ch=0,d=0,nc=0,nm=0; bool lateClash=false,tease=false;
    for(auto&e:ev){ if(e.type==1){b.push_back(e.t);if(e.ring<N-1){d+=e.who?1:-1;mx=max(mx,(double)abs(d));if(d&&d*lead<0)ch++;if(d)lead=d;}} else lastq=e.t; if(e.type==0)q[e.who].push_back(e.t); if(e.type==2){nc++;if(!q[0].empty()&&e.t<3.5&&nc==1)sc+=1;if(e.ring==N-1)lateClash=true;if(te-e.t<.4)return -1e9;} if(e.type==0&&e.ring==N-1&&e.near<26){nm++;if(e.who!=win&&te-e.t<2.5)tease=true;} }
    if(ev.back().near<38||te-lastq<.10)return -1e9; double L=te-b[N-2],g=0; for(int i=0;i<N-1;i++){double z=b[i]-(i?b[i-1]:0);g=max(g,z);if(i&&z<.3)sc-=.7;} for(int w=0;w<2;w++)for(size_t i=1;i<q[w].size();i++)if(q[w][i]-q[w][i-1]<.08)sc-=.25;
    if(b[0]<.6)sc-=2; sc-=1.5*max(0.,g-3.2)+fabs(L-5); sc+=1.5*min(ch,3)+.35*min(nc,8)+1.3*min(nm,3)+(lateClash?1.5:0)+(tease?2.5:0)+(mx>=2?.8:0); return sc; }
};
// ---------- rendering ----------
struct C{F r,g,b;}; C operator*(C a,F s){return{a.r*s,a.g*s,a.b*s};} C operator+(C a,C b){return{a.r+b.r,a.g+b.g,a.b+b.b};} C mix(C a,C b,F t){return a*(1-t)+b*t;}
C pal(int i){return mix(C{.075f,.060f,.20f},C{.16f,.10f,.30f},i/(N-1.f));} const C BC[2]={{1.f,.006f,.012f},{.004f,.14f,1.f}};   // neutral rings, red and blue ball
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
    sort(r.rbegin(),r.rend());for(int i=0;i<8&&i<(int)r.size();i++){Sim q;q.run(r[i].second,true);int c=0;for(auto&e:q.ev)c+=e.type==2;printf("seed %d score %.2f %s wins at %.2f, %d clashes, breaks",r[i].second,r[i].first,q.win?"blue":"red",q.te,c);for(auto&e:q.ev)if(e.type==1)printf(" %c%.1f",e.who?'B':'R',e.t);printf(" | near");for(auto&e:q.ev)if(e.type==0&&e.ring==N-1&&e.near<26)printf(" %c%.0f@%.1f",e.who?'B':'R',e.near,e.t);puts("");}printf("%zu candidates\n",r.size());return 0;}
  Sim S;S.run(atoi(a[2]),true); if(S.te<0){fprintf(stderr,"no winner for this seed\n");return 1;}
  // playback clock: impacts hold the picture, the escape runs into slow motion and a dead stop
  const double PM=power(LIMIT),SLOW=.34; auto heat=[&](double t){return (power(min(t,LIMIT))-1)/(PM-1);}; const size_t NE=S.ev.size(); vector<double> tp(NE),simAt; double play=0,ts=0,next=0,tpSlow=0; size_t ne=0;
  { const double h=1./3840; auto emit=[&](){while(next<=play+1e-9){simAt.push_back(ts);next+=1./FPS;}};
    while(ts<S.te){ emit(); double x=(ts-(S.te-SLOW))/SLOW,rate=x>0?1-.86*ss(0,.55,x):1; if(x>0&&!tpSlow)tpSlow=play; ts=min(ts+h*rate,S.te);play+=h;
      while(ne<NE&&S.ev[ne].t<=ts){tp[ne]=play;auto&e=S.ev[ne];double E=heat(e.t),hold=e.type==1?(e.ring==N-1?.20:.055+.055*E):e.type==2?.05+.05*E:.004+.022*E,end=play+hold;while(play<end){play+=h;emit();}ne++;} } }
  const double tpGo=play; const int TF=lround((play+OUT)*FPS); const double To=TF/(double)FPS-tpGo,Ttot=S.te+To; while((int)simAt.size()<TF){double q=S.te+simAt.size()/(double)FPS-tpGo;simAt.push_back(q);}
  if(m=="events"){FILE*o=fopen(a[3],"w");fprintf(o,"%f %f %f %f\n",tp.back(),tpGo,TF/(double)FPS,tpSlow);for(size_t i=0;i<NE;i++){auto&e=S.ev[i];fprintf(o,"%f %d %d %f %f %f %f %d\n",tp[i],e.type,e.ring,e.p.x,e.near,heat(e.t),e.t,e.who);}fclose(o);return 0;}
  if(m=="info"){printf("%d frames, %s wins, simulated %.3f s, playback %.3f s\n",TF,S.win?"blue":"red",S.te,tpGo);return 0;}
  string D=a[3]; int fa=atoi(a[4]),fb=min(TF,atoi(a[5]));
  Spr title=load(D+"/title.a"),last=load(D+"/last.a"),wins=load(D+(S.win?"/win1.a":"/win0.a")),close=load(D+"/close.a"),clash=load(D+"/clash.a"),pick=load(D+"/pick.a"),colon=load(D+"/colon.a"),dig[10];for(int i=0;i<10;i++)dig[i]=load(D+"/d"+to_string(i)+".a");
  auto ball=[&](int w,double t)->V{ t=fmod(t+Ttot,Ttot); if(t<S.te){double x=t*FPS*8;int i=x;if(i+1>=(int)S.path[w].size())return S.pe[w];return S.path[w][i]*(1-(x-i))+S.path[w][i+1]*(x-i);} double s=(t-S.te)/To,s2=s*s,s3=s2*s; return S.pe[w]*(2*s3-3*s2+1)+S.ve[w]*((w==S.win?.42:.20)*To*(s3-2*s2+s))+S.p0[w]*(-2*s3+3*s2)+S.v0[w]*(To*(s3-s2)); };
  double tl=0;for(size_t i=0;i<NE;i++)if(S.ev[i].type==1&&S.ev[i].ring==N-2)tl=S.ev[i].t;
  Img bg(W/4,H/4); vector<unsigned char> out(W*H*3);
  for(int f=fa;f<fb;f++){ double t=simAt[f],T0=f/(double)FPS,o=t-S.te; bool fin=T0>=tpGo,stop=!fin&&T0>=tp.back(); if(!fin)o=min(o,-1e-6); Fr fr; if(!fin)fr=S.fr[min((int)(t*FPS*8+.5),(int)S.fr.size()-1)]; for(int w=0;w<2;w++)fr.p[w]=ball(w,t); double al[N];
    for(int i=0;i<N;i++)al[i]=1; if(fin){ fr.k=0; for(int i=0;i<N;i++){double st=To-1.25,x=cl((o-st-.022*i)/(1.25-.022*N),0.,1.),e=1-pow(1-x,4);fr.R[i]=S.R0[i]+(1-e)*620;fr.A[i]=S.A0[i]-S.om[i]*(Ttot-t)*(1+2.5*(1-e));al[i]=ss(0,.25,x);} }
    // camera
    double sh=0,pz=0,zb=0,rot=0,lit[2]={0,0}; V kick={0,0}; for(size_t i=0;i<NE;i++){auto&e=S.ev[i];bool big=e.type==1&&e.ring==N-1;double d=T0-(big?tpGo:tp[i]);if(d<0||d>1.4)continue;double E=heat(e.t),A=big?3.2:e.type==1?1.1+1.2*E:e.type==2?.7+.9*E:.20+.62*E;V u={cos(e.ang),sin(e.ang)};
      kick=kick+u*(A*17*exp(-11*d)*cos(d*46));sh+=A*(e.type?5:1.6)*exp(-8.5*d);pz+=A*.017*exp(-9*d);zb+=A*(e.type?.018:.005)*exp(-13*d);rot+=(i&1?-1:1)*A*.008*exp(-9*d)*cos(d*38);for(int w=0;w<2;w++)if(e.type==2||e.who==w)lit[w]+=A*.7*exp(-15*d);}
    double lr=fin?1-ss(0,1.2,o):ss(tl,S.te,t),sl=fin?1-ss(0,.35,o):ss(S.te-SLOW,S.te-SLOW*.2,t),Z=1+pz+.10*lr+.10*sl; V ct={W*.5+kick.x+sh*.5*sin(T0*97),945+kick.y+sh*.5*cos(T0*113)};
    const double cr=cos(rot),sr=sin(rot); auto scr=[&](V p){return V{ct.x+(p.x*cr-p.y*sr)*Z,ct.y+(p.x*sr+p.y*cr)*Z};}; auto inv=[&](double x,double y){x=(x-ct.x)/Z;y=(y-ct.y)/Z;return V{x*cr+y*sr,-x*sr+y*cr};};
    F grey=fin?ss(0,.3,o)*(1-ss(To-1.3,To-.4,o)):0; C bc[2]; F pw[2]; for(int w=0;w<2;w++){F q=w==S.win?0:grey;bc[w]=mix(BC[w],C{.10f,.10f,.12f},q);pw[w]=1-.75f*q;}
    // light carried by both balls: escapes only through the gaps
    #pragma omp parallel for schedule(dynamic,8)
    for(int y=0;y<bg.h;y++)for(int x=0;x<bg.w;x++){ V p=inv((x+.5)*4,(y+.5)*4); double rp=len(p); F ds=.55f+.9f*vn(p.x*.012f+T0*.12f,p.y*.012f-T0*.2f,3)*vn(p.x*.03f,p.y*.03f+T0*.3f,4)+.25f*vn(p.x*.09f,p.y*.09f,5); ds=mix(C{ds,0,0},C{.55f+.9f*vn(p.x*.012f+(T0-Ttot-tpGo+S.te)*.12f,p.y*.012f-(T0-Ttot-tpGo+S.te)*.2f,3)*vn(p.x*.03f,p.y*.03f+(T0-Ttot-tpGo+S.te)*.3f,4)+.25f*vn(p.x*.09f,p.y*.09f,5),0,0},fin?ss(To-1.2,To,o):0).r;
      F v=1-.55f*cl((F)(hypot(p.x,p.y*.75)/1000),0.f,1.f); C sum=C{.0022f,.0020f,.0062f}*v;
      for(int w=0;w<2;w++){ V d=p-fr.p[w]; double L=len(d)+1e-6; V u=d*(1/L); double T=1,B=dot(fr.p[w],u),b2=dot(fr.p[w],fr.p[w]);
        for(int i=fr.k;i<N&&T>.002;i++){double R=fr.R[i];if(rp<R)continue;double q=B*B-b2+R*R;if(q<0)continue;double s=-B+sqrt(q);if(s<0||s>L)continue;V h=fr.p[w]+u*s;double g=(S.hg[i]-fabs(wrap(atan2(h.y,h.x)-fr.A[i])))*R,q2=2.5+.07*(L-s);T*=max(1-al[i],ss(-q2,q2,g));}
        F I=T*(1+(F)lit[w])*(1+.6f*(F)(fin?1-ss(0,.8,o):heat(t)))*pw[w]*(.50/(1+L*L/(95.*95))+.075/(1+L/420)); sum=sum+mix(bc[w],C{1,1,1},.03f)*(I*ds*.8f); }
      bg.at(x,y)=sum; }
    Img im(W,H); upadd(im,bg,1);
    // rings: neutral, lit and dented by whoever hits them
    vector<Ev> hit; for(size_t i=0;i<NE;i++){Ev q=S.ev[i];double z=T0-tp[i];if(!q.type&&z>=0&&z<.9&&!fin){q.t=z;q.p.x=.6+1.6*heat(S.ev[i].t);hit.push_back(q);}}
    #pragma omp parallel for schedule(dynamic,16)
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){ V ip=inv(x+.5,y+.5);double px=ip.x,py=ip.y,r=sqrt(px*px+py*py); if(r>1150||r<fr.R[fr.k]-70)continue; double th=1e9; C&q=im.at(x,y);
      for(int i=fr.k;i<N;i++){ double R=fr.R[i]; if(fabs(r-R)>50)continue; if(th>1e8)th=atan2(py,px); double d=wrap(th-fr.A[i]),fl[2]={0,0}; for(auto&e:hit)if(e.ring==i){double z=e.t,w=wrap(th-e.ang),ee=exp(-5.5*z);fl[e.who]+=(ee*exp(-w*w*6)*2.4+ee*.30)*e.p.x*.8;R+=9*e.p.x*ee*exp(-w*w*3.5/(1+z*6))*cos(w*7)*cos(z*48);}
        double Dd; if(fabs(d)>S.hg[i])Dd=fabs(r-R);else{double qx=fr.A[i]+(d>0?S.hg[i]:-S.hg[i]);Dd=hypot(px-cos(qx)*R,py-sin(qx)*R);}
        F cov=cl((F)((TH/2-Dd)*Z+.5),0.f,1.f); bool act=i==fr.k; F pu=(i==N-1&&act)?1.25f+.5f*sin(T0*11):1,fs=fl[0]+fl[1]; C cb=act?C{.95f,.90f,1.15f}*pu:pal(i)*.85f; for(int w=0;w<2;w++){double dl=hypot(px-fr.p[w].x,py-fr.p[w].y);cb=cb+bc[w]*(F)(pw[w]*1.5/(1+dl*dl/(110*110.))+fl[w]*1.5);}
        F hot=expf(-Dd*Dd/3.5f); C cc=cb+C{1,1,1}*(hot*((act?.30f:.01f)+.30f*fs)); q=q*(1-cov*(F)al[i])+cc*(cov*(F)al[i]); q=q+cb*(expf(-Dd*.22f)*.16f*(F)al[i]*(1-cov)); } }
    Img*mx=nullptr; auto cap=[&](V A,V B,F r0,F r1,C c){ A=scr(A);B=scr(B);r0*=Z;r1*=Z;F R=max(r0,r1)+1.5f;int x0=max(0.,min(A.x,B.x)-R),x1=min(W-1.,max(A.x,B.x)+R),y0=max(0.,min(A.y,B.y)-R),y1=min(H-1.,max(A.y,B.y)+R);V d=B-A;double l=dot(d,d)+1e-9;for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){V p={x+.5-A.x,y+.5-A.y};double s=cl(dot(p,d)/l,0.,1.);F D=len(p-d*s),rr=r0+(r1-r0)*s,k=min(1.f,rr/.5f)*cl(rr-D+.5f,0.f,1.f);if(k>0){if(mx){C&q=mx->at(x,y);q={max(q.r,c.r*k),max(q.g,c.g*k),max(q.b,c.b*k)};}else{C&q=im.at(x,y);q=q+c*k;}}} };
    static Img tb(W,H);fill(tb.d.begin(),tb.d.end(),C{0,0,0});mx=&tb; const int TR=60; for(int w=0;w<2;w++)for(int i=0;i<TR;i++){double s0=i*.0065,s1=(i+1)*.0065;F u=1-i/(F)TR;cap(ball(w,t-s0),ball(w,t-s1),RB*.92f*u,RB*.92f*(1-(i+1)/(F)TR),bc[w]*(1.05f*u*u*pw[w]));} mx=nullptr;
    #pragma omp parallel for
    for(size_t i=0;i<im.d.size();i++)im.d[i]=im.d[i]+tb.d[i];
    // shards, sparks, shock fronts
    for(size_t e=0;e<NE;e++){ auto&E=S.ev[e]; double z=t-E.t; if(z<0||z>2.6)continue; const bool brk=E.type==1,cla=E.type==2,big=brk&&E.ring==N-1; if(big)z=.38*z+.10*(1-exp(-6*z)); if(z>1.25)continue; const C c=cla?C{1.f,.75f,.9f}:BC[E.who]; const F EE=heat(E.t);
      if(brk){ Fr&q=S.fr[min((int)(E.t*FPS*8),(int)S.fr.size()-1)]; double R=q.R[E.ring],A=q.A[E.ring]; int M=big?96:34+E.ring*2; double arc=2*PI-2*S.hg[E.ring];
        for(int i=0;i<M;i++){double th=A+S.hg[E.ring]+arc*(i+.5)/M; V n={cos(th),sin(th)},tn={-n.y,n.x}; double sp=(big?420:150)+(420+45*E.ring)*pow(h01(e,i,1),2.),st=S.om[E.ring]*R*.8+160*(h01(e,i,2)-.5),dr=(1-exp(-2.2*z))/2.2; V p=n*R+(n*sp+tn*st)*dr; p.y+=.5*G*.9*z*z; double an=th+PI/2+(h01(e,i,3)-.5)*16*z,hl=arc*R/M*.5*(1-.35*z/1.25); F fa=pow(max(0.,1-z/1.25),1.4)*(z<.04?1:.75+.5*h01(e,i,f/2)); V d={cos(an)*hl,sin(an)*hl}; cap(p-d,p+d,TH*.5f,TH*.5f,(c*2.4f+C{1,1,1}*(1.6f*expf(-9*z)))*fa);} }
      int M=brk?(big?620:120+90*EE):cla?90+110*EE:12+36*EE; for(int i=0;i<M;i++){ double lf=(brk?.9:cla?.65:.4)*(.4+.6*h01(e,i,14)); if(z>lf)continue; double sp=(brk?(big?1500:850+350*EE):cla?700+500*EE:420+420*EE)*pow(h01(e,i,11),.7)+60,an=cla||(brk&&i%3)?2*PI*h01(e,i,12):atan2(-E.p.y,-E.p.x)+(h01(e,i,12)-.5)*2.4+(brk?PI:0); V d={cos(an),sin(an)}; auto P=[&](double q){double g=(1-exp(-3.2*q))/3.2;V p=E.p+d*(sp*g);p.y+=.5*G*.7*q*q;return p;}; F fa=1-z/lf; C sc=cla?BC[(d.x*cos(E.ang)+d.y*sin(E.ang))>0]:c; cap(P(z),P(max(0.,z-.022)),(2.1f+1.1f*EE)*fa+.6f,.5f,mix(sc,C{1,.95f,.9f},.30f)*(3.6f*fa)); }
      if(E.type||EE>.12f){ double z2=big?z*2.4:z*1.3; if(z2<.8){F w=z2/.8,I=(1-w)*(1-w)*(big?1.5f:brk?.22f+.30f*EE:cla?.35f+.35f*EE:.05f+.14f*EE);double R=(brk?(big?330:len(E.p)):0)+(big?1100:brk?260+160*EE:cla?200+220*EE:60+170*EE)*(1-pow(1-w,2.5));V sc=scr(brk?V{0,0}:E.p);
        #pragma omp parallel for
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){F r=hypotf(x-sc.x,y-sc.y)/Z,d=(r-R)/(10+50*w);if(fabsf(d)<3)im.at(x,y)=im.at(x,y)+c*(I*expf(-d*d));}}} }
    // balls: coloured body, white-hot core, squash and stretch
    for(int w=0;w<2;w++){ V c=scr(fr.p[w]); double E=fin?1-ss(0,1.8,o):heat(t),q=0; V ax={0,1}; for(size_t i=0;i<NE;i++){auto&e=S.ev[i];double d=T0-tp[i];if(d>=0&&d<.25&&e.type!=1&&(e.type==2||e.who==w)){q=-(.16+.24*E)*exp(-15*d)*cos(d*42);ax={cos(e.ang),sin(e.ang)};}} if(fabs(q)<.02){V v=ball(w,t+.002)-ball(w,t-.002);double L=len(v);if(L>1e-6){ax=v*(1/L);q=min(.22,L/.004/9000);}}
      ax={ax.x*cr-ax.y*sr,ax.x*sr+ax.y*cr}; F R=RB*Z*1.06f,a1=1+q,a2=1/sqrt(1+q); for(int y=max(0.,c.y-R*1.6);y<min((double)H,c.y+R*1.6);y++)for(int x=max(0.,c.x-R*1.6);x<min((double)W,c.x+R*1.6);x++){double dx=x+.5-c.x,dy=y+.5-c.y,u=(dx*ax.x+dy*ax.y)/a1,v=(-dx*ax.y+dy*ax.x)/a2;F d=hypot(u,v),k=cl(R-d+.5f,0.f,1.f),e=min(1.f,d/R);F hx=hypotf(dx+R*.28f,dy+R*.30f)/R;C col=bc[w]*(1.15f+.25f*(F)E)+C{1,1,1}*((1.1f*expf(-hx*hx*16)+1.2f*(F)ss(.80,.92,e))*pw[w]);im.at(x,y)=im.at(x,y)*(1-k)+col*k;} }
    // impact stars
    for(size_t i=0;i<NE;i++){double d=T0-tp[i];if(d<0||d>.13)continue;auto&e=S.ev[i];F EE=heat(e.t),A=(e.type==1?1.2f:e.type==2?.9f+.5f*EE:.40f+.55f*EE)*(F)pow(1-d/.13,1.5),L=(e.type==1?300:e.type==2?230+170*EE:120+170*EE)*(.55f+.45f*A);V p=scr(e.p);double an=i*1.3;
      #pragma omp parallel for
      for(int y=(int)max(0.,p.y-L);y<(int)min((double)H,p.y+L);y++)for(int x=max(0.,p.x-L);x<min((double)W,p.x+L);x++){double dx=x+.5-p.x,dy=y+.5-p.y;F st=0;for(int k=0;k<4;k++){double b=an+k*PI/4,u=dx*cos(b)+dy*sin(b),v=-dx*sin(b)+dy*cos(b),w=1-fabs(u)/(L*(k&1?.55:1));if(w>0)st+=exp(-v*v/(w*w*14+.05))*w;}F g=expf(-(dx*dx+dy*dy)/(L*L*.03f));im.at(x,y)=im.at(x,y)+(e.type==2?C{1,.9f,1}:mix(BC[e.who],C{1,1,1},.45f))*(A*(st*1.5f+g*1.6f));}}
    // text: title, score, calls
    auto pop=[&](double z){return (F)(1+.35*exp(-9*z)*cos(z*22));}; const C wh{1.05f,1.05f,1.08f},tc[2]={{1.25f,.022f,.03f},{.02f,.24f,1.35f}}; F sw=fin?ss(To-1.0,To-.55,o):0,ls=fin?0:ss(tl,tl+.25,t),fy=250;
    if(!fin){blit(im,title,W/2,fy,1,wh,1-ls);if(t>tl)blit(im,last,W/2,fy,pop(t-tl),C{1.7f,1.25f,.2f},ls);}else{blit(im,wins,W/2,fy,pop(o),tc[S.win],1-ss(0,.45,sw));blit(im,title,W/2,fy,1,wh,ss(.55,1,sw));}
    { int sc[2]={0,0};double z[2]={9,9};for(size_t i=0;i<NE;i++){auto&e=S.ev[i];double q=T0-(e.ring==N-1?tpGo:tp[i]);if(e.type==1&&q>=0){sc[e.who]++;z[e.who]=q;}} F bk=fin?ss(To-1.0,To-.1,o):0; for(int w=0;w<2;w++)blit(im,dig[(int)floor(sc[w]*(1-bk)+.5)],W/2+(w?125:-125),392,1.12f*(1+.55f*expf(-8*z[w])*cosf(z[w]*20)),mix(tc[w]*1.05f,C{2.4f,2.4f,2.4f},.8f*expf(-7*z[w])),1); blit(im,colon,W/2,384,1,wh,.8f); }
    { double nz=9,cz=9;int nw=0;for(size_t i=0;i<NE;i++){auto&e=S.ev[i];double q=T0-tp[i];if(q<0||e.type==1)continue;if(e.type==2)cz=q;if(!e.type&&e.ring==N-1&&e.near<26){nz=q;nw=e.who;cz=9;}} F y=1530; F pk=fin?ss(To-.9,To-.4,o):1-ss(3.2,3.7,T0);
      if(nz<.75&&!fin)blit(im,close,W/2,y,pop(nz),tc[nw]*1.1f,1-ss(.55,.75,nz)); else if(cz<.65&&!fin)blit(im,clash,W/2,y,pop(cz)*1.05f,C{1.7f,1.25f,.2f},1-ss(.45,.65,cz)); else blit(im,pick,W/2,y,1,wh,pk); }
    // one inverted impact frame at the escape, in the winner's colour
    if(stop&&T0-tp.back()<.10){ const C ic=BC[S.win]*1.3f+C{.10f,.10f,.10f};
      #pragma omp parallel for
      for(size_t i=0;i<im.d.size();i++){C&q=im.d[i];F k=1-min(1.f,max(q.r,max(q.g,q.b))*1.1f);q=mix(C{.006f,.004f,.01f},ic,k*k);} }
    { double fx=0,rad=0;V c0=scr({0,0}); for(size_t i=0;i<NE;i++)if(S.ev[i].type){auto&e=S.ev[i];bool b=e.type==1&&e.ring==N-1;double d=T0-(b?tpGo:tp[i]);if(d>=0&&d<.45){fx=(b?34:8+11*heat(e.t))*pow(1-d/.45,2);rad=(e.type==1?len(e.p):0)+1500*d;c0=scr(e.type==1?V{0,0}:e.p);}} if(zb>.002||fx>.5){ static Img src; src=im;
      #pragma omp parallel for
      for(int y=0;y<H;y++)for(int x=0;x<W;x++){F dx=x-c0.x,dy=y-c0.y,rr=hypotf(dx,dy)+1e-3f,q=(rr-rad)/60,D=fx*q*expf(-q*q)*2;C sm_{0,0,0};const int K=7;for(int k=0;k<K;k++){F mm=1-zb*(k+h01(x,y,f))/K-D/rr,u=cl((F)(c0.x+dx*mm),0.f,W-1.001f),v=cl((F)(c0.y+dy*mm),0.f,H-1.001f);int i=u,j=v;u-=i;v-=j;sm_=sm_+(src.at(i,j)*(1-u)+src.at(i+1,j)*u)*(1-v)+(src.at(i,j+1)*(1-u)+src.at(i+1,j+1)*u)*v;}im.at(x,y)=sm_*(1.f/K);} } }
    // bloom
    vector<Img> P;P.push_back(down(im));for(int i=0;i<5;i++)P.push_back(down(P.back())); for(int i=5;i>0;i--)upadd(P[i-1],P[i],.85f); upadd(im,P[0],.075f+(fin?.10f*expf(-5*(F)o):0));
    F ca=min(9.,sh*.42);
    #pragma omp parallel for
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){ C c=im.at(x,y); if(ca>.15f){int s=lroundf(ca*(x-W/2)/(W/2.f));c.r=im.at(cl(x+s,0,W-1),y).r;c.b=im.at(cl(x-s,0,W-1),y).b;} F m=max(c.r,max(c.g,c.b)); if(m>1){F k=cl((m-1.3f)*.13f,0.f,.75f);c=mix(c,C{m,m,m},k);} F v[3]={c.r,c.g,c.b};
      for(int k=0;k<3;k++){F q=1-expf(-v[k]*1.25f);q=q<.0031308f?12.92f*q:1.055f*powf(q,1/2.4f)-.055f;F dn=(h01(x+y*W,f,k)+h01(x+y*W,f,k+9)-1);out[(y*W+x)*3+k]=cl(q*255+.5f+dn*.9f,0.f,255.f);} }
    fwrite(out.data(),1,out.size(),stdout);
  } }
