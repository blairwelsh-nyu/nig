"""What interviewers saw in each sampled area (Afrobarometer rounds 4-6, 2008-2015): clinic, police station,
piped water, post office, paved road, electricity. All after the splits, so this shows levels only.
Run from new_states/:  python -I code/05_afrobarometer_facilities.py   (reads ../NIG_r4..6.csv.xlsx; slow to load)
Writes output/afrobarometer_facilities_numbers.txt. One row per sampled area (distinct coordinates in a round).
"""
import os, sys, warnings
import numpy as np, pandas as pd, geopandas as gpd, pyfixest as pf
warnings.simplefilter("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); L = []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import S, add_capital_distance
def say(s=""): print(s, flush=True); L.append(s)
CACHE = sys.argv[1] if len(sys.argv) > 1 else None
V = {"ea_svc_a": "electricity grid", "ea_svc_b": "piped water", "ea_fac_a": "post office", "ea_fac_c": "police station",
     "ea_fac_d": "health clinic", "road": "paved road"}
rows = []
for r in (4, 5, 6):
    pk = os.path.join(CACHE, f"ab_r{r}.pkl") if CACHE else None
    d = pd.read_pickle(pk) if pk and os.path.exists(pk) else pd.read_excel(os.path.join(HERE, "..", f"NIG_r{r}.csv.xlsx"))
    d["road"] = d["ea_road"] if "ea_road" in d else d["ea_road_a"]
    for v in V: d[v] = d[v].where(d[v].isin([0, 1])).astype(float)
    d["urban"] = (d.urbrur == 1).astype(float)
    e = d.groupby(["latitude", "longitude"])[list(V) + ["urban"]].mean().reset_index().assign(round=r, n=d.groupby(["latitude", "longitude"]).size().values)
    rows.append(e)
e = pd.concat(rows).rename(columns={"latitude": "lat", "longitude": "lon"})
st = gpd.read_file(os.path.join(HERE, "data", "raw", "nga_admin1.geojson"))[["adm1_name", "geometry"]].rename(columns={"adm1_name": "state"})
st["state"] = st.state.replace({"Nassarawa": "Nasarawa"}); st = st.to_crs(32632)
g = gpd.GeoDataFrame(e, geometry=gpd.points_from_xy(e.lon, e.lat), crs=4326).to_crs(32632)
g = gpd.sjoin_nearest(g, st, max_distance=10000).drop(columns="index_right").drop_duplicates(["round", "lat", "lon"])
g = g[g.state.isin(S)].copy()
g["group"] = g.state.map(lambda s: S[s][0]); g["side"] = g.state.map(lambda s: S[s][1])
out = []
for (grp, side), d in g.groupby(["group", "side"]):
    opp = st[st.state.map(lambda s: s in S and S[s][0] == grp and S[s][1] != side)]
    dist = pd.concat([d.geometry.distance(x) for x in opp.geometry], axis=1); dist.columns = opp.state.values
    out.append(d.assign(dist_km=dist.min(1) / 1000 * (1 if side == "new" else -1), other=dist.idxmin(1)))
g = add_capital_distance(pd.DataFrame(pd.concat(out).drop(columns="geometry")))
g["border"] = g[["state", "other"]].apply(lambda r: "|".join(sorted(r)), axis=1)
g["new"] = (g.side == "new") * 1.0; g["dn"] = g.d_new / 100; g["do"] = g.d_old / 100; g["db"] = g.d_big / 100
g["d"] = g.dist_km; g["d_new_side"] = g.dist_km * g.new; g["br"] = g.border + "_" + g["round"].astype(str); g["sr"] = g.state + "_" + g["round"].astype(str)
g["w"] = 1.0
say(f"sampled areas in the split groups: {len(g)} (new side {int(g.new.sum())}); within 50 km of a new border: {int((g.d.abs()<=50).sum())}; within 100 km: {int((g.d.abs()<=100).sum())}")
say("A. Jump at the border, new side against old side (share of areas; border x round effects; clustered by state)")
for v, lab in V.items():
    res = []
    for h in (50, 100):
        d = g[(g.d.abs() <= h) & g[v].notna()]
        m = pf.feols(f"{v} ~ new + d + d_new_side + urban | br", data=d, vcov={"CRV1": "state"})
        res.append(f"{h} km {m.coef()['new']:+.2f} ({m.se()['new']:.2f}) n={m._N}")
    say(f"  {lab:18s} " + "   ".join(res) + f"   old-side mean {g[v][g.new==0].mean():.2f}")
say("B. Gradient with distance to the state capital (per 100 km; state x round effects; controls urban, large city)")
for v, lab in V.items():
    a = pf.feols(f"{v} ~ dn + do + urban + db | sr", data=g[(g.new == 1) & g[v].notna()], vcov={"CRV1": "state"})
    b = pf.feols(f"{v} ~ do + urban + db | sr", data=g[(g.new == 0) & g[v].notna()], vcov={"CRV1": "state"})
    say(f"  {lab:18s} new side: present capital {a.coef()['dn']:+.2f} ({a.se()['dn']:.2f}), old capital {a.coef()['do']:+.2f} ({a.se()['do']:.2f}), n={a._N}"
        f"   | old side: own capital {b.coef()['do']:+.2f} ({b.se()['do']:.2f}), n={b._N}")
open(os.path.join(HERE, "output", "afrobarometer_facilities_numbers.txt"), "w").write("\n".join(L) + "\n")
