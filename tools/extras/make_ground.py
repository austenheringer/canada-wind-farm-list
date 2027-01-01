"""Makes res/raw/ground.bin: the roads and water around every site, from Overture Maps (OpenStreetMap, ODbL).
Run get.py first. Layout: see Ground.java."""
import pyarrow.parquet as pq, numpy as np, shapely, math, collections, zlib, sys, heapq, re
from shapely.strtree import STRtree
from get import sites,REMOTE
T=pq.read_table('roads.parquet').to_pydict(); n=len(T['id'])
G=shapely.from_wkb(np.array(T['geometry'],object)); tree=STRtree(G)
W=pq.read_table('water.parquet').to_pydict(); WG=shapely.from_wkb(np.array(W['geometry'],object)); wt=STRtree(WG)
PUB={'trunk','primary','secondary','tertiary','unclassified','residential','living_street'}
OWN={'service','track','unknown'}
HIGH={'trunk','primary','secondary'}
def oneway(i):
    for a in T['access_restrictions'][i] or []:
        w=a['when'] or {}
        if a['access_type']=='denied' and w.get('heading') and not w.get('using') and not w.get('during') and (not w.get('mode') or 'motor_vehicle' in w['mode']): return w['heading']
    return None
def shut(i):
    for a in T['access_restrictions'][i] or []:
        w=a['when'] or {}
        if a['access_type']=='denied' and not w.get('heading') and not w.get('using') and not w.get('during') and a['between'] is None and w.get('mode') and 'motor_vehicle' in w['mode']: return True
    return False
def label(i):
    x=(T['names'][i] or {}).get('primary') or ''
    if not x:
        for r in T['routes'][i] or []:
            if r.get('ref'): x='Route '+r['ref'] if re.match(r'^\d',r['ref']) else r['ref']; break
    return x.replace('\t',' ')[:60]
def var(b,v):
    v=(v<<1)^(v>>63) if v>=0 else ((-v)<<1)-1
    while v>127: b.append(v&127|128); v>>=7
    b.append(v)
