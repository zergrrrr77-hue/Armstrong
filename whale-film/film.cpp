// 별을 건너는 고래 — 전용 오프라인 시네마 렌더러
// 빌드: g++ -O3 -march=native -ffast-math -std=c++20 film.cpp -o film
// 실행: ./film <작업폴더> <출력폴더> <시작프레임> <끝프레임> <간격> <축소배율(1=1920x804)>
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
const F PI=3.14159265f, FPS=24, WS=1.6f;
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
// ---------- 하늘 ----------
const int SW=4096,SH=2048; vector<V> sky; struct Star{V d,c;F tw;}; vector<Star> stars;
V mwN,mwC; // 은하면 법선, 중심 방향
F skyYaw=0,horizonGlow=1,skyDim=1;
void mwCoord(V d,F&b,F&l){b=dot(d,mwN);V e=cross(mwN,mwC);l=atan2f(dot(d,e),dot(d,mwC));}
V mwColor(V d,F*dens=0){ F b,l;mwCoord(d,b,l);V al=cross(mwN,mwC)*sinf(l)*0+d;V p=al*5.2f;V wp={noise(p*.8f),noise(p*.8f+V{5,5,5}),noise(p*.8f+V{9,1,4})};p+=wp*.42f;
 F b2=b+.030f*noise(d*3.1f+V{3,3,3})+.012f*noise(d*9.f);F core=expf(-l*l/.42f),wd=.085f+.085f*core;F g=expf(-powf(fabsf(b2/wd),1.7f)),halo=expf(-fabsf(b2)/.20f);
 F cl1=.55f+1.2f*fbm(p*1.9f,7);F I=g*(.34f+.95f*core)*cl(cl1*1.25f,.10f,2);
 F env=expf(-sq((b2+.012f)/(.050f+.045f*core)));F n1=ridge(p*.9f+V{2,8,1},8),n2=fbm(p*2.6f+V{1,4,2},7);F dust=ss(.20f,.62f,n1*.8f+.55f*n2+.22f*env)*env;
 F dust2=ss(-.02f,.34f,fbm(p*1.7f+V{31,7,3},7))*g*.62f;F att=(1-.95f*dust)*(1-dust2);
 if(dens)*dens=g*att*(.4f+core);
 V warm={1.f,.70f,.44f},blue={.30f,.50f,1.f},c=mix(blue,warm,cl(core*1.2f*expf(-sq(b2/.10f))+.08f));
 V o=c*(I*att*.33f)+V{.05f,.10f,.30f}*(halo*.055f*(.7f+fbm(p*.8f,4)));
 o+=V{.40f,.13f,.07f}*(I*dust*(1-dust)*.30f);
 F hii=ss(.34f,.62f,fbm(p*2.9f+V{11,2,6},6)+.12f)*g*ss(.0f,.4f,cl1);o+=V{1.f,.14f,.30f}*(hii*.20f);
 F teal=ss(.05f,.5f,fbm(d*2.4f+V{4,14,8},5)+.1f);o+=V{.03f,.17f,.22f}*(teal*.045f);
 return o;}
void initSky(string dir){F az=1.13f,el=.36f,ti=.50f;mwC={cosf(el)*cosf(az),sinf(el),cosf(el)*sinf(az)};V rt=norm(cross(mwC,V{0,1,0})),up=cross(rt,mwC);mwN=cross(mwC,up*cosf(ti)-rt*sinf(ti));sky.resize(SW*SH);string f=dir+"/sky.bin";FILE*fp=fopen(f.c_str(),"rb");
 if(fp){size_t r=fread(sky.data(),12,SW*SH,fp);(void)r;fclose(fp);}else{
  #pragma omp parallel for schedule(dynamic,16)
  for(int j=0;j<SH;j++)for(int i=0;i<SW;i++){F th=(j+.5f)/SH*PI,ph=(i+.5f)/SW*2*PI;sky[j*SW+i]=mwColor({sinf(th)*cosf(ph),cosf(th),sinf(th)*sinf(ph)});}
  fp=fopen(f.c_str(),"wb");fwrite(sky.data(),12,SW*SH,fp);fclose(fp);}
 Rng r{77};auto col=[&](F t){return t<.5f?mix(V{1,.62f,.38f},V{1,.95f,.88f},t*2):mix(V{1,.95f,.88f},V{.52f,.70f,1.f},t*2-1);};
 auto add=[&](V d,F mx){F u=r.u();F m=min(.012f*powf(u+1e-6f,-.72f),mx);stars.push_back({d,col(r.u())*m,r.u()*100});};
 for(int i=0;i<70000;i++)add(r.sph(),9);
 for(int n=0;n<330000;){V d=r.sph();F b,l;mwCoord(d,b,l);if(fabsf(b)>.42f)continue;int i=cl((atan2f(d.z,d.x)/(2*PI)+1)*SW,0,2*SW-1);i%=SW;int j=cl(acosf(d.y)/PI*SH,0,SH-1);
   if(r.u()<dot(sky[j*SW+i],V{1,1,1})*2.2f){add(d,1.2f);n++;}}}
V rotY(V d,F a){F c=cosf(a),s=sinf(a);return{c*d.x-s*d.z,d.y,s*d.x+c*d.z};}
V skyBase(V d){F y=fabsf(d.y);V e=rotY(d,-skyYaw);F i=(atan2f(e.z,e.x)/(2*PI)+1)*SW,j=acosf(cl(e.y,-1,1))/PI*SH-.5f;i=fmodf(i+SW-.5f,SW);int a=i,b=cl(floorf(j),0,SH-2);F u=i-a,v=cl(j-b);int a1=(a+1)%SW;a%=SW;
 V c=mix(mix(sky[b*SW+a],sky[b*SW+a1],u),mix(sky[(b+1)*SW+a],sky[(b+1)*SW+a1],u),v);
 F ext=1-.8f*expf(-y*11);if(!horizonGlow)ext=1;
 return c*(ext*skyDim)+(V{.005f,.019f,.031f}*expf(-y*5.f)+V{.035f,.066f,.078f}*expf(-y*20)*.42f)*horizonGlow+V{.0025f,.005f,.011f};}
// ---------- 메시 ----------
struct Mesh{vector<V>q,p,n;vector<int>t,m;void load(string f){FILE*fp=fopen(f.c_str(),"rb");if(!fp){fprintf(stderr,"모델 파일 없음: %s (models.py 먼저 실행)\n",f.c_str());exit(1);}int k[2];size_t r=fread(k,4,2,fp);q.resize(k[0]);t.resize(k[1]*3);m.resize(k[0]);r+=fread(q.data(),12,k[0],fp);r+=fread(t.data(),12,k[1],fp);r+=fread(m.data(),4,k[0],fp);fclose(fp);p=q;n.resize(q.size());}
 void normals(){fill(n.begin(),n.end(),V{});for(size_t i=0;i<t.size();i+=3){V a=p[t[i]],c=cross(p[t[i+1]]-a,p[t[i+2]]-a);for(int k=0;k<3;k++)n[t[i+k]]+=c;}for(auto&v:n)v=norm(v);}};
Mesh whale,boat;
// ---------- 고래 경로/변형 ----------
struct Path{vector<V>P,T;F s0,ds=.25f;V up{0,1,0};template<class A,class B>void make(V o,F a,F b,A pitch,B yaw){s0=a;int n=(b-a)/ds+2,z=-a/ds;P.resize(n);T.resize(n);for(int i=0;i<n;i++){F s=a+i*ds,p=pitch(s),w=yaw(s);T[i]={cosf(p)*cosf(w),sinf(p),cosf(p)*sinf(w)};}P[z]=o;for(int i=z+1;i<n;i++)P[i]=P[i-1]+(T[i-1]+T[i])*(ds/2);for(int i=z-1;i>=0;i--)P[i]=P[i+1]-(T[i+1]+T[i])*(ds/2);}
 void at(F s,V&p,V&t)const{F f=cl((s-s0)/ds,0,P.size()-1.01f);int i=f;f-=i;p=mix(P[i],P[i+1],f);t=norm(mix(T[i],T[i+1],f));}};
