// 노이즈 / 볼류메트릭 안개 / 깊이 재투영 / 하늘 (OpenMP)
#include <math.h>
#include <stdlib.h>
#include <string.h>
static inline unsigned h3(int x,int y,int z){unsigned h=x*374761393u+y*668265263u+z*2147483647u*3u+z*1274126177u;h=(h^(h>>13))*1274126177u;return h^(h>>16);}
static inline float gr(int X,int Y,int Z,float x,float y,float z){unsigned h=h3(X,Y,Z)&15;float u=h<8?x:y,v=h<4?y:(h==12||h==14?x:z);return((h&1)?-u:u)+((h&2)?-v:v);}
static inline float fd(float t){return t*t*t*(t*(t*6-15)+10);}
static inline float L(float a,float b,float t){return a+(b-a)*t;}
static float pn(float x,float y,float z){int X=floorf(x),Y=floorf(y),Z=floorf(z);x-=X;y-=Y;z-=Z;float u=fd(x),v=fd(y),w=fd(z);
 return L(L(L(gr(X,Y,Z,x,y,z),gr(X+1,Y,Z,x-1,y,z),u),L(gr(X,Y+1,Z,x,y-1,z),gr(X+1,Y+1,Z,x-1,y-1,z),u),v),
          L(L(gr(X,Y,Z+1,x,y,z-1),gr(X+1,Y,Z+1,x-1,y,z-1),u),L(gr(X,Y+1,Z+1,x,y-1,z-1),gr(X+1,Y+1,Z+1,x-1,y-1,z-1),u),v),w);}
void fbm(const float*x,const float*y,const float*z,float*o,long n,int oct){
#pragma omp parallel for schedule(static)
 for(long i=0;i<n;i++){float a=1,s=0,f=1;for(int k=0;k<oct;k++){s+=a*pn(x[i]*f+k*17.3f,y[i]*f+k*5.1f,z[i]*f-k*9.7f);a*=.5f;f*=2.03f;}o[i]=s;}}
// 타일링 3D 노이즈 텍스처
#define NT 96
static float *T3=0;
static void initT(){if(T3)return;T3=malloc(NT*NT*NT*4);
#pragma omp parallel for
 for(int k=0;k<NT;k++)for(int j=0;j<NT;j++)for(int i=0;i<NT;i++){float s=0,a=.5f;int per=6;
  for(int o=0;o<4;o++){float x=(float)i/NT*per,y=(float)j/NT*per,z=(float)k/NT*per;int X=x,Y=y,Z=z;float fx=x-X,fy=y-Y,fz=z-Z,u=fd(fx),v=fd(fy),w=fd(fz);
   #define G(a1,b1,c1) gr((X+a1)%per+o*31,(Y+b1)%per,(Z+c1)%per,fx-a1,fy-b1,fz-c1)
   s+=a*L(L(L(G(0,0,0),G(1,0,0),u),L(G(0,1,0),G(1,1,0),u),v),L(L(G(0,0,1),G(1,0,1),u),L(G(0,1,1),G(1,1,1),u),v),w);a*=.55f;per*=2;}
  T3[(k*NT+j)*NT+i]=s;}}
static inline float t3(float x,float y,float z){x*=NT;y*=NT;z*=NT;int X=floorf(x),Y=floorf(y),Z=floorf(z);float u=x-X,v=y-Y,w=z-Z;
 #define M(a) ((((a)%NT)+NT)%NT)
 int x0=M(X),x1=M(X+1),y0=M(Y)*NT,y1=M(Y+1)*NT,z0=M(Z)*NT*NT,z1=M(Z+1)*NT*NT;
 return L(L(L(T3[z0+y0+x0],T3[z0+y0+x1],u),L(T3[z0+y1+x0],T3[z0+y1+x1],u),v),L(L(T3[z1+y0+x0],T3[z1+y0+x1],u),L(T3[z1+y1+x0],T3[z1+y1+x1],u),v),w);}
/* 카메라: c[0..2]=pos, c[3..5]=right, c[6..8]=up, c[9..11]=fwd, c[12]=tan(hfov/2)  깊이=fwd 방향 거리
   그림자맵 sm: 정사영 카메라 s 와 같은 배치, s[12]=반폭 */
