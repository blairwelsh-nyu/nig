"""Place every DHS cluster relative to the borders made by the 1991 and 1996 state creations.

Run from new_states/:  python -I code/01_clusters_borders.py <folder holding the unzipped DHS GPS files>
Writes data/derived/clusters.csv (survey, cluster, state, group, side, signed distance; no survey answers).
State shapes: HDX COD-AB Nigeria admin 1 (downloaded to data/raw/ if missing).

A "group" is a state as it stood at the 1990 DHS. Inside a group, the side that kept the old capital is
"old"; a state carved out with a new capital is "new". Distance is to the nearest state of the other
side in the same group, positive on the new side.
"""
import glob, io, os, sys, zipfile, urllib.request
import warnings; warnings.simplefilter("ignore")
import pandas as pd, geopandas as gpd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(HERE, "data", "raw"); os.makedirs(RAW, exist_ok=True)
HDX = ("https://data.humdata.org/dataset/81ac1d38-f603-4a98-804d-325c658599a3/resource/"
       "f585538a-34c4-4f75-8f4c-4e7f6dd32dca/download/nga_admin_boundaries.geojson.zip")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import S

p1 = os.path.join(RAW, "nga_admin1.geojson")
if not os.path.exists(p1):
    zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(HDX, timeout=180).read())).extract("nga_admin1.geojson", RAW)
st = gpd.read_file(p1)[["adm1_name", "geometry"]].rename(columns={"adm1_name": "state"})
st["state"] = st.state.replace({"Nassarawa": "Nasarawa"})
assert set(S) <= set(st.state), set(S) - set(st.state)
st = st.to_crs(32632)

GE = {1990: "NGGE23FL", 2003: "NGGE4BFL", 2008: "NGGE52FL", 2013: "NGGE6AFL", 2018: "NGGE7BFL", 2023: "NGGE8AFL"}
rows = []
for yr, stem in GE.items():
    f = [x for x in glob.glob(os.path.join(sys.argv[1], "**", stem + ".shp"), recursive=True) if "__MACOSX" not in x]
    if not f: print("missing", stem); continue
    g = gpd.read_file(f[0]); g = g[(g.LATNUM != 0) | (g.LONGNUM != 0)]
    g = gpd.GeoDataFrame({"survey": yr, "cluster": g.DHSCLUST.astype(int), "urban": (g.URBAN_RURA == "U").astype(int),
                          "lat": g.LATNUM, "lon": g.LONGNUM}, geometry=gpd.points_from_xy(g.LONGNUM, g.LATNUM), crs=4326).to_crs(32632)
    g = gpd.sjoin_nearest(g, st, max_distance=10000).drop(columns="index_right").drop_duplicates(["survey", "cluster"])
    rows.append(g)
c = pd.concat(rows)
c["group"] = c.state.map(lambda s: S.get(s, (None,))[0]); c = c[c.group.notna()].copy()
c["side"] = c.state.map(lambda s: S[s][1]); c["created"] = c.state.map(lambda s: S[s][2])
out = []
for (grp, side), d in c.groupby(["group", "side"]):
    opp = st[st.state.map(lambda s: s in S and S[s][0] == grp and S[s][1] != side)]
    dist = pd.concat([d.geometry.distance(geom) for geom in opp.geometry], axis=1); dist.columns = opp.state.values
    d = d.assign(dist_km=dist.min(1) / 1000 * (1 if side == "new" else -1), other=dist.idxmin(1))
    out.append(d)
c = pd.concat(out)
c["new_state"] = c.state.where(c.side == "new", c.other)           # the new state on this stretch of border
c["border"] = c[["state", "other"]].apply(lambda r: "|".join(sorted(r)), axis=1)
c["border_year"] = c.new_state.map(lambda s: S[s][2])
c.drop(columns=["geometry", "other"]).round({"dist_km": 2}).to_csv(os.path.join(HERE, "data", "derived", "clusters.csv"), index=False)
print(c.groupby("survey").size().to_dict())
print("within 50 km:", c[c.dist_km.abs() <= 50].groupby(["survey", "side"]).size().unstack().to_string())
print(c[(c.dist_km.abs() <= 50)].groupby(["border", "survey"]).size().unstack(fill_value=0).to_string())
