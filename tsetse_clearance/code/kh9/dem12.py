import numpy as np, math, os, requests, io, cv2
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
import os; W=os.environ['FLY_WORK'].rstrip('/')+'/'
L,B,Rr,T=6.65,9.3,8.35,10.75; RES=0.0003; Z=12
def t(lon,lat): n=2**Z; return int((lon+180)/360*n), int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
x0,y0=t(L,T); x1,y1=t(Rr,B)
s=requests.Session(); s.verify='/root/.ccr/ca-bundle.crt'
def get(xy):
    x,y=xy; p=W+'dem12/%d_%d.png'%(x,y)
    if not os.path.exists(p):
        r=s.get('https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png'%(Z,x,y),timeout=60); open(p,'wb').write(r.content)
    a=np.array(Image.open(p).convert('RGB')).astype('float32'); return (a[...,0]*256+a[...,1]+a[...,2]/256)-32768
xy=[(x,y) for y in range(y0,y1+1) for x in range(x0,x1+1)]; print(len(xy))
with ThreadPoolExecutor(8) as ex: tiles=list(ex.map(get,xy))
nxt=x1-x0+1; nyt=y1-y0+1
mos=np.vstack([np.hstack(tiles[j*nxt:(j+1)*nxt]) for j in range(nyt)])
# mercator mosaic -> lat/lon grid
nx=int(round((Rr-L)/RES)); ny=int(round((T-B)/RES)); n=2**Z
lon=L+(np.arange(nx)+.5)*RES; lat=T-(np.arange(ny)+.5)*RES
mx=((lon+180)/360*n-x0)*256; my=((1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)/2*n-y0)*256
dem=cv2.remap(mos,np.tile(mx.astype('float32'),(ny,1)),np.tile(my.astype('float32')[:,None],(1,nx)),cv2.INTER_LINEAR)
np.save(W+'corona/dem.npy',dem.astype('float32')); print(dem.shape,dem.min(),dem.max())
v=cv2.GaussianBlur(dem,(0,0),12)-cv2.GaussianBlur(dem,(0,0),2); v=np.clip(v,0,None)   # valley depth below surroundings
cv2.imwrite(W+'corona/valley_view.png',cv2.resize((255-np.clip(v*12,0,255)).astype('uint8')[1750:3150,1900:4500],(1400,754),interpolation=cv2.INTER_AREA))
