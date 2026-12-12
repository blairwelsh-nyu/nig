"""Do reserves add anything beyond remoteness and bush? Descriptive; not a causal estimate.

Script 01 found violence per person falling with distance from large reserves in the six bandit states.
Reserves were put on remote, wooded, thinly peopled land, so that gradient could be remoteness alone.
This script asks whether it survives (a) controls for remoteness and woodland, and (b) a side-by-side
comparison with large woodland that was never reserved.

Fixed before any result was seen:
  units      5 km blocks of the 1 km population grid whose centre lies in Zamfara, Katsina, Sokoto, Kebbi,
             Kaduna or Niger, with at least 1 person in 2015
  outcomes   counts of ACLED political-violence events 2018-25 (main), abductions 2018-25,
             and events 2010-17 (earlier period)
  reserve    WDPCA forest reserves, game reserves, national parks etc. of 100 sq km or more (as script 01)
  bands      block inside (half or more of it), else mean distance 0-5, 5-10, 10-20, 20-40 km; base 40+ km
  woodland   ESA WorldCover 2020, tree cover or shrubland, read at about 300 m and averaged to 1 km
  unreserved woodland   connected 1 km cells that are half or more woodland and outside every reserve,
             100 sq km or more in total; same distance bands
  remoteness log population of the block, log population within 25 km, distance to the nearest trunk,
             primary or secondary road, distance to the nearest town or city (OpenStreetMap)
  model      Poisson, standard errors clustered by LGA
             M1 reserve bands + log population + state effects
             M2 M1 + remoteness
             M3 M2 + woodland share of the block and within 10 km
             M4 M3 + bands of distance to unreserved woodland
             M5 M4 with LGA effects in place of state effects
Caveat fixed in advance: the woodland map is from 2020, after banditry began, and reserves themselves
keep land wooded, so M3 to M5 may take out part of what reserves do.

Usage: python -I 02_remoteness_test.py <wdpca polygons geojson> <acled csv> <admin1 shp> <admin2 shp> <work dir>
Roads and places: highway_kidnappings/data/raw/osm (not committed). Writes output/remoteness_test.txt and
data/derived/remoteness_models.csv.
"""
import os, sys, io, warnings
import numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from rasterio import features
from rasterio.warp import reproject, Resampling
from scipy import ndimage
import statsmodels.api as sm
warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); ROOT = os.path.dirname(PROJ)
wd_path, acled_path, adm1_path, adm2_path, WORK = sys.argv[1:6]
POP = os.path.join(ROOT, "highway_kidnappings", "data", "raw", "worldpop", "nga_ppp_2015_1km_Aggregated.tif")
OSM = os.path.join(ROOT, "highway_kidnappings", "data", "raw", "osm")
WC = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v100/2020/map/ESA_WorldCover_10m_2020_v100_N{la:02d}E{lo:03d}_Map.tif"
KEEP = {"Forest Reserve", "Game Reserve", "National Park", "Strict Nature Reserve", "Wildlife Sanctuary"}
BANDIT = ["Zamfara", "Katsina", "Sokoto", "Kebbi", "Kaduna", "Niger"]
EDGES = [5, 10, 20, 40]; BL = ["inside", "0-5", "5-10", "10-20", "20-40", "40+"]
B = 5
out = io.StringIO()
def P(*a): print(*a); print(*a, file=out)

with rasterio.open(POP) as src:
    pop = src.read(1).astype("float64"); tr = src.transform; shape = pop.shape; nodata = src.nodata; crs = src.crs
land = pop != nodata; pop[~land] = 0
dy = abs(tr.e) * 110.57; dx = tr.a * 111.32 * np.cos(np.deg2rad(11.0))

def rast(geoms, touched=True):
    return features.rasterize(((g, 1) for g in geoms), out_shape=shape, transform=tr, fill=0, all_touched=touched, dtype="uint8").astype(bool)
def edt(mask): return ndimage.distance_transform_edt(~mask, sampling=(dy, dx))

