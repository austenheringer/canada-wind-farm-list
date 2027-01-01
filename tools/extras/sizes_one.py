"""How many megabytes a picture takes for one site, by the app's own rule."""
import scenes
from scenes import *
def megabytes(path,z,s):
    c=Cog('sentinel-s2-l2a-cogs/'+path+'/TCI.tif'); T=Transformer.from_crs(4326,32600+z,always_xy=True)
    q=[T.transform(o,a) for a,o in tower(s)]; d=c.i[0]; L,Tp=c.left,c.top; assert d[256][0]==10980 and c.i[2][256][0]==2745; n=0
    for k,b in enumerate(d[325]):
        x,y=k%11*1024,k//11*1024
        if any(L+x*10-1500<e<L+(x+1024)*10+1500 and Tp-(y+1024)*10-1500<g<Tp-y*10+1500 for e,g in q): n+=b
    return max(1,round(n/1e6+.5))
