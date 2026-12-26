#define main old_main
#include "../blackhole-short/bh.cpp"
#undef main
int main(){state(5.f);lightning=0;int n=1800;Cam c;c.W=c.H=n;c.look({0,2,-900},L0,62,0);vector<float>o(n*n*4);
#pragma omp parallel for schedule(dynamic,8)
for(int j=0;j<n;j++)for(int i=0;i<n;i++){V s{};for(int k=0;k<4;k++){F q;V x=bhRay(c.o,norm(c.rayu(i+.25f+.5f*(k&1),j+.25f+.5f*(k>>1))),q);s+=x*.25f;}float*p=&o[((n-1-j)*n+i)*4];p[0]=s.x;p[1]=s.y;p[2]=s.z;p[3]=1;}
FILE*f=fopen("sky.raw","wb");fwrite(o.data(),4,o.size(),f);fclose(f);}
