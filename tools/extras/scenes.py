"""Picks, for every site, the newest summer Sentinel-2 picture without clouds or snow over the towers. Public bucket sentinel-cogs, no account.
Writes res/raw/sky.tsv: site/region, then per picture: path, zone, left, top (metres), date."""
import urllib.request,re,json,math,struct,zlib,sys,time
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from get import sites
B='https://sentinel-cogs.s3.us-west-2.amazonaws.com/'
def get(p,r=None):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(B+p,headers={'Range':'bytes=%d-%d'%r} if r else {}),timeout=60).read()
        except Exception as e:
            if k==3 or getattr(e,'code',0) in(403,404): raise
            time.sleep(1+k)
def ls(p):
    t=get('?list-type=2&prefix='+p+'&delimiter=/').decode(); return re.findall('<Prefix>([^<]+)</Prefix>',t)[1:]
class Cog:
    def __init__(s,p):
        s.p=p; b=s.b=get(p,(0,32767)); s.i=[]; o=struct.unpack('<I',b[4:8])[0]
        while o:
            n=struct.unpack('<H',b[o:o+2])[0]; d={}
            for i in range(n):
                q=o+2+12*i; t,ty,c=struct.unpack('<HHI',b[q:q+8]); f={3:'H',4:'I',12:'d'}.get(ty)
                if not f: continue
                z=struct.calcsize(f)*c; at=q+8 if z<=4 else struct.unpack('<I',b[q+8:q+12])[0]; d[t]=struct.unpack('<%d%s'%(c,f),b[at:at+z])
            s.i.append(d); o=struct.unpack('<I',b[o+2+12*n:o+6+12*n])[0]
        d=s.i[0]; s.left,s.top=d[33922][3],d[33922][4]; s.res=d[33550][0]
    def window(s,lev,x0,y0,x1,y1): # metres
        d=s.i[lev]; r=s.res*round(s.i[0][256][0]/d[256][0]); W,H,t=d[256][0],d[257][0],d[322][0]; nb=d.get(277,(1,))[0]
        c0,c1=max(0,int((x0-s.left)/r)),min(W,int((x1-s.left)/r)+1); r0,r1=max(0,int((s.top-y1)/r)),min(H,int((s.top-y0)/r)+1); a=np.zeros((r1-r0,c1-c0,nb),np.uint8)
        for ty in range(r0//t,(r1-1)//t+1):
            for tx in range(c0//t,(c1-1)//t+1):
                k=ty*math.ceil(W/t)+tx; n=d[325][k]
                if not n: continue
                z=np.frombuffer(zlib.decompress(get(s.p,(d[324][k],d[324][k]+n-1))),np.uint8).reshape(t,t,nb)
                if d.get(317,(1,))[0]==2: z=np.cumsum(z,1,dtype=np.uint8)
                a0,a1=max(r0,ty*t),min(r1,ty*t+t); b0,b1=max(c0,tx*t),min(c1,tx*t+t)
                a[a0-r0:a1-r0,b0-c0:b1-c0]=z[a0-ty*t:a1-ty*t,b0-tx*t:b1-tx*t]
        return a
def tower(s): 
    la,lo=float(s[4]),float(s[5]); return [(la+int(t.split(',')[1])/1e5,lo+int(t.split(',')[2])/1e5) for t in s[7].split(';') if t] or [(la,lo)]
def tiles(s):
    """The 100 km squares whose picture holds the site, best first: (zone, band, letters, left, top)."""
    tw=tower(s); la,lo=tw[0]; out=[]
    z0=int((lo+180)//6)+1
    for z in (z0,z0-1,z0+1):
        T=Transformer.from_crs(4326,32600+z,always_xy=True); p=[T.transform(o,a) for a,o in tw]
        x0=min(q[0] for q in p)-1500; x1=max(q[0] for q in p)+1500; y0=min(q[1] for q in p)-1500; y1=max(q[1] for q in p)+1500
        for cx in range(1,9):
            for cy in range(int(y0//1e5)-1,int(y1//1e5)+2):
                l,t=cx*1e5-20*0,cy*1e5+100000
                if l<=x0 and l+109800>=x1 and t>=y1 and t-109800<=y0:
                    lat=Transformer.from_crs(32600+z,4326,always_xy=True).transform(l+5e4,t-5e4)[1]
                    band='CDEFGHJKLMNPQRSTUVWX'[min(19,int((lat+80)//8))]
                    L=['ABCDEFGH','JKLMNPQR','STUVWXYZ'][(z-1)%3][cx-1]; R=('ABCDEFGHJKLMNPQRSTUV' if z%2 else 'FGHJKLMNPQRSTUVABCDE')[cy%20]
                    out.append((abs(z-z0),z,band,L+R,(x0,y0,x1,y1)))
    return sorted(out)
def split(s): return tiles(s)
GOOD={4,5,6,7,2} # plants, bare ground, water, unclassified, dark
cache={}
YEAR=time.gmtime().tm_year
def month(z,b,l,y,m):
    k=(z,b,l,y,m)
    if k not in cache:
        try: cache[k]=ls('sentinel-s2-l2a-cogs/%d/%s/%s/%d/%d/'%k)
        except Exception as e: cache[k]=[]
    return cache[k]
def pick(s):
    best=None; tried=0
    ts=tiles(s)
    if not ts: return s,None,'no single tile'
    for y,ms in((YEAR,(9,8,7,6,10,5)),(YEAR-1,(9,8,7,6,10,5)),(YEAR-2,(9,8,7,6))): # summer pictures, newest first
        for m in ms:
            L=[(p,t) for t in ts for p in month(t[1],t[2],t[3],y,m)]
            for p,t in sorted(L,key=lambda q:q[0].split('_')[-3],reverse=True):
                try:
                    c=Cog(p+'SCL.tif'); a=c.window(0 if t[4][2]-t[4][0]<30000 else 1,*t[4])[:,:,0]
                except Exception as e: continue
                tried+=1
                if a.size==0: continue
                bad=np.isin(a,[0,1,3,8,9,10,11]).mean(); 
                if best is None or bad<best[0]-.002: best=(float(bad),p,t,c.left,c.top)
                if bad<.004: return s,best,tried
        if best and best[0]<.03: return s,best,tried
    return s,best,tried
if __name__=='__main__':
    t0=time.time()
    with ThreadPoolExecutor(24) as ex: R=list(ex.map(pick,sites))
    with open('sky.tsv','w') as f:
        for s,b,n in R:
            if not b: print('none',s[0],n); continue
            d=re.search(r'_(\d{8})_',b[1]).group(1); f.write('\t'.join([s[0]+'/'+s[1],b[1],str(b[2][1]),str(int(b[3])),str(int(b[4])),d,'%.4f'%b[0]])+'\n')
    print(time.time()-t0)
