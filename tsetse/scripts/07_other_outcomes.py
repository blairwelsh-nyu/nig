"""Tsetse: outcomes other than 'herder-related violence', and violence split by type.

A. Violence by type. Scripts 02-06 counted any ACLED event (2010-2024) in which an actor or associated
   actor is named Fulani, pastoralist or herder. That mixes farmer-herder clashes with raids on
   villages by 'Fulani ethnic militia', which is also how ACLED labels much north-western banditry.
   Here events are split into types that are not mutually exclusive:
     farmer_herder  herder actor AND the note mentions farmers, farmland, crops or grazing
     raid           herder actor, event type 'Violence against civilians', not farmer_herder
     rustling       note mentions rustling, or cattle/cows/livestock together with stolen/seized/carted
     kidnap         sub-event 'Abduction/forced disappearance'
     bandit         'bandit' in an actor name or in the note
     jihadist       Boko Haram, ISWAP, Islamic State, JAS or Ansaru among the actors
     communal       a communal or ethnic militia among the actors, no herder actor, not jihadist
B. Cattle. FAO Gridded Livestock of the World 2020 (GLW4, cattle per 5-arc-minute cell). This is a
   model that spreads census totals over the map using land cover and climate, so within a state it
   is partly a prediction, not a count. Values are read as head per km2 (see the note in the code).
C. Child survival by year of birth, from the birth histories of the 1990 and 2003 DHS, whose
   clusters have coordinates. Births 1960-2002. This is the Egypt-paper design in outline (cohort x
   place): did infant and under-five mortality fall faster in the cleared blocks once they were
   cleared? Block A was cleared first (north-east, done by about 1970), B and C mostly 1969-75, D
   and E only in part after 1975. Only group-by-cohort aggregates are written out.

D. Land cover today: ESA WorldCover 2021 (10 m), sampled about every 500 m by reading the files at
   reduced resolution straight from ESA's public storage. Shares of tree cover, shrub, cropland
   and built-up land per LGA. Cached in data/derived/lga_landcover_2021.csv.
E. One belt, two halves. Bourn draws the eastern part of the big belt west of Zaria (his belt 27)
   as cleared by the programme and the western part as still infested in 1980. LGAs in each half.

Run:  python -I scripts/07_other_outcomes.py <dir with unzipped DHS files> <GLW4 2020 cattle tif>
"""
import io
import os
import sys
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
import rasterio
from rasterio import features
from rasterio.windows import from_bounds
from scipy.spatial import cKDTree
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
DHS, GLW = sys.argv[1], sys.argv[2]
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
gm = g.to_crs(32632)
d = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_better_maps.csv"))
blocks = gpd.read_file(os.path.join(HERE, "data", "derived", "naisa1979_blocks_belts.geojson"))
classes = gpd.read_file(os.path.join(HERE, "data", "derived", "bourn1983_belt_classes.geojson"))

# ---------------------------------------------------------------- Muslim share (as in script 03) for the controls
cl = []
for ir, ge in [("NGIR21DT/NGIR21FL.DTA", "NGGE23FL/NGGE23FL.shp"), ("NGIR4BDT/NGIR4BFL.DTA", "NGGE4BFL/NGGE4BFL.shp")]:
    w = pd.read_stata(os.path.join(DHS, ir), columns=["v001", "v130"]).dropna()
    w["muslim"] = (w.v130.astype(str).str.lower() == "islam").astype(float)
    c = w.groupby("v001").agg(muslim=("muslim", "mean"), n=("muslim", "size")).reset_index()
    c = c.merge(gpd.read_file(os.path.join(DHS, ge))[["DHSCLUST", "LATNUM", "LONGNUM"]], left_on="v001", right_on="DHSCLUST")
    cl.append(c[(c.LATNUM != 0) & (c.LONGNUM != 0)])
cl = pd.concat(cl, ignore_index=True)
cg = gpd.GeoSeries(gpd.points_from_xy(cl.LONGNUM, cl.LATNUM), crs=4326).to_crs(32632)
cxy = np.c_[cg.x, cg.y]
tree = cKDTree(cxy)
pt = gm.representative_point()
ms = []
for p in np.c_[pt.x, pt.y]:
    idx = tree.query_ball_point(p, 100000)
    if not idx:
        ms.append(np.nan)
        continue
    w = cl.n.values[idx] / (np.hypot(*(cxy[idx] - p).T) / 1000 + 10) ** 2
    ms.append(float(np.sum(w * cl.muslim.values[idx]) / w.sum()))
