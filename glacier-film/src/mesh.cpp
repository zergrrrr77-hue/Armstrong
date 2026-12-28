// Builds: fractured calving pieces, static glacier front, far glacier, plus physics proxies.
#include "field.h"
#include <cstdio>
#include <string>
#include <random>
#include <omp.h>
#include <unordered_map>
using namespace std;
struct Mesh{vector<V3>v;vector<int>q;vector<uint32_t>fresh;};
template<class F> void nets(V3 lo,int nx,int ny,int nz,float h,F&f,Mesh&m){ // naive surface nets on a dense block
  vector<float>g((size_t)nx*ny*nz);auto id=[&](int i,int j,int k){return(size_t)(k*ny+j)*nx+i;};
  bool a=0,b=0;
  for(int k=0;k<nz;k++)for(int j=0;j<ny;j++)for(int i=0;i<nx;i++){float s=f(V3{lo.x+i*h,lo.y+j*h,lo.z+k*h});g[id(i,j,k)]=s;(s<0?a:b)=1;}
  if(!a||!b)return;
  vector<int>vi(g.size(),-1);
  for(int k=0;k<nz-1;k++)for(int j=0;j<ny-1;j++)for(int i=0;i<nx-1;i++){
    float c[8];int in=0;for(int t=0;t<8;t++){c[t]=g[id(i+(t&1),j+((t>>1)&1),k+(t>>2))];in+=c[t]<0;}
    if(in==0||in==8)continue;V3 s{0,0,0};int n=0;
    for(int t=0;t<8;t++)for(int ax=0;ax<3;ax++){int u=t|(1<<ax);if(u==t)continue;if((c[t]<0)==(c[u]<0))continue;
      float w=c[t]/(c[t]-c[u]);V3 e{float(t&1),float((t>>1)&1),float(t>>2)};(ax==0?e.x:ax==1?e.y:e.z)+=w;s=s+e;n++;}
    s=s*(1.f/n);vi[id(i,j,k)]=m.v.size();m.v.push_back({lo.x+(i+s.x)*h,lo.y+(j+s.y)*h,lo.z+(k+s.z)*h});}
  auto quad=[&](int A,int B,int C,int D,bool fl){if(A<0||B<0||C<0||D<0)return;if(fl)swap(B,D);m.q.insert(m.q.end(),{A,B,C,D});};
  for(int k=1;k<nz-1;k++)for(int j=1;j<ny-1;j++)for(int i=1;i<nx-1;i++){float s=g[id(i,j,k)];bool in=s<0;
    if(in!=(g[id(i+1,j,k)]<0))quad(vi[id(i,j-1,k-1)],vi[id(i,j,k-1)],vi[id(i,j,k)],vi[id(i,j-1,k)],!in);
    if(in!=(g[id(i,j+1,k)]<0))quad(vi[id(i-1,j,k-1)],vi[id(i-1,j,k)],vi[id(i,j,k)],vi[id(i,j,k-1)],!in);
    if(in!=(g[id(i,j,k+1)]<0))quad(vi[id(i-1,j-1,k)],vi[id(i,j-1,k)],vi[id(i,j,k)],vi[id(i-1,j,k)],!in);}
}
// per vertex RGBA8: sRGB ice colour + fresh-fracture mask in alpha
void attrs(Mesh&m){vector<V3>n(m.v.size(),V3{0,0,0});for(size_t i=0;i<m.q.size();i+=4){V3 a=m.v[m.q[i]],b=m.v[m.q[i+1]],c=m.v[m.q[i+2]],d=m.v[m.q[i+3]];V3 u=cross(c-a,d-b);for(int k=0;k<4;k++)n[m.q[i+k]]=n[m.q[i+k]]+u;}
  auto e=[](float x){x=sat(x);return (uint32_t)(255*(x<.0031308f?12.92f*x:1.055f*powf(x,1/2.4f)-.055f)+.5f);};
  for(size_t i=0;i<m.v.size();i++){V3 p=m.v[i],d=n[i]*(1/(len(n[i])+1e-9f));float fr=sstep(.25f,1.8f,-glacier(p));
    float o=sat(.5f*glacier(p+d*3.5f,0)/3.5f+.5f*glacier(p+d*9,0)/9);V3 c=iceColor(p,d,fr,o);
    m.fresh.push_back(e(c.x)|e(c.y)<<8|e(c.z)<<16|(uint32_t)(fr*255)<<24);}}
