import sys; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from track import *
import json
def basis(x,y): 
    x=(x-2800)/2800.; y=(y-2400)/2400.
    return np.stack([np.ones_like(x),x,x*x,x**3,y,x*y,x*x*y],-1)
def fit(a):
    keep=np.ones(len(a),bool)
    for _ in range(4):
        A=basis(a[keep,0],a[keep,1]); cx_,_,_,_=np.linalg.lstsq(A,a[keep,2],rcond=None); cy_,_,_,_=np.linalg.lstsq(A,a[keep,3],rcond=None)
        r=np.hypot(basis(a[:,0],a[:,1])@cx_-a[:,2],basis(a[:,0],a[:,1])@cy_-a[:,3])
        keep=r<max(8,3*np.median(r[keep]))
    return cx_,cy_,keep,r
def rect(fid,refl,o='10'):
    ims,M,a=track(fid,refl,o)
    if len(a)<12: return None
    a=np.unique(a,axis=0); cx_,cy_,keep,r=fit(a)
    x0,x1=a[keep,0].min()-200,a[keep,0].max()+200
    X,Y=np.meshgrid(np.arange(nx,dtype='float32'),np.arange(ny,dtype='float32'))
    def d(X,Y): 
        Bm=basis(X,Y); return (Bm@cx_).astype('float32'),(Bm@cy_).astype('float32')
    dx,dy=d(X,Y); dx,dy=d(X-dx,Y-dy); wx,wy=X-dx,Y-dy
    Mi=np.linalg.inv(M); den=Mi[2,0]*wx+Mi[2,1]*wy+Mi[2,2]
    u=((Mi[0,0]*wx+Mi[0,1]*wy+Mi[0,2])/den).astype('float32'); v=((Mi[1,0]*wx+Mi[1,1]*wy+Mi[1,2])/den).astype('float32')
    out=cv2.remap(ims,u,v,cv2.INTER_LINEAR,borderValue=0)
    h,w=ims.shape; ok=(u>5)&(u<w-5)&(v>5)&(v<h-5)&(wx>x0)&(wx<x1)
    out[~ok]=0
    # leftover error: match small tiles of the rectified image again
    pl=lines_photo(out); res=[]; ts=256; S=20
    oke=cv2.erode(ok.astype('uint8'),np.ones((ts,ts),'uint8'))>0
    ys,xs=np.nonzero(oke)
    for cy in range(ys.min(),ys.max(),150):
        for cx in range(xs.min(),xs.max(),150):
            if not oke[cy,cx] or cy-ts//2-S<0 or cx-ts//2-S<0 or cy+ts//2+S>ny or cx+ts//2+S>nx: continue
            t=pl[cy-ts//2:cy+ts//2,cx-ts//2:cx+ts//2]; s=refl[cy-ts//2-S:cy+ts//2+S,cx-ts//2-S:cx+ts//2+S]
            if t.std()<1 or s.std()<.2: continue
            rr=cv2.matchTemplate(s,t,cv2.TM_CCOEFF_NORMED); _,mx,_,loc=cv2.minMaxLoc(rr)
            if mx>0.12: res.append((loc[0]-S,loc[1]-S))
    res=np.array(res) if res else np.zeros((0,2))
    e=np.hypot(res[:,0],res[:,1])*33 if len(res) else np.array([np.nan])
    info=dict(id=fid,orient=o,matches=int(len(a)),kept=int(keep.sum()),check_tiles=int(len(res)),median_err_m=float(np.median(e)),p90_err_m=float(np.percentile(e,90)) if len(res) else None,area_px=int(ok.sum()))
    np.save(W+'corona/rect_%s.npy'%fid,out); return info
if __name__=='__main__':
    refl=valley(); sel=gpd.read_file(W+'corona/sel.gpkg'); infos=[]
    ids=[i for i in sel.id if i.startswith(sys.argv[1])]
    for fid in sorted(ids):
        best=None
        for o in (['10'] if len(sys.argv)<3 else sys.argv[2].split(',')):
            i=rect(fid,refl,o)
            if i and (best is None or i['check_tiles']>best['check_tiles']): best=i
        print(fid,best,flush=True); infos.append(best or dict(id=fid,failed=True))
    json.dump(infos,open(W+'corona/rect_%s.json'%sys.argv[1].replace('/','_'),'w'))