d = d.merge(pd.DataFrame({"GID_2": g.GID_2, "muslim": ms}), on="GID_2")
d["rain"] = d.rain_mm / 1000
d["abc_in"] = (d.dist_abc_km > 0).astype(int)

# ================================================================ A. violence by type
a = pd.read_csv(os.path.join(ROOT, "nigeria_acled.csv"), low_memory=False)
a["year"] = pd.to_datetime(a.event_date).dt.year
a = a[a.year.between(2010, 2024)].copy()
actors = (a.actor1.fillna("") + "|" + a.actor2.fillna("") + "|" + a.assoc_actor_1.fillna("") + "|" + a.assoc_actor_2.fillna("")).str.lower()
notes = a.notes.fillna("").str.lower()
violent = a.event_type.isin(["Battles", "Explosions/Remote violence", "Violence against civilians", "Riots"])
herd = actors.str.contains("fulani|pastoralist|herder")
jih = actors.str.contains("boko haram|iswap|islamic state|jas|ansaru")
T = {
    "herder_any": herd,
    "farmer_herder": herd & notes.str.contains(r"farmer|farmland|farm land|crops?\b|graz"),
    "raid": herd & (a.event_type == "Violence against civilians") & ~notes.str.contains(r"farmer|farmland|farm land|crops?\b|graz"),
    "rustling": notes.str.contains("rustl") | (notes.str.contains(r"cattle|cows\b|livestock") & notes.str.contains(r"stole|stolen|seized|carted|made away|made off")),
    "kidnap": a.sub_event_type == "Abduction/forced disappearance",
    "bandit": actors.str.contains("bandit") | notes.str.contains("bandit"),
    "jihadist": jih,
    "communal": actors.str.contains("communal militia|ethnic militia") & ~herd & ~jih & violent,
}
ev = gpd.GeoDataFrame(pd.DataFrame({k: v.values for k, v in T.items()}), geometry=gpd.points_from_xy(a.longitude, a.latitude), crs=4326)
j = gpd.sjoin(ev, g[["GID_2", "geometry"]], predicate="within")
d = d.merge(j.groupby("GID_2")[list(T)].sum().reset_index(), on="GID_2", how="left").fillna({k: 0 for k in T})

say("TSETSE: OTHER OUTCOMES, AND VIOLENCE BY TYPE (descriptive)")
say("\nA. VIOLENCE BY TYPE, ACLED 2010-2024")
say("  Events in the country: " + ", ".join(f"{k} {int(v.sum()):,}" for k, v in T.items()))
say(f"  Of the {int(herd.sum()):,} 'herder-related' events used so far: farmer-herder by the note {int(T['farmer_herder'].sum()):,}, raids on civilians "
    f"{int(T['raid'].sum()):,}, also called bandits {int((herd & T['bandit']).sum()):,}, kidnappings {int((herd & T['kidnap']).sum()):,}")
north = d.lat >= 7.3
say("\n  Events per 100,000 people, LGAs north of 7.3N, by Bourn's belt class")
say("    class                 n   " + "  ".join(f"{k:>13}" for k in T))
for c, lab in [("cleared", "cleared by programme"), ("vanished", "faded, no spraying  "), ("extant", "still there in 1980 "), ("none", "never in a belt     ")]:
    s = d[north & (d.bourn_class == c)]
    say(f"    {lab} {len(s):>3}   " + "  ".join(f"{1e5 * s[k].sum() / s['pop'].sum():>13.2f}" for k in T))
say("\n  Regressions (Poisson, population offset, rainfall, Muslim share, state fixed effects, clustered by state; log points)")
say("    (i) inside blocks A-C, LGAs within 100 km of the A-C edge (Na'isa map)   (ii) belt still there in 1980 against never in a belt, north of 7.3N")
s1 = d[(d.dist_abc_km.abs() <= 100) & d.muslim.notna()].copy()
s2 = d[north & d.muslim.notna()].copy()
for c in ["cleared", "vanished", "extant"]:
    s2["b_" + c] = (s2.bourn_class == c).astype(int)