struct Pose{const Path*path=0;F u=0,ph=0,amp=.55f,flA=-.25f,flB=.35f,roll=0;V side{0,0,0};F sc=WS;};
V deform(V q,const Pose&P){F az=fabsf(q.z),sg=q.z<0?-1:1;
 if(q.x>-1.6f&&q.x<4&&az>1.f){F w=ss(1.f,2.4f,az);F a=(P.flA+P.flB*sinf(P.ph*.8f+.25f*(az-1)))*w;F y=q.y+.75f,z=az-1.f;q.y=-.75f+y*cosf(a)+z*sinf(a);q.z=sg*(1.f+z*cosf(a)-y*sinf(a));q.x-=.0f;}
 F e=cl((4.f-q.x)/11.5f);e=e*e;F k=.42f,A=P.amp,ar=P.ph+k*q.x;F dy=A*e*sinf(ar)*1.5f,sl=A*e*k*cosf(ar)*1.5f-A*2*sqrtf(e)/11.5f*sinf(ar)*1.5f;
 F x=q.x-sl*q.y,y=q.y+dy;V c,T;P.path->at(P.u+x*P.sc,c,T);V B=norm(cross(T,dot(P.side,P.side)>0?P.side:P.path->up)),N=cross(B,T);
 if(P.roll!=0){F cr=cosf(P.roll),sr=sinf(P.roll);V N2=N*cr+B*sr;B=B*cr-N*sr;N=N2;}
 return c+N*(y*P.sc)+B*(q.z*P.sc);}
// ---------- 카메라 ----------
struct Cam{V o,r,u,f;F fl;int W,H;void look(V p,V t,F vf,F roll,V up={0,1,0}){o=p;f=norm(t-p);r=norm(cross(f,up));u=cross(r,f);F c=cosf(roll),s=sinf(roll);V r2=r*c+u*s;u=u*c-r*s;r=r2;fl=H*.5f/tanf(vf*PI/360);}
 bool proj(V p,F&x,F&y,F&z)const{V d=p-o;return projd(d,x,y,z);}
 bool projd(V d,F&x,F&y,F&z)const{z=dot(d,f);if(z<.12f)return false;x=W*.5f+dot(d,r)/z*fl;y=H*.5f-dot(d,u)/z*fl;return true;}
 V ray(F x,F y)const{return norm(f*fl+r*(x-W*.5f)+u*(H*.5f-y));}} cam;
// ---------- FFT 바다 ----------
typedef complex<F> C;
void fft(C*a,int n,int st){static thread_local C b[1024];for(int i=0,j=0;i<n;i++){b[j]=a[i*st];int m=n>>1;while(m&&(j&m)){j^=m;m>>=1;}j|=m;}
 for(int l=2;l<=n;l<<=1){F an=2*PI/l;C w(cosf(an),sinf(an));for(int i=0;i<n;i+=l){C k(1,0);for(int j=0;j<l/2;j++){C u=b[i+j],q=b[i+j+l/2];C v(q.real()*k.real()-q.imag()*k.imag(),q.real()*k.imag()+q.imag()*k.real());b[i+j]=u+v;b[i+j+l/2]=u-v;k=C(k.real()*w.real()-k.imag()*w.imag(),k.real()*w.imag()+k.imag()*w.real());}}}for(int i=0;i<n;i++)a[i*st]=b[i];}
struct Casc{int N;F L,ang;vector<C>h0;vector<F>h;struct M{int n;vector<V>s;};vector<M>mip;
 void init(int n,F l,F an,F wind,F slope,F kmin,uint32_t sd){N=n;L=l;ang=an;h0.resize(N*N);Rng r{sd};double v=0;F Lw=wind*wind/9.8f;for(int j=0;j<N;j++)for(int i=0;i<N;i++){F kx=2*PI/L*(i<N/2?i:i-N),kz=2*PI/L*(j<N/2?j:j-N),k=sqrtf(kx*kx+kz*kz);C c(0,0);if(k>kmin&&k<PI*N/L*.8f){F P=expf(-1/sq(k*Lw))/(k*k*k*k)*(.15f+sq(kx/k));F a=sqrtf(P);c=C(r.g()*a,r.g()*a);v+=norm(c)*k*k*2;}h0[j*N+i]=c;}F s=slope/sqrt(v);for(auto&c:h0)c*=s;}
 static F norm(C c){return c.real()*c.real()+c.imag()*c.imag();}
 void upd(F t){vector<C>A(N*N),B(N*N);for(int j=0;j<N;j++)for(int i=0;i<N;i++){F kx=2*PI/L*(i<N/2?i:i-N),kz=2*PI/L*(j<N/2?j:j-N),k=sqrtf(kx*kx+kz*kz),w=sqrtf(9.8f*k*(1+k*k*7e-5f))*t;C e(cosf(w),sinf(w));C H=h0[j*N+i]*e+conj(h0[((N-j)%N)*N+(N-i)%N])*conj(e);A[j*N+i]=H;B[j*N+i]=C(0,kx)*H+C(0,1)*C(0,kz)*H;}
  for(auto*X:{&A,&B}){for(int j=0;j<N;j++)fft(&(*X)[j*N],N,1);for(int i=0;i<N;i++)fft(&(*X)[i],N,N);}
  h.resize(N*N);mip.clear();mip.push_back({N,vector<V>(N*N)});for(int i=0;i<N*N;i++){h[i]=A[i].real();F a=B[i].real(),b=B[i].imag();mip[0].s[i]={a,b,a*a+b*b};}
  while(mip.back().n>1){M&p=mip.back();int n=p.n/2;M q{n,vector<V>(n*n)};for(int j=0;j<n;j++)for(int i=0;i<n;i++)q.s[j*n+i]=(p.s[2*j*p.n+2*i]+p.s[2*j*p.n+2*i+1]+p.s[(2*j+1)*p.n+2*i]+p.s[(2*j+1)*p.n+2*i+1])*.25f;mip.push_back(q);}}
 void uv(F x,F z,F&a,F&b)const{F c=cosf(ang),s=sinf(ang);a=(c*x+s*z)/L;b=(-s*x+c*z)/L;a-=floorf(a);b-=floorf(b);}
 F H(F x,F z)const{F a,b;uv(x,z,a,b);a*=N;b*=N;int i=a,j=b;F u=a-i,v=b-j;int m=N-1;i&=m;j&=m;int i1=(i+1)&m,j1=(j+1)&m;return mix(mix(h[j*N+i],h[j*N+i1],u),mix(h[j1*N+i],h[j1*N+i1],u),v);}
 V sm(const M&m,F a,F b)const{a=a*m.n;b=b*m.n;int i=floorf(a),j=floorf(b);F u=a-i,v=b-j;int k=m.n-1;i&=k;j&=k;int i1=(i+1)&k,j1=(j+1)&k;return mix(mix(m.s[j*m.n+i],m.s[j*m.n+i1],u),mix(m.s[j1*m.n+i],m.s[j1*m.n+i1],u),v);}
 V S(F x,F z,F fp)const{F a,b;uv(x,z,a,b);F l=cl(log2f(fp*N/L+1e-6f),0,mip.size()-1.01f);int k=l;V s=mix(sm(mip[k],a,b),sm(mip[k+1],a,b),l-k);F c=cosf(ang),q=sinf(ang);return{c*s.x-q*s.y,q*s.x+c*s.y,max(0.f,s.z-s.x*s.x-s.y*s.y)};}} c1,c2;
F seaAmp=1; F brT=-1; V brC; // 수면 폭발 시각/중심
F breach(F r){if(brT<=-3)return 0;F h=0;if(brT<1.2f)h+=1.5f*ss(-3,0,brT)*(1-ss(0,1.2f,brT))*expf(-sq(r/5.5f));if(brT>0){F R=2.5f+3.1f*brT,A=.75f*expf(-brT*.22f)*ss(0,.7f,brT);F x=r-R;h+=A*expf(-sq(x/(2.f+.35f*brT)))*cosf(x*1.25f)*(x>0?expf(-x*.5f):1);}return h;}
F seaH(F x,F z){F h=(c1.H(x,z)+c2.H(x,z))*seaAmp;if(brT>-3){F r=hypotf(x-brC.x,z-brC.z);if(r<60)h+=breach(r);}return h;}
V seaS(F x,F z,F fp){V a=c1.S(x,z,fp),b=c2.S(x,z,fp);V s={(a.x+b.x)*seaAmp,(a.y+b.y)*seaAmp,(a.z+b.z)*seaAmp*seaAmp};if(brT>-3){F dx=x-brC.x,dz=z-brC.z,r=hypotf(dx,dz)+1e-3f;if(r<60){F g=(breach(r+.1f)-breach(r-.1f))*5;s.x+=g*dx/r;s.y+=g*dz/r;
   F ch=brT>0?.10f*expf(-brT*.12f)*expf(-sq(r/(6+3*brT))):0;s.x+=ch*noise({x*1.6f,z*1.6f,brT*1.5f});s.y+=ch*noise({x*1.6f,z*1.6f+40,brT*1.5f});}}return s;}