static inline float shadow(const float*sm,int sn,const float*s,float x,float y,float z){float dx=x-s[0],dy=y-s[1],dz=z-s[2];
 float u=(dx*s[3]+dy*s[4]+dz*s[5])/s[12],v=(dx*s[6]+dy*s[7]+dz*s[8])/s[12],d=dx*s[9]+dy*s[10]+dz*s[11];
 if(fabsf(u)>=.999f||fabsf(v)>=.999f)return 1;int i=(u*.5f+.5f)*sn,j=(.5f-v*.5f)*sn;return d<sm[j*sn+i]+.4f?1:0;}
/* 안개. p: 0 균일밀도 1 높이안개밀도 2 기준높이 3 감쇠높이 4 노이즈스케일(m) 5 노이즈강도 6 시간 7 HG g 8 최대거리
   9..11 태양색 12..14 환경색 15 운해밀도 16 운해상단높이 17 운해요철(m) 18 산란증폭(그늘) */
void fog(const float*dep,int w,int h,const float*c,const float*sm,int sn,const float*s,const float*p,float*out,int steps,int seed){
 initT();float asp=(float)h/w,g=p[7];
#pragma omp parallel for schedule(dynamic,4)
 for(int j=0;j<h;j++)for(int i=0;i<w;i++){float px=((i+.5f)/w*2-1)*c[12],py=(1-(j+.5f)/h*2)*c[12]*asp;float d[3];for(int k=0;k<3;k++)d[k]=c[9+k]+c[3+k]*px+c[6+k]*py;
  float len=sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);float D=dep[j*w+i];if(D>p[8])D=p[8];
  float mu=-(d[0]*s[9]+d[1]*s[10]+d[2]*s[11])/len;float ph=(1-g*g)/powf(1+g*g-2*g*mu,1.5f)*.8f+.25f;
  float tr=1,sr=0,ar=0;float jit=((h3(i,j,seed)&1023)+.5f)/1024.f;float prev=0;
  for(int k=0;k<steps;k++){float f1=(k+1.f)/steps;float t1=D*(f1*.35f+.65f*f1*f1);float t=prev+(t1-prev)*jit;float dt=(t1-prev)*len;prev=t1;
   float x=c[0]+d[0]*t,y=c[1]+d[1]*t,z=c[2]+d[2]*t;float q=1.f/p[4];
   float n=t3(x*q+p[6]*.010f,y*q+p[6]*.004f,z*q*1.6f-p[6]*.003f);float n2=t3(x*q*.31f+p[6]*.004f,y*q*.31f+.3f,z*q*.3f);
   float mod=1+p[5]*(n*2.2f+n2*2.5f);if(mod<0.02f)mod=0.02f;
   float hh=(z-p[2])/p[3];float de=(p[0]+p[1]*(hh>0?expf(-hh):1))*mod;
   if(p[15]>0){float top=p[16]+p[17]*(n2*2.4f+n*.9f);float e=(top-z)/7.f;if(e>0)de+=p[15]*(e>1?1:e*e);}
   float ds=de*dt;if(ds<=0)continue;float a=1-expf(-ds);unsigned hq=h3(i*7+k,j*3+1,seed+5);float jr=p[19];float sh=sm?.5f*(shadow(sm,sn,s,x+jr*((hq&255)/128.f-1),y+jr*((hq>>8&255)/128.f-1),z+jr*((hq>>16&255)/128.f-1))+shadow(sm,sn,s,x-jr*((hq>>4&255)/128.f-1),y+jr*((hq>>12&255)/128.f-1),z-jr*((hq>>20&255)/128.f-1))):1;
   if(p[15]>0){float top=p[16]+p[17]*(n2*2.4f+n*.9f);float u=(top-z)/14.f;if(u>0)sh*=expf(-u*1.6f);}
   sr+=tr*a*(sh*ph+p[18]);ar+=tr*a;tr*=1-a;if(tr<.004f)break;}
  float*o=out+4*(j*w+i);for(int k=0;k<3;k++)o[k]=sr*p[9+k]+ar*p[12+k];o[3]=tr;}}
