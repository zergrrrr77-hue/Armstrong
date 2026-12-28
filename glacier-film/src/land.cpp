// Far glacier + mountain walls as one eroded height field (particle hydraulic erosion).  land out.bin N
#include "field.h"
#include <cstdio>
#include <random>
#include <string>
using namespace std;
int main(int c,char**a){int N=atoi(a[2]);const float L=9000,x0=-4500,y0=60,d=L/N;vector<float>h(N*N),ice(N*N);
  auto val=[&](float x,float y){return -140*sinf(y/2300)+180*noise(y/2600,3,0,400);}; // valley axis
  #pragma omp parallel for
  for(int j=0;j<N;j++)for(int i=0;i<N;i++){float x=x0+i*d,y=y0+j*d;float wx=x+260*fbm(x/900,y/900,1,3,401),wy=y+260*fbm(x/900,y/900,9,3,402);
    float r=.62f*ridged(wx/3100,wy/3100,0,7,403)+.42f*(.5f+fbm(wx/2400,wy/2400,0,7,406));float half=1050+.10f*y+160*noise(y/800,1,0,404);float u=(fabs(x-val(x,y))-half);
    float wall=sstep(-60,1900,u),back=sstep(4200,7600,y);float m=max(wall,back);
    float z=-60+m*(180+1650*powf(r,1.5f))+90*sstep(-100,300,u)*fbm(wx/260,wy/260,0,5,405);h[j*N+i]=z;}
  mt19937 R(1);uniform_real_distribution<float>U(0,1);
  for(long k=0;k<(long)N*N*2/3;k++){float x=U(R)*(N-3)+1,y=U(R)*(N-3)+1,dx=0,dy=0,v=1,w=1,s=0;
    for(int t=0;t<70;t++){int i=x,j=y;float u=x-i,q=y-j;float*p=&h[j*N+i];float gx=((p[1]-p[0])*(1-q)+(p[N+1]-p[N])*q)/d,gy=((p[N]-p[0])*(1-u)+(p[N+1]-p[1])*u)/d;float h0=mixf(mixf(p[0],p[1],u),mixf(p[N],p[N+1],u),q);
      dx=dx*.08f-gx*.92f;dy=dy*.08f-gy*.92f;float l=hypotf(dx,dy);if(l<1e-4f)break;dx/=l;dy/=l;x+=dx;y+=dy;if(x<1||y<1||x>=N-2||y>=N-2)break;int I=x,J=y;float U_=x-I,V_=y-J;float*n=&h[J*N+I];float h1=mixf(mixf(n[0],n[1],U_),mixf(n[N],n[N+1],U_),V_),dh=h1-h0;
      float cap=max(-dh/d,.03f)*v*w*5.f;if(s>cap||dh>0){float e=dh>0?min(dh,s):(s-cap)*.25f;s-=e;p[0]+=e*(1-u)*(1-q);p[1]+=e*u*(1-q);p[N]+=e*(1-u)*q;p[N+1]+=e*u*q;}
      else{float e=min((cap-s)*.28f,-dh);s+=e;for(int b=-1;b<=1;b++)for(int g=-1;g<=1;g++){int X=i+g,Y=j+b;if(X>0&&Y>0&&X<N&&Y<N)h[Y*N+X]-=e*(b||g?.09f:.28f);}}
      v=sqrtf(max(0.f,v*v-dh*.35f));w*=.975f;}}
  // talus: slopes above ~44 degrees shed material downhill
  for(int it=0;it<90;it++){vector<float>g=h;
    #pragma omp parallel for
    for(int j=1;j<N-1;j++)for(int i=1;i<N-1;i++){float a=0;const int o[8]={1,-1,N,-N,N+1,N-1,-N+1,-N-1};for(int k=0;k<8;k++){float dd=d*(k<4?1:1.414f),t=dd*(.92f+.35f*noise(i*.02f,j*.02f,0,420)),e=h[j*N+i]-h[j*N+i+o[k]];if(e>t)a-=.09f*(e-t);else if(e<-t)a+=.09f*(-e-t);}g[j*N+i]+=a;}
    swap(g,h);}
  // glacier surface fills the valley: gently rising, crevassed, convex across
  #pragma omp parallel for
  for(int j=0;j<N;j++)for(int i=0;i<N;i++){float x=x0+i*d,y=y0+j*d;float g=108+.062f*y+ (y>1800?(y-1800)*.05f:0)-pow((x-val(x,y))/1500,2)*30+14*fbm(x/240,y/240,0,3,410);
    float cv=ridged(x/70+.4f*noise(x/60,y/60,0,412),y/24,0,3,411);g+=(13*(cv-.5f)+4.5f*(ridged(x/22,y/13,0,2,413)-.5f))*mixf(1,.45f,sstep(700,4000,y));
    if(y<470&&fabs(x)<1510)g-=70*sstep(470,430,y);h[j*N+i]>g?ice[j*N+i]=0:(h[j*N+i]=g,ice[j*N+i]=1);}
  FILE*o=fopen(a[1],"wb");fwrite(h.data(),4,h.size(),o);fwrite(ice.data(),4,ice.size(),o);fclose(o);}