// ---------- 조명/재질 ----------
V lampP,lampC,glowP,glowC,keyD=norm({.3f,.8f,.5f}),keyC;F lampI=1,glow=1,T;bool cloudShot=false;F whaleFade=1;
V tealC={.10f,.75f,1.f},violC={.45f,.28f,1.f};
F cellDot(V p,F th,F sz,uint32_t sd,F lod){V i={floorf(p.x),floorf(p.y),floorf(p.z)};uint32_t h=hs((int)i.x*73856093u^(int)i.y*19349663u^(int)i.z*83492791u^sd);if((h&1023)/1023.f>th)return 0;V c={.25f+.5f*((h>>10&255)/255.f),.25f+.5f*((h>>18&255)/255.f),.25f+.5f*((hs(h)&255)/255.f)};F r=len(p-i-c);F s=max(sz,lod);F b=.3f+1.4f*sq((hs(h+7)&255)/255.f);return b*expf(-sq(r/s))*cl(sq(sz/s)*1.4f,0,1);}
V shade(int m,V q,V p,V n,V v,F px){ // px: 화소 크기(모델 단위)
 V L=lampP-p;F ld=len(L);L=L*(1/ld);F ln=dot(n,L);F la=lampI/(.12f+ld*ld);V G=glowP-p;F gd=len(G);G=G*(1/gd);
 V r=v*-1.f+n*(2*dot(n,v));F fr=powf(1-cl(dot(n,v)),4);V amb=mix(V{.004f,.010f,.016f},V{.020f,.032f,.055f},n.y*.5f+.5f);
 if(m==0){
  F y0=-.06f-.55f*powf(cl((6.95f-q.x)/2.9f),1.6f);
  F bl=ss(.05f,-.55f,q.y+.35f*fbm(q*.9f,4)+.25f*ss(-1,-6,q.x));bl*=ss(5.2f,1.f,fabsf(q.z))*.8f+.2f;
  V al=mix(V{.030f,.050f,.080f},V{.30f,.36f,.42f},bl);al=al*(.75f+.7f*fbm(q*3.1f+V{5,1,2},4)+.25f);
  F sc=ridge(q*1.3f+V{1,2,3},3);al+=V{.05f,.06f,.07f}*(.5f*ss(.62f,.85f,sc));
  F mth=expf(-sq((q.y-y0)/.035f))*(q.x>4.05f&&fabsf(q.z)>.2f?1.f:0.f);al=al*(1-.8f*mth);
  V bn=n+V{noise(q*9),noise(q*9+V{7,7,7}),noise(q*9+V{3,9,1})}*(.10f*cl(1-px*6));bn=norm(bn);
  F kd=cl(dot(bn,keyD)*.85f+.15f);V o=al*(keyC*kd*1.1f+amb*2.2f);V h=norm(keyD+v);F sp=powf(cl(dot(bn,h)),70)*1.6f+powf(cl(dot(bn,h)),14)*.16f;o+=keyC*sp*.75f;
  r=v*-1.f+bn*(2*dot(bn,v));V env=skyBase(norm(r));F f2=.03f+.75f*powf(1-cl(dot(bn,v)),3.2f);o+=(env*1.6f+V{.03f,.065f,.11f}*(.35f+.65f*cl(bn.y*.5f+.6f)))*f2;
  if(lampI>0)o+=al*lampC*(la*cl(ln));
  // 피부 속의 은하
  F nb=fbm(q*V{.55f,.9f,.9f}+V{T*.03f,0,0},5),nb2=fbm(q*1.5f+V{9,T*-.05f,3},4);F back=ss(-1.3f,.4f,q.y+.4f*nb)*.85f+.15f;
  V hue=mix(tealC,violC,ss(-.2f,.3f,nb2+.15f*sinf(q.x*.6f)));F neb=ss(-.02f,.42f,nb+.10f)*(.35f+1.2f*ss(-.1f,.4f,nb2));
  F vein=0;{F a=fabsf(fbm(q*V{.7f,1.5f,1.5f}+V{3,8,T*.02f},4));vein=expf(-a/.016f/(1+px*20))*ss(-.15f,.25f,nb2);}
  V em=hue*(neb*.12f*back)+hue*(vein*.38f*back);
  F dt=cellDot(q*3.2f,.42f,.085f,1,px*3.2f*.7f)*1.3f+cellDot(q*6.5f+V{.3f,.1f,.7f},.42f,.10f,2,px*6.5f*.7f)*.65f+cellDot(q*1.5f+V{.5f,.2f,.9f},.40f,.05f,3,px*1.5f*.7f)*3.2f;
  em+=mix(V{.65f,.92f,1.f},hue,.3f)*(dt*(.25f+1.6f*ss(-.12f,.30f,nb))*1.5f*(back*.8f+.2f));
  F edge=ss(3.f,5.6f,fabsf(q.z))+ss(1.4f,2.7f,fabsf(q.z))*(q.x<-6?1.f:0.f);em+=tealC*(edge*.030f);
  F pl=q.y<y0-.15f&&q.x>-.5f?powf(.5f+.5f*cosf(atan2f(fabsf(q.z),-(q.y+.1f))*46+PI),6.f)*ss(.12f,.02f,px):0;em+=tealC*(pl*.10f*ss(-.5f,1.5f,q.x));
  return o+em*glow;}
 V al,em{};F gl=.2f,ex=24;
 switch(m){case 1:{F g=noise({q.x*1.4f,q.y*22,q.z*9});F pk=fabsf(fmodf(q.y*7.5f+20,1.f)-.5f);al=V{.20f,.115f,.062f}*(.8f+.5f*g)*(.45f+.55f*ss(.03f,.12f,.5f-pk));if(q.y>.26f+.3f*powf(cl(fabsf(q.x)/2.05f),2.5f)-.03f)al=V{.42f,.36f,.27f};break;}
  case 2:al=V{.55f,.36f,.06f}*(.9f+.3f*noise(q*14));gl=.1f;break;case 3:al={.62f,.40f,.29f};break;case 4:al=V{.62f,.05f,.045f}*(.75f+.35f*sinf((q.x-q.y)*95));gl=.04f;break;
  case 5:al={.05f,.045f,.04f};gl=.8f;ex=50;break;case 6:return V{1.f,.50f,.16f}*(9*lampI);
  case 7:{V h=norm(keyD+v);F sp=powf(cl(dot(n,h)),300)*4;V env=skyBase(norm(r));return V{.004f,.007f,.012f}+env*(.4f+fr)*2+V{.7f,.9f,1}*sp+tealC*(.25f*glow*fr);}
  case 8:al={.06f,.065f,.09f};break;default:al=V{.60f,.55f,.48f}*(.85f+.25f*sinf(q.y*120));gl=.03f;}
 V o=al*(amb*2.f+keyC*cl(dot(n,keyD)*.8f+.2f)*.55f);
 o+=al*lampC*(la*(cl(ln)*.9f+.1f*cl(ln+.6f)))+lampC*(la*gl*powf(cl(dot(norm(L+v),n)),ex));
 o+=al*glowC*((cl(dot(n,G))*.8f+.2f)/(1+sq(gd/14)));o+=(V{.05f,.09f,.14f}+glowC*(.16f/(1+sq(gd/14))))*(fr*.6f);return o+em;}