a1 = gpd.read_file(adm1_path).reset_index(drop=True); n1 = [c for c in a1.columns if c.lower() in ("adm1_en", "adm1_name")][0]
a1["code"] = a1.index + 1
st = features.rasterize(zip(a1.geometry, a1["code"]), out_shape=shape, transform=tr, fill=0, dtype="int16")
a2 = gpd.read_file(adm2_path).reset_index(drop=True); a2["code"] = a2.index + 1
lga = features.rasterize(zip(a2.geometry, a2["code"]), out_shape=shape, transform=tr, fill=0, dtype="int16")
bcodes = [int(a1.loc[a1[n1] == s, "code"].iloc[0]) for s in BANDIT]

wd = gpd.read_file(wd_path); wd = wd[wd["desig_eng"].isin(KEEP)].copy(); wd["geometry"] = wd.geometry.buffer(0)
in_any = rast(wd.geometry); in_big = rast(wd[wd["gis_area"] >= 100].geometry); d_res = edt(in_big)

# woodland share at 1 km from WorldCover 2020 (cached in the work folder)
wpath = os.path.join(WORK, "woodland_1km.npy")
if os.path.exists(wpath):
    wood = np.load(wpath)
else:
    num = np.zeros(shape, "float32"); den = np.zeros(shape, "float32")
    for la in (6, 9, 12):
        for lo in (3, 6, 9):
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
                with rasterio.open("/vsicurl/" + WC.format(la=la, lo=lo)) as s:
                    f = 32; h, w = s.height // f, s.width // f
                    a = s.read(1, out_shape=(h, w), resampling=Resampling.nearest)
                    t2 = s.transform * s.transform.scale(s.width / w, s.height / h)
            for arr, acc in ((((a == 10) | (a == 20)).astype("float32"), num), ((a > 0).astype("float32"), den)):
                dst = np.zeros(shape, "float32")
                reproject(arr, dst, src_transform=t2, src_crs="EPSG:4326", dst_transform=tr, dst_crs=crs, resampling=Resampling.average)
                acc += dst
            print("land cover tile", la, lo, "read", flush=True)
    wood = np.where(den > 0.5, num / np.maximum(den, 1e-6), np.nan); np.save(wpath, wood)

six = land & np.isin(st, bcodes)
woodc = np.nan_to_num(wood, nan=0.0)
cand = six & (woodc >= 0.5) & ~in_any
lab, n = ndimage.label(cand, structure=np.ones((3, 3)))
sizes = ndimage.sum(cand, lab, index=np.arange(1, n + 1)) * dy * dx
bigp = np.isin(lab, np.where(sizes >= 100)[0] + 1)
d_wood = edt(bigp)
k10 = int(round(10 / dy)); k25 = int(round(25 / dy))
wood10 = ndimage.uniform_filter(woodc, size=2 * k10 + 1, mode="nearest")
pop25 = ndimage.uniform_filter(pop, size=2 * k25 + 1, mode="constant") * (2 * k25 + 1) ** 2

import pyarrow.parquet as pq
rd = pq.read_table(os.path.join(OSM, "roads.parquet"), columns=["highway", "geom"], filters=[("highway", "in", ["trunk", "primary", "secondary"])]).to_pandas()
d_road = edt(rast(shapely.from_wkb(rd["geom"].values)))
pl = pq.read_table(os.path.join(OSM, "populated_places.parquet"), columns=["place", "geom"], filters=[("place", "in", ["town", "city"])]).to_pandas()
d_town = edt(rast(shapely.from_wkb(pl["geom"].values)))

ac = pd.read_csv(acled_path, low_memory=False, encoding="utf-8-sig")
ac = ac[ac["disorder_type"].str.contains("Political violence", na=False) & ac["year"].between(2010, 2025)]
r, c = rasterio.transform.rowcol(tr, ac["longitude"].values, ac["latitude"].values); r = np.asarray(r); c = np.asarray(c)
ok = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1]); ac = ac[ok]; r = r[ok]; c = c[ok]
def count(mask):
    g = np.zeros(shape); np.add.at(g, (r[mask], c[mask]), 1); return g