template<class T>void wr(string f,const vector<T>&v){FILE*o=fopen(f.c_str(),"wb");fwrite(v.data(),sizeof(T),v.size(),o);fclose(o);}
struct Seeds{vector<V3>s;unordered_map<int,vector<int>>g;float c=16;
  int key(int i,int j,int k){return (i+200)*160000+(j+200)*400+k+100;}
  void add(V3 p){g[key(floorf(p.x/c),floorf(p.y/c),floorf(p.z/c))].push_back(s.size());s.push_back(p);}
  template<class F>void near(V3 p,int R,F f){int I=floorf(p.x/c),J=floorf(p.y/c),K=floorf(p.z/c);
    for(int i=I-R;i<=I+R;i++)for(int j=J-R;j<=J+R;j++)for(int k=K-R;k<=K+R;k++){auto it=g.find(key(i,j,k));if(it!=g.end())for(int a:it->second)f(a);}}};
int main(int c,char**av){
  string out=av[1];float hp=atof(av[2]),hs=atof(av[3]);string what=c>4?av[4]:"all";
  // variable-density Poisson seeds
  Seeds S;mt19937 R(5);auto U=[&]{return uniform_real_distribution<float>(0,1)(R);};
  auto rad=[&](V3 p){float n=.5f+.9f*noise(p.x/34,p.y/30,p.z/30,81);float r=mixf(7.f,18.f,sat(n));return r*mixf(.62f,1.f,sstep(0,45,p.z));};
  for(int t=0;t<700000;t++){V3 p{XC0-60+U()*(XC1-XC0+120),-60+U()*220,-32+U()*215};
    if(glacier(p,0)>6)continue;float r=rad(p);bool ok=1;
    S.near(p,1,[&](int a){V3 d=S.s[a]-p;d.z*=.62f;if(dot(d,d)<r*r)ok=0;});if(ok)S.add(p);}
  int N=S.s.size();vector<char>dyn(N);int nd=0;for(int i=0;i<N;i++)nd+=dyn[i]=calving(S.s[i])&&S.s[i].x>XC0&&S.s[i].x<XC1;
  printf("seeds %d dynamic %d\n",N,nd);
  const float ZS=.62f; // metric squashed in z -> taller blocks
  auto M=[&](V3 a){a.z*=ZS;return a;};
  if(what=="test"){}else if(what!="static"){
    vector<int>ids;for(int i=0;i<N;i++)if(dyn[i])ids.push_back(i);
    vector<Mesh>ms(ids.size());
    #pragma omp parallel for schedule(dynamic,4)
    for(size_t n=0;n<ids.size();n++){int k=ids[n];V3 s=S.s[k],ms0=M(s);vector<pair<V3,float>>pl;
      S.near(s,3,[&](int a){if(a==k)return;V3 e=M(S.s[a])-ms0;float l=len(e);if(l>50)return;e=e*(1/l);V3 mid=(M(S.s[a])+ms0)*.5f;pl.push_back({e,dot(e,mid)});});
      auto cell=[&](V3 q){q=M(q);float d=-1e9;for(auto&p:pl)d=max(d,dot(p.first,q)-p.second);return d;};
      // bbox of the convex cell by ray probing
      V3 lo=s,hi=s;for(int a=0;a<400;a++){float z=1-2*(a+.5f)/400,r=sqrt(1-z*z),ph=a*2.399963f;V3 dr{r*cosf(ph),r*sinf(ph),z};float t=45;
        V3 md=M(dr);for(auto&p:pl){float dn=dot(p.first,md);if(dn>1e-4f)t=min(t,(p.second-dot(p.first,ms0))/dn);}
        V3 e=s+dr*t;lo={min(lo.x,e.x),min(lo.y,e.y),min(lo.z,e.z)};hi={max(hi.x,e.x),max(hi.y,e.y),max(hi.z,e.z)};}
      float pad=5.5f;lo=lo-V3{pad,pad,pad};hi=hi+V3{pad,pad,pad};if(lo.z<-24)lo.z=-24;
      auto f=[&](V3 p){float cd=cell(warp(p))-.9f*hp;if(p.z<-23)return 1.f;if(cd>1.6f*hp)return cd;return max(cd,glacier(p));};
      nets(lo,(hi.x-lo.x)/hp+2,(hi.y-lo.y)/hp+2,(hi.z-lo.z)/hp+2,hp,f,ms[n]);
      attrs(ms[n]);}
    vector<V3>V;vector<int>Q,off,pid;vector<int>ri;vector<float>rp;if(c>5){auto L=[&](auto&v,string f){FILE*i=fopen((string(av[5])+f).c_str(),"rb");fseek(i,0,2);v.resize(ftell(i)/4);rewind(i);if(fread(v.data(),4,v.size(),i)){}fclose(i);};L(ri,"/pids.bin");L(rp,"/pphys.bin");}vector<uint32_t>F;vector<float>phys;vector<V3>hull;int np=0;vector<int>hoff;
    for(size_t n=0;n<ids.size();n++){Mesh&m=ms[n];int rk=-1;if(c>5){if(np<(int)ri.size()&&ri[np]==(int)n)rk=np;else continue;}else if(m.q.size()<4*60)continue;
      double vol=0;double cx=0,cy=0,cz=0;V3 o=m.v[0];
      for(size_t i=0;i<m.q.size();i+=4)for(int t=0;t<2;t++){V3 a=m.v[m.q[i]]-o,b=m.v[m.q[i+1+t]]-o,d=m.v[m.q[i+2+t]]-o;double w=dot(a,cross(b,d))/6;vol+=w;cx+=w*(a.x+b.x+d.x)/4;cy+=w*(a.y+b.y+d.y)/4;cz+=w*(a.z+b.z+d.z)/4;}
      if(rk<0&&vol<12)continue;V3 C{float(cx/vol)+o.x,float(cy/vol)+o.y,float(cz/vol)+o.z};if(rk>=0){C={rp[rk*4],rp[rk*4+1],rp[rk*4+2]};vol=rp[rk*4+3];}pid.push_back(n);
      off.push_back(V.size());off.push_back(Q.size());int b=V.size();for(auto&v:m.v)V.push_back(v-C);for(int q:m.q)Q.push_back(q+0);(void)b;F.insert(F.end(),m.fresh.begin(),m.fresh.end());
      hoff.push_back(hull.size());for(int a=0;a<42;a++){float z=1-2*(a+.5f)/42,r=sqrt(1-z*z),ph=a*2.399963f;V3 d{r*cosf(ph),r*sinf(ph),z};float bst=-1e9;V3 w=C;for(auto&v:m.v){float t=dot(v,d);if(t>bst)bst=t,w=v;}hull.push_back((w-C)*.94f);}
      phys.insert(phys.end(),{C.x,C.y,C.z,(float)vol});np++;}
    off.push_back(V.size());off.push_back(Q.size());
    printf("pieces %d verts %zu quads %zu\n",np,V.size(),Q.size()/4);
    wr(out+"/pids.bin",pid);wr(out+"/pv.bin",V);wr(out+"/pq.bin",Q);wr(out+"/poff.bin",off);wr(out+"/pfresh.bin",F);wr(out+"/pphys.bin",phys);wr(out+"/phull.bin",hull);
  }
  if(what!="pieces"){
    auto dynSdf=[&](V3 p){if(p.x<XC0-45||p.x>XC1+45||p.y>150)return -1e3f;V3 q=M(warp(p));float a=1e9,b=1e9;int ia=-1,ib=-1;
      S.near(p,2,[&](int i){V3 e=M(S.s[i])-q;float d=dot(e,e);if(dyn[i]){if(d<a)a=d,ia=i;}else if(d<b)b=d,ib=i;});
      if(ia<0)return -1e3f;if(ib<0)return 1e3f;return (b-a)/(2*len(M(S.s[ia])-M(S.s[ib])));}; // >0 inside the calved volume
    // near = fine marching, back = coarser
    struct Reg{V3 lo,hi;float h;const char*n;};
    vector<Reg>regs={{{-620,-70,-6},{620,175,200},hs,"s0"},{{-1500,-70,-6},{-620,330,230},hs*2.0f,"s1"},{{620,-70,-6},{1500,330,230},hs*2.0f,"s2"},{{-620,175,40},{620,480,240},hs*1.6f,"s3"}};
    if(what=="test")regs={{{-470,-70,-6},{-225,120,190},hs,"s0"}};
    for(auto&r:regs){int B=24;float w=B*r.h;int nx=ceil((r.hi.x-r.lo.x)/w),ny=ceil((r.hi.y-r.lo.y)/w),nz=ceil((r.hi.z-r.lo.z)/w);
      vector<Mesh>ms(nx*ny*nz);
      #pragma omp parallel for schedule(dynamic,4)
      for(int n=0;n<nx*ny*nz;n++){int i=n%nx,j=n/nx%ny,k=n/nx/ny;V3 lo{r.lo.x+i*w,r.lo.y+j*w,r.lo.z+k*w};
        float cc=glacier(lo+V3{w/2,w/2,w/2},0);if(cc>w*1.7f+10)continue;
        auto f=[&](V3 p){float g=glacier(p);if(g>3*r.h)return g;return max(g,dynSdf(p)+.03f);};
        nets(lo-V3{r.h,r.h,r.h},B+2,B+2,B+2,r.h,f,ms[n]);
        attrs(ms[n]);}
      vector<V3>V;vector<int>Q;vector<uint32_t>F;for(auto&m:ms){int b=V.size();V.insert(V.end(),m.v.begin(),m.v.end());for(int q:m.q)Q.push_back(q+b);F.insert(F.end(),m.fresh.begin(),m.fresh.end());}
      printf("%s verts %zu quads %zu\n",r.n,V.size(),Q.size()/4);
      wr(out+"/"+r.n+"_v.bin",V);wr(out+"/"+r.n+"_q.bin",Q);wr(out+"/"+r.n+"_f.bin",F);}
  }
}