// ---------- 래스터 ----------
struct Ras{int W,H;vector<F>z,b1,b2;vector<int>id;void init(int w,int h){W=w;H=h;z.assign(w*h,1e9f);id.assign(w*h,-1);b1.resize(w*h);b2.resize(w*h);}
 // xf: 투영용 월드변환 (반사/굴절)
 template<class X>void draw(const Mesh&m,int base,F s,X xf){static vector<V>P;P.resize(m.p.size());for(size_t i=0;i<m.p.size();i++){F x,y,z;if(cam.proj(xf(m.p[i]),x,y,z))P[i]={x*s,y*s,z};else P[i]={0,0,-1};}
  for(size_t k=0;k<m.t.size();k+=3){V a=P[m.t[k]],b=P[m.t[k+1]],c=P[m.t[k+2]];if(a.z<0||b.z<0||c.z<0)continue;
   int x0=max(0.f,ceilf(min({a.x,b.x,c.x})-.5f)),x1=min(W-1.f,floorf(max({a.x,b.x,c.x})-.5f)),y0=max(0.f,ceilf(min({a.y,b.y,c.y})-.5f)),y1=min(H-1.f,floorf(max({a.y,b.y,c.y})-.5f));if(x0>x1||y0>y1)continue;
   F ar=(b.x-a.x)*(c.y-a.y)-(c.x-a.x)*(b.y-a.y);if(fabsf(ar)<1e-9f)continue;F ia=1/ar;F za=1/a.z,zb=1/b.z,zc=1/c.z;
   for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){F px=x+.5f,py=y+.5f;F v=((px-a.x)*(c.y-a.y)-(c.x-a.x)*(py-a.y))*ia,w=((b.x-a.x)*(py-a.y)-(px-a.x)*(b.y-a.y))*ia;if(v<-1e-5f||w<-1e-5f||v+w>1.00001f)continue;F iz=za+(zb-za)*v+(zc-za)*w,z=1/iz;int i=y*W+x;if(z<this->z[i]){this->z[i]=z;id[i]=base+k/3;b1[i]=v*zb*z;b2[i]=w*zc*z;}}}}};
Ras ras;const int BB=1<<28;
bool hit(int i,V&q,V&p,V&n,int&mt){int id=ras.id[i];if(id<0)return false;const Mesh&m=id>=BB?boat:whale;int k=(id>=BB?id-BB:id)*3;F b=ras.b1[i],c=ras.b2[i],a=1-b-c;int A=m.t[k],B=m.t[k+1],D=m.t[k+2];q=m.q[A]*a+m.q[B]*b+m.q[D]*c;p=m.p[A]*a+m.p[B]*b+m.p[D]*c;n=norm(m.n[A]*a+m.n[B]*b+m.n[D]*c);mt=m.m[A];return true;}
// ---------- 입자 ----------
void splat(Img&im,F x,F y,F s,V c,const vector<F>*zb=0,F z=0){if(!(x>-20&&y>-20&&x<im.w+20&&y<im.h+20))return;s=max(s,.55f);int R=min(24,(int)ceilf(s*2.4f));if(zb){int i=x,j=y;if(i>=0&&j>=0&&i<im.w&&j<im.h&&(*zb)[j*im.w+i]<z)return;}F k=-1/(2*s*s),nm=1/(2*PI*s*s);int x0=max(0,(int)floorf(x)-R),x1=min(im.w-1,(int)floorf(x)+R),y0=max(0,(int)floorf(y)-R),y1=min(im.h-1,(int)floorf(y)+R);F ex[64];for(int i=x0;i<=x1;i++)ex[i-x0]=expf(k*sq(i+.5f-x));for(int j=y0;j<=y1;j++){F e=expf(k*sq(j+.5f-y))*nm;V cc=c*e;for(int i=x0;i<=x1;i++)im.d[j*im.w+i]+=cc*ex[i-x0];}}
struct Drop{V p,v;F t0,b,g;V c;};vector<Drop>drops;struct Mote{V q;F ph,life,b;V dr;};vector<Mote>motes;
Path pB,pU,pS,pF,pA; const F TB=30.f;
Pose breachPose(F t){Pose P;P.path=&pB;F k=max(0.f,t-TB);P.u=-11.5f+(t<TB?(t-TB)*3.f:6.6f*k-.17f*k*k);P.ph=t*1.1f;P.amp=.5f;P.flA=-.15f+.6f*ss(1.5f,5,k);P.flB=.18f;P.roll=-.25f-.55f*ss(1,8,k);P.side={0,1,0};return P;}
void initParticles(){Rng r{5};brC={0,0,32};
 for(int i=0;i<520000;i++){V q=whale.q[(int)(r.u()*.9999f*whale.q.size())];F a=TB-1,b=TB+9;if(deform(q,breachPose(b)).y<0)continue;for(int k=0;k<16;k++){F m=(a+b)/2;(deform(q,breachPose(m)).y>0?b:a)=m;}
  bool shed=r.u()<.72f;F tb=b+(shed?-logf(r.u()+1e-6f)*1.1f:0);if(tb>TB+9.5f)continue;Pose P=breachPose(tb),P2=breachPose(tb+.03f);V p=deform(q,P),vel=(deform(q,P2)-p)*(1/.03f);V c,Tn;P.path->at(P.u+q.x*WS,c,Tn);V out=norm((p-c)-Tn*dot(p-c,Tn));F nz=noise(q*2.3f+V{0,0,tb*.8f}),n2=noise(q*6.f+V{0,tb,0});
  V v=vel*(shed?.55f+.3f*r.u():.5f+.5f*r.u())+out*((shed?.35f:1.4f)*(1+2.2f*max(0.f,nz)*2)*(.5f+r.u()))+r.sph()*(.22f+.4f*r.u())+V{0,n2*1.2f,0};
  drops.push_back({p,v,tb,.35f+1.8f*powf(r.u(),6)*3,1.9f,{}});}
 for(int i=0;i<620000;i++){F tb=TB-.05f+2.9f*powf(r.u(),1.7f);F a=r.u()*2*PI;F f=tb*.6f;F jet=.7f*noise({cosf(a)*3.f+4,sinf(a)*3.f,f})+.9f*noise({cosf(a)*8,sinf(a)*8,f*2});jet=cl(.55f+1.1f*jet,.08f,1.5f);F e=powf(r.u(),.55f);F fade=1-.6f*ss(TB,TB+2.9f,tb);
  F up=(2.2f+6.2f*jet)*e*fade,ou=(.7f+1.9f*jet)*(.5f+.7f*r.u())*fade;F R=2.f+.8f*r.u()+(tb-TB)*.4f;V p=brC+V{cosf(a)*R*1.35f,.1f,sinf(a)*R};drops.push_back({p,V{cosf(a)*ou,up,sinf(a)*ou}+r.sph()*.32f,tb,.30f+2.f*powf(r.u(),7)*3,1.9f,{}});}
 for(auto&d:drops)d.c=mix(V{.50f,.78f,1.f},V{.92f,.96f,1.f},r.u())*d.b;
 for(int i=0;i<420000;i++){V q=whale.q[(int)(r.u()*.9999f*whale.q.size())];motes.push_back({q,r.u(),4.f+7*r.u(),.3f+4*powf(r.u(),6),r.sph()*powf(r.u(),.6f)});}}