ev_post = count((ac["year"] >= 2018).values); ev_pre = count((ac["year"] <= 2017).values)
abd = count(((ac["year"] >= 2018) & ac["sub_event_type"].eq("Abduction/forced disappearance")).values)
ev_p1 = count(((ac["year"] >= 2018) & ac["geo_precision"].eq(1)).values)   # added after seeing the first results

H, W = (shape[0] // B) * B, (shape[1] // B) * B
def blk(a, how):
    x = a[:H, :W].reshape(H // B, B, W // B, B)
    return x.sum((1, 3)) if how == "sum" else np.nanmean(np.where(np.isnan(x), np.nan, x), axis=(1, 3))
ctr = (slice(B // 2, H, B), slice(B // 2, W, B))
df = pd.DataFrame({
    "st": st[ctr].ravel(), "lga": lga[ctr].ravel(), "pop": blk(pop, "sum").ravel(),
    "ev_post": blk(ev_post, "sum").ravel(), "ev_pre": blk(ev_pre, "sum").ravel(), "abd": blk(abd, "sum").ravel(), "ev_p1": blk(ev_p1, "sum").ravel(),
    "in_res": blk(in_big.astype(float), "mean").ravel(), "d_res": blk(d_res, "mean").ravel(),
    "in_wood": blk(bigp.astype(float), "mean").ravel(), "d_wood": blk(d_wood, "mean").ravel(),
    "wood": blk(woodc, "mean").ravel(), "wood10": blk(wood10, "mean").ravel(), "pop25": blk(pop25, "mean").ravel(),
    "d_road": blk(d_road, "mean").ravel(), "d_town": blk(d_town, "mean").ravel()})
df = df[df["st"].isin(bcodes) & (df["pop"] >= 1) & (df["lga"] > 0)].copy()
def bands(inside, d): return np.where(inside >= 0.5, 0, 1 + np.digitize(d, EDGES))
df["rb"] = bands(df["in_res"], df["d_res"]); df["wb"] = bands(df["in_wood"], df["d_wood"])
df["lpop"] = np.log(df["pop"]); df["lpop25"] = np.log(df["pop25"] + 1)

P("FOREST RESERVES: DO THEY ADD ANYTHING BEYOND REMOTENESS AND BUSH? (descriptive)")
P(f"Blocks (5 km): {len(df):,} in {df['lga'].nunique()} LGAs; events 2018-25 {int(df['ev_post'].sum()):,}, abductions {int(df['abd'].sum()):,}, events 2010-17 {int(df['ev_pre'].sum()):,}")
P(f"Large reserves cover {100*(six&in_big).sum()/six.sum():.1f}% of the six states. Unreserved woodland patches of 100 sq km or more: "
  f"{(sizes>=100).sum()}, covering {100*(six&bigp).sum()/six.sum():.1f}% (woodland of any kind outside reserves: {100*cand.sum()/six.sum():.1f}%)")
P(f"Woodland share inside large reserves {100*woodc[six&in_big].mean():.0f}%, outside {100*woodc[six&~in_big].mean():.0f}%")
P("\nBlock means by distance to a large reserve")
P(f"{'band':8s} {'blocks':>7s} {'pop/km2':>8s} {'pop 25km (000)':>15s} {'road km':>8s} {'town km':>8s} {'wood %':>7s} {'wood10 %':>9s} {'ev/100k 18-25':>14s}")
for k in range(6):
    g = df[df["rb"] == k]
    P(f"{BL[k]:8s} {len(g):7d} {g['pop'].sum()/(len(g)*B*B*dy*dx):8.1f} {g['pop25'].mean()/1e3:15.0f} {g['d_road'].mean():8.1f} {g['d_town'].mean():8.1f} "
      f"{100*g['wood'].mean():7.0f} {100*g['wood10'].mean():9.0f} {1e5*g['ev_post'].sum()/g['pop'].sum():14.1f}")
P("\nSame, by distance to large unreserved woodland")
for k in range(6):
    g = df[df["wb"] == k]
    if len(g): P(f"{BL[k]:8s} {len(g):7d} {g['pop'].sum()/(len(g)*B*B*dy*dx):8.1f} {g['pop25'].mean()/1e3:15.0f} {g['d_road'].mean():8.1f} {g['d_town'].mean():8.1f} "
      f"{100*g['wood'].mean():7.0f} {100*g['wood10'].mean():9.0f} {1e5*g['ev_post'].sum()/g['pop'].sum():14.1f}")

def dummies(col, pre):
    d = pd.get_dummies(df[col], prefix=pre, dtype=float); base = f"{pre}_5"
    return d.drop(columns=[base]) if base in d else d.iloc[:, :-1]
RB = dummies("rb", "res"); WB = dummies("wb", "wood"); SF = pd.get_dummies(df["st"], prefix="s", drop_first=True, dtype=float)
LF = pd.get_dummies(df["lga"], prefix="l", drop_first=True, dtype=float)
REM = df[["lpop25", "d_road", "d_town"]]; WO = df[["wood", "wood10"]]
SPECS = {"M1": [RB, df[["lpop"]], SF], "M2": [RB, df[["lpop"]], REM, SF], "M3": [RB, df[["lpop"]], REM, WO, SF],
         "M4": [RB, WB, df[["lpop"]], REM, WO, SF], "M5": [RB, WB, df[["lpop"]], REM, WO, LF]}
rows = []
def run(y, name):
    P(f"\n{name}: rate ratios against blocks 40+ km away (95% interval), Poisson, clustered by LGA")
    P(f"{'':5s}" + "".join(f"{'res '+b:>20s}" for b in BL[:5]))
    res = {}
    for m, parts in SPECS.items():
        X = sm.add_constant(pd.concat(parts, axis=1))
        f = sm.GLM(df[y], X, family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": df["lga"].values}, maxiter=200)
        res[m] = f; ci = f.conf_int()
        P(f"{m:5s}" + "".join(f"{np.exp(f.params[f'res_{k}']):7.2f} ({np.exp(ci.loc[f'res_{k}',0]):4.2f}-{np.exp(ci.loc[f'res_{k}',1]):5.2f})" for k in range(5)))
        for p_ in f.params.index:
            if p_.startswith(("res_", "wood", "lpop", "d_")):
                rows.append(dict(outcome=y, model=m, term=p_, coef=f.params[p_], se=f.bse[p_]))
    for m in ("M4", "M5"):
        f = res[m]; ci = f.conf_int()
        P(f"{m} unreserved woodland bands: " + "".join(f"  {BL[k]} {np.exp(f.params[f'wood_{k}']):.2f} ({np.exp(ci.loc[f'wood_{k}',0]):.2f}-{np.exp(ci.loc[f'wood_{k}',1]):.2f})"
                                                       for k in range(5) if f"wood_{k}" in f.params))
    f = res["M3"]
    P("M3 other terms (coef, se): " + "; ".join(f"{t} {f.params[t]:.3f} ({f.bse[t]:.3f})" for t in ["lpop", "lpop25", "d_road", "d_town", "wood", "wood10"]))
run("ev_post", "Events 2018-25"); run("abd", "Abductions 2018-25"); run("ev_pre", "Events 2010-17")
P("\nAdded after seeing the results above: the same models on precisely located events only, to see whether the")
P("loss of the gradient within LGAs (M5) comes from events being placed at district towns.")
run("ev_p1", "Events 2018-25, geo_precision 1 only")
P("\nNotes: events sit where ACLED places them, usually the nearest named settlement. Population is 2015. The woodland")
P("map is 2020. Distances are block means. Nothing here separates what reserves do from where they were put.")
pd.DataFrame(rows).to_csv(os.path.join(PROJ, "data", "derived", "remoteness_models.csv"), index=False)
open(os.path.join(PROJ, "output", "remoteness_test.txt"), "w").write(out.getvalue())