for k in T:
    m1 = pf.fepois(f"{k} ~ abc_in + rain + muslim | NAME_1", data=s1, offset="lpop", vcov={"CRV1": "NAME_1"})
    m2 = pf.fepois(f"{k} ~ b_cleared + b_vanished + b_extant + rain + muslim | NAME_1", data=s2, offset="lpop", vcov={"CRV1": "NAME_1"})
    say(f"    {k:<14} (i) inside {m1.coef()['abc_in']:+.2f} ({m1.se()['abc_in']:.2f}) n={m1._N}, events {int(s1[k].sum()):>5}    "
        f"(ii) cleared {m2.coef()['b_cleared']:+.2f} ({m2.se()['b_cleared']:.2f})  faded {m2.coef()['b_vanished']:+.2f} ({m2.se()['b_vanished']:.2f})  "
        f"extant {m2.coef()['b_extant']:+.2f} ({m2.se()['b_extant']:.2f})")

# ================================================================ B. cattle
with rasterio.open(GLW) as r:
    win = from_bounds(2, 4, 15, 14.5, r.transform).round_offsets().round_lengths()
    arr = r.read(1, window=win)
    tr = r.window_transform(win)
    prof = r.profile
arr = np.where(arr > 0, arr, 0).astype("float32")
prof.update(height=arr.shape[0], width=arr.shape[1], transform=tr, compress="deflate")
clip = os.path.join(HERE, "data", "raw", "glw4_2020", "glw4_2020_cattle_nigeria_clip.tif")
os.makedirs(os.path.dirname(clip), exist_ok=True)
with rasterio.open(clip, "w", **prof) as w:
    w.write(arr, 1)
# the file's own description says "animals per pixel", but the values only make sense as head per km2 (as counts Nigeria would
# have 0.2 million cattle; as densities about 17 million, close to the usual figure), so they are read as head per km2
K = 10
fine = np.kron(arr, np.ones((K, K), "float32"))
ftr = tr * tr.scale(1 / K, 1 / K)
ids = features.rasterize(((geom, i + 1) for i, geom in enumerate(g.geometry)), out_shape=fine.shape, transform=ftr, fill=0)
cnt = np.bincount(ids.ravel(), minlength=len(g) + 1)[1:]
cat = pd.DataFrame({"GID_2": g.GID_2, "cattle_km2": np.bincount(ids.ravel(), weights=fine.ravel(), minlength=len(g) + 1)[1:] / np.maximum(cnt, 1)})
d = d.merge(cat, on="GID_2")
d["cattle"] = d.cattle_km2 * d.area_km2
d["lcattle"] = np.log(d.cattle_km2 + 0.1)
d["cattle_pc"] = d.cattle / d["pop"].clip(lower=1)
say("\nB. CATTLE (FAO GLW4 2020, modelled)")
say(f"  Nigeria total in the grid: {d.cattle.sum() / 1e6:.1f} million head")
say("  By block (Na'isa): " + ", ".join(f"{b} {s.cattle.sum() / s.area_km2.sum():.0f}/km2" for b, s in d[d.block != 'none'].groupby("block")))
say("  North of 7.3N, cattle per km2 and per 100 people, by Bourn's belt class")
for c, lab in [("cleared", "cleared by programme"), ("vanished", "faded, no spraying  "), ("extant", "still there in 1980 "), ("none", "never in a belt     ")]:
    s = d[north & (d.bourn_class == c)]
    say(f"    {lab} n={len(s):>3}  {s.cattle.sum() / s.area_km2.sum():>5.1f} per km2   {100 * s.cattle.sum() / s['pop'].sum():>5.1f} per 100 people")
s2 = d[north & d.muslim.notna()].copy()
for c in ["cleared", "vanished", "extant"]:
    s2["b_" + c] = (s2.bourn_class == c).astype(int)
s2["b_any"] = s2.b_cleared + s2.b_vanished + s2.b_extant
m = pf.feols("lcattle ~ b_cleared + b_vanished + b_extant + rain + muslim | NAME_1", data=s2, vcov={"CRV1": "NAME_1"})
say("  log cattle per km2 on belt class (never in a belt = 0), rainfall, Muslim share, state fixed effects: "
    + "   ".join(f"{c} {m.coef()['b_' + c]:+.2f} ({m.se()['b_' + c]:.2f})" for c in ["cleared", "vanished", "extant"]) + f"   n={m._N}")