def text(b,s): e=s.encode(); var(b,len(e)); b+=e
def one(s):
    global lines
    lines=0; total=0
    la,lo=float(s[4]),float(s[5]); k=111320*math.cos(math.radians(la)); M=np.array([k,111320.]); O=np.array([lo,la])
    tw=[((int(t.split(',')[2])/1e5)*k,int(t.split(',')[1])/1e5*111320) for t in s[7].split(';') if t] or [(0,0)]
    near=shapely.union_all([shapely.Point(p).buffer(1500,8) for p in tw]); wide=shapely.union_all([shapely.Point(p).buffer(4500,8) for p in tw])
    shapely.prepare(near); shapely.prepare(wide)
    b=wide.bounds; q=shapely.box(lo+b[0]/k,la+b[1]/111320,lo+b[2]/k,la+b[3]/111320)
    m=24000/111320 if s[0] in REMOTE else 0; q=shapely.box(lo+b[0]/k-m/.6,la+b[1]/111320-m,lo+b[2]/k+m/.6,la+b[3]/111320+m)
    seg={}; inside=set()
    for i in tree.query(q):
        c=T['class'][i]
        if T['subtype'][i]!='road' or c not in PUB|OWN|{'motorway'}: continue
        p=(shapely.get_coordinates(G[i])-O)*M; g=shapely.LineString(p)
        if wide.intersects(g): inside.add(i)
        elif s[0] not in REMOTE: continue
        seg[i]=(p,g)
    nav={i for i in seg if T['class'][i]!='motorway' and not (shut(i) and T['class'][i] not in OWN)}
    # cut every line where another one meets it
    use=collections.Counter(c['connector_id'] for i in nav for c in T['connectors'][i])
    pos={}; pts={}   # line -> list of (connector or None, simplified xy)
    adj=collections.defaultdict(list)
    for i in nav:
        p,g=seg[i]; cs=sorted((c['at'],c['connector_id']) for c in T['connectors'][i])
        # 'at' is a share of the length on the ground
        d=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]; L=d[-1] or 1
        cut=[]
        for at,cid in cs:
            j=int(np.argmin(abs(d-at*L)))
            if abs(d[j]-at*L)>3: # not at a vertex: put one in
                j=int(np.searchsorted(d,at*L)); r=(at*L-d[j-1])/(d[j]-d[j-1]); p=np.insert(p,j,p[j-1]+r*(p[j]-p[j-1]),0); d=np.insert(d,j,at*L)
            if use[cid]>1 or j in(0,len(p)-1): cut.append((j,cid))
        cut=sorted(dict(cut).items())
        p=p.copy()
        for j,cid in cut: p[j]=pos.setdefault(cid,tuple(p[j])) # every line through a junction gets the very same spot
        if not cut or cut[0][0]!=0: cut.insert(0,(0,None))
        if cut[-1][0]!=len(p)-1: cut.append((len(p)-1,None))
        pts[i]=(p,cut)
        ids=[c for _,c in cut]
        for (a,ca),(z,cz) in zip(cut,cut[1:]):
            if ca and cz: w=(d[z]-d[a])*(1.6 if T['class'][i]=='track' else 1); adj[ca].append((cz,w,i)); adj[cz].append((ca,w,i))
    # the way from the public roads to every connector, so that no tower's road is left dangling
    dist={}; via={}; h=[]
    for i in nav:
        if T['class'][i] in PUB:
            for _,c in pts[i][1]:
                if c and c not in dist: dist[c]=0; heapq.heappush(h,(0,c))
    while h:
        x,c=heapq.heappop(h)
        if x>dist[c]: continue
        for o,w,i in adj[c]:
            if x+w<dist.get(o,1e18): dist[o]=x+w; via[o]=(c,i); heapq.heappush(h,(x+w,o))
    keep=set()
    for i in nav:
        c=T['class'][i]; g=seg[i][1]
        if i not in inside: continue
        if c in HIGH or c in('tertiary','unclassified'): keep.add(i)
        elif near.intersects(g) and (T['subclass'][i] not in('driveway','parking_aisle','alley') or min(g.distance(shapely.Point(t)) for t in tw)<150):
            keep.add(i)
    bad=0
    for t in tw: # its nearest road, and the way out from there
        P=shapely.Point(t); c=[(seg[i][1].distance(P),i) for i in nav]
        if not c: continue
        bad+=not any(x in dist for _,x in pts[min(c)[1]][1])
        for dd,i in sorted(c)[:3]:
            if dd>400: break
            for _,x in pts[i][1]:
                while x in via and x: keep.add(via[x][1]); x=via[x][0]
                if x: # and a stretch of the public road it comes out on
                    keep.update(j for _,_,j in adj[x] if T['class'][j] in PUB)
    # only what hangs together
    par={}
    def f(x):
        while par.setdefault(x,x)!=x: par[x]=par[par[x]]; x=par[x]
        return x
    for i in keep:
        ids=[c for _,c in pts[i][1] if c]
        for c in ids[1:]: par[f(c)]=f(ids[0])
    size=collections.Counter()
    for i in keep:
        ids=[c for _,c in pts[i][1] if c]
        if ids: size[f(ids[0])]+=seg[i][1].length
    alive={r for r,z in size.items() if z>=1000}
    keep={i for i in keep if any(c and f(c) in alive for _,c in pts[i][1])}
    names=['']; ix={'':0}; body=bytearray(); lines=0
    def put(kind,name,xy):
        nonlocal_=0; global lines
        z=np.rint(np.asarray(xy)/M*1e5).astype(int); z=[tuple(z[0])]+[tuple(z[j]) for j in range(1,len(z)) if tuple(z[j])!=tuple(z[j-1])]
        if len(z)<2: return 0
        if name not in ix: ix[name]=len(names); names.append(name)
        body.append(kind); var(body,ix[name]); var(body,len(z)); x=y=0
        for a,c in z: var(body,int(c)-y); var(body,int(a)-x); x,y=int(a),int(c)
        return 1
    def slim(p,t): return shapely.get_coordinates(shapely.LineString(p).simplify(t)) if len(p)>2 else p
    km=0; order=sorted(keep,key=lambda i:(T['class'][i] in HIGH,T['class'][i] in PUB,i))
    for i in order:
        p,cut=pts[i]; q=[]
        for (a,_),(z,_) in zip(cut,cut[1:]):
            r=slim(p[a:z+1],2.5 if T['class'][i] in OWN else 4); q+=list(r if not q else r[1:])
        c=T['class'][i]; w=oneway(i)
        if w=='forward': q=q[::-1]
        kind=0 if c in('service','unknown') else 1 if c=='track' else 3 if c in HIGH else 2
        lines+=put(kind|(16 if w else 0),label(i) if c in PUB else '',q); km+=seg[i][1].length
    for i in seg:
        if T['class'][i]=='motorway' and i in inside: lines+=put(4,label(i),slim(seg[i][0],8))
    water=bytearray(); nw=0
    for i in wt.query(q_:=shapely.box(lo+b[0]/k,la+b[1]/111320,lo+b[2]/k,la+b[3]/111320)):
        g=WG[i]; t=g.geom_type
        if t in('LineString','MultiLineString'):
            if W['class'][i] not in('river','canal'): continue
            for l in shapely.get_parts(g):
                x=shapely.LineString((shapely.get_coordinates(l)-O)*M).intersection(shapely.box(*b))
                for y in shapely.get_parts(x):
                    if y.geom_type=='LineString' and y.length>200: lines+=put(5,'',slim(shapely.get_coordinates(y),12))
        elif t in('Polygon','MultiPolygon') and W['class'][i] not in('swimming_pool','wastewater'):
            z=shapely.transform(g,lambda c:(c-O)*M)
            if z.area<15000: continue
            z=shapely.make_valid(z).intersection(shapely.box(*b)).simplify(10)
            for y in shapely.get_parts(z):
                if y.geom_type!='Polygon' or y.area<15000: continue
                rings=[y.exterior]+[r for r in y.interiors if shapely.Polygon(r).area>10000]
                var(water,len(rings)); nw+=1
                for r in rings:
                    c=np.rint(shapely.get_coordinates(r)[:-1]/M*1e5).astype(int); var(water,len(c)); x0=y0=0
                    for a,o in c: var(water,int(o)-y0); var(water,int(a)-x0); x0,y0=int(a),int(o)
    # how near the kept roads come to each tower
    kg=[seg[i][1] for i in keep]; far=[min([g.distance(shapely.Point(t)) for g in kg] or [9e9]) for t in tw]
    known=sum(d<=100 for d in far)
    head=bytearray(); var(head,known); var(head,len(names))
    for x in names: text(head,x)
    var(head,lines); head+=body; var(head,nw); head+=water
    z=zlib.compress(bytes(head),9); return (s[0]+'/'+s[1],z),(s[0],len(tw),known,len(z),round(km/1000),max(far)),bad

if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(4) as p: R=p.map(one,sites,chunksize=4)
    out=[r[0] for r in R]; stat=[r[1] for r in R]
    print('no way out:',[(r[1][0],r[2]) for r in R if r[2]])
    b=bytearray(); var(b,len(out))
    for n_,z in out: text(b,n_); var(b,len(z))
    for n_,z in out: b+=z
    open(sys.argv[1],'wb').write(b)
    import pickle; pickle.dump(stat,open('stat.pkl','wb'))
    print('bytes',len(b),'sites',len(out),'towers',sum(x[2] for x in stat),sum(x[1] for x in stat),'all known',sum(x[2]==x[1] for x in stat),'none',sum(x[2]==0 for x in stat))
    print(sorted(stat,key=lambda x:-x[3])[:8]); print([x for x in stat if x[0]=='Madawaska'],[x for x in stat if x[2]<x[1]])
    