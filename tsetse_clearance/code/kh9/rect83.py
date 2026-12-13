import sys; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from rectify import *
mo=np.load(W+'corona/mos_1972.npy'); v=valley()
pl=lines_photo(mo); pl[cv2.erode((mo>0).astype('uint8'),np.ones((25,25),'uint8'))==0]=0
refl=pl/ pl[mo>0].std() + np.where(mo>0,0.5,1.0)*v/v.std()      # 1972 stream lines where there are any, terrain everywhere
refl=refl.astype('float32')*10
sel=gpd.read_file(W+'corona/sel.gpkg'); infos=[]
for fid in sorted(i for i in sel.id if i.startswith(sys.argv[1])):
    i=rect(fid,refl,'10'); print(fid,i,flush=True); infos.append(i or dict(id=fid,failed=True))
json.dump(infos,open(W+'corona/rect_%s.json'%sys.argv[1],'w'))
