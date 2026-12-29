// 눈보라: 거센 돌풍의 눈안개(레이마칭) + 바람에 쓸리는 눈송이(모션블러 스트릭)
#include <math.h>
#include <stdlib.h>
#define NT 96
static float*T3=0;
static inline float hs(int a,int b,int c){unsigned h=a*374761393u+b*668265263u+c*1274126177u;h=(h^(h>>13))*1274126177u;return((h^(h>>16))&0xffff)/65535.f;}
static void init(){if(T3)return;float*q=malloc(NT*NT*NT*4);
#pragma omp parallel for
 for(int k=0;k<NT;k++)for(int j=0;j<NT;j++)for(int i=0;i<NT;i++){float s=0,a=.5f;int per=4;for(int o=0;o<5;o++){float x=(float)i/NT*per,y=(float)j/NT*per,z=(float)k/NT*per;int X=x,Y=y,Z=z;x-=X;y-=Y;z-=Z;x=x*x*(3-2*x);y=y*y*(3-2*y);z=z*z*(3-2*z);
  #define H(a1,b1,c1) hs((X+a1)%per+o*37,(Y+b1)%per+o*11,(Z+c1)%per)
  float v=((H(0,0,0)*(1-x)+H(1,0,0)*x)*(1-y)+(H(0,1,0)*(1-x)+H(1,1,0)*x)*y)*(1-z)+((H(0,0,1)*(1-x)+H(1,0,1)*x)*(1-y)+(H(0,1,1)*(1-x)+H(1,1,1)*x)*y)*z;s+=a*(v-.5f);a*=.55f;per*=2;}q[(k*NT+j)*NT+i]=s*2;}T3=q;}
static inline float t3(float x,float y,float z){x=(x-floorf(x))*NT;y=(y-floorf(y))*NT;z=(z-floorf(z))*NT;int X=x,Y=y,Z=z;x-=X;y-=Y;z-=Z;int x0=X%NT,x1=(X+1)%NT,y0=(Y%NT)*NT,y1=((Y+1)%NT)*NT,z0=(Z%NT)*NT*NT,z1=((Z+1)%NT)*NT*NT;
 return((T3[z0+y0+x0]*(1-x)+T3[z0+y0+x1]*x)*(1-y)+(T3[z0+y1+x0]*(1-x)+T3[z0+y1+x1]*x)*y)*(1-z)+((T3[z1+y0+x0]*(1-x)+T3[z1+y0+x1]*x)*(1-y)+(T3[z1+y1+x0]*(1-x)+T3[z1+y1+x1]*x)*y)*z;}
/* p: 0 기본밀도 1 돌풍밀도 2 돌풍크기 3 풍속 4 문턱 5 지면눈날림밀도 6 지면눈날림높이 7 근거리결밀도 8 최대거리 9 하늘쪽 밝기폭 10 시간
   hm: 지형높이 n×n [-R,R]²,  wd 바람(2),  c0 어두운색 c1 밝은색 ld 빛 방향 */
void storm(const float*dep,int w,int h,const float*c,const float*hm,int n,float R,const float*p,const float*wd,const float*c0,const float*c1,const float*ld,float*out,int steps,int seed){init();float asp=(float)h/w,t=p[10];
#pragma omp parallel for schedule(dynamic,4)
 for(int j=0;j<h;j++)for(int i=0;i<w;i++){float*o=out+4*(j*w+i);float px=((i+.5f)/w*2-1)*c[12],py=(1-(j+.5f)/h*2)*c[12]*asp,d[3];for(int k=0;k<3;k++)d[k]=c[9+k]+c[3+k]*px+c[6+k]*py;float len=sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);float D=dep[j*w+i];if(D>p[8])D=p[8];
  float mu=(d[0]*ld[0]+d[1]*ld[1]+d[2]*ld[2])/len;float T=1,S=0,A=0,prev=.5f,jt=hs(i,j,seed);float lr=logf(D/.5f);
  for(int k=0;k<steps;k++){float q1=.5f*expf(lr*(k+1)/steps);float q=prev+(q1-prev)*jt,ds=(q1-prev)*len;prev=q1;float x=c[0]+d[0]*q,y=c[1]+d[1]*q,z=c[2]+d[2]*q;float a=x*wd[0]+y*wd[1],b=-x*wd[1]+y*wd[0];
   float s=p[2];float g=t3((a-p[3]*t)/(s*2.1f),b/(s*1.25f)+.05f*t,z/s+.03f*t);float g2=t3((a-p[3]*1.5f*t)/(s*.62f),b/(s*.30f),(z)/(s*.26f)+.07f*t);float gu=(g*1.15f+g2*.55f+.5f-p[4])*2.2f;if(gu<0)gu=0;if(gu>1.8f)gu=1.8f;
   float de=p[0]+p[1]*gu;
   float u=(x/R*.5f+.5f)*(n-1),v=(y/R*.5f+.5f)*(n-1);int X=u,Y=v;if(X>=0&&Y>=0&&X<n-1&&Y<n-1){u-=X;v-=Y;float hh=(hm[Y*n+X]*(1-u)+hm[Y*n+X+1]*u)*(1-v)+(hm[(Y+1)*n+X]*(1-u)+hm[(Y+1)*n+X+1]*u)*v;float ab=z-hh;if(ab<0)ab=0;float e=expf(-ab/p[6]);if(e>.01f){float l=p[6]*9;float m=t3((a-p[3]*.9f*t)/(l*2.6f),b/(l*.42f),z/(l*.5f)+.2f*t);m=(m+.13f)*4;if(m>0)de+=p[5]*e*m*(.4f+gu);}}
   if(q<90&&p[7]>0){float m=t3((a-p[3]*1.1f*t)/16.f,b/7.f,z/5.5f+.25f*t)+.05f;if(m>0)de+=p[7]*m*(.3f+gu)*(1-q/90);}
   float al=1-expf(-de*ds);float li=.5f+.5f*g*1.3f+.25f*(gu>1?1:gu);S+=T*al*li;A+=T*al;T*=1-al;if(T<.003f)break;}
  float b=A>0?S/A:0;float l=b*.75f+.5f*powf(.5f+.5f*mu,3)*p[9];if(l<0)l=0;if(l>1.4f)l=1.4f;for(int k=0;k<3;k++)o[k]=A*(c0[k]*(1-l)+c1[k]*l);o[3]=T;}}
