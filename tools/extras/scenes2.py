"""The sites that lie across the edge of a picture: two or more pictures each."""
import scenes; from scenes import *
have={l.split('\t')[0] for l in open('sky.tsv')}
rows=[]
for s in sites:
    key=s[0]+'/'+s[1]
    if key in have: continue
    left=tower(s); n=0
    while left and n<5:
        best=None
        for anchor in left[:1]+left[-1:]:
            for t in tiles([*s[:4],'%.5f'%anchor[0],'%.5f'%anchor[1],s[6],'']):
                if t[0]: continue
                T=Transformer.from_crs(4326,32600+t[1],always_xy=True)
                m=ls('sentinel-s2-l2a-cogs/%d/%s/%s/'%t[1:4]+'%d/'%(YEAR-1))
                if not m: continue
                q=[T.transform(o,a) for a,o in left]; cx=round((t[4][0]//1e5)); 
                # corner of this square again
                ts=[(l,tp) for l in [c*1e5 for c in range(1,9)] for tp in [c*1e5+100000 for c in range(int(t[4][1]//1e5)-1,int(t[4][3]//1e5)+2)] if l<=t[4][0] and l+109800>=t[4][2] and tp>=t[4][3] and tp-109800<=t[4][1]]
                for l,tp in ts:
                    inn=[a for a,(x,y) in zip(left,q) if l+1500<=x<=l+108300 and tp-108300<=y<=tp-1500]
                    if best is None or len(inn)>len(best[1]): best=(t,inn,(l,tp))
        if not best or not best[1]: print('stuck',key,len(left)); break
        # name of that square
        z=best[0][1]; l,tp=best[2]; cx=int(l/1e5); cy=int(tp/1e5)-1
        L=['ABCDEFGH','JKLMNPQR','STUVWXYZ'][(z-1)%3][cx-1]; R=('ABCDEFGHJKLMNPQRSTUV' if z%2 else 'FGHJKLMNPQRSTUVABCDE')[cy%20]
        T=Transformer.from_crs(4326,32600+z,always_xy=True); q=[T.transform(o,a) for a,o in best[1]]
        w=(min(x for x,y in q)-1500,min(y for x,y in q)-1500,max(x for x,y in q)+1500,max(y for x,y in q)+1500)
        scenes.tiles=lambda s,w=w,z=z,b=best[0][2],n=L+R:[(0,z,b,n,w)]
        r=pick(s); scenes.tiles=T0=tiles
        print(key,len(best[1]),'of',len(left),z,L+R,r[1] and r[1][:2],flush=True)
        if r[1]:
            b=r[1]; d=re.search(r'_(\d{8})_',b[1]).group(1); rows.append('\t'.join([key,b[1],str(z),str(int(b[3])),str(int(b[4])),d,'%.4f'%b[0]]))
        left=[a for a in left if a not in best[1]]; n+=1
open('sky2.tsv','w').write('\n'.join(rows)+'\n')