static inline float cub(const float*q,float t){return q[1]+.5f*t*(q[2]-q[0]+t*(2*q[0]-5*q[1]+4*q[2]-q[3]+t*(3*(q[1]-q[2])+q[3]-q[0])));}
static void samp(const float*im,int w,int h,float x,float y,float*o){int X=floorf(x),Y=floorf(y);float u=x-X,v=y-Y;for(int c=0;c<4;c++){float r[4],mn=1e9,mx=-1e9;for(int b=0;b<4;b++){int yy=Y-1+b;yy=yy<0?0:yy>=h?h-1:yy;float q[4];for(int a=0;a<4;a++){int xx=X-1+a;xx=xx<0?0:xx>=w?w-1:xx;q[a]=im[(yy*w+xx)*4+c];if(a>0&&a<3&&b>0&&b<3){if(q[a]<mn)mn=q[a];if(q[a]>mx)mx=q[a];}}r[b]=cub(q,u);}float s=cub(r,v),m=(mx-mn)*.15f;o[c]=s<mn-m?mn-m:s>mx+m?mx+m:s;}}
static inline int proj(const float*c,float asp,const float*P,int w,int h,float*x,float*y,float*z){float d[3]={P[0]-c[0],P[1]-c[1],P[2]-c[2]};*z=d[0]*c[9]+d[1]*c[10]+d[2]*c[11];if(*z<.01f)return 0;
 float u=(d[0]*c[3]+d[1]*c[4]+d[2]*c[5])/(*z*c[12]),v=(d[0]*c[6]+d[1]*c[7]+d[2]*c[8])/(*z*c[12]*asp);*x=(u*.5f+.5f)*w-.5f;*y=(.5f-v*.5f)*h-.5f;return 1;}
static inline void unproj(const float*c,float asp,float fx,float fy,float D,float*P){float px=(fx*2-1)*c[12],py=(1-fy*2)*c[12]*asp;for(int k=0;k<3;k++)P[k]=c[k]+D*(c[9+k]+c[3+k]*px+c[6+k]*py);}
/* 두 키프레임 A,B(RGBA+깊이)를 새 카메라 C 로 재투영. 출력 W×H RGBA + 깊이 */
void interp(const float*A,const float*dA,const float*cA,const float*B,const float*dB,const float*cB,int w,int h,const float*C,float t,float*O,float*dO,int W,int H){
 float asp=(float)h/w;float*z=malloc(w*h*4),*z2=malloc(w*h*4);for(int i=0;i<w*h;i++)z[i]=1e9;
 for(int s=0;s<2;s++){const float*d=s?dB:dA,*c=s?cB:cA;for(int j=0;j<h;j++)for(int i=0;i<w;i++){float P[3],x,y,zz;unproj(c,asp,(i+.5f)/w,(j+.5f)/h,d[j*w+i],P);if(!proj(C,asp,P,w,h,&x,&y,&zz))continue;
   int X=lrintf(x),Y=lrintf(y);if(X<0||Y<0||X>=w||Y>=h)continue;if(zz<z[Y*w+X])z[Y*w+X]=zz;}}
#pragma omp parallel for
 for(int j=0;j<h;j++)for(int i=0;i<w;i++){float v=z[j*w+i];if(v>1e8){float m=0;for(int b=-2;b<=2;b++)for(int a=-2;a<=2;a++){int y=j+b,x=i+a;if(x<0||y<0||x>=w||y>=h)continue;float q=z[y*w+x];if(q<1e8&&q>m)m=q;}if(m<=0){for(int r=3;r<=28&&m<=0;r++)for(int q=-r;q<=r;q++){int ps[4][2]={{i+q,j-r},{i+q,j+r},{i-r,j+q},{i+r,j+q}};for(int k=0;k<4;k++){int x=ps[k][0],y=ps[k][1];if(x<0||y<0||x>=w||y>=h)continue;float g=z[y*w+x];if(g<1e8&&g>m)m=g;}}}
   v=m>0?m:(t<.5f?dA:dB)[j*w+i];}z2[j*w+i]=v;}
#pragma omp parallel for schedule(dynamic,8)
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){float fx=(i+.5f)/W,fy=(j+.5f)/H;int zi=fx*w,zj=fy*h;float D=z2[zj*w+zi];float P[3];unproj(C,asp,fx,fy,D,P);float acc[4]={0},ws=0;
  for(int s=0;s<2;s++){const float*I=s?B:A,*d=s?dB:dA,*c=s?cB:cA;float x,y,zz;if(!proj(c,asp,P,w,h,&x,&y,&zz))continue;if(x<-1||y<-1||x>w||y>h)continue;
   float best=1e9;int X=floorf(x),Y=floorf(y);for(int b=0;b<2;b++)for(int a=0;a<2;a++){int xx=X+a,yy=Y+b;xx=xx<0?0:xx>=w?w-1:xx;yy=yy<0?0:yy>=h?h-1:yy;float e=fabsf(d[yy*w+xx]-zz)/zz;if(e<best)best=e;}
   float k=(s?t:1-t)*(expf(-best*best*2500)+.0008f);float o[4];samp(I,w,h,x,y,o);for(int q=0;q<4;q++)acc[q]+=k*o[q];ws+=k;}
  if(ws<=0){samp(t<.5f?A:B,w,h,fx*w-.5f,fy*h-.5f,acc);ws=1;}
  for(int q=0;q<4;q++)O[(j*W+i)*4+q]=acc[q]/ws;dO[j*W+i]=D;}
 free(z);free(z2);}
