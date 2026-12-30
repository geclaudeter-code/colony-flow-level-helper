// Schneller Rechenkern fuer colony.py planen. Gleiche Regeln wie Klasse Spiel in colony.py.
#include <bits/stdc++.h>
using namespace std; typedef unsigned char u8; typedef vector<int> VI;
const u8 ZU=254,AUF=255; int N,W,R,C,KEY; double BB,HH; vector<array<int,4>> nb; VI prio,von; vector<array<double,2>> dist_;
struct Box{short g;signed char c;short n;}; vector<vector<pair<int,int>>> grp; vector<VI> col; vector<VI> ort; vector<VI> tz,tu; VI tf; VI sf;
struct Z{string g; vector<Box> b; array<u8,8> p; bool auf; VI t, s; vector<unsigned long long> r;};
const double MO[6][3]={{4,.4,1},{6,.3,1},{12,.1,0},{2,.3,0},{8,.2,0},{2,.5,1}};
int maxlauf=0;
VI modell(int m,int seed){mt19937 r(seed);uniform_real_distribution<double> u(-5,5);VI l(N);auto&a=MO[m%6];for(int p=0;p<N;p++)l[p]=max(1,(int)(a[0]+a[1]*dist_[p][(int)a[2]]+(seed?u(r):0)+.5));for(int x:l)maxlauf=max(maxlauf,x);return l;}
void flut(string&g,int p,VI&neu){neu.clear();neu.push_back(p);g[p]=AUF;for(size_t i=0;i<neu.size();i++)for(int q:nb[neu[i]])if(q>=0&&(u8)g[q]==ZU){g[q]=AUF;neu.push_back(q);}}
int kopf(const Z&z,int s,int*pos=0){size_t i=z.p[s];while(i<col[s].size()&&col[s][i]<0){int x=col[s][i];if(x==-1?!z.auf:z.s[-x-10]>0)return -1;i++;}if(pos)*pos=i;return i<col[s].size()?col[s][i]:-1;}
bool can(const Z&z,int g){if(z.b.size()+grp[g].size()>5)return 0;for(int s:ort[g]){if(kopf(z,s)!=g)return 0;}return !ort[g].empty();}
VI moeglich(const Z&z){VI r;for(size_t s=0;s<col.size();s++){int g=kopf(z,s);if(g>=0&&find(r.begin(),r.end(),g)==r.end()&&can(z,g))r.push_back(g);}return r;}
typedef unsigned long long u64; const int MW=64; int NW; // Bitfelder ueber prio
// rand: Bloecke, die an eine offene Flaeche grenzen (Index = prio). Wird im Zustand mitgefuehrt, damit nicht jedes Mal das ganze Bild durchsucht wird.
void rand_neu(Z&z){z.r.assign(NW,0);for(int p=0;p<N;p++)if((u8)z.g[p]<32)for(int q:nb[p])if(q>=0&&(u8)z.g[q]==AUF){z.r[prio[p]>>6]|=1ull<<(prio[p]&63);break;}}
Z zug(const Z&z,int gid,const VI&lauf){Z r=z;for(int s:ort[gid]){int i=0;kopf(z,s,&i);r.p[s]=i+1;}for(auto&x:grp[gid])r.b.push_back({(short)gid,(signed char)x.first,(short)x.second});
 static thread_local u64 h[32][MW]; static thread_local int lo[32]; bool akt[32]={};int vor[16];int nbx=r.b.size();for(int j=0;j<nbx;j++){auto&b=r.b[j];vor[j]=b.n;if(b.n>0&&!akt[b.c]){akt[b.c]=1;memset(h[b.c],0,NW*8);lo[b.c]=NW;}} string&g=r.g;
 auto rein=[&](int c,int q){int k=prio[q];h[c][k>>6]|=1ull<<(k&63);lo[c]=min(lo[c],k>>6);};
 for(int w=0;w<NW;w++)for(u64 x=r.r[w];x;x&=x-1){int k=w*64+__builtin_ctzll(x);u8 c=g[von[k]];if(akt[c]){h[c][w]|=x&-x;lo[c]=min(lo[c],w);}}
 static thread_local vector<vector<int>> ring; static thread_local VI neu; int RG=maxlauf+2;if((int)ring.size()<RG)ring.resize(RG);int T=0,unterwegs=0;
 auto rnd=[&](int q){int k=prio[q];if(r.r[k>>6]>>(k&63)&1)return;r.r[k>>6]|=1ull<<(k&63);u8 c=g[q];if(akt[c])rein(c,q);};
 auto frei=[&](int p){flut(g,p,neu);for(int a:neu){int k=prio[a];r.r[k>>6]&=~(1ull<<(k&63));for(int q:nb[a])if(q>=0&&(u8)g[q]<32)rnd(q);}};
 while(1){auto&R0=ring[T%RG];if(!R0.empty()){if(R0.size()>1)sort(R0.begin(),R0.end());for(int p:R0){unterwegs--;int c=(u8)g[p];frei(p);
   for(size_t t=0;t<tf.size();t++)if(r.t[t]>0&&(tf[t]<0||tf[t]==c))if(--r.t[t]==0){for(size_t i=0;i<tz[t].size();i++)g[tz[t][i]]=(char)tu[t][i];for(int q:tz[t]){u8 e=g[q];if(e==ZU){for(int a:nb[q])if(a>=0&&(u8)g[a]==AUF){frei(q);break;}}else if(e<32)for(int a:nb[q])if(a>=0&&(u8)g[a]==AUF){rnd(q);break;}}}}
   R0.clear();}
  bool los=0;for(int j=0;j<nbx;j++){auto&b=r.b[j];if(b.n>0){int w=lo[b.c];while(w<NW&&!h[b.c][w])w++;lo[b.c]=w;if(w<NW){int k=w*64+__builtin_ctzll(h[b.c][w]);h[b.c][w]&=h[b.c][w]-1;int p=von[k];b.n--;ring[(T+lauf[p])%RG].push_back(p);unterwegs++;los=1;}}}
  if(!los&&!unterwegs)break;T++;}
 for(size_t i=0;i<sf.size();i++)for(int j=0;j<nbx;j++)if(vor[j]>0&&r.b[j].n==0&&(sf[i]<0||sf[i]==r.b[j].c))r.s[i]=max(0,r.s[i]-1);
 vector<Box> x;for(auto&b:r.b){bool w=0;for(auto&c:r.b)if(c.g==b.g&&c.n>0)w=1;if(w)x.push_back(b);}r.b=x;if(KEY>=0&&(u8)g[KEY]==AUF)r.auf=1;return r;}