// ---------- 구름 ----------
const int CN=96;vector<F>ctex;void initCloud(){ctex.resize(CN*CN*CN);for(int k=0;k<CN;k++)for(int j=0;j<CN;j++)for(int i=0;i<CN;i++){V p={(F)i/CN,(F)j/CN,(F)k/CN};F s=0,a=.5f;int f=4;for(int o=0;o<4;o++){s+=a*noise(p*(F)f+V{.37f,.11f,.71f},f);f*=2;a*=.52f;}ctex[(k*CN+j)*CN+i]=s;}}
F ctx(V p){p=p*(F)CN;int i=floorf(p.x),j=floorf(p.y),k=floorf(p.z);F u=p.x-i,v=p.y-j,w=p.z-k;auto g=[&](int a,int b,int c){return ctex[(((c%CN+CN)%CN)*CN+((b%CN+CN)%CN))*CN+((a%CN+CN)%CN)];};return mix(mix(mix(g(i,j,k),g(i+1,j,k),u),mix(g(i,j+1,k),g(i+1,j+1,k),u),v),mix(mix(g(i,j,k+1),g(i+1,j,k+1),u),mix(g(i,j+1,k+1),g(i+1,j+1,k+1),u),v),w);}
const F CT=-5,CBm=-46;
F cloudD(V p,bool det){if(p.y>CT||p.y<CBm)return 0;F h=(p.y-CBm)/(CT-CBm);V q={p.x+T*1.2f,p.y,p.z};F b=ctx(q*(1/330.f))*1.1f+.95f*ctx(q*(1/120.f)+V{.3f,.6f,.1f});F d=b+.42f-1.35f*h*h;if(d<-.12f)return 0;if(det)d+=.42f*ctx(q*(1/42.f)+V{0,T*.004f,0})+.20f*ctx(q*(1/15.f))+.09f*ctx(q*(1/6.f));return cl(d*1.6f)*.16f;}
// ---------- 장면 ----------
struct Scene{bool wh=false,bt=true,sea=true,uw=false,spray=false,trail=false;Pose P;F ex=1,fr0=.025f,uwY=.75f,Dobj=6,constel=0,bYaw=0,t0=0;}sc;
F ez(F t){return t*t*(3-2*t);}
void setup(F t){sc=Scene{};T=t;horizonGlow=1;keyC={.10f,.16f,.26f};keyD=norm({-.4f,.75f,.5f});glow=1;cloudShot=false;brT=-9;seaAmp=1;whaleFade=1;skyYaw=0;skyDim=t>50?1-.45f*ss(54,57.5f,t):t<10?1-.3f*ss(2.8f,4.8f,t)*(1-ss(8,9.6f,t)):1;
 lampC={1.f,.50f,.17f};lampI=.95f+.05f*sinf(t*7.3f)*sinf(t*3.1f)+.04f*noise({t*5,0,0});glowP={0,-1000,0};glowC={};
 V up{0,1,0};
 if(t<10){F k=ez(t/10*.5f+.0f)*2;cam.look(mix(V{-13,2.3f,-30},V{-6.5f,1.35f,-15},k),mix(V{-1,8.6f,0},V{.0f,3.6f,0},ss(0,1,t/10)),40,0);skyYaw=.06f;}
 else if(t<16.667f){F k=(t-10)/6.667f;cam.look(mix(V{-4.6f,1.75f,-2.3f},V{-3.4f,1.62f,-1.6f},ez(k)),mix(V{4,1.35f,1.2f},V{5,1.0f,1.6f},ez(k)),42,0);skyYaw=-.62f;
   sc.wh=true;sc.uw=true;sc.P.path=&pA;sc.P.u=-52+31*k;sc.P.ph=t*1.3f;glow=1.25f*ss(11.6f,15.5f,t);sc.uwY=.34f;sc.trail=true;}
 else if(t<26.667f){F k=(t-16.667f)/10;V c=mix(V{0,15,0},V{0,35,0},ez(cl(k*1.05f)));cam.look(c,{0,0,0},46,-.10f+.16f*k,{0,0,1});skyYaw=.4f;sc.wh=sc.uw=sc.trail=true;sc.P.path=&pU;sc.P.u=-31+59*k;sc.P.ph=t*1.35f;sc.P.amp=.6f;sc.P.flA=-.1f;sc.P.flB=.28f;glow=1.05f;sc.uwY=.78f;sc.fr0=.035f;sc.bYaw=.62f;}
 else if(t<30){F k=(t-26.667f)/3.333f;cam.look(mix(V{5.2f,.95f,-3.6f},V{4.7f,.85f,-3.2f},k),mix(V{-.4f,1.45f,2.6f},V{-.2f,1.5f,3.4f},k),38,0);skyYaw=1.0f;brT=t-TB;glow=0;sc.bYaw=1.35f;}
 else if(t<40){F k=t-30;V tg=mix(V{-1,6.4f,32},V{6,21.f,32},ss(.6f,9.f,k));F sh=.10f*expf(-k*1.1f);cam.look(mix(V{-3.6f,1.9f,-15.5f},V{-1.0f,2.3f,-12.5f},ss(0,10,k)),tg+V{sh*sinf(t*31),sh*sinf(t*37),0},mix(30,40,ss(0,8.5f,k)),0);skyYaw=.42f;sc.wh=true;sc.P=breachPose(t);brT=k;glow=1.5f;sc.spray=true;sc.Dobj=16;sc.bYaw=1.35f;keyC={.16f,.24f,.36f};keyD=norm({-.55f,.6f,-.45f});}
 else if(t<50){F k=(t-40)/10;sc.bt=sc.sea=false;sc.wh=true;sc.trail=true;cloudShot=true;horizonGlow=.55f;sc.P.path=&pS;sc.P.u=(t-40)*5;sc.P.ph=t*1.15f;sc.P.amp=.55f;sc.P.flA=.05f;sc.P.flB=.42f;sc.P.roll=.10f*sinf(t*.5f);glow=1.1f;V c,tt;pS.at(sc.P.u,c,tt);
   F a=mix(-1.02f,-2.30f,ss(.12f,1,k)),d=mix(8.6f,28,powf(ss(.0f,1.05f,k),1.35f));V h=c+V{mix(4.6f,.5f,ss(.1f,.8f,k)),mix(-.3f,1.6f,k),mix(-1.6f,0,ss(0,.6f,k))};
   cam.look(h+V{cosf(a)*d,mix(.6f,1.5f,ss(0,1,k))-mix(0,3.0f,ss(.3f,1,k)),sinf(a)*d},h+V{0,mix(0,3.6f,ss(.25f,1,k)),0},mix(38,47,k),mix(.05f,-.03f,k));skyYaw=-.22f;keyC={.10f,.16f,.26f};keyD=norm({-.3f,.85f,-.25f});}
 else{F k=(t-50)/14;cam.look(mix(V{-5.2f,1.2f,-7.6f},V{-6.2f,1.35f,-9.4f},ez(cl(k))),mix(V{2.6f,5.2f,10},V{2.2f,5.6f,10},k),47,0);skyYaw=-.02f;sc.wh=true;sc.P.sc=2.7f;sc.P.path=&pF;F s=t-50;sc.P.u=-20+5.2f*s-.24f*s*s*(s<10.8f)-(s>=10.8f?(.24f*116.64f+5.2f*(s-10.8f)-0):0);sc.P.ph=t*1.1f*(1)-0;sc.P.amp=.5f;glow=1.5f*(1-ss(54.5f,58,t));whaleFade=1-ss(54.8f,58.2f,t);sc.constel=ss(53.8f,56.5f,t);sc.trail=t<60;sc.bYaw=.85f;keyC={.12f,.18f,.28f};
   if(t>55){F f=min(t-55,4.f);sc.P.ph=55*1.1f+1.1f*(f-f*f/8);}}
 if(t>62)lampI*=1-ss(62.0f,63.3f,t);
}
vector<vector<F>> titles;int TW=1920,TH=804;
int main(int ac,char**av){if(ac<7){puts("film 작업폴더 출력폴더 시작 끝 간격 축소배율");return 1;}string wd=av[1],od=av[2];int f0=atoi(av[3]),f1=atoi(av[4]),st=atoi(av[5]);F dv=atof(av[6]);
 int W=1920/dv,H=804/dv;W&=~1;H&=~1;F S=(F)W/1920;cam.W=W;cam.H=H;
 initSky(wd);if(f0<0)return 0;whale.load(wd+"/whale.bin");boat.load(wd+"/boat.bin");for(int i=0;i<3;i++){vector<F>v(TW*TH);FILE*fp=fopen((wd+"/title"+to_string(i)+".bin").c_str(),"rb");if(fp){size_t r=fread(v.data(),4,TW*TH,fp);(void)r;fclose(fp);}titles.push_back(v);}
 pA.make({6,-5.5f,5},-90,60,[](F s){return 0.f;},[](F s){return PI*1.0f+.12f+.003f*s;});
 pU.make({1.5f,-6.2f,.5f},-70,70,[](F s){return .0f;},[](F s){return .10f+.0075f*s;});
 pB.make({0,0,32},-60,70,[](F s){return s<0?1.22f:1.22f-.0135f*s;},[](F s){return .05f-.002f*s;});
 pS.make({0,3,0},-70,110,[](F s){return .10f*sinf(s*.06f+.6f);},[](F s){return .003f*s;});
 pF.make({22,41,82},-90,120,[](F s){return .20f+.004f*s;},[](F s){return .15f+.0f*s;});
 initParticles();initCloud();c1.init(256,83,.3f,6,.036f,.05f,1);c2.init(256,11.7f,1.1f,6,.052f,2.2f,2);
 Img im,mir,mob,uw,soft;Pyr pm,po,pu;vector<F>zb;
 for(int fr=f0;fr<f1;fr+=st){F t=fr/FPS;setup(t);c1.upd(t*.9f);c2.upd(t*.9f);
  // --- 자세
  if(sc.wh){for(size_t i=0;i<whale.q.size();i++)whale.p[i]=deform(whale.q[i],sc.P);whale.normals();V c,tt;sc.P.path->at(sc.P.u,c,tt);glowP=c;glowC=V{.10f,.50f,.75f}*glow*1.3f;}
  if(sc.bt){F bh=c1.H(0,0)*seaAmp;V s=c1.S(0,0,2.5f)*seaAmp*1.6f;F rk=.035f*sinf(t*1.7f)*(brT>1.5f?1+3*expf(-sq((brT-5.5f)/2.5f)):1);if(brT>1.5f)bh+=.35f*sinf((brT-3)*2.2f)*expf(-sq((brT-6)/2.6f));V n=norm({-s.x,1,-s.y});F cy=cosf(sc.bYaw),sy=sinf(sc.bYaw);V X=norm(V{cy,0,sy}-n*(n.x*cy+n.z*sy)),Z=cross(X,n);F cr=cosf(rk),sr=sinf(rk);V n2=n*cr+Z*sr;Z=Z*cr-n*sr;n=n2;auto xf=[&](V q){return V{0,bh+.02f,0}+X*q.x+n*q.y+Z*q.z;};
   for(size_t i=0;i<boat.q.size();i++){V q=boat.q[i];int m=boat.m[i];if(m==4&&q.x<-.44f){F e=(-.44f-q.x);q.z+=e*.5f*sinf(t*4+q.x*9);q.y+=e*.35f*sinf(t*5.1f+q.x*7);}boat.p[i]=xf(q);}boat.normals();lampP=xf({2.1f,1.3f,0});}else lampI=0;
  auto surf=[&](F x,F z){return seaH(x,z);};
  auto depthSplat=[&](Img&I,V p,F size,V c,const vector<F>*z){F x,y,zz;if(!cam.proj(p,x,y,zz))return;F s=size*cam.fl/zz;F area=sq(cam.fl/zz);splat(I,x,y,s,c*area,z,zz);};
  // --- 하늘+별
  auto drawSky=[&](Img&I,bool mr){for(int j=0;j<H;j++)for(int i=0;i<W;i++){V d=cam.ray(i+.5f,j+.5f);if(mr)d.y=-d.y;V c{};if(d.y>-.03f||cloudShot)c=skyBase(d);I.d[j*W+i]=c;}
   for(auto&s:stars){V d=rotY(s.d,skyYaw);if(d.y<0&&!cloudShot)continue;V e=d;if(mr)e.y=-e.y;F x,y,z;if(!cam.projd(e,x,y,z)||x<-3||y<-3||x>W+3||y>H+3)continue;F b=s.c.y+s.c.x;F ex=horizonGlow?1-.93f*expf(-max(d.y,0.f)*9):1;F tw=1+.35f*sinf(t*(3+fmodf(s.tw,3))+s.tw*7)*(1-.5f*d.y);splat(I,x,y,(.62f+min(.5f,b*.10f))*max(S,.6f),s.c*(ex*tw*2.3f*S*S*(mr?1.6f:1)));}};
  im.init(W,H);drawSky(im,false);zb.assign(W*H,1e9f);
  // --- 별자리
  auto constel=[&](Img&I,bool mr){if(sc.constel<=0)return;static const V K[]={{7,-.15f,0},{5.6f,.55f,0},{3.4f,1.1f,0},{.8f,1.2f,0},{-1.9f,1.35f,0},{-4.4f,.5f,0},{-6.7f,.08f,0},{-7.9f,.15f,2.6f},{-7.9f,.15f,-2.6f},{-3.6f,-.7f,0},{-.2f,-1.5f,0},{2.6f,-1.75f,0},{5.2f,-1.35f,0},{2.4f,-.8f,1.2f},{.6f,-1.6f,4.9f},{3.95f,-.42f,1.2f}};
   static const int E[][2]={{0,1},{1,2},{2,3},{3,4},{4,5},{5,6},{6,7},{6,8},{6,9},{9,10},{10,11},{11,12},{12,0},{11,13},{13,14},{13,15},{15,0}};V P[16];F x[16],y[16],z[16];for(int i=0;i<16;i++){Pose p=sc.P;P[i]=deform(K[i],p);if(mr)P[i].y=-P[i].y;cam.proj(P[i],x[i],y[i],z[i]);}
   F fd=1-ss(62.2f,63.6f,t);for(int i=0;i<16;i++){F b=ss(0,.35f,sc.constel-i*.035f)*(1+.25f*sinf(t*3+i*2.f))*fd;F k=i==15?2.2f:(i%3==0?1.7f:1);splat(I,x[i],y[i],1.25f*S,V{.75f,.92f,1}*(44*b*k*S*S));splat(I,x[i],y[i],5*S,V{.25f,.6f,1}*(44*b*k*S*S));}
   for(int i=0;i<17;i++){F g=ss(0,.45f,sc.constel-.2f-i*.03f)*fd;int a=E[i][0],b=E[i][1];F L=hypotf(x[a]-x[b],y[a]-y[b]);int n=L/(.9f*S);for(int k=0;k<n;k++){F u=(k+.5f)/n;if(u>g||u*L<7*S||(1-u)*L<7*S)continue;splat(I,mix(x[a],x[b],u),mix(y[a],y[b],u),.6f*S,V{.40f,.72f,1.f}*(.62f*fd*S));}}};
  constel(im,false);
  F uwAbs=1;
  auto uwXf=[&](V p){return p.y<0?V{p.x,p.y*sc.uwY,p.z}:p;};
  auto uwTint=[&](V p,V c){F dc=max(.0f,-p.y);V d=norm(p-cam.o);F path=dc/max(.45f,fabsf(d.y))*uwAbs;return V{c.x*expf(-path*.34f),c.y*expf(-path*.075f),c.z*expf(-path*.05f)};};
  // --- 잔광 입자
  auto trail=[&](auto fn){if(!sc.trail)return;for(auto&m:motes){F c=t/m.life+m.ph;F age=(c-floorf(c))*m.life;Pose P=sc.P;F spd=cloudShot?5:5.9f;P.u-=age*spd;P.ph-=age*1.2f;V p=deform(m.q,P);F e=age/m.life;p+=m.dr*(age*.42f)+V{noise(p*.25f),noise(p*.25f+V{9,0,0}),noise(p*.25f+V{0,9,0})}*(age*.55f);F b=m.b*ss(.04f,.26f,e)*(1-e)*(1-e);fn(p,mix(tealC,V{.7f,.85f,1.f},m.ph)*b);}};
  // --- 반사 버퍼, 수중 버퍼
  if(sc.sea){mir.init(W,H);drawSky(mir,true);constel(mir,true);pm.build(mir,7);mob.init(W,H,true);ras.init(W,H);auto fl=[](V p){return V{p.x,-p.y,p.z};};if(sc.bt)ras.draw(boat,BB,1,fl);if(sc.wh&&!sc.uw)ras.draw(whale,0,1,fl);
   for(int i=0;i<W*H;i++){V q,p,n;int m;if(!hit(i,q,p,n,m)||p.y<-.05f)continue;V ce=cam.o;ce.y=-ce.y;F fd=m==0||m==7?whaleFade:1;mob.d[i]=shade(m,q,p,n,norm(ce-p),ras.z[i]/cam.fl/WS)*fd;mob.a[i]=fd;}
   if(sc.spray)for(auto&d:drops){F a=t-d.t0;if(a<0)continue;V p=d.p+d.v*a;p.y-=.5f*d.g*a*a;if(p.y<0)continue;p.y=-p.y;depthSplat(mob,p,.03f,d.c*.00005f,0);}
   if(sc.bt){V p=lampP;p.y=-p.y;depthSplat(mob,p,.16f,lampC*(.16f*lampI),0);}
   po.build(mob,7);
   uw.init(W,H);if(sc.uw){ras.init(W,H);ras.draw(whale,0,1,uwXf);for(int i=0;i<W*H;i++){V q,p,n;int m;if(!hit(i,q,p,n,m)||p.y>0)continue;uw.d[i]=uwTint(p,shade(m,q,p,n,norm(cam.o-p),ras.z[i]/cam.fl/WS));}
     trail([&](V p,V c){if(p.y>-.3f)p.y=-.3f;depthSplat(uw,uwXf(p),.02f,uwTint(p,c*(.00034f*glow*ss(1.2f,4.f,len(p-glowP)*.35f))),0);});
     for(int k=0;k<60;k++){V q={7-14*(k+.5f)/60,0,0};V p=deform(q,sc.P);depthSplat(uw,uwXf(p),2.0f,V{.0f,.35f,.55f}*(.022f*glow),0);}}
   if(brT>-3&&brT<4){F g=ss(-3,0,brT)*(1-ss(1,4,brT));for(int k=0;k<40;k++){F a=k*2.4f,r=sqrtf(k/40.f)*7;V p=brC+V{cosf(a)*r,-.5f,sinf(a)*r};depthSplat(uw,p,1.8f,V{.06f,.6f,.85f}*(g*(brT>0?.35f:.7f)),0);}}
   pu.build(uw,7);
   // --- 바다 셰이딩
   static const F jx[4]={.125f,.625f,.375f,.875f},jy[4]={.375f,.125f,.875f,.625f};
   for(int j=0;j<H;j++)for(int i=0;i<W;i++){V acc{};F cov=0;F zmin=1e9f;for(int s=0;s<4;s++){V d=cam.ray(i+jx[s],j+jy[s]);if(d.y>-.0008f)continue;F tt=max(0.f,(cam.o.y-1.6f)/-d.y);if(tt>260)tt=cam.o.y/-d.y;else for(int k=0;k<14;k++){V p=cam.o+d*tt;F g=p.y-seaH(p.x,p.z);tt+=g/(.13f-d.y);if(fabsf(g)<.004f)break;}
     if(tt<0||tt>9000)continue;V p=cam.o+d*tt;F pw=tt/cam.fl;F fp=pw/sqrtf(max(-d.y,.02f));V sl=seaS(p.x,p.z,fp*.8f);
     // 경사면의 가시성 보정
     V n=norm({-sl.x,1,-sl.y});F nv=-dot(d,n);if(nv<.02f){n=norm(n+d*-(.03f-nv));nv=max(.02f,-dot(d,n));}
     F F0=.02f+.98f*powf(1-nv,5);F fr=F0/(1+2.5f*sqrtf(sl.z)*0+0);fr=fr+sc.fr0;
     F sig=sqrtf(sl.z+1e-7f);V refl{};V hx=norm({d.x,0,d.z});
     for(int q=-1;q<=1;q++){V n2=q?norm(n+hx*(q*sig*.9f)):n;V r=d+n2*(-2*dot(d,n2));if(r.y<.004f)r.y=.004f+.3f*(.004f-r.y);V m=norm({r.x,-r.y,r.z});F lod=log2f(max(1.f,sig*cam.fl*.9f));F w=q?.27f:.46f;V c;F x,y,z;V sk;
       if(cam.projd(m,x,y,z)&&x>0&&x<W&&y>0&&y<H){sk=pm.s(x,y,lod);}else{V r2=norm(r);sk=skyBase(r2);}
       V ob{};F oa=0;if(cam.proj(p+m*sc.Dobj,x,y,z)&&x>0&&x<W&&y>0&&y<H)ob=po.s(x,y,max(0.f,lod-.7f),&oa);refl+=(sk*(1-oa)+ob)*w;}
     V deep=V{.0008f,.0050f,.0085f};F gx=0,gy=0;F x,y,z;V under{};if(cam.proj(p+V{-sl.x,0,-sl.y}*1.5f,x,y,z)){under=pu.s(x,y,.3f)+pu.s(x,y,4.f)*.22f+pu.s(x,y,5.6f)*.30f;}
     V body=deep+under;if(lampI>0){V L=lampP-p;F ld=dot(L,L);body+=V{.06f,.05f,.022f}*(lampI*cl(L.y/sqrtf(ld))/(.6f+ld))*1.6f;}
     if(!sc.uw&&sc.wh&&glow>0){F r2=dot(glowP-p,glowP-p);body+=V{.01f,.10f,.15f}*(whaleFade*glow*.30f/(1+r2/160));}
     V c=refl*fr+body*(1-fr);
     if(brT>0){F r=hypotf(p.x-brC.x,p.z-brC.z);if(r<45){F R=2.5f+3.1f*brT;F fo=ss(R+1.8f,R-2.f,r)*ss(0,1.2f,brT)*expf(-brT*.16f);F nn=fbm({p.x*.8f,p.z*.8f,brT*.35f},5)+.25f*noise({p.x*4,p.z*4,brT});F fm=ss(.02f,.34f,nn+.18f*expf(-sq((r-R)/1.6f))-.06f+.12f*expf(-r*.12f))*fo;c=mix(c,V{.07f,.13f,.175f}+glowC*(.05f/(1+sq(r/9))),fm*.7f);}}
     F hz=1-expf(-tt/1500);c=mix(c,skyBase({d.x,.004f,d.z}),hz);acc+=c;cov+=1;zmin=min(zmin,tt*dot(d,cam.f));}
    if(cov>0){int k=j*W+i;im.d[k]=im.d[k]*(1-cov/4)+acc*.25f;zb[k]=zmin;}}}
  // --- 직접 보이는 물체 (2x2 SSAA)
  if(sc.bt||(sc.wh&&!sc.uw)){ras.init(W*2,H*2);auto id=[](V p){return p;};if(sc.bt)ras.draw(boat,BB,2,id);if(sc.wh&&!sc.uw&&whaleFade>0)ras.draw(whale,0,2,id);
   for(int j=0;j<H;j++)for(int i=0;i<W;i++){V a{};F c=0,z=1e9f;for(int s=0;s<4;s++){int k=(2*j+(s>>1))*2*W+2*i+(s&1);V q,p,n;int m;if(!hit(k,q,p,n,m))continue;bool inner=m!=0&&m!=7&&(n.y>.35f||n.x*p.x+n.z*p.z<0);if(sc.sea&&!inner&&p.y<4&&p.y<surf(p.x,p.z))continue;V v=norm(cam.o-p);if(dot(n,v)<0)n=norm(n-v*(dot(n,v)*1.02f));F al=m==0||m==7?whaleFade:1;V cc=shade(m,q,p,n,v,ras.z[k]/cam.fl/WS);if(sc.constel>0||t>50)if(m==0)cc=cc*1.25f;a+=cc*al;c+=al;if(al>.5f)z=min(z,ras.z[k]);}
    if(c>0){int k=j*W+i;im.d[k]=im.d[k]*(1-c/4)+a*.25f;zb[k]=min(zb[k],z);}}}
  if(sc.wh&&!sc.uw&&whaleFade>0){ // 몸을 감싸는 부드러운 빛
   for(int k=0;k<50;k++){V p=deform({7-14*(k+.5f)/50,0,0},sc.P);if(sc.sea&&p.y<0)continue;F x,y,z;if(cam.proj(p,x,y,z)){F s=3.0f*cam.fl/z;int R=1;(void)R;if(s<10)splat(im,x,y,s,V{.05f,.42f,.7f}*(.10f*glow*whaleFade*sq(cam.fl/z)));}}}
  // --- 구름 바다
  if(cloudShot){int w=W/2,h=H/2;Img ci;ci.init(w,h,true);Rng r{(uint32_t)fr*7919u};for(int j=0;j<h;j++)for(int i=0;i<w;i++){V d=cam.ray(2*i+1,2*j+1);F zl=min({zb[2*j*W+2*i],zb[2*j*W+2*i+1],zb[(2*j+1)*W+2*i],zb[(2*j+1)*W+2*i+1]});F tm=zl>1e8f?900:zl/dot(d,cam.f);F a,b;if(cam.o.y>CT){if(d.y>-.002f){ci.a[j*w+i]=1;continue;}a=(CT-cam.o.y)/d.y;b=min(tm,(CBm-cam.o.y)/d.y);}else{a=0;b=min(tm,d.y>0?(CT-cam.o.y)/d.y:900.f);}
     b=min(b,900.f);F tr=1;V c{};F ign=fmodf(52.9829189f*fmodf(.06711056f*i+.00583715f*j+(fr%16)*.618f,1.f),1.f);F tt=a;F stp=max(.8f,a*.020f);tt+=stp*ign;for(int k=0;k<72&&tt<b&&tr>.02f;k++){V p=cam.o+d*tt;F de=cloudD(p,tt<260);if(de>.001f){F sh=cloudD(p+keyD*4.f,true)*9+cloudD(p+keyD*12.f,true)*18+cloudD(p+keyD*26.f,false)*24;F li=expf(-sh*1.1f)+.25f*expf(-sh*.25f);F hh=cl((p.y-CBm)/(CT-CBm));V G=glowP-p;F g2=dot(G,G);V s=keyC*(li*.62f)+V{.003f,.007f,.018f}*(.1f+1.1f*hh*hh)+glowC*(.30f*exp(-sh*.12f)/(1+g2/80));s=mix(s,V{.012f,.026f,.042f},1-expf(-tt/420));F e=1-expf(-de*stp);c+=s*(tr*e);tr*=1-e;}tt+=stp;stp=max(.8f,tt*.022f);}
     ci.d[j*w+i]=c;ci.a[j*w+i]=tr;}
   // 디더 정리용 3x3
   Img b=ci;for(int j=1;j<h-1;j++)for(int i=1;i<w-1;i++){V s{};F a=0,wt=0;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){F w2=(2-abs(x))*(2-abs(y));if(fabsf(ci.a[(j+y)*w+i+x]-ci.a[j*w+i])>.35f)w2*=.05f;s+=ci.d[(j+y)*w+i+x]*w2;a+=ci.a[(j+y)*w+i+x]*w2;wt+=w2;}b.d[j*w+i]=s*(1/wt);b.a[j*w+i]=a/wt;}
   for(int j=0;j<H;j++)for(int i=0;i<W;i++){F x=(i+.5f)*.5f,y=(j+.5f)*.5f;im.d[j*W+i]=im.d[j*W+i]*b.bila(x,y)+b.bil(x,y);}}
  // --- 공중 입자
  if(sc.trail&&!sc.uw)trail([&](V p,V c){F fd=t>50?whaleFade:1;if(fd<=0)return;F x,y,z;if(!cam.proj(p,x,y,z)||z<1.2f)return;F s=.012f*cam.fl/z;F foc=len(glowP-cam.o);F coc=cl(fabsf(1/z-1/foc)*26*S,0,9*S);F a=min(sq(cam.fl/z)*.00011f,1.0f*S*S);splat(im,x,y,max(s,coc),c*(a*glow*fd*(t>50?2.6f:1.f)),&zb,z-.3f);});
  if(sc.spray){for(auto&d:drops){F a=t-d.t0;if(a<0||a>9)continue;V p=d.p+d.v*a;p.y-=.5f*d.g*a*a;if(p.y<0)continue;F x,y,z;if(!cam.proj(p,x,y,z)||z<1)continue;F gd=len(p-glowP);V c=d.c*(.6f+.9f/(1+sq(gd/7)))+tealC*(.8f*d.b*glow/(1+sq(gd/6)));splat(im,x,y,max(.6f*S,.012f*cam.fl/z),c*(sq(cam.fl/z)*.000040f*(.55f+.45f*ss(.2f,2.5f,a))*(1-ss(6,9,a))),&zb,z-.2f);}
   // 물안개
   int w=W/4,h=H/4;soft.init(w,h);Rng r{99};for(int i=0;i<2600;i++){F tb=TB+4.8f*powf(r.u(),1.5f),a=r.u()*2*PI,e=r.u();F ag=t-tb;V v={cosf(a)*(.4f+1.1f*e),1.2f+3.6f*r.u()*(1-.5f*(tb-TB)/5),sinf(a)*(.4f+e)};F br=.6f+.8f*r.u();if(ag<0||ag>7)continue;V p=brC+V{cosf(a)*2.5f,.3f,sinf(a)*2.5f}+v*(1.5f*(1-expf(-ag/1.5f)))*1.6f;p.y-=.10f*ag*ag;if(p.y<0)p.y=.1f;p+=V{noise({(F)i,ag*.4f,0}),noise({(F)i,ag*.4f,5})*.6f,0}*1.4f;F x,y,z;if(!cam.proj(p,x,y,z))continue;F s=(.5f+.42f*ag)*cam.fl/z/4;F k=min(1.f,ag*1.5f)*(1-ag/7)*br;splat(soft,x/4,y/4,min(s,10.f),V{.35f,.62f,.85f}*(.0036f*k*sq(cam.fl/z/4)));}
   for(int j=0;j<H;j++)for(int i=0;i<W;i++){V c=soft.bil((i+.5f)/4,(j+.5f)/4);im.d[j*W+i]+=c;}}
  if(sc.bt){F x,y,z;if(cam.proj(lampP,x,y,z)&&z<zb[(int)cl(y,0,H-1)*W+(int)cl(x,0,W-1)]+.4f){F s=.17f*cam.fl/z;splat(im,x,y,min(s,10.f*S*1.f+0),lampC*(lampI*.055f*sq(cam.fl/z)*min(1.f,sq(10*S/s))));}}
  // --- 제목
  auto title=[&](int k,F a,F gl){if(a<=0)return;for(int j=0;j<H;j++)for(int i=0;i<W;i++){F v=titles[k][min(TH-1,(int)((j+.5f)/S))*TW+min(TW-1,(int)((i+.5f)/S))];if(v>0)im.d[j*W+i]=mix(im.d[j*W+i],V{.92f,.97f,1.05f}*gl,v*a);}};
  if(t<10)title(0,ss(3.2f,5.2f,t)*(1-ss(7.8f,9.3f,t)),1.1f);if(t>56)title(1,ss(57.6f,59.4f,t)*(1-ss(62.2f,63.3f,t)),.95f);
  // --- 후반 작업: 블룸, 톤매핑, 그레인
  Pyr b;b.build(im,8);for(int k=6;k>=1;k--){Img&d=b.m[k];for(int j=0;j<d.h;j++)for(int i=0;i<d.w;i++){F x=(i+.5f)*.5f,y=(j+.5f)*.5f;const Img&u=b.m[k+1];V s=(u.bil(x-.5f,y-.5f)+u.bil(x+.5f,y-.5f)+u.bil(x-.5f,y+.5f)+u.bil(x+.5f,y+.5f))*.25f;d.d[j*d.w+i]=d.d[j*d.w+i]*.5f+s*.62f;}}
  F ex=1.75f*ss(0,2.6f,t)*(1-ss(62.6f,63.9f,t));ex*=1-.9f*(1-ss(0,.35f,fabsf(t-50)))*0;if(t>=30&&t<31)ex*=1+.9f*expf(-(t-30)*7);
  if(t<50)ex*=1-ss(49.55f,50,t);else ex*=ss(50,50.7f,t);if(t<40&&t>39.6f)ex*=1+1.6f*sq((t-39.6f)/.4f);if(t>=40&&t<41)ex*=1+1.6f*expf(-(t-40)*5);
  vector<uint8_t>o(W*H*3);Rng r{(uint32_t)fr*104729u+1};for(int j=0;j<H;j++)for(int i=0;i<W;i++){V bl=b.m[1].bil((i+.5f)*.5f,(j+.5f)*.5f);V c=im.d[j*W+i]*.86f+bl*.17f;F vx=(i+.5f)/W-.5f,vy=((j+.5f)/H-.5f)*.55f;F vg=1-1.15f*(vx*vx+vy*vy);c=c*(ex*vg);
    auto tm=[](F x){return cl((x*(2.51f*x+.03f))/(x*(2.43f*x+.59f)+.14f));};F lum=dot(c,V{.25f,.6f,.15f});c=mix(V{lum,lum,lum},c,1.08f);c={max(c.x,0.f),max(c.y,0.f),max(c.z,0.f)};{F mx=max({c.x,c.y,c.z});c=mix(c,V{mx,mx,mx},.55f*ss(.5f,4.f,mx));}c={tm(c.x*1.02f),tm(c.y),tm(c.z*1.04f)};
    F g=(r.u()+r.u()-1)*.012f;auto en=[&](F x){return(uint8_t)cl((powf(x,1/2.2f)+g*(1-.5f*x))*255+.5f+(r.u()-.5f),0,255);};uint8_t*q=&o[(j*W+i)*3];q[0]=en(c.x);q[1]=en(c.y);q[2]=en(c.z);}
  char nm[512];snprintf(nm,512,"%s/%05d.ppm",od.c_str(),fr);string tp=string(nm)+".tmp";FILE*fp=fopen(tp.c_str(),"wb");if(!fp){perror(nm);return 1;}fprintf(fp,"P6\n%d %d\n255\n",W,H);if(fwrite(o.data(),1,o.size(),fp)!=o.size()){perror("write");return 1;}fclose(fp);rename(tp.c_str(),nm);}
}
