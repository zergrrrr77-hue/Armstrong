// 능선에서 바람에 찢겨 날리는 눈보라 (볼류메트릭)
#include <math.h>
#include <stdlib.h>
static inline float fr(float x){return x-floorf(x);}
static inline float hs(int a,int b,int c){unsigned h=a*374761393u+b*668265263u+c*1274126177u;h=(h^(h>>13))*1274126177u;return((h^(h>>16))&0xffff)/65535.f;}
static float vn(float x,float y,float z){int X=floorf(x),Y=floorf(y),Z=floorf(z);x-=X;y-=Y;z-=Z;x=x*x*(3-2*x);y=y*y*(3-2*y);z=z*z*(3-2*z);
 #define H(a,b,c) hs(X+a,Y+b,Z+c)
 float a=H(0,0,0)*(1-x)+H(1,0,0)*x,b=H(0,1,0)*(1-x)+H(1,1,0)*x,c=H(0,0,1)*(1-x)+H(1,0,1)*x,d=H(0,1,1)*(1-x)+H(1,1,1)*x;return(a*(1-y)+b*y)*(1-z)+(c*(1-y)+d*y)*z;}
static float fb(float x,float y,float z){return .5f*vn(x,y,z)+.27f*vn(x*2.1f+3,y*2.1f,z*2.1f)+.15f*vn(x*4.3f,y*4.3f+7,z*4.3f)+.08f*vn(x*8.7f,y*8.7f,z*8.7f+2);}
/* zc,sd,st: n×n 격자 [-R,R]² : 능선 높이, 능선에서의 거리, 세기.  wind(2), t, spd */
void plume(const float*dep,int w,int h,const float*c,const float*zc,const float*sd,const float*st,int n,float R,const float*wd,float t,float spd,float dens,const float*sun,const float*scol,const float*amb,float*out,int steps){float asp=(float)h/w;
#pragma omp parallel for schedule(dynamic,4)
 for(int j=0;j<h;j++)for(int i=0;i<w;i++){float*o=out+4*(j*w+i);o[0]=o[1]=o[2]=0;o[3]=1;float px=((i+.5f)/w*2-1)*c[12],py=(1-(j+.5f)/h*2)*c[12]*asp,d[3];for(int k=0;k<3;k++)d[k]=c[9+k]+c[3+k]*px+c[6+k]*py;float len=sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
  float t0=0,t1=dep[j*w+i];for(int k=0;k<2;k++){float a=(-R*.98f-c[k])/d[k],b=(R*.98f-c[k])/d[k];if(a>b){float q=a;a=b;b=q;}if(a>t0)t0=a;if(b<t1)t1=b;}if(d[2]!=0){float a=(1500-c[2])/d[2],b=(3700-c[2])/d[2];if(a>b){float q=a;a=b;b=q;}if(a>t0)t0=a;if(b<t1)t1=b;}if(t1<=t0)continue;
  float mu=(d[0]*sun[0]+d[1]*sun[1]+d[2]*sun[2])/len;float g=.62f,ph=(1-g*g)/powf(1+g*g-2*g*mu,1.5f)*.55f+.35f;float ds=(t1-t0)/steps,T=1,S=0,A=0;float jt=hs(i,j,(int)(t*24));
  for(int k=0;k<steps;k++){float q=t0+(k+jt)*ds,x=c[0]+d[0]*q,y=c[1]+d[1]*q,z=c[2]+d[2]*q;float u=(x/R*.5f+.5f)*(n-1),v=(y/R*.5f+.5f)*(n-1);int X=u,Y=v;if(X<0||Y<0||X>=n-1||Y>=n-1)continue;u-=X;v-=Y;
   #define B(m) ((m[Y*n+X]*(1-u)+m[Y*n+X+1]*u)*(1-v)+(m[(Y+1)*n+X]*(1-u)+m[(Y+1)*n+X+1]*u)*v)
   float e=B(st);if(e<.01f)continue;float s=B(sd),zz=B(zc);float a=x*wd[0]+y*wd[1]-spd*t,b=-x*wd[1]+y*wd[0];float nn=fb(a*.0052f,b*.0125f+1.3f*vn(a*.002f,b*.002f,t*.12f),z*.0135f+t*.10f);float wz=9+.13f*s;float dz=(z-zz-.10f*s-(nn-.5f)*.55f*s)/wz;if(fabsf(dz)>3)continue;
   float m=(nn-.36f)*3.6f;if(m<=0)continue;float de=dens*e*expf(-s/430)*expf(-dz*dz)*m*fminf(s/14,1);float al=1-expf(-de*ds*len);S+=T*al;T*=1-al;}
  for(int k=0;k<3;k++)o[k]=S*(scol[k]*ph+amb[k]);o[3]=T;}}