m = pf.feols("lcattle ~ b_any + b_vanished + b_extant + rain + muslim | NAME_1", data=s2, vcov={"CRV1": "NAME_1"})
m3 = pf.feols("lcattle ~ b_any + b_vanished + b_extant + rain + muslim + ldens | NAME_1", data=s2, vcov={"CRV1": "NAME_1"})
say(f"  extant against cleared: {m.coef()['b_extant']:+.2f} ({m.se()['b_extant']:.2f});  same with log people per km2 held fixed: {m3.coef()['b_extant']:+.2f} ({m3.se()['b_extant']:.2f})")
s1 = d[(d.dist_abc_km.abs() <= 100) & d.muslim.notna()].copy()
for dep, lab in [("lcattle", "log cattle per km2"), ("ldens", "log people per km2")]:
    m = pf.feols(f"{dep} ~ abc_in + rain + muslim | NAME_1", data=s1, vcov={"CRV1": "NAME_1"})
    say(f"  within 100 km of the A-C edge, {lab}: inside {m.coef()['abc_in']:+.2f} ({m.se()['abc_in']:.2f})   n={m._N}")

# ================================================================ C. child survival by year of birth
abc = unary_union(list(blocks[blocks.name.isin(["A", "B", "C"])].geometry))
geomA = blocks[blocks.name == "A"].geometry.iloc[0]
de = unary_union(list(blocks[blocks.name.isin(["D", "E"])].geometry))
belt_cleared = classes[classes["class"] == "cleared"].geometry.iloc[0]
births = []
for yr, br, ge in [(1990, "NGBR21DT/NGBR21FL.dta", "NGGE23FL/NGGE23FL.shp"), (2003, "NGBR4BDT/NGBR4BFL.dta", "NGGE4BFL/NGGE4BFL.shp")]:
    b = pd.read_stata(os.path.join(DHS, br), columns=["v001", "v005", "v008", "b3", "b5", "b7", "v012"], convert_categoricals=False)
    xy = gpd.read_file(os.path.join(DHS, ge))[["DHSCLUST", "LATNUM", "LONGNUM", "geometry"]]
    xy = xy[(xy.LATNUM != 0) & (xy.LONGNUM != 0)].copy()
    xy["grp"] = np.where(xy.within(geomA), "A", np.where(xy.within(abc), "BC", np.where(xy.within(de), "DE", np.where(xy.LATNUM >= 9, "north, no block", "south"))))
    xy["cbelt"] = xy.within(belt_cleared.buffer(0.15)).astype(int)  # within about 15 km of a belt the programme cleared
    xy = xy.merge(gpd.sjoin(xy[["DHSCLUST", "geometry"]], g[["NAME_1", "geometry"]], predicate="within")[["DHSCLUST", "NAME_1"]], on="DHSCLUST", how="left")
    b = b.merge(xy[["DHSCLUST", "grp", "cbelt", "NAME_1"]], left_on="v001", right_on="DHSCLUST")
    b["survey"] = yr
    b["cid"] = yr * 10000 + b.v001.astype(int)
    births.append(b)
b = pd.concat(births, ignore_index=True)
b["byear"] = 1900 + (b.b3 - 1) // 12
b["age_exposed"] = b.v008 - b.b3
b["inf"] = np.where(b.age_exposed >= 12, ((b.b5 == 0) & (b.b7 < 12)).astype(float), np.nan) * 1000
b["u5"] = np.where(b.age_exposed >= 60, ((b.b5 == 0) & (b.b7 < 60)).astype(float), np.nan) * 1000
b = b[b.byear.between(1960, 2002) & (b.grp != "south")].copy()
b["coh"] = pd.cut(b.byear, [1959, 1969, 1974, 1979, 1984, 1989, 1994, 2002], labels=["1960-69", "1970-74", "1975-79", "1980-84", "1985-89", "1990-94", "1995-2002"])
say("\nC. CHILD SURVIVAL BY YEAR OF BIRTH (DHS 1990 and 2003 birth histories; clusters north of 9N or in a block)")
say("  Clusters: " + ", ".join(f"{k} {v}" for k, v in b.groupby("grp").cid.nunique().items()) + f"; births {len(b):,}")
for dep, lab in [("inf", "Deaths before age 1 per 1,000 births"), ("u5", "Deaths before age 5 per 1,000 births")]:
    say(f"  {lab} (number of births in brackets)")
    tab = b.dropna(subset=[dep]).groupby(["grp", "coh"], observed=True)[dep].agg(["mean", "size"]).unstack("coh")
    say("    group             " + "  ".join(f"{c:>13}" for c in tab["mean"].columns))
    for grp in ["A", "BC", "DE", "north, no block"]:
        say(f"    {grp:<16}  " + "  ".join(f"{tab['mean'].loc[grp, c]:>5.0f} ({int(tab['size'].loc[grp, c]):>5})" for c in tab["mean"].columns))
