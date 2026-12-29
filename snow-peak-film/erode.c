// 물방울 수력 침식 + 열 침식(사면 붕괴) + 눈 쌓기  — 산을 진짜 산처럼 깎는다
#include <math.h>
#include <stdlib.h>
#include <string.h>
static inline float rnd(unsigned*s){*s^=*s<<13;*s^=*s>>17;*s^=*s<<5;return(*s&0xffffff)/16777216.f;}
void hydro(float*h,int n,float cell,long drops,int seed){
 #pragma omp parallel
 {
 #pragma omp for schedule(dynamic,2000)
 for(long d=0;d<drops;d++){unsigned s=(unsigned)(d*2654435761u+seed*977+1);for(int k=0;k<4;k++)rnd(&s);float x=rnd(&s)*(n-3)+1,y=rnd(&s)*(n-3)+1,dx=0,dy=0,v=1,w=1,c=0;
  for(int it=0;it<90;it++){int X=x,Y=y;float u=x-X,t=y-Y;float*p=h+Y*n+X;float a=p[0],b=p[1],e=p[n],f=p[n+1];float gx=((b-a)*(1-t)+(f-e)*t),gy=((e-a)*(1-u)+(f-b)*u),H=a*(1-u)*(1-t)+b*u*(1-t)+e*(1-u)*t+f*u*t;
   dx=dx*.12f-gx*.88f;dy=dy*.12f-gy*.88f;float l=sqrtf(dx*dx+dy*dy);if(l<1e-6f)break;dx/=l;dy/=l;x+=dx;y+=dy;if(x<1||y<1||x>=n-2||y>=n-2)break;
   int X2=x,Y2=y;float u2=x-X2,t2=y-Y2;float*q=h+Y2*n+X2;float H2=q[0]*(1-u2)*(1-t2)+q[1]*u2*(1-t2)+q[n]*(1-u2)*t2+q[n+1]*u2*t2,dh=H2-H;
   float cap=fmaxf(-dh/cell,.02f)*v*w*3.2f*cell*.12f;
   if(c>cap||dh>0){float dep=dh>0?fminf(dh,c):(c-cap)*.25f;c-=dep;p[0]+=dep*(1-u)*(1-t);p[1]+=dep*u*(1-t);p[n]+=dep*(1-u)*t;p[n+1]+=dep*u*t;}
   else{float er=fminf((cap-c)*.30f,-dh);c+=er;for(int j=-1;j<=2;j++)for(int i=-1;i<=2;i++){int xi=X+i,yi=Y+j;if(xi<0||yi<0||xi>=n||yi>=n)continue;float r=1-sqrtf((i-u)*(i-u)+(j-t)*(j-t))/2.3f;if(r>0)h[yi*n+xi]-=er*r*.24f;}}
   v=sqrtf(fmaxf(v*v-dh/cell*1.2f,.05f));if(v>5)v=5;w*=.982f;}}
 }}
void thermal(float*h,int n,float maxd,int it){float*o=malloc((long)n*n*4);for(int k=0;k<it;k++){memcpy(o,h,(long)n*n*4);
#pragma omp parallel for
 for(int y=1;y<n-1;y++)for(int x=1;x<n-1;x++){float c=o[y*n+x],s=0;for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){if(!i&&!j)continue;float m=(i&&j)?maxd*1.414f:maxd,d=o[(y+j)*n+x+i]-c;if(d>m)s+=(d-m);else if(d<-m)s+=(d+m);}h[y*n+x]=c+s*.10f;}}free(o);}