struct E{Z z;VI w;int sum;};
bool spiele(Z&z,const VI&w,const VI&l){for(int g:w){if(!can(z,g))return 0;z=zug(z,g,l);}return 1;}
void aus(const char*t,const VI&w){printf("%s",t);for(int g:w)printf(" %d",g);puts("");}
int main(int,char**v){ifstream f(v[1]);Z st;f>>R>>C>>BB>>HH;W=C+2;N=(R+2)*W;nb.resize(N);prio.resize(N);von.resize(N);dist_.resize(N);
 for(int p=0;p<N;p++){int z=p/W,s=p%W;nb[p]={z<=R?p+W:-1,z>0?p-W:-1,s<=C?p+1:-1,s>0?p-1:-1};prio[p]=(R+1-z)*W+s;double dx=fabs(s-(C+1)/2.)*BB/HH,dy=R+9-z;dist_[p]={dx+dy,sqrt(dx*dx+dy*dy)};}
 for(int p=0;p<N;p++)von[prio[p]]=p; st.g.resize(N);int x,k;for(int i=0;i<N;i++){f>>x;st.g[i]=x;} f>>KEY>>x;st.auf=x;
 f>>k;tf.resize(k);tz.resize(k);tu.resize(k);for(int i=0;i<k;i++){int n,m;f>>tf[i]>>n>>m;st.t.push_back(n);tz[i].resize(m);for(int&q:tz[i])f>>q;tu[i].resize(m);for(int&q:tu[i])f>>q;}
 f>>k;sf.resize(k);for(int i=0;i<k;i++){f>>sf[i]>>x;st.s.push_back(x);}
 f>>k;grp.resize(k);for(auto&g:grp){f>>k;while(k--){int a,b;f>>a>>b;g.push_back({a,b});}} ort.resize(grp.size());
 f>>k;col.resize(k);for(size_t s=0;s<col.size();s++){f>>k;col[s].resize(k);for(int&q:col[s]){f>>q;if(q>=0)ort[q].push_back(s);}}
 f>>k;while(k--){int a,b,c;f>>a>>b>>c;st.b.push_back({(short)a,(signed char)b,(short)c});} st.p.fill(0);int alle=0;for(auto&o:ort)alle+=!o.empty();
 NW=(N+63)/64;if(NW>MW)return 3;rand_neu(st);string line;while(getline(cin,line)){stringstream s(line);string b;s>>b;if(b.empty())continue;
  if(b=="Q"){int n,rest;s>>n>>rest;VI w;while(s>>x)w.push_back(x);int ok=0;for(int i=0;i<n;i++){Z z=st;if(spiele(z,w,modell(i,1000+i))&&(int)z.b.size()<=rest)ok++;}printf("Q %d\n",ok);}
  else if(b=="R"){int seed;s>>seed;VI w;while(s>>x)w.push_back(x);Z z=st;bool ok=spiele(z,w,modell(seed,seed));printf("R %d %d",ok,(int)z.auf);for(char c:z.g)printf(" %d",(u8)c);for(int t:z.t)printf(" %d",t);for(int t:z.s)printf(" %d",t);printf(" %d",(int)z.b.size());for(auto&q:z.b)printf(" %d %d %d",q.g,q.c,q.n);puts("");}
  else if(b=="S"||b=="X"){int B,J,mo,mx;s>>B>>J>>mo>>mx;VI pre;while(s>>x)pre.push_back(x);VI L=modell(mo,mo<6?0:mo);Z z0=st;bool ok=spiele(z0,pre,L);vector<E> lay;if(ok)lay.push_back({z0,pre,0});int tot=alle-pre.size();
   for(int d=0;ok&&d<tot;d++){vector<E> a;for(auto&e:lay)for(int g:moeglich(e.z)){E n{zug(e.z,g,L),e.w,0};n.w.push_back(g);int o=n.z.b.size();n.sum=e.sum+o*o;a.push_back(move(n));}
    if(a.empty()){ok=0;break;} auto sc=[](const E&e){int o=e.z.b.size();return e.sum+8*o*o;};VI ix(a.size());iota(ix.begin(),ix.end(),0);sort(ix.begin(),ix.end(),[&](int p,int q){return sc(a[p])<sc(a[q]);});
    map<array<u8,8>,int> cn;unordered_set<string> seen;vector<E> nx;bool last=d==tot-1;for(int i:ix){auto&e=a[i];if(last){if(!e.z.b.empty())continue;}else{if(cn[e.z.p]>=J)continue;string key=e.z.g;for(auto&q:e.z.b){key+=char(q.g);key+=char(q.n);}for(u8 q:e.z.p)key+=char(q);if(!seen.insert(key).second)continue;cn[e.z.p]++;}
      nx.push_back(move(e));if((int)nx.size()>=B)break;}
    lay=move(nx);
    if(b=="X"){for(size_t i=0;i<lay.size()&&i<60;i++)if(lay[i].z.b.size()<=2){printf("X %d %d",(int)lay[i].z.b.size(),lay[i].sum);aus("",lay[i].w);}if(d==7)break;}}
   if(b=="S"&&ok)for(size_t i=0;i<lay.size()&&(int)i<mx;i++)if(lay[i].z.b.empty())aus("W",lay[i].w);
   puts("ENDE");}
  fflush(stdout);}}