say("  Difference-in-differences: blocks B and C (cleared mostly 1969-75) against D and E (mostly never cleared), births 1960-2002,")
say("  cluster and year-of-birth fixed effects, clustered by cluster. Coefficient = change in B and C relative to D and E, against births 1960-69.")
s = b[b.grp.isin(["BC", "DE"])].copy()
s["bc"] = (s.grp == "BC").astype(int)
for dep, lab in [("inf", "before age 1"), ("u5", "before age 5")]:
    q = s.dropna(subset=[dep])
    m = pf.feols(f"{dep} ~ i(coh, bc, ref='1960-69') | cid + byear", data=q, vcov={"CRV1": "cid"})
    say(f"    deaths {lab} per 1,000: " + "  ".join(f"{k.split('::')[1].split(':')[0] if '::' in k else k} {v:+.0f} ({m.se()[k]:.0f})" for k, v in m.coef().items()) + f"   n={m._N}")
    q = q.assign(post=(q.byear >= 1976).astype(int))
    q2 = q[~q.byear.between(1969, 1975)]
    m = pf.feols(f"{dep} ~ post:bc | cid + byear", data=q2, vcov={"CRV1": "cid"})
    say(f"      one number (born 1976 or later against born before 1969, clearance years left out): {m.coef().iloc[0]:+.0f} ({m.se().iloc[0]:.0f})   n={m._N}")
say("  The same, clusters in or near a belt the programme cleared against all other clusters north of 9N or in a block")
for dep, lab in [("inf", "before age 1"), ("u5", "before age 5")]:
    q = b.dropna(subset=[dep])
    q = q.assign(post=(q.byear >= 1976).astype(int))
    q2 = q[~q.byear.between(1969, 1975)]
    m = pf.feols(f"{dep} ~ post:cbelt | cid + byear", data=q2, vcov={"CRV1": "cid"})
    say(f"    deaths {lab} per 1,000: {m.coef().iloc[0]:+.0f} ({m.se().iloc[0]:.0f})   n={m._N}; clusters in or near a cleared belt: {q2[q2.cbelt == 1].cid.nunique()}")

# ================================================================ D. land cover today
lcf = os.path.join(HERE, "data", "derived", "lga_landcover_2021.csv")
if not os.path.exists(lcf):
    from rasterio.enums import Resampling
    tot = np.zeros((len(g) + 1, 5))
    for la0 in [3, 6, 9, 12]:
        for lo0 in [0, 3, 6, 9, 12]:
            url = f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N{la0:02d}E{lo0:03d}_Map.tif"
            with rasterio.open(url) as r:
                n = 720
                lc = r.read(1, out_shape=(n, n), resampling=Resampling.nearest)
                t2 = r.transform * r.transform.scale(r.width / n, r.height / n)
            idl = features.rasterize(((geom, i + 1) for i, geom in enumerate(g.geometry)), out_shape=lc.shape, transform=t2, fill=0)
            for k, cls in enumerate([10, 20, 40, 50]):
                tot[:, k] += np.bincount(idl.ravel(), weights=(lc == cls).ravel().astype(float), minlength=len(g) + 1)
            tot[:, 4] += np.bincount(idl.ravel(), weights=(lc > 0).ravel().astype(float), minlength=len(g) + 1)
    lcd = pd.DataFrame(tot[1:, :4] / np.maximum(tot[1:, 4:5], 1), columns=["tree", "shrub", "crop", "built"])
    lcd.insert(0, "GID_2", g.GID_2.values)
    lcd["lc_samples"] = tot[1:, 4]
    lcd.round(4).to_csv(lcf, index=False)
d = d.merge(pd.read_csv(lcf), on="GID_2")
say("\nD. LAND COVER TODAY (ESA WorldCover 2021), share of land, LGAs north of 7.3N, by Bourn's belt class")
say("    class                  n    tree   shrub   cropland   built-up   people per km2")
for c, lab in [("cleared", "cleared by programme"), ("vanished", "faded, no spraying  "), ("extant", "still there in 1980 "), ("none", "never in a belt     ")]:
    s = d[north & (d.bourn_class == c)]
    wt = s.area_km2
    say(f"    {lab} {len(s):>3}   " + "   ".join(f"{np.average(s[k], weights=wt):>5.0%}" for k in ["tree", "shrub", "crop", "built"]) + f"      {s['pop'].sum() / s.area_km2.sum():>5.0f}")
s2 = d[north & d.muslim.notna()].copy()
for c in ["cleared", "vanished", "extant"]:
    s2["b_" + c] = (s2.bourn_class == c).astype(int)
