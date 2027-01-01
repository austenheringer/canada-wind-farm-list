import pyarrow.fs as fs, pyarrow.parquet as pq, pyarrow as pa, os, sys, time, math, json
from concurrent.futures import ThreadPoolExecutor
fs.initialize_s3 if False else None
import pyarrow.compute as pc
fs.initialize_s3  # noqa
ca=os.environ.get('SSL_CERT_FILE') or os.path.expanduser('~/.ccr/ca-bundle.crt')
import pyarrow._s3fs as s3m
s3=fs.S3FileSystem(anonymous=True,region='us-west-2',**({'proxy_options':os.environ['HTTPS_PROXY']} if os.environ.get('HTTPS_PROXY') else {}),**({'tls_ca_file_path':ca} if 'tls_ca' in (s3m.S3FileSystem.__init__.__doc__ or '') else {}))
REL=max(f.path for f in s3.get_file_info(fs.FileSelector('overturemaps-us-west-2/release/')) if f.type==fs.FileType.Directory)+'/' # only the newest stay online
REMOTE=set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'remote.txt')).read().split('\n'))
ONLY=set(os.environ['ONLY'].split('|')) # Name/Region|Name/Region
sites=[s for s in (l.rstrip('\n').split('\t') for l in open(os.environ['SITES'],encoding='utf-8')) if s[0]+'/'+s[1] in ONLY]
def box(s):
    la,lo=float(s[4]),float(s[5]); xs=[lo];ys=[la]
    for t in s[7].split(';'):
        if not t: continue
        p=t.split(','); ys.append(la+int(p[1])/1e5); xs.append(lo+int(p[2])/1e5)
    k=111320*math.cos(math.radians(la)); m=26000 if s[0] in REMOTE else 6000
    return min(xs)-m/k,min(ys)-m/111320,max(xs)+m/k,max(ys)+m/111320
B=[box(s) for s in sites]
def hit(x0,y0,x1,y1): return any(b[0]<=x1 and b[2]>=x0 and b[1]<=y1 and b[3]>=y0 for b in B)
def run(theme,cols,out):
    fl=[f.path for f in s3.get_file_info(fs.FileSelector(REL+theme)) if f.path.endswith('parquet')]
    print(theme,len(fl),'files',flush=True); t=time.time()
    def meta(p):
        f=pq.ParquetFile(s3.open_input_file(p)); md=f.metadata; r=[]
        idx={md.schema.column(i).path:i for i in range(md.num_columns)}
        for g in range(md.num_row_groups):
            G=md.row_group(g); st=lambda n:G.column(idx['bbox.'+n]).statistics
            if hit(st('xmin').min,st('ymin').min,st('xmax').max,st('ymax').max): r.append(g)
        return p,r,md.num_row_groups
    with ThreadPoolExecutor(16) as ex: M=list(ex.map(meta,fl))
    jobs=[(p,g) for p,r,n in M for g in r]; print('groups',len(jobs),'of',sum(m[2] for m in M),time.time()-t,flush=True)
    def get(j):
        for k in range(3):
            try:
                f=pq.ParquetFile(s3.open_input_file(j[0])); T=f.read_row_group(j[1],columns=cols); break
            except Exception as e:
                if k==2: raise
        b=T.column('bbox').combine_chunks(); x0,x1,y0,y1=[b.field(n).to_numpy() for n in('xmin','xmax','ymin','ymax')]
        import numpy as np
        m=np.zeros(len(T),bool)
        for q in B: m|=(x0<=q[2])&(x1>=q[0])&(y0<=q[3])&(y1>=q[1])
        return T.filter(pa.array(m))
    with ThreadPoolExecutor(8) as ex: R=list(ex.map(get,jobs))
    T=pa.concat_tables(R,promote_options='permissive'); pq.write_table(T,out); print(out,len(T),os.path.getsize(out),time.time()-t,flush=True)
if __name__=='__main__':
    run('theme=transportation/type=segment/',['id','geometry','bbox','subtype','class','subclass','names','sources','access_restrictions','road_surface','connectors','routes'],'roads.parquet')
    run('theme=base/type=water/',['geometry','bbox','subtype','class','names','sources'],'water.parquet')