// 먼지/송화가루: pos(n,3) 를 투영, 그림자·깊이 검사 후 가우시안 스플랫
void motes(float*img,const float*dep,int w,int h,const float*c,const float*sm,int sn,const float*s,const float*pos,const float*br,int n,const float*col,float size,float focus,float amb){float asp=(float)h/w;
 for(int i=0;i<n;i++){float x,y,z;if(!proj(c,asp,pos+3*i,w,h,&x,&y,&z)||z<.15f)continue;if(x<-60||y<-60||x>w+60||y>h+60)continue;int xi=x<0?0:x>=w?w-1:x,yi=y<0?0:y>=h?h-1:y;if(dep[yi*w+xi]<z)continue;
  float sh=sm?shadow(sm,sn,s,pos[3*i],pos[3*i+1],pos[3*i+2]):1;sh=sh+amb;float r=size*w*.5f/(z*c[12]);float coc=fabsf(1/z-1/focus)*w*.010f;float R=sqrtf(r*r+coc*coc+.5f);if(R>34)R=34;
  float I=br[i]*sh*(r*r+.12f)/(R*R);if(I<.0008f)continue;int q=ceilf(R*2.2f);
  for(int b=-q;b<=q;b++)for(int a=-q;a<=q;a++){int X=xi+a,Y=yi+b;if(X<0||Y<0||X>=w||Y>=h)continue;float e=((X-x)*(X-x)+(Y-y)*(Y-y))/(R*R);float k=I*expf(-e*e);for(int m=0;m<3;m++)img[(Y*w+X)*3+m]+=k*col[m];}}}

/* 저해상 안개 F(lw×lh×4)를 깊이 인식 블러 후 고해상도로 확대 */
void upfog(const float*F,const float*ld,int lw,int lh,const float*D,int W,int H,float*O){float*A=malloc(lw*lh*16),*B=malloc(lw*lh*16);memcpy(A,F,lw*lh*16);
 for(int it=0;it<3;it++){int st=1<<it;
#pragma omp parallel for
  for(int j=0;j<lh;j++)for(int i=0;i<lw;i++){float a[4]={0},ws=0,d0=ld[j*lw+i];for(int b=-1;b<=1;b++)for(int q=-1;q<=1;q++){int x=i+q*st,y=j+b*st;if(x<0||y<0||x>=lw||y>=lh)continue;float d=ld[y*lw+x];float e=fabsf(d-d0)/(d<d0?d:d0);float w=(b?1:2)*(q?1:2)*expf(-e*4);for(int k=0;k<4;k++)a[k]+=w*A[(y*lw+x)*4+k];ws+=w;}for(int k=0;k<4;k++)B[(j*lw+i)*4+k]=a[k]/ws;}
  float*t=A;A=B;B=t;}
#pragma omp parallel for
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){float x=(i+.5f)*lw/W-.5f,y=(j+.5f)*lh/H-.5f;int X=floorf(x),Y=floorf(y);float a[4]={0},ws=0,d0=D[j*W+i];if(d0>1e4f)d0=1e4f;for(int b=-1;b<=2;b++)for(int q=-1;q<=2;q++){int xx=X+q,yy=Y+b;if(xx<0||yy<0||xx>=lw||yy>=lh)continue;float dx=x-xx,dy=y-yy,d=ld[yy*lw+xx];float e=fabsf(d-d0)/(d<d0?d:d0);float w=expf(-(dx*dx+dy*dy)*.9f)*(expf(-e*6)+1e-5f);for(int k=0;k<4;k++)a[k]+=w*A[(yy*lw+xx)*4+k];ws+=w;}for(int k=0;k<4;k++)O[(j*W+i)*4+k]=a[k]/ws;}
 free(A);free(B);}
