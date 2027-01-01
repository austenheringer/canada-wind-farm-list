"""Makes extras-v1.tsv and roads-v1/: roads and satellite pictures for sites that are newer than the app, or whose roads were rebuilt.
  python3 make_extras.py REPO "Name/Region" ["Name/Region" ...]     adds or renews those sites, keeps the others, then checks everything
  python3 make_extras.py REPO --drop "Name/Region" ...              takes sites out (once an app version has them built in)
  python3 make_extras.py REPO --check                               only checks
REPO holds sites-v1.tsv. Needs: pip install pyarrow numpy shapely pyproj. Reads the public Overture Maps and Sentinel-2 stores; no account.
extras-v1.tsv: first line "extras <tab> 1 <tab> number of lines after this one", then
  road, Name/Region, centre lat, centre lon, file (in roads-v1/, without .bin), bytes, sha256
  sky, Name/Region, picture path, zone, left, top, day, megabytes"""
import sys,os,hashlib,re,subprocess,tempfile,unicodedata,zlib
HERE=os.path.dirname(os.path.abspath(__file__)); repo=os.path.abspath(sys.argv[1]); LIST=os.path.join(repo,'extras-v1.tsv'); BIN=os.path.join(repo,'roads-v1')
SITES=os.path.join(repo,'sites-v1.tsv')
def sites(): return {l.split('\t')[0]+'/'+l.split('\t')[1]:l.rstrip('\n').split('\t') for l in open(SITES,encoding='utf-8') if l.strip()}
def load(): return [l.rstrip('\n').split('\t') for l in open(LIST,encoding='utf-8')][1:] if os.path.exists(LIST) else []
def save(rows):
    rows=sorted(rows,key=lambda r:(r[1],r[0]))
    with open(LIST+'.new','w',encoding='utf-8') as f: f.write('extras\t1\t%d\n'%len(rows)+''.join('\t'.join(r)+'\n' for r in rows))
    os.replace(LIST+'.new',LIST)
    live={r[4]+'.bin' for r in rows if r[0]=='road'}
    if os.path.isdir(BIN):
        for f in os.listdir(BIN):
            if f not in live: os.remove(os.path.join(BIN,f))
def unpack(b):
    """Reads a road file the way the app does and returns (towers with a road, lines, largest offset in degrees)."""
    d=zlib.decompress(b); p=0
    def num():
        nonlocal p; v=s=0
        while 1:
            x=d[p]; p+=1; v|=(x&127)<<s; s+=7
            if x<128: return (v>>1)^-(v&1)
    known=num()
    for _ in range(num()): n=num(); d[p:p+n].decode(); p+=n
    lines=num(); far=0
    def line():
        nonlocal far; y=x=0
        for _ in range(num()): y+=num(); x+=num(); far=max(far,abs(x),abs(y))
    for _ in range(lines): p+=1; num(); line()
    for _ in range(num()):
        for _ in range(num()): line()
    assert p==len(d),'bytes left over'
    return known,lines,far/1e5
def check():
    S=sites(); L=open(LIST,encoding='utf-8').read(); assert L.endswith('\n'); L=L[:-1].split('\n'); assert L[0]=='extras\t1\t%d'%(len(L)-1),'first line'
    seen=set()
    for l in L[1:]:
        r=l.split('\t'); s=S.get(r[1]); assert s,'not in sites-v1.tsv: '+r[1]
        if r[0]=='road':
            assert len(r)==7 and r[1] not in seen,l; seen.add(r[1]); assert re.fullmatch('[a-z0-9-]+',r[4]),r[4]
            assert (r[2],r[3])==(s[4],s[5]),'centre moved: '+r[1]
            b=open(os.path.join(BIN,r[4]+'.bin'),'rb').read(); assert len(b)==int(r[5])<=400000 and hashlib.sha256(b).hexdigest()==r[6],'file differs: '+r[4]
            k,n,far=unpack(b); t=len([x for x in s[7].split(';') if x]); assert n>0 and far<1.5; print('%s: %d of %d towers have a road within 100 m, %d lines, %d bytes'%(r[1],k,t,n,len(b)))
        else:
            assert r[0]=='sky' and len(r)==8 and re.fullmatch('[A-Za-z0-9/_-]+',r[2]) and 7<=int(r[3])<=22 and re.fullmatch(r'20\d{6}',r[6]),l; float(r[4]); float(r[5]); int(r[7]); print('%s: picture of %s, %s MB'%(r[1],r[6],r[7]))
    print('all good:',len(L)-1,'lines')
def build(names):
    S=sites()
    for n in names: assert n in S,'not in sites-v1.tsv: '+n
    rows=[r for r in load() if r[1] not in names]; w=tempfile.mkdtemp()
    env=dict(os.environ,SITES=SITES,ONLY='|'.join(names),PYTHONPATH=HERE)
    for f,*a in(['get.py'],['make_ground.py','ground.bin'],['scenes.py'],['scenes2.py']): subprocess.run([sys.executable,os.path.join(HERE,f),*a],cwd=w,env=env,check=True)
    os.makedirs(BIN,exist_ok=True); d=open(w+'/ground.bin','rb').read(); p=0
    def num():
        nonlocal p; v=s=0
        while 1:
            x=d[p]; p+=1; v|=(x&127)<<s; s+=7
            if x<128: return (v>>1)^-(v&1)
    idx=[]
    for _ in range(num()): n=num(); k=d[p:p+n].decode(); p+=n; idx.append((k,num()))
    for k,n in idx:
        b=d[p:p+n]; p+=n
        if unpack(b)[1]==0: print('NO ROADS',k); continue
        h=hashlib.sha256(b).hexdigest(); s=S[k]; slug=re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFD',k).encode('ascii','ignore').decode().lower()).strip('-')
        name=slug+'-'+h[:8]; open(os.path.join(BIN,name+'.bin'),'wb').write(b); rows.append(['road',k,s[4],s[5],name,str(n),h]) # the name changes with the content, so an old copy is never mistaken for it
    os.environ.update(SITES=SITES,ONLY='|'.join(names)); import sizes_one
    for f in('sky.tsv','sky2.tsv'):
        for l in open(os.path.join(w,f),encoding='utf-8'):
            if l.strip(): r=l.rstrip('\n').split('\t'); path=r[1].replace('sentinel-s2-l2a-cogs/','').rstrip('/'); rows.append(['sky',r[0],path,*r[2:6],str(sizes_one.megabytes(path,int(r[2]),S[r[0]]))])
    save(rows)
if __name__=='__main__':
    sys.path.insert(0,HERE); a=sys.argv[2:]
    if a[0]=='--drop': save([r for r in load() if r[1] not in a[1:]])
    elif a[0]!='--check': build(a)
    check()