/* 눈송이: 카메라를 따라다니는 상자(B)에 감싸 반복. 셔터 동안의 이동을 선으로 그림 */
void flakes(float*im,const float*dep,int w,int h,const float*cA,const float*cB,const float*pos,const float*rn,int n,const float*V,float B,float t,float sh,float size,float focus,float coc,float bright,const float*col,float turb,float cs){init();float asp=(float)h/w;
 #pragma omp parallel for schedule(dynamic,256)
 for(int i=0;i<n;i++){float S[2][3];int ok=1;float P0[3];
  for(int e=0;e<2;e++){float tt=t+(e?sh:0);const float*c=e?cB:cA;float P[3];float r=rn[3*i],r2=rn[3*i+1];float sp=.75f+.5f*r;
   for(int k=0;k<3;k++){float q=pos[3*i+k]*B+V[k]*tt*(k==2?.6f+.8f*r2:sp)+turb*sinf(tt*(2.2f+3*r)+r2*40+k*2.1f+pos[3*i]*9)*(k==2?.8f:.55f)-c[k]*cs;if(e==0){P0[k]=floorf(q/B+.5f)*B;}P[k]=q-P0[k];}
   float z=P[0]*c[9]+P[1]*c[10]+P[2]*c[11];if(z<.12f){ok=0;break;}float u=(P[0]*c[3]+P[1]*c[4]+P[2]*c[5])/(z*c[12]),v=(P[0]*c[6]+P[1]*c[7]+P[2]*c[8])/(z*c[12]*asp);S[e][0]=(u*.5f+.5f)*w;S[e][1]=(.5f-v*.5f)*h;S[e][2]=z;}
  if(!ok)continue;float mx=.5f*(S[0][0]+S[1][0]),my=.5f*(S[0][1]+S[1][1]),z=S[0][2];float dx=S[1][0]-S[0][0],dy=S[1][1]-S[0][1],L=sqrtf(dx*dx+dy*dy);if(L>w*.5f)continue;if(mx<-L||my<-L||mx>w+L||my>h+L)continue;int X=mx<0?0:mx>=w?w-1:mx,Y=my<0?0:my>=h?h-1:my;if(dep[Y*w+X]<z)continue;
  float f=w*.5f/cA[12];float r=size*(.32f+1.5f*rn[3*i+2]*rn[3*i+2]*rn[3*i+2])*f/z;float bl=fabsf(1/z-1/focus)*coc*f;float R=sqrtf(r*r+bl*bl+.30f);if(R>70)continue;float edge=1-fmaxf(fmaxf(fabsf(S[0][2])/(B*.5f)-.75f,0)*4,0);if(edge<=0)continue;
  float I=bright*(.35f+.65f*rn[3*i+1])*edge*(r*r+.02f)/(R*R)*(2*R)/(2*R+L);if(I<.002f)continue;if(I>1)I=1;float l2=L*L+1e-6f;{float m=.62f+1.5f*t3((mx+w*.35f*t)/(w*.9f),my/(h*1.1f),t*.23f);if(m<.12f)m=.12f;if(m>1)m=1;I*=m;}int x0=fminf(S[0][0],S[1][0])-R*1.9f,x1=fmaxf(S[0][0],S[1][0])+R*1.9f,y0=fminf(S[0][1],S[1][1])-R*1.9f,y1=fmaxf(S[0][1],S[1][1])+R*1.9f;if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=w)x1=w-1;if(y1>=h)y1=h-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float ax=x+.5f-S[0][0],ay=y+.5f-S[0][1];float q=(ax*dx+ay*dy)/l2;q=q<0?0:q>1?1:q;ax-=q*dx;ay-=q*dy;float d=(ax*ax+ay*ay)/(R*R);if(d>3.6f)continue;float e4=2*q-1;e4*=e4;float k=I*expf(-d*1.35f)*(L>R?1-.8f*e4*e4:1);float*o=im+3*(y*w+x);for(int m=0;m<3;m++)o[m]+=k*(col[m]-o[m]);}}}
