import sys; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from reg import *
import json
def mosaic(prefixes,drop=()):
    infos=[i for p in prefixes for i in json.load(open(W+'corona/rect_%s.json'%p)) if not i.get('failed') and i['id'] not in drop]
    infos.sort(key=lambda i:i['median_err_m'])
    mo=np.zeros((ny,nx),'uint8'); src=np.zeros((ny,nx),'uint8')
    for n,i in enumerate(infos,1):
        a=np.load(W+'corona/rect_%s.npy'%i['id'])
        # flatten exposure within the frame before mosaicking
        m=a>0; bg=cv2.GaussianBlur(np.where(m,a,0).astype('float32'),(0,0),150)/np.maximum(cv2.GaussianBlur(m.astype('float32'),(0,0),150),1e-3)
        f=np.clip(a.astype('float32')-bg+128,1,255).astype('uint8')
        m=cv2.erode(m.astype('uint8'),np.ones((15,15),'uint8'))>0
        put=m&(mo==0); mo[put]=f[put]; src[put]=n
    return mo,src,infos
if __name__=='__main__':
    mo,src,infos=mosaic(sys.argv[2].split(','),drop=sys.argv[3].split(',') if len(sys.argv)>3 else ())
    np.save(W+'corona/mos_%s.npy'%sys.argv[1],mo); np.save(W+'corona/src_%s.npy'%sys.argv[1],src)
    aoi=gpd.read_file(W+'corona/aoi.gpkg'); from rasterio import features; from rasterio.transform import from_origin
    tr=from_origin(L,T,RES,RES)
    v=cv2.cvtColor(mo,cv2.COLOR_GRAY2BGR)
    for g,col in [(aoi.geometry.iloc[0],(0,255,255))]:
        e=features.rasterize([(g.boundary,1)],out_shape=(ny,nx),transform=tr,dtype='uint8'); e=cv2.dilate(e,np.ones((9,9),'uint8')); v[e>0]=col
    cv2.imwrite(W+'corona/mos_%s.png'%sys.argv[1],cv2.resize(v[400:3900,300:5000],None,fx=0.29,fy=0.29,interpolation=cv2.INTER_AREA))
    print([(i['id'][-4:],round(i['median_err_m'])) for i in infos], 'covered share of grid',(mo>0).mean().round(3))
