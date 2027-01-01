// 토성 항해 — CPU SIMD 렌더러. 출력은 선형 HDR RGB + 배경 투과율(A: 별을 더할 때 사용)
typedef float<3> float3;
struct Params {
  float pos[3]; float R[9];        // 셔터 열림 시 카메라 위치, 기저(right, up, fwd)
  float pos2[3]; float R2[9];      // 셔터 닫힘 시
  float M[9]; float mpos[3];       // 로컬 방향 -> 토성 좌표계, 토성 좌표계에서의 위치(적도 반지름=1)
  float sunM[3]; float sunL[3];    // 태양 방향(토성계, 로컬계)
  float tanx; float tany; float time; float sunI;
  float milky; float nebula; float planetOn; float misc[16];
  int mode; int spp; int seed;
};

#define N_TAB 8192
static inline float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static inline float3 v3(float x,float y,float z){float3 r={x,y,z};return r;}
static inline float3 cross(float3 a,float3 b){return v3(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
static inline float len(float3 a){return sqrt(dot(a,a));}
static inline float3 norm(float3 a){return a*(1.0f/sqrt(dot(a,a)+1e-30f));}
static inline float3 max3(float3 a,float3 b){return v3(max(a.x,b.x),max(a.y,b.y),max(a.z,b.z));}
static inline float sat(float x){return clamp(x,0.0f,1.0f);}
static inline float sstep(float a,float b,float x){float t=sat((x-a)/(b-a));return t*t*(3-2*t);}
static inline float mixf(float a,float b,float t){return a+(b-a)*t;}
static inline float3 mix3(float3 a,float3 b,float t){return a+(b-a)*t;}
static inline float sq(float x){return x*x;}
static inline unsigned int ihash(int x,int y,int z){
  unsigned int h=(unsigned int)x*374761393u+(unsigned int)y*668265263u+(unsigned int)z*2246822519u;
  h=(h^(h>>13))*1274126177u; h=(h^(h>>15))*2654435761u; return h^(h>>16);
}
static inline float h01(unsigned int h){return (h&0xffffff)*(1.0f/16777216.0f);}
static inline float gradd(unsigned int h,float x,float y,float z){
  float gx=(float)((int)(h&255))-127.5f; float gy=(float)((int)((h>>8)&255))-127.5f; float gz=(float)((int)((h>>16)&255))-127.5f;
  return (gx*x+gy*y+gz*z)*(1.0f/110.0f);
}
static float noise(float3 p){
  float fx=floor(p.x); float fy=floor(p.y); float fz=floor(p.z);
  int ix=(int)fx; int iy=(int)fy; int iz=(int)fz;
  float x=p.x-fx; float y=p.y-fy; float z=p.z-fz;
  float u=x*x*x*(x*(x*6-15)+10); float v=y*y*y*(y*(y*6-15)+10); float w=z*z*z*(z*(z*6-15)+10);
  float a=mixf(mixf(gradd(ihash(ix,iy,iz),x,y,z),gradd(ihash(ix+1,iy,iz),x-1,y,z),u),
               mixf(gradd(ihash(ix,iy+1,iz),x,y-1,z),gradd(ihash(ix+1,iy+1,iz),x-1,y-1,z),u),v);
  float b=mixf(mixf(gradd(ihash(ix,iy,iz+1),x,y,z-1),gradd(ihash(ix+1,iy,iz+1),x-1,y,z-1),u),
               mixf(gradd(ihash(ix,iy+1,iz+1),x,y-1,z-1),gradd(ihash(ix+1,iy+1,iz+1),x-1,y-1,z-1),u),v);
  return mixf(a,b,w);
}
static inline float3 rotOct(float3 p){ // 옥타브마다 회전 -> 격자 무늬 제거
  return v3(0.00f*p.x+0.80f*p.y+0.60f*p.z,-0.80f*p.x+0.36f*p.y-0.48f*p.z,-0.60f*p.x-0.48f*p.y+0.64f*p.z);
}
static float fbm(float3 p,uniform int oct){
  float s=0; float a=0.5f;
  for(uniform int i=0;i<oct;i++){s+=a*noise(p);p=rotOct(p)*2.03f+v3(1.7f,9.2f,3.1f);a*=0.5f;}
  return s;
}
static inline float fract(float x){return x-floor(x);}
static inline float3 mulM(const uniform float M[9],float3 d){
  return v3(M[0]*d.x+M[1]*d.y+M[2]*d.z,M[3]*d.x+M[4]*d.y+M[5]*d.z,M[6]*d.x+M[7]*d.y+M[8]*d.z);
}
// ───────── 토성 데이터 테이블 (파이썬에서 전달) ─────────
static uniform float ringCum[(8192+2)*4];   // [N_TAB+1][4] 누적합: 밝기 r,g,b, 광학 깊이
static uniform float bandTab[1025*3];   // [1024][3] 위도별 색
export void setTables(const uniform float rc[],const uniform float bt[]){
  for(uniform int i=0;i<8193*4;i++)ringCum[i]=rc[i];
  for(uniform int i=0;i<1024*3;i++)bandTab[i]=bt[i];
}
#define RIN 1.10f
#define ROUT 2.34f
#define POLAR 0.902f
static float<4> ringTex(float r,float w){ // 반지름 r, 폭 w 의 정확한 박스 필터
  float s=N_TAB/(ROUT-RIN);
  float a=clamp((r-0.5f*w-RIN)*s,0.0f,(float)N_TAB-1.01f); float b=clamp((r+0.5f*w-RIN)*s,0.0f,(float)N_TAB-0.005f);
  if(b-a<1.0f){float m=0.5f*(a+b);a=max(0.0f,m-0.5f);b=min((float)N_TAB-0.005f,a+1.0f);}
  int ia=clamp((int)a,0,N_TAB-1); int ib=clamp((int)b,0,N_TAB-1); float fa=a-ia; float fb=b-ib; float<4> o;
  for(uniform int k=0;k<4;k++){
    float A=mixf(ringCum[ia*4+k],ringCum[(ia+1)*4+k],fa); float B=mixf(ringCum[ib*4+k],ringCum[(ib+1)*4+k],fb);
    o[k]=(B-A)/(b-a);
  }
  return o;
}
static inline float hg(float c,float g){float d=1+g*g-2*g*c;return (1-g*g)/(d*sqrt(d));}
// 타원체 교차
static bool hitPlanet(float3 o,float3 d,float &t,float &miss){
  float3 os=v3(o.x,o.y,o.z/POLAR); float3 ds=v3(d.x,d.y,d.z/POLAR);
  float a=dot(ds,ds); float b=dot(os,ds)/a; float3 q=os-ds*b; float h2=dot(q,q); miss=sqrt(h2);
  if(h2>1)return false; float s=sqrt((1-h2)/a); t=-b-s; return t>0;
}
static float planetShadow(float3 p,float3 L){
  float t; float m; float3 ps=v3(p.x,p.y,p.z/POLAR); float3 ls=v3(L.x,L.y,L.z/POLAR);
  float b=dot(ps,ls)/dot(ls,ls); if(b>0)return 1; float3 q=ps-ls*b; m=len(q); return sstep(0.988f,1.012f,m);
}
// 고리의 반사/투과광. 반환 rgb, a=투과율
static float<4> shadeRing(float3 p,float3 d,float3 L,float w,float grain){
  float r=sqrt(p.x*p.x+p.y*p.y); float<4> o={0,0,0,1};
  if(r<RIN||r>ROUT)return o;
  float<4> T=ringTex(r,w);
  float tau=T.w*(1+grain); float mu=max(abs(d.z),0.004f); float mu0=max(abs(L.z),0.02f);
  bool lit=(d.z*L.z)<0;  // 태양과 같은 면에서 보고 있음
  float s; 
  if(lit) s=mu0/(mu+mu0)*(1-exp(-tau*(1/mu+1/mu0)));
  else { float dm=mu-mu0; if(abs(dm)<0.002f)dm=0.002f; s=abs(mu0/dm*(exp(-tau/mu)-exp(-tau/mu0))); s+=0.10f*(1-exp(-tau/mu))*exp(-tau*0.6f);}
  float c=dot(d,L); float ph=0.85f*hg(c,-0.28f)+0.22f*hg(c,0.72f);
  float sh=planetShadow(p,L);
  float e=s*ph*(sh+0.006f)*1.25f;
  o.x=T.x*e;o.y=T.y*e;o.z=T.z*e;o.w=exp(-tau/mu);
  return o;
}
static float ringShadow(float3 p,float3 L){ // 고리가 행성에 드리우는 그림자
  if(p.z*L.z>0)return 1; float t=-p.z/L.z; float3 q=p+L*t; float r=sqrt(q.x*q.x+q.y*q.y);
  if(r<RIN||r>ROUT)return 1; float<4> T=ringTex(r,0.006f); return exp(-T.w/max(abs(L.z),0.05f));
}
static float3 planetAlbedo(float3 n,uniform float time,uniform int oct,float &hgt){
  // n: 위치(단위 타원체 좌표). 위도 띠 + 난류 + 북극 육각형 제트
  float s=clamp(n.z,-1.0f,1.0f); float rho=sqrt(max(0.0f,1-s*s)); float lon=atan2(n.y,n.x);
  float colat=acos(s);
  float3 tp=v3(n.x*3.5f,n.y*3.5f,n.z*26.0f);
  float w1=fbm(tp,4); float w2=fbm(v3(n.x*16.0f,n.y*16.0f,n.z*95.0f)+v3(w1,w1,w1)*1.5f,oct);
  float polar=sstep(0.62f,0.36f,colat);
  float ss=s+(1-polar)*(0.006f*w1+0.0035f*w2);
  float u=clamp((ss*0.5f+0.5f)*1023.0f,0.0f,1022.0f); int iu=clamp((int)u,0,1022); float fu=u-iu;
  float3 c; for(uniform int k=0;k<3;k++)c[k]=mixf(bandTab[iu*3+k],bandTab[iu*3+3+k],fu);
  c=c*(1+0.05f*w1+0.11f*w2*(1-polar)); hgt=0.25f*w2*(1-polar);
  if(polar>0.001f && s>0){
    // 육각형: 각도별 경계 반지름
    float hr=lon+0.02f*time; float a6=hr/(PI/3); a6=(a6-floor(a6)-0.5f)*(PI/3);
    float hex=0.886f/cos(a6); hex=1+(hex-0.94f)*0.88f*sstep(0.02f,0.16f,colat)*sstep(0.50f,0.24f,colat);
    float q=colat/hex;                         // 육각 좌표에서의 여위도
    float swirl=1.6f*log(q+0.03f)-time*0.05f*exp(-q*9);
    float cs=cos(swirl); float sn=sin(swirl);
    float3 e=v3((n.x*cs-n.y*sn),(n.x*sn+n.y*cs),0);
    float inv=q/max(rho,1e-4f); e=e*inv;
    // 흐름 방향으로 길게 늘어난 난류: (각도, 반지름) 비등방
    float la=atan2(e.y,e.x);
    float3 st=v3(cos(la)*7.0f,sin(la)*7.0f,q*85.0f);
    float f1=fbm(st,oct);
    float f2=fbm(e*46.0f+v3(f1,-f1,0)*1.3f,oct);
    float f3=fbm(e*190.0f+v3(f2,f2,3)*1.6f,4);
    float qq=q+0.0030f*f1+0.0022f*f2;
    float R=0.212f;                            // 78도N
    float bands=0.5f+0.5f*sin(qq*150.0f+f1*1.2f);
    float fine=0.5f+0.5f*sin(qq*410.0f+f1*2.5f);
    float jet=exp(-sq((qq-R)/0.0085f)); float jet2=exp(-sq((qq-R*1.09f)/0.006f)); float rim=exp(-sq((qq-R*0.93f)/0.006f));
    float inside=sstep(R*1.02f,R*0.96f,qq);
    float3 cin=mix3(v3(0.50f,0.40f,0.235f),v3(0.68f,0.545f,0.32f),bands*0.6f+fine*0.4f);
    float3 cou=mix3(v3(0.66f,0.52f,0.31f),v3(0.88f,0.74f,0.49f),bands*0.55f+fine*0.45f);
    float3 cp=mix3(cou,cin,inside);
    cp=cp*(1+0.34f*f2+0.24f*f3+0.10f*f1);
    cp=mix3(cp,v3(0.30f,0.215f,0.11f),0.70f*jet); cp=mix3(cp,v3(0.98f,0.86f,0.62f),0.55f*jet2+0.45f*rim);
    // 극 중심의 눈
    float eye=exp(-sq(q/0.015f)); float wall=exp(-sq((q-0.027f)/0.007f));
    cp=mix3(cp,v3(0.13f,0.08f,0.04f),0.9f*eye); cp=mix3(cp,v3(1.0f,0.88f,0.66f),0.6f*wall);
    // 작은 소용돌이들
    c=mix3(c,cp,polar); hgt=mixf(hgt,0.9f*f2+0.35f*f3-0.7f*jet+0.5f*jet2+0.5f*rim-1.2f*eye+0.7f*wall,polar);
  }
  return c;
}
static float3 shadePlanet(float3 p,float3 d,float3 L,uniform Params &P,float dist){
  float3 nE=norm(v3(p.x,p.y,p.z/(POLAR*POLAR))); float3 uN=v3(p.x,p.y,p.z/POLAR);
  float h; uniform int oct=(P.misc[15]>0.5f)?6:4;
  float3 alb=planetAlbedo(uN,P.time,oct,h);
  float bump=0;
  if(P.misc[15]>0.5f){ // 근접: 태양 쪽으로 미분해 구름 높낮이 음영
    float3 T=norm(L-nE*dot(L,nE)); float h2; float3 q=norm(uN+T*0.0022f); float3 dum=planetAlbedo(q,P.time,oct,h2); bump=(h-h2)*0.85f;
  }
  float nl=dot(nE,L); float nv=max(dot(nE,-1*d),0.0f);
  float lit=sstep(-0.05f,0.22f,nl)*max(nl+0.02f,0.0f);
  lit*=clamp(1+bump,0.35f,1.9f);
  float ld=pow(max(nl,0.0f)*nv+1e-4f,0.12f)*1.12f;
  float rs=ringShadow(p,L);
  float3 c=alb*alb*v3(1.0f,0.97f,0.86f)*lit*ld*(0.05f+0.95f*rs)*1.25f;
  float fr=pow(1-nv,4.0f);
  c=c+v3(0.90f,0.72f,0.45f)*fr*0.30f*sstep(-0.12f,0.35f,nl)*(0.2f+0.8f*rs);
  // 고리 반사광이 밤쪽을 희미하게 비춤
  c=c+alb*v3(0.011f,0.010f,0.008f)*sstep(0.25f,-0.1f,nl)*(1-abs(nE.z));
  return c;
}
static float3 milkyWay(float3 d,uniform Params &P){
  float3 ax=v3(0.36f,0.28f,0.89f); float b=dot(d,ax);
  float n=fbm(d*3.1f+v3(4,1,7),5); float m=fbm(d*8.0f+v3(n,2*n,0),5);
  float band=exp(-sq((b+0.05f*n)*4.2f)); float core=exp(-3.5f*(1-dot(d,norm(v3(0.90f,-0.30f,-0.27f)))));
  float lane=sstep(0.02f,0.42f,fbm(d*6.3f+v3(11,n*2,3),6)+0.34f*exp(-sq((b+0.02f+0.08f*n)*17.0f)));
  float3 c=mix3(v3(0.50f,0.60f,0.95f),v3(1.0f,0.76f,0.52f),sat(core*1.4f))*band*(0.20f+1.0f*core)*(0.75f+0.9f*m)*(1-0.86f*lane);
  c=max3(c,v3(0,0,0))*0.20f*P.milky;
  if(P.nebula>0){
    float3 q=d*1.5f+v3(2,0,5); float w=fbm(q,5); float a=fbm(q*2.1f+v3(w,-w,w*0.5f)*1.1f,8); float e=fbm(q*3.4f+v3(a,w,-a)*0.9f+v3(7,1,3),8);
    float cen=dot(d,norm(v3(0.80f,0.47f,0.20f))); float env=sstep(0.55f,1.02f,cen+0.42f*w+0.16f*a);
    float gas=sat(0.32f+1.5f*a+0.5f*w); float wis=pow(sat(1-abs(e)*3.2f),2.2f); float dust=sstep(0.02f,0.42f,e*0.9f+0.55f*fbm(q*5.0f+v3(3,9,1),7)+0.10f);
    float hot=exp(-26.0f*(1-dot(d,norm(v3(0.84f,0.43f,0.17f)))));
    float3 nb=mix3(v3(0.07f,0.20f,0.40f),v3(0.62f,0.17f,0.22f),sstep(-0.18f,0.30f,w+0.5f*e));
    nb=nb*gas*(0.55f+0.55f*wis)+mix3(v3(0.35f,0.55f,0.85f),v3(1.0f,0.66f,0.42f),sstep(-0.1f,0.25f,a))*gas*gas*(0.10f+1.1f*hot);
    nb=nb*(1-0.88f*dust);
    c=c*(1-0.35f*env)+max3(nb,v3(0,0,0))*env*0.34f*P.nebula;
  }
  return c;
}
// 토성 + 고리 + 하늘. a = 뒤쪽 별의 투과율
static float<4> background(float3 o,float3 d,uniform Params &P,float w){
  float3 L=v3(P.sunM[0],P.sunM[1],P.sunM[2]); float3 col=v3(0,0,0); float T=1;
  float tp=1e9f; float miss=9; bool hp=false; 
  if(P.planetOn>0){
    hp=hitPlanet(o,d,tp,miss);
    float tr=(abs(d.z)>1e-6f)?-o.z/d.z:-1.0f;
    float3 pr=o+d*tr; float rr=sqrt(pr.x*pr.x+pr.y*pr.y);
    bool hr=tr>0 && rr>RIN && rr<ROUT;
    if(hr && (!hp||tr<tp)){
      float fw=w*tr*min(1/max(abs(d.z),0.02f),12.0f);
      float<4> R=shadeRing(pr,d,L,fw,0); col=v3(R.x,R.y,R.z); T=R.w;
    }
    if(hp){ if(T>0.003f)col=col+shadePlanet(o+d*tp,d,L,P,tp)*T; T=0; }
    else {
      float3 cl=o-d*dot(o,d); float tca=-dot(o,d);
      if(tca>0&&miss<1.05f){ // 가장자리 대기
        float g=exp(-(miss-1)*260.0f); float3 n=norm(cl); col=col+v3(0.85f,0.70f,0.48f)*g*0.28f*T*sstep(-0.2f,0.4f,dot(n,L)); T*=1-0.8f*g;
      }
      if(hr&&tr>=tp){float<4> R=shadeRing(pr,d,L,w*tr,0);col=col+v3(R.x,R.y,R.z)*T;T*=R.w;}
    }
    col=col*P.sunI;
  }
  if(T>0.002f){col=col+milkyWay(d,P)*T;}
  float<4> r={col.x,col.y,col.z,T}; return r;
}
// ───────── 얼음/암석 조각 지대 (모드 1: 고리, 모드 2: 소행성) ─────────
// misc: 0 셀크기, 1 두께, 2 밀도, 3 안개, 4 최대거리, 5 최소반지름비, 6 어두운암석
static float rockSDF(float3 q,float rad,float3 seed,uniform int lod){
  float3 s=q*(1/rad); float n=noise(s*1.25f+seed)*0.42f+abs(noise(s*2.6f+seed*1.7f))*0.26f;
  if(lod>0)n+=noise(s*6.3f+seed)*0.075f+abs(noise(s*13.0f+seed))*0.05f;
  if(lod>1)n+=noise(s*31.0f+seed)*0.018f;
  return (len(s)-0.80f+n*0.62f)*rad;
}
static bool rocks(float3 o,float3 d,uniform Params &P,float tmax,float &tout,float3 &N,float3 &alb,float &ao){
  uniform float C=P.misc[0]; uniform float H=P.misc[1]; float ic=1/C;
  float t0=0.0f; float t1=tmax;
  if(abs(d.z)>1e-5f){float a=(-H-o.z)/d.z; float b=(H-o.z)/d.z;t0=max(0.0f,min(a,b));t1=min(t1,max(a,b));}
  else if(abs(o.z)>H)return false;
  if(t0>=t1)return false;
  float3 p=(o+d*(t0+1e-3f))*ic; int cx=(int)floor(p.x); int cy=(int)floor(p.y); int cz=(int)floor(p.z);
  int sx=d.x>0?1:-1; int sy=d.y>0?1:-1; int sz=d.z>0?1:-1;
  float ix=1/max(abs(d.x),1e-6f)*C; float iy=1/max(abs(d.y),1e-6f)*C; float iz=1/max(abs(d.z),1e-6f)*C;
  float tx=t0+(d.x>0?(cx+1-p.x):(p.x-cx))*ix; float ty=t0+(d.y>0?(cy+1-p.y):(p.y-cy))*iy; float tz=t0+(d.z>0?(cz+1-p.z):(p.z-cz))*iz;
  float t=t0; 
  for(uniform int i=0;i<190;i++){
    if(t>t1)break;
    unsigned int h=ihash(cx,cy,cz); float a=h01(h); float b=h01(ihash(cz+91,cx,cy)); float c=h01(ihash(cy,cz+17,cx)); float e=h01(ihash(cx+5,cy+3,cz+77));
    float zc=(cz+0.5f)*C/H; float dens=P.misc[2]*(H>9000?1.0f:exp(-zc*zc*2.2f));
    if(a<dens){
      float sz01=pow(b,5.0f); float rad=C*(P.misc[5]+(0.46f-P.misc[5])*sz01);
      float pad=rad/C*1.02f; float3 ce=v3(cx+pad+(1-2*pad)*b,cy+pad+(1-2*pad)*c,cz+pad+(1-2*pad)*e)*C;
      // 천천히 자전
      float3 oc=o-ce; float B=dot(oc,d); float R=rad*1.04f; float q=B*B-dot(oc,oc)+R*R;
      if(q>0){
        float s=sqrt(q); float ta=max(-B-s,0.02f); float tb=-B+s;
        if(tb>0.02f){
          float px=rad/max(ta,0.1f); float an=P.time*(0.10f+0.35f*c)*(e>0.5f?1.0f:-1.0f)*sq(1-sz01*0.8f)+b*40; float ca=cos(an); float sa=sin(an);
          float3 o2=v3(oc.x*ca-oc.y*sa,oc.x*sa+oc.y*ca,oc.z); float3 d2=v3(d.x*ca-d.y*sa,d.x*sa+d.y*ca,d.z);
          float3 seed=v3(b*57+a*300,c*91,e*73); bool hit=false; float tt=ta;
          if(px<0.0035f){ // 먼 조각은 구로 근사
            float q2=B*B-dot(oc,oc)+sq(rad*0.80f); if(q2>0){hit=true;tt=-B-sqrt(q2);N=norm(oc+d*tt);}
          } else {
            for(uniform int k=0;k<26;k++){float ds=rockSDF(o2+d2*tt,rad,seed,1);if(ds<0.0016f*rad+0.0003f*tt){hit=true;break;}tt+=ds*0.72f;if(tt>tb)break;}
            if(hit){
              float ep=max(0.012f*rad,tt*0.0009f); float3 q0=o2+d2*tt; uniform int ld=2;
              float f0=rockSDF(q0,rad,seed,ld);
              float3 g=v3(rockSDF(q0+v3(ep,0,0),rad,seed,ld)-f0,rockSDF(q0+v3(0,ep,0),rad,seed,ld)-f0,rockSDF(q0+v3(0,0,ep),rad,seed,ld)-f0);
              g=norm(g); N=v3(g.x*ca+g.y*sa,-g.x*sa+g.y*ca,g.z);
            }
          }
          if(hit){
            tout=tt; float3 lp=(o2+d2*tt)*(1/rad); float m=noise(lp*3.0f+seed); float f=px>0.03f?noise(lp*17.0f+seed):0.0f;
            ao=sat(0.35f+1.1f*(len(lp)-0.55f));
            if(P.misc[6]>0.5f)alb=mix3(v3(0.30f,0.25f,0.21f),v3(0.62f,0.56f,0.50f),sat(0.5f+m+0.5f*f));
            else alb=mix3(v3(0.66f,0.60f,0.52f),v3(0.90f,0.92f,0.95f),sat(0.62f+0.9f*m+0.35f*f));
            return true;
          }
        }
      }
    }
    if(tx<ty&&tx<tz){t=tx;tx+=ix;cx+=sx;}else if(ty<tz){t=ty;ty+=iy;cy+=sy;}else{t=tz;tz+=iz;cz+=sz;}
  }
  return false;
}
static float rockShadow(float3 o,float3 L,uniform Params &P){ // 구 근사 그림자
  uniform float C=P.misc[0]; uniform float H=P.misc[1]; float3 p=o*(1/C); float sh=1; float last=1e9f;
  for(uniform int i=1;i<=7;i++){
    float3 q=p+L*(0.75f*i); int cx=(int)floor(q.x); int cy=(int)floor(q.y); int cz=(int)floor(q.z);
    float a=h01(ihash(cx,cy,cz)); float b=h01(ihash(cz+91,cx,cy)); float c=h01(ihash(cy,cz+17,cx)); float e=h01(ihash(cx+5,cy+3,cz+77));
    float zc=(cz+0.5f)*C/H; if(a<P.misc[2]*(H>9000?1.0f:exp(-zc*zc*2.2f))){
      float rr=(P.misc[5]+(0.46f-P.misc[5])*pow(b,5.0f)); float pad=rr*1.02f;
      float3 oc=p-v3(cx+pad+(1-2*pad)*b,cy+pad+(1-2*pad)*c,cz+pad+(1-2*pad)*e); float B=-dot(oc,L);
      if(B>rr*0.95f){float m=len(oc+L*B);sh=min(sh,sstep(rr*0.72f,rr*0.95f,m));}
    }
  }
  return sh;
}
static float<4> sceneRocks(float3 o,float3 d,uniform Params &P,float w,float rnd){
  float3 L=v3(P.sunL[0],P.sunL[1],P.sunL[2]); uniform float H=P.misc[1]; uniform float far=P.misc[4];
  float3 md=mulM(P.M,d); float3 mo=v3(P.mpos[0],P.mpos[1],P.mpos[2]);
  float<4> B; 
  if(P.mode==1){ // 고리 면은 로컬에서 직접 그리므로 매크로 고리 높이를 연출용으로 과장
    mo.z=o.z*P.misc[7]; if(abs(mo.z)<2e-5f)mo.z=2e-5f;
  }
  float t=far; float3 N; float3 al; float ao; bool hit=rocks(o,d,P,far,t,N,al,ao);
  // 안개(얼음 먼지) 광학 깊이: 판 안에서의 경로 길이
  float tH=far*1.6f; if(hit)tH=t;
  float od=0; uniform const int NS=10;
  if(P.misc[3]>0)for(uniform int i=0;i<NS;i++){float s=(i+rnd)/NS;s=s*s*tH;float z=(o.z+d.z*s)/(H*0.8f);od+=exp(-z*z)*2*sqrt(s*tH)/NS*P.misc[3];}
  float c=dot(d,L); float Tr=exp(-od); float ph=0.10f+0.16f*hg(c,0.62f)+0.02f*hg(c,0.90f);
  float3 fog=v3(0.95f,0.84f,0.68f)*ph*(1-Tr)*P.sunI*0.62f;
  float3 col;
  if(hit){
    float nl=dot(N,L); float3 p=o+d*t; float sh=(t<far*0.5f)?rockShadow(p+N*0.05f,L,P):1.0f;
    float wrap=(P.misc[6]>0.5f)?0.0f:0.16f; float dif=sat((nl+wrap)/(1+wrap))*(0.08f+0.92f*sh);
    float3 pd=norm(v3(-P.misc[8],-P.misc[9],-P.misc[10]))*-1.0f; float ps=sat(dot(N,pd)*0.6f+0.4f);
    col=al*dif*v3(1.0f,0.955f,0.88f)*1.25f*P.sunI; if(P.misc[6]<0.5f)col=col+al*v3(0.95f,0.84f,0.68f)*(0.07f+0.06f*ao);
    col=col+al*v3(0.95f,0.70f,0.42f)*ps*P.misc[11]*ao;                       // 토성 반사광
    if(P.misc[6]<0.5f){ // 얼음: 역광 투과 + 반짝임
      float tr=pow(sat(c),3.0f)*pow(1-abs(dot(N,d)),2.0f); col=col+v3(0.78f,0.88f,1.0f)*tr*0.05f*P.sunI*sh;
      float3 hv=norm(L-d); float sp=pow(sat(dot(N,hv)),60.0f); col=col+v3(1,0.97f,0.9f)*sp*0.7f*sh*P.sunI;
    } else col=col+al*v3(0.10f,0.13f,0.20f)*ao*P.misc[12];
    float fade=sstep(far,far*0.72f,t);
    if(fade<1){B=background(mo,md,P,w);col=mix3(v3(B.x,B.y,B.z),col,fade);}
    col=col*Tr+fog; float<4> r={col.x,col.y,col.z,0}; return r;
  }
  B=background(mo,md,P,w); col=v3(B.x,B.y,B.z)*Tr+fog; float<4> r={col.x,col.y,col.z,B.w*Tr}; return r;
}
// ───────── 토성 대기: 구름 바다 (단위 km) ─────────
// misc: 0..2 번개 위치, 3 번개 세기, 4 지평 안개, 5 어두움
static float cloudTop(float3 p){ float3 q=v3(p.x*0.0125f,p.y*0.0125f,0.3f); float a=fbm(q,3); float b=fbm(v3(p.x*0.045f,p.y*0.045f,1.7f)+v3(a,a,0)*1.5f,3); return -12+62*a+21*b; }
static float cloudTop2(float3 p){ float3 q=v3(p.x*0.011f,p.y*0.011f,7.3f); return -80+62*fbm(q,3)+16*noise(q*4.1f); }
static float cloudD(float3 p,uniform int oct){
  float d=-1;
  if(p.z>-44){
    float top=cloudTop(p); d=(top-p.z)*0.13f; d=min(d,1.1f); d-=sstep(-20,-40,p.z)*3.0f;
  }
  if(p.z<-36){float e=(cloudTop2(p)-p.z)*0.10f; d=max(d,min(e,1.1f));}
  if(d<-0.62f)return 0;
  float3 q=p*0.105f; q.z*=1.25f; float f=0; float a=0.62f; 
  for(uniform int i=0;i<oct;i++){float n=noise(q);f+=a*(i<2?n:(0.28f-abs(n)*1.25f));q=rotOct(q)*2.13f+v3(3,1,2);a*=0.5f;}
  return sat((d+f*1.05f)*1.5f);
}
static float3 skyGas(float3 d,float3 L,uniform Params &P,float w){
  float e=max(d.z,0.0f); float c=dot(d,L);
  float3 zen=v3(0.07f,0.085f,0.13f); float3 hor=v3(0.58f,0.37f,0.17f);
  float3 s=mix3(hor,zen,1-exp(-e*3.6f)); s=s+v3(1.0f,0.72f,0.40f)*(0.055f*hg(c,0.80f)+0.018f*hg(c,0.95f));
  float3 md=mulM(P.M,d); float3 mo=v3(P.mpos[0],P.mpos[1],P.mpos[2]);
  if(md.z*mo.z<0){float t=-mo.z/md.z;float3 q=mo+md*t;float3 LM=v3(P.sunM[0],P.sunM[1],P.sunM[2]);
    float<4> R=shadeRing(q,md,LM,0.004f,0);float k=sstep(0.02f,0.30f,d.z)*0.95f; s=s*(1-0.22f*k*(1-R.w))+v3(R.x,R.y,R.z)*k*1.05f;}
  return s;
}
static float<4> sceneCloud(float3 o,float3 d,uniform Params &P,float w,float rnd){
  float3 L=v3(P.sunL[0],P.sunL[1],P.sunL[2]); float3 col=v3(0,0,0); float T=1; float t=0.15f+rnd*0.5f;
  uniform const int NST=150; float c=dot(d,L);
  float p1=0.62f*hg(c,0.62f)+0.38f*hg(c,-0.15f); float p2=0.55f*hg(c,0.35f)+0.45f; float p3=1.0f;
  float3 lp=v3(P.misc[0],P.misc[1],P.misc[2]);
  for(uniform int i=0;i<NST;i++){
    if(T<0.012f||t>420)break; float3 p=o+d*t; 
    float dt=0.42f+t*0.0165f;
    if(p.z>32){ if(d.z>=0)break; t+=max(dt,(p.z-32)/max(-d.z,0.02f)*0.95f); continue; }
    float den=cloudD(p,5);
    if(den>0.004f){
      float od=0; float s0=0; uniform const float ls[5]={1.0f,3.2f,7.5f,15.0f,30.0f};
      for(uniform int k=0;k<5;k++){float3 q=p+L*(0.55f*(s0+ls[k]));od+=cloudD(q,k<2?3:2)*(ls[k]-s0);s0=ls[k];}
      od*=0.40f; 
      float sun=p1*exp(-od)+0.34f*p2*exp(-od*0.34f)+0.10f*p3*exp(-od*0.11f);
      sun*=1-0.55f*exp(-den*5.0f);
      float dep=sstep(-95.0f,24.0f,p.z); float deep=sstep(-30.0f,-62.0f,p.z);
      float3 a=mix3(v3(0.60f,0.33f,0.15f),v3(1.0f,0.885f,0.68f),sstep(-46.0f,14.0f,p.z));
      float3 S=a*(v3(1.0f,0.80f,0.52f)*sun*0.80f*(1-0.86f*deep)+v3(0.42f,0.37f,0.40f)*(0.03f+0.30f*dep*dep));
      if(P.misc[3]>0){float3 q=p-lp;float r2=dot(q,q);S=S+v3(0.72f,0.80f,1.0f)*P.misc[3]*200.0f/(r2+70)*exp(-sqrt(r2)*0.030f);}
      float al=1-exp(-den*0.34f*dt); 
      float hz=exp(-t*P.misc[4])*sstep(430.0f,190.0f,t); float3 fogc=mix3(v3(0.085f,0.042f,0.02f),v3(0.50f,0.32f,0.15f)+v3(0.5f,0.33f,0.16f)*0.07f*hg(c,0.7f),sstep(-52.0f,0.0f,o.z));
      S=mix3(fogc,S,hz); col=col+S*al*T; T*=1-al;
    }
    t+=dt*(den<=0.004f?1.5f:1.0f);
  }
  float3 dd=d; dd.z=max(dd.z,0.0f); float3 s=skyGas(norm(dd),L,P,w);
  float3 fc=mix3(v3(0.085f,0.042f,0.02f),v3(0.50f,0.32f,0.15f)+v3(0.5f,0.33f,0.16f)*0.07f*hg(c,0.7f),sstep(-52.0f,0.0f,o.z));
  s=mix3(s,fc,max(sstep(0.10f,-0.02f,d.z),sstep(-4.0f,-22.0f,o.z)));
  col=col+s*T; float<4> r={col.x,col.y,col.z,0}; return r;
}
// ───────── 엔셀라두스 ─────────
static float terrH(float3 p,uniform int oct){
  float3 q=v3(p.x,p.y,0);
  float wx=noise(q*0.0031f+v3(5,2,1))*70+noise(q*0.011f+v3(1,8,2))*16;
  float h=46*fbm(q*0.0021f+v3(0,0,4),3);
  // 호랑이 줄무늬: 나란한 균열과 양옆의 능선
  float s=(p.y+0.30f*p.x+wx)*(1.0f/330.0f)+0.18f; float f=(fract(s)-0.5f)*330.0f; float a=abs(f);
  h+=17*exp(-sq((a-42)/27))-24*exp(-sq(a/24));
  float s2=(p.x*0.8f-p.y*0.5f+wx*1.4f)*(1.0f/170.0f); float f2=abs(fract(s2)-0.5f)*170.0f; h+=5.5f*exp(-sq((f2-9)/7))-6*exp(-sq(f2/5));
  float a2=0.5f; float3 r=q*0.021f; float amp=7.5f;
  for(uniform int i=0;i<oct;i++){float n=noise(r);h+=amp*(0.45f-abs(n)*1.5f);r=rotOct(r)*2.07f+v3(1,4,0.3f);r.z=0.3f*(i+1);amp*=0.46f;}
  float d2=p.x*p.x+p.y*p.y; float fl=exp(-d2*(1/(150.0f*150.0f))); // 착륙장 주변은 완만하게
  h=mixf(h,0.07f*noise(q*0.10f)+0.035f*noise(q*0.45f)+(oct>5?0.030f*noise(q*1.9f)+0.012f*noise(q*5.3f):0.0f),sstep(0.05f,0.92f,fl));
  return h-d2*(1/(2*26000.0f)); // 지평선 곡률(연출용으로 강조)
}
static float jets(float3 o,float3 d,float tmax,uniform Params &P,float ang,float3 L){
  float s=0;
  for(uniform int j=0;j<7;j++){
    uniform float jx=P.misc[13]+(-900+300*j+((j*53)%7)*45-120); uniform float jy=3300+((j*37)%5)*330;
    uniform float str=0.55f+0.13f*((j*29)%5);
    uniform float lx=-0.14f+0.05f*((j*17)%6);
    // 제트 축(살짝 기울어진 수직선)에 대한 최근접점
    float3 a=norm(v3(lx,0,1)); float3 b=v3(jx,jy,-30-(jx*jx+jy*jy)*(1/52000.0f)); float3 r=o-b; float e=dot(a,d); float den=1-e*e;
    float tc=(e*dot(r,a)-dot(r,d))/max(den,1e-4f); tc=clamp(tc,0.0f,tmax); float3 p=o+d*tc; float h=dot(p-b,a);
    if(h>0){
      float wd=10+h*0.085f+h*h*0.000012f; float3 rr=p-b-a*h; float dd=len(rr);
      float side=rr.x; float n=fbm(v3(side/wd*1.3f+j*7.0f,h*0.0032f-P.time*0.16f,h*0.0008f+j),5);
      float n2=noise(v3(side/wd*3.5f,h*0.011f-P.time*0.5f,j*3.0f));
      float q=dd/wd; s+=str*exp(-q*q*(1.3f))*exp(-h*0.00048f)*(26/(wd+14))*max(0.0f,1+1.5f*n+0.5f*n2)*4.6f*sstep(0,40,h);
    }
  }
  return s;
}
static float<4> sceneSurface(float3 o,float3 d,uniform Params &P,float w,float rnd){
  float3 L=v3(P.sunL[0],P.sunL[1],P.sunL[2]); float t=0.5f; bool hit=false; float pt=0;
  uniform float maxT=9000; 
  if(d.z>0.16f&&o.z>60)t=maxT+1;
  for(uniform int i=0;i<230;i++){
    if(t>maxT)break; float3 p=o+d*t; float dh=p.z-terrH(p,5); if(dh<0.0007f*t+0.004f){hit=true;break;}
    if(p.z>95&&d.z>0){t=maxT+1;break;} pt=t; t+=max(dh*0.40f,0.0011f*t+0.01f);
  }
  if(!hit&&t<maxT)hit=true;
  if(hit&&pt>0){float a=pt;float b=t;for(uniform int i=0;i<7;i++){float m=0.5f*(a+b);float3 p=o+d*m;if(p.z-terrH(p,5)<0.0003f*m)b=m;else a=m;}t=b;}
  float3 md=mulM(P.M,d); float3 mo=v3(P.mpos[0],P.mpos[1],P.mpos[2]); float c=dot(d,L);
  float3 col; float A=0; float tj=12000;
  if(hit&&t<maxT){
    tj=t; float3 p=o+d*t; float ep=max(0.02f,t*0.0011f); uniform const int ld=6;
    float h0=terrH(p,ld); float3 N=norm(v3(h0-terrH(p+v3(ep,0,0),ld),h0-terrH(p+v3(0,ep,0),ld),ep));
    float sh=1; float s=max(0.25f,t*0.006f); for(uniform int k=0;k<34;k++){float3 q=p+L*s;float dh=q.z-terrH(q,5)+0.06f+t*0.0009f;sh=min(sh,sat(0.5f+9*dh/s));if(sh<0.01f||q.z>95)break;s+=max(dh*0.7f,s*0.09f+0.12f);}
    float nl=sat(dot(N,L)); float fine=noise(p*0.7f)*0.5f+noise(p*0.09f);
    float3 al=mix3(v3(0.72f,0.80f,0.90f),v3(0.97f,0.965f,0.955f),sat(0.55f+0.6f*fine));
    // 균열 바닥의 푸른 얼음
    float wx=noise(v3(p.x,p.y,0)*0.0031f+v3(5,2,1))*70+noise(v3(p.x,p.y,0)*0.011f+v3(1,8,2))*16; float f=abs(fract((p.y+0.30f*p.x+wx)*(1.0f/330.0f)+0.18f)-0.5f)*330; float near=exp(-(p.x*p.x+p.y*p.y)/8000.0f);
    al=mix3(al,v3(0.26f,0.55f,0.72f),0.75f*exp(-sq(f/20))*(1-near));
    col=al*v3(1.0f,0.95f,0.875f)*nl*sh*1.25f;
    float3 ps=v3(P.misc[8],P.misc[9],P.misc[10]); col=col+al*v3(0.95f,0.74f,0.46f)*sat(dot(N,ps)*0.7f+0.3f)*P.misc[11];
    col=col+al*v3(0.15f,0.22f,0.34f)*(0.10f+0.10f*N.z)*P.misc[12];
    // 눈 결정 반짝임
    if(t<60){float3 g=v3(floor(p.x*55.0f),floor(p.y*55.0f),0);float hh=h01(ihash((int)g.x,(int)g.y,3));float tw=h01(ihash((int)g.y,(int)g.x,(int)(floor(hh*50+dot(d,v3(31,47,23))*6))));if(tw>0.9965f)col=col+v3(1,1,1)*3.5f*nl*sh*exp(-t*0.05f);}
    col=col*P.sunI; float hz=exp(-t*0.000055f); col=mix3(v3(0.30f,0.34f,0.40f)*0.20f*P.sunI,col,hz);
  } else {
    float<4> B=background(mo,md,P,w); col=v3(B.x,B.y,B.z)*P.misc[14]; A=B.w;
  }
  float J=jets(o,d,tj,P,0,L); float Tj=exp(-J*0.33f); float ph=0.35f+0.22f*hg(c,0.55f);
  col=col*Tj+v3(0.80f,0.91f,1.0f)*(1-Tj)*ph*1.75f*P.sunI; A*=Tj;
  float<4> r={col.x,col.y,col.z,A}; return r;
}
// 궤도에서 본 엔셀라두스: 로컬 좌표, 반지름 1, 남극 = -z
static float crackField(float3 n,float &blue){
  float w=fbm(n*3.0f,4); float h=0.7f*fbm(n*9.0f,6); blue=0;
  float3 q=n+v3(w,w*0.7f,-w)*0.09f; 
  for(uniform int k=0;k<4;k++){uniform float an=k*0.83f+0.3f;float u=(q.x*cos(an)+q.y*sin(an)*0.8f+q.z*(0.5f-0.3f*k))*(7.0f+2.5f*k);float f=abs(fract(u)-0.5f);float m=sstep(-0.10f,0.22f,noise(n*(2.3f+k)+v3(k,3,1)));h+=m*(0.30f*exp(-sq((f-0.06f)/0.03f))-0.50f*exp(-sq(f/0.022f)));blue+=0.30f*m*exp(-sq(f/0.03f));}
  float pol=sstep(-0.72f,-0.90f,n.z); float u=(q.x*0.9f+q.y*0.3f)*9.0f; float f=abs(fract(u)-0.5f); h+=pol*(0.9f*exp(-sq((f-0.11f)/0.05f))-1.5f*exp(-sq(f/0.04f))); blue+=pol*exp(-sq(f/0.07f));
  return h;
}
static float<4> sceneMoon(float3 o,float3 d,uniform Params &P,float w,float rnd){
  float3 L=v3(P.sunL[0],P.sunL[1],P.sunL[2]); float B=dot(o,d); float q=B*B-dot(o,o)+1; float3 col; float A=0; float tm=100;
  if(q>0&&-B-sqrt(q)>0){
    float t=-B-sqrt(q); tm=t; float3 n=o+d*t; float b0; float bb; float h=crackField(n,b0); float e=max(0.0012f,t*0.0007f);
    float3 T1=norm(cross(n,v3(0.3f,0.9f,0.1f))); float3 T2=cross(n,T1); float hx=crackField(norm(n+T1*e),bb); float hy=crackField(norm(n+T2*e),bb);
    float3 N=norm(n-(T1*(hx-h)+T2*(hy-h))*(0.0085f/e)); float nl=sat(dot(N,L))*sstep(-0.03f,0.10f,dot(n,L));
    float3 al=mix3(v3(0.95f,0.95f,0.94f),v3(0.34f,0.60f,0.74f),sat(b0)*0.8f)*(0.92f+0.2f*h);
    float3 ps=v3(P.misc[8],P.misc[9],P.misc[10]);
    col=al*(v3(1.0f,0.96f,0.90f)*nl*1.2f+v3(0.95f,0.74f,0.46f)*sat(dot(n,ps))*P.misc[11])*P.sunI;
  } else { float<4> G=background(v3(P.mpos[0],P.mpos[1],P.mpos[2]),mulM(P.M,d),P,w); col=v3(G.x,G.y,G.z); A=G.w; }
  float J=0;
  for(uniform int j=0;j<9;j++){
    uniform float jx=-0.30f+0.075f*j; uniform float jy=-0.12f+0.06f*((j*5)%5); uniform float jl=sqrt(jx*jx+jy*jy+0.9f);
    float3 b=v3(jx/jl,jy/jl,-0.9487f/jl); float3 a=norm(b+v3(0.10f*((j*3)%4)-0.15f,0.05f*((j*7)%3)-0.05f,0));
    float3 r=o-b; float e=dot(a,d); float den=max(1-e*e,1e-3f); float tc=clamp((e*dot(r,a)-dot(r,d))/den,0.0f,tm); float3 p=o+d*tc; float h=dot(p-b,a);
    if(h>0){float wd=0.006f+h*0.15f;float3 rr=p-b-a*h;float dd=len(rr)/wd;float n=fbm(v3(dot(rr,v3(0.8f,0.6f,0))/wd*1.5f+j*5,h*7-P.time*0.25f,j),4);J+=exp(-dd*dd*1.4f)*exp(-h*3.0f)*(0.030f/(wd+0.018f))*max(0.0f,1+1.3f*n);}
  }
  float Tj=exp(-J*0.5f); float ph=0.30f+0.25f*hg(dot(d,L),0.55f); col=col*Tj+v3(0.80f,0.90f,1.0f)*(1-Tj)*ph*1.9f*P.sunI; A*=Tj;
  float<4> r={col.x,col.y,col.z,A}; return r;
}
export void render(uniform Params &P,uniform float out[],uniform int W,uniform int H){
  uniform float w=2*P.tanx/W;
  foreach_tiled(y=0...H,x=0...W){
    float<4> acc={0,0,0,0};
    for(uniform int s=0;s<P.spp;s++){
      unsigned int h=ihash(x,y,s*7+P.seed*131); float r1=h01(h); float r2=h01(ihash(y,x+77,s+P.seed*17)); float r3=h01(ihash(x+13,y+5,s*3+P.seed*7));
      // 층화 샘플링
      uniform float sx=(s+0.5f)/P.spp; uniform float sy=sx*0.618034f*P.spp; sy=sy-floor(sy);
      float jx=P.spp>1?fract(sx+r1*0.5f/P.spp):0.5f; float jy=P.spp>1?fract(sy+r2/P.spp):0.5f;
      float tm=(s+r3)/P.spp; // 셔터 시간(모션 블러)
      float u=(2*(x+jx)/W-1)*P.tanx; float v=(1-2*(y+jy)/H)*P.tany;
      float R[9]; for(uniform int k=0;k<9;k++)R[k]=mixf(P.R[k],P.R2[k],tm);
      float3 d=norm(v3(R[0]*u+R[3]*v+R[6],R[1]*u+R[4]*v+R[7],R[2]*u+R[5]*v+R[8]));
      float3 o=v3(mixf(P.pos[0],P.pos2[0],tm),mixf(P.pos[1],P.pos2[1],tm),mixf(P.pos[2],P.pos2[2],tm));
      float<4> c;
      if(P.mode==0)c=background(o,d,P,w);
      else if(P.mode==1||P.mode==2)c=sceneRocks(o,d,P,w,r3);
      else if(P.mode==3)c=sceneCloud(o,d,P,w,r3);
      else if(P.mode==4)c=sceneSurface(o,d,P,w,r3);
      else c=sceneMoon(o,d,P,w,r3);
      // 한 샘플이 너무 밝아 생기는 반짝이 잡음 억제
      for(uniform int k=0;k<3;k++)c[k]=min(c[k],14.0f);
      acc=acc+c;
    }
    acc=acc*(1.0f/P.spp); for(uniform int k=0;k<4;k++)out[(y*W+x)*4+k]=acc[k];
  }
}
// 별·먼지 입자: 셔터 동안 움직인 궤적을 선으로 그림
export void splat(uniform const float a[],uniform const float b[],uniform const float rgb[],uniform const float sz[],uniform int n,uniform float img[],uniform int W,uniform int H,uniform int useA){
  for(uniform int i=0;i<n;i++){
    uniform float x0=a[2*i]; uniform float y0=a[2*i+1]; uniform float x1=b[2*i]; uniform float y1=b[2*i+1]; uniform float s=sz[i]; uniform float L=sqrt((x1-x0)*(x1-x0)+(y1-y0)*(y1-y0));
    uniform float R=s*2.6f; uniform int xa=max(0,(uniform int)floor(min(x0,x1)-R)); uniform int xb=min(W-1,(uniform int)ceil(max(x0,x1)+R)); uniform int ya=max(0,(uniform int)floor(min(y0,y1)-R)); uniform int yb=min(H-1,(uniform int)ceil(max(y0,y1)+R));
    if(xa>xb||ya>yb||L>1500)continue;
    uniform float k=1/(s*s); uniform float dx=x1-x0; uniform float dy=y1-y0; uniform float il=L>0.01f?1/(L*L):0; uniform float e=1/(1+L/(s*1.77f));
    for(uniform int y=ya;y<=yb;y++)foreach(x=xa...xb+1){
      float px=x+0.5f-x0; float py=y+0.5f-y0; float t=sat((px*dx+py*dy)*il); float qx=px-dx*t; float qy=py-dy*t; float g=exp(-(qx*qx+qy*qy)*k)*e;
      int o=(y*W+x)*4; if(useA)g*=img[o+3]; img[o]+=g*rgb[3*i];img[o+1]+=g*rgb[3*i+1];img[o+2]+=g*rgb[3*i+2];
    }
  }
}
