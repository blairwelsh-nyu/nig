import sys; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from reg import *
def track(fid,refl,o='10',ts=320,step=120,S0=330,S=45,verbose=False):
    ims,gp=load(fid); M=init_M(ims,gp,o)
    wimg=cv2.warpPerspective(ims,M,(nx,ny),flags=cv2.INTER_LINEAR)
    m=cv2.warpPerspective(np.full_like(ims,255),M,(nx,ny))>250
    pl=lines_photo(wimg)
    inside=cv2.erode(m.astype('uint8'),np.ones((ts,ts),'uint8'))>0
    ys,xs=np.nonzero(inside)
    if len(xs)==0: return ims,M,np.zeros((0,6))
    def one(cx,cy,px,py,S):
        y0,x0=cy-ts//2+py,cx-ts//2+px
        if y0-S<0 or x0-S<0 or y0+ts+S>ny or x0+ts+S>nx: return None
        t=pl[cy-ts//2:cy+ts//2,cx-ts//2:cx+ts//2]; s=refl[y0-S:y0+ts+S,x0-S:x0+ts+S]
        if t.std()<1 or s.std()<.2: return None
        res=cv2.matchTemplate(s,t,cv2.TM_CCOEFF_NORMED); _,mx,_,loc=cv2.minMaxLoc(res)
        r2=res.copy(); cv2.circle(r2,loc,12,-1,-1)
        return px+loc[0]-S,py+loc[1]-S,mx,r2.max()
    cols=np.arange(xs.min(),xs.max()+1,step); out=[]
    # rows: up to three tracks across the strip at each column
    def rows_at(cx):
        yy=ys[xs==cx]
        if len(yy)==0: return []
        return sorted(set([int(yy.min()),int((yy.min()+yy.max())//2),int(yy.max())]))
    # seed: global search on every column's middle row, take the most confident
    seeds=[]
    for cx in cols:
        rr=rows_at(cx)
        if not rr: continue
        r=one(cx,rr[len(rr)//2],0,0,S0)
        if r: seeds.append((r[2]-r[3],cx,rr[len(rr)//2],r))
    seeds.sort(reverse=True)
    if verbose: print('seeds',[(round(s[0],3),s[1],s[3][:2]) for s in seeds[:5]])
    if not seeds or seeds[0][0]<0.02: return ims,M,np.zeros((0,6))
    _,sx,sy,r=seeds[0]
    for direction in [1,-1]:
        px,py=r[0],r[1]; miss=0
        cc=[c for c in cols if (c-sx)*direction>=0]; cc=sorted(cc,key=lambda c:abs(c-sx))
        for cx in cc:
            got=[]
            for cy in rows_at(cx):
                q=one(cx,cy,px,py,S+15*miss)
                if q and q[2]>0.09 and q[2]-q[3]>0.015: got.append(q); out.append((cx,cy,q[0],q[1],q[2],q[3]))
            if got: px=int(np.median([g[0] for g in got])); py=int(np.median([g[1] for g in got])); miss=0
            else: miss=min(miss+1,4)
    return ims,M,np.array(out)
if __name__=='__main__':
    refl=valley(); ims,M,a=track(sys.argv[1],refl,verbose=True)
    print(len(a))
    for t in a[np.argsort(a[:,0])]: print('  x %4d y %4d  dx %4d dy %4d  peak %.3f second %.3f'%tuple(t))
