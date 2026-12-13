import numpy as np, geopandas as gpd, cv2, sys
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
import os; W=os.environ['FLY_WORK'].rstrip('/')+'/'
L,B,Rr,T=6.65,9.3,8.35,10.75; RES=0.0003
nx=int(round((Rr-L)/RES)); ny=int(round((T-B)/RES))
KER=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(21,21))
def lines_photo(a):   # dark thin features
    a=cv2.GaussianBlur(a,(0,0),1.5); return cv2.morphologyEx(a,cv2.MORPH_BLACKHAT,KER).astype('float32')
def lines_ref(tree):
    a=cv2.GaussianBlur((tree*255).astype('uint8'),(0,0),1.5); return cv2.morphologyEx(a,cv2.MORPH_TOPHAT,KER).astype('float32')
def valley():
    dem=np.load(W+'corona/dem.npy'); dem=np.where(dem<0,np.nan,dem); dem=np.where(np.isnan(dem),np.nanmedian(dem),dem).astype('float32')
    v=cv2.GaussianBlur(dem,(0,0),12)-cv2.GaussianBlur(dem,(0,0),2); return np.clip(v,0,12).astype('float32')
ORI={'00':(0,0),'02':(0,2),'10':(1,0),'12':(1,2)}
def load(fid,k=2):
    sel=gpd.read_file(W+'corona/sel.gpkg'); r=sel[sel.id==fid].iloc[0]
    c=list(r.geometry.exterior.coords)[:4]
    im=np.array(Image.open(W+'corona/prev/%s.jpg'%fid).convert('L'))
    im=im[40:-40,60:-60]     # film edge
    ims=cv2.resize(im,(im.shape[1]//k,im.shape[0]//k),interpolation=cv2.INTER_AREA)
    gp=np.float32([[(x-L)/RES,(T-y)/RES] for x,y in c])
    return ims,gp
def init_M(ims,gp,o):
    h,w=ims.shape; icorn=np.float32([[0,0],[w,0],[w,h],[0,h]]); flip,rot=ORI[o]
    return cv2.getPerspectiveTransform(icorn,np.roll(gp[::-1] if flip else gp,rot,axis=0))
def match_tiles(ims,M,refl,ts=384,S=330,step=300,warp=None):
    """warp photo with M (3x3) into ref grid, cut square tiles inside it, find shift of each against ref."""
    wimg=cv2.warpPerspective(ims,M,(nx,ny),flags=cv2.INTER_LINEAR)
    m=cv2.warpPerspective(np.full_like(ims,255),M,(nx,ny))>250
    pl=lines_photo(wimg)
    inside=cv2.erode(m.astype('uint8'),np.ones((ts,ts),'uint8'))>0     # centres of tiles fully inside
    ys,xs=np.nonzero(inside); out=[]
    if len(ys)==0: return out
    for cy in range(ys.min(),ys.max()+1,step):
        xr=xs[ys==cy]
        if len(xr)==0: continue
        for cx in range(xr.min(),xr.max()+1,step):
            if not inside[cy,cx]: continue
            y0,x0=cy-ts//2,cx-ts//2
            if y0-S<0 or x0-S<0 or y0+ts+S>ny or x0+ts+S>nx: continue
            t=pl[y0:y0+ts,x0:x0+ts]; s=refl[y0-S:y0+ts+S,x0-S:x0+ts+S]
            if t.std()<1 or s.std()<1: continue
            res=cv2.matchTemplate(s,t,cv2.TM_CCOEFF_NORMED)
            _,mx,_,loc=cv2.minMaxLoc(res)
            r2=res.copy(); cv2.circle(r2,loc,25,-1,-1); mx2=r2.max()
            out.append((cx,cy,loc[0]-S,loc[1]-S,mx,mx2,(mx-res.mean())/res.std()))
    return out
if __name__=='__main__':
    refl=valley()
    ims,gp=load(sys.argv[1]); print(ims.shape)
    for o in ORI:
        r=match_tiles(ims,init_M(ims,gp,o),refl)
        a=np.array(r)
        if len(a)==0: print(o,'no tiles'); continue
        print(o,'tiles',len(a),'median peak %.3f  median z %.1f  best z %.1f'%(np.median(a[:,4]),np.median(a[:,6]),a[:,6].max()))
        for t in a[np.argsort(-a[:,6])][:8]: print('    at (%4d,%4d) shift dx %4d dy %4d  peak %.3f second %.3f z %.1f'%tuple(t))