s2["b_any"] = s2.b_cleared + s2.b_vanished + s2.b_extant
say("  Share of land on belt class (never in a belt = 0), rainfall, Muslim share, state fixed effects; last column extant against cleared")
for k in ["tree", "shrub", "crop", "built"]:
    m = pf.feols(f"{k} ~ b_cleared + b_vanished + b_extant + rain + muslim | NAME_1", data=s2, vcov={"CRV1": "NAME_1"})
    m3 = pf.feols(f"{k} ~ b_any + b_vanished + b_extant + rain + muslim | NAME_1", data=s2, vcov={"CRV1": "NAME_1"})
    say(f"    {k:<6} " + "   ".join(f"{c} {m.coef()['b_' + c]:+.3f} ({m.se()['b_' + c]:.3f})" for c in ["cleared", "vanished", "extant"])
        + f"   extant-cleared {m3.coef()['b_extant']:+.3f} ({m3.se()['b_extant']:.3f})")
s1 = d[(d.dist_abc_km.abs() <= 100) & d.muslim.notna()].copy()
say("  Within 100 km of the A-C edge (Na'isa map), same controls: " + ", ".join(
    f"{k} inside {m.coef()['abc_in']:+.3f} ({m.se()['abc_in']:.3f})" for k in ["tree", "shrub", "crop", "built"]
    for m in [pf.feols(f"{k} ~ abc_in + rain + muslim | NAME_1", data=s1, vcov={"CRV1": "NAME_1"})]))

# ================================================================ E. one belt, two halves
from shapely.geometry import shape  # noqa: E402
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("m06", os.path.join(HERE, "scripts", "06_better_maps_and_suitability.py"))
src = open(spec.origin).read()
ns = {}
exec(src[src.index("def fit(ctrl):"):src.index("# ================================================================ (a) Na'isa 1979")], {"np": np, "Polygon": __import__("shapely.geometry").geometry.Polygon}, ns)
exec(src[src.index("B41_CTRL = "):src.index("# ================================================================ (c) Bourn 1983, Figure 2.6")], {"np": np, "fit": ns["fit"], "blob": ns["blob"]}, ns)
east = gpd.GeoSeries([ns["b41_geo"](ns["B41"]["cleared"]["27 west, cleared part"])], crs=4326).to_crs(32632).buffer(0).iloc[0]
west = gpd.GeoSeries([ns["b41_geo"](ns["B41"]["extant"]["27 west of Zaria"])], crs=4326).to_crs(32632).buffer(0).iloc[0]
gm2 = gm.copy()
gm2["geometry"] = gm2.buffer(0)
half = pd.DataFrame({"GID_2": g.GID_2, "e": gm2.intersection(east).area.values / gm2.area.values, "w": gm2.intersection(west).area.values / gm2.area.values})
dd = d.merge(half, on="GID_2")
dd["half"] = np.where((dd.e + dd.w) < 0.30, "", np.where(dd.e >= dd.w, "cleared half", "extant half"))
say("\nE. ONE BELT, TWO HALVES: the belt west of Zaria (Bourn's belt 27). LGAs with 30% or more of their land in the belt, by the larger half.")
for h in ["cleared half", "extant half"]:
    s = dd[dd.half == h]
    p_ = s["pop"].sum()
    say(f"  {h}: n={len(s)} ({', '.join(s.NAME_2 + ' [' + s.NAME_1.str[:3] + ']')})")
    say(f"      people per km2 {p_ / s.area_km2.sum():.0f}; cattle per km2 {s.cattle.sum() / s.area_km2.sum():.0f}; tree {np.average(s.tree, weights=s.area_km2):.0%}, shrub {np.average(s.shrub, weights=s.area_km2):.0%}, "
        f"cropland {np.average(s.crop, weights=s.area_km2):.0%}; rain {s.rain_mm.mean():.0f} mm")
    say("      events per 100,000: " + ", ".join(f"{k} {1e5 * s[k].sum() / p_:.1f}" for k in T))

d = d.merge(dd[["GID_2", "half"]].rename(columns={"half": "belt27_half"}), on="GID_2")
d.drop(columns=["muslim", "rain", "abc_in"]).round(4).to_csv(os.path.join(HERE, "data", "derived", "lga_other_outcomes.csv"), index=False)
open(os.path.join(HERE, "output", "other_outcomes.txt"), "w").write("\n".join(OUT) + "\n")
