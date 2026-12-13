"""Landsat MSS before and after, for the five helicopter blocks that have a scene from before spraying.

Usage: python -I 08_mss_five_blocks.py <work dir> <repo root>
Blocks: 1973-74 (west; north of Bauchi), 1974-75 (north of Bauchi; west of Bauchi), 1975-76 (south of Kaduna).
Bauchi blocks: MSS paths 202 (Landsat 1-2) and 188 (Landsat 5), rows 52 and 53 joined, downloaded here.
Kaduna block: the stack written by 06_landsat_mss.py.
Measure as in 07_mss_analysis.py: dry-season red reflectance ranked, per date, among the clear pixels of each block's
own comparison area (the block from 2 to 10 km inside its edge, and unsprayed-by-helicopter land 2 to 10 km outside);
"open" = top fifth. Writes output/mss_five_blocks_numbers.txt and mss_five_blocks_by_date.csv.
"""
import os, sys, re, warnings
import numpy as np, pandas as pd, rasterio, requests
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
from scipy.spatial import cKDTree
import statsmodels.formula.api as smf
warnings.filterwarnings("ignore")
W, R = sys.argv[1], sys.argv[2]
M = os.path.join(W, "mss"); OUT = os.path.join(R, "tsetse_clearance", "output")
log = open(os.path.join(OUT, "mss_five_blocks_numbers.txt"), "w")


def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.write(s + "\n")


RES = 0.0006
BOX2 = (8.2, 9.8, 9.9, 11.6)
D2 = {"19721105": ("LM01", 202), "19721229": ("LM01", 202), "19730116": ("LM01", 202), "19730221": ("LM01", 202),
      "19751205": ("LM02", 202), "19760110": ("LM02", 202), "19760304": ("LM02", 202),
      "19841111": ("LM05", 188), "19841229": ("LM05", 188), "19850114": ("LM05", 188), "19850130": ("LM05", 188),
      "19861219": ("LM05", 188), "19870104": ("LM05", 188)}
s = requests.Session(); s.verify = "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True


def find(sat, path, row, date):
    j = s.get("https://storage.googleapis.com/storage/v1/b/gcp-public-data-landsat/o", params={"prefix": "%s/01/%03d/%03d/%s_L1TP_%03d%03d_%s" % (sat, path, row, sat, path, row, date), "delimiter": "/"}, timeout=60).json()
    p = j.get("prefixes", [])
    return p[0].rstrip("/").split("/")[-1] if p else None


def get(name, suffix):
    p = os.path.join(M, name + suffix)
    if not os.path.exists(p):
        r = s.get("https://storage.googleapis.com/gcp-public-data-landsat/%s/01/%s/%s/%s/%s%s" % (name[:4], name[10:13], name[13:16], name, name, suffix), timeout=600)
        r.raise_for_status(); open(p, "wb").write(r.content)
    return p


def build(box, dates):
    L, B, Rr, T = box; nx = int(round((Rr - L) / RES)); ny = int(round((T - B) / RES)); tr = from_origin(L, T, RES, RES)
    def grid(path, rs):
        with rasterio.open(path) as src:
            out = np.zeros((ny, nx), "float32")
            reproject(rasterio.band(src, 1), out, dst_transform=tr, dst_crs="EPSG:4326", resampling=rs, src_nodata=0, dst_nodata=0)
        return out
    st = {}
    for date, (sat, path) in dates.items():
        red = np.full((ny, nx), np.nan, "float32")
        for row in (53, 52):
            name = find(sat, path, row, date)
            if not name: continue
            b = "B5" if sat in ("LM01", "LM02", "LM03") else "B2"
            mtl = open(get(name, "_MTL.txt")).read(); g = lambda k: float(re.search(k + r" = ([-0-9.Ee+]+)", mtl).group(1))
            dn = grid(get(name, "_%s.TIF" % b), Resampling.average); qa = grid(get(name, "_BQA.TIF"), Resampling.nearest).astype("uint16")
            ok = (dn > 0) & ((qa & 16) == 0) & np.isnan(red)
            red[ok] = ((dn * g("REFLECTANCE_MULT_BAND_%s" % b[1]) + g("REFLECTANCE_ADD_BAND_%s" % b[1])) / np.sin(np.deg2rad(g("SUN_ELEVATION"))))[ok]
        st[date] = red; print(date, sat, path, "valid", (~np.isnan(red)).mean().round(2), flush=True)
    return st


p2 = os.path.join(M, "stack_bauchi.npz")
if not os.path.exists(p2):
    np.savez_compressed(p2, **build(BOX2, D2))
z2 = np.load(p2); z1 = np.load(os.path.join(M, "stack.npz"))
STACKS = [((6.65, 9.3, 8.35, 10.75), {k[:8]: z1[k] for k in z1.files if k.endswith("_red") and k[:8] != "19861124"}),
          (BOX2, {k: z2[k] for k in z2.files})]

d = pd.read_parquet(os.path.join(W, "fly_cells.parquet")); d["key"] = d.r.astype("int64") * 10000 + d.c
ar = pd.read_csv(os.path.join(W, "fly_areas.csv")); ar = ar[ar.year >= 1974].set_index("id")
near = d.loc[d.heli, ["r", "c", "spray_id"]]; _, ix = cKDTree(near[["r", "c"]].values).query(d[["r", "c"]].values)
d["blk"] = np.where(d.heli, d.spray_id, near.spray_id.values[ix])
d["x"] = d.sd_heli                                    # km to the edge of helicopter-sprayed land, negative inside
e = d[d.blk.isin(ar.index) & (d.x.abs() >= 2) & (d.x.abs() <= 10)].copy(); e["inside"] = e.heli.astype(int)
e["sq"] = (e.r // 11).astype(str) + "_" + (e.c // 11).astype(str)
e["side"] = np.where(e.heli, "block", np.where(e.inf76, "still infested 1976", "fly-free or ground-sprayed by 1976"))
with rasterio.open(os.path.join(W, "pop", "nga_ppp_2010_1km_Aggregated.tif")) as src: ptr = src.transform

panel = []
for (L, B, Rr, T), st in STACKS:
    ny, nx = next(iter(st.values())).shape
    lon = L + (np.arange(nx) + .5) * RES; lat = T - (np.arange(ny) + .5) * RES
    key = (np.floor((lat - ptr.f) / ptr.e).astype("int64")[:, None] * 10000 + np.floor((lon - ptr.c) / ptr.a).astype("int64")[None, :])
    for b in ar.index:
        eb = e[e.blk == b]; area = np.isin(key, eb.key.values)
        if area.sum() < 5000: continue
        for date, red in st.items():
            ok = area & ~np.isnan(red)
            if ok.sum() < 0.6 * area.sum(): continue
            v = red[ok]; rk = (np.argsort(np.argsort(v)) + .5) / len(v)
            u, inv = np.unique(key[ok], return_inverse=True); n = np.bincount(inv)
            c = pd.DataFrame({"key": u, "npix": n, "open": np.bincount(inv, weights=(rk > .8).astype(float)) / n, "rank": np.bincount(inv, weights=rk) / n})
            c = c[c.npix >= 100]; c["blk"] = b; c["date"] = date; panel.append(c)
p = pd.concat(panel).merge(e[["key", "blk", "inside", "x", "sq", "side", "in_any", "rain", "elev", "rugged", "d_river", "d_town", "hyde1950", "wc_crop", "crop1985", "pop2020"]], on=["key", "blk"])
p["season"] = p.date.str[:4].astype(int) + (p.date.str[4:6].astype(int) >= 7)          # dry season named by its January
p["spray"] = p.blk.map(ar.year); p["rel"] = p.season - p.spray
p["period"] = np.where(p.rel < 0, "before", np.where(p.rel == 0, "spraying season", np.where(p.season <= 1979, "1-2 years after", "9-13 years after")))
p["name"] = p.blk.map(ar.name)

P("WHAT LIES BESIDE EACH BLOCK (cells 2-10 km outside the edge) AND CHECKS ON THE MEASURE")
for b, g in p.groupby("blk"):
    c1 = g.drop_duplicates("key"); o = c1[c1.inside == 0]
    bef = g[g.period == "before"].groupby("key").open.mean(); c1 = c1.set_index("key").assign(bef=bef)
    P("  %-38s cells in %4d out %4d | outside: %s | open-before corr with cropland 1985 %.2f, 2020 %.2f" % (
        ar.name[b], c1.inside.sum(), len(o), ", ".join("%s %d%%" % (k, round(100 * v)) for k, v in o.side.value_counts(normalize=True).items()), c1.bef.corr(c1.crop1985), c1.bef.corr(c1.wc_crop)))

P("\nSHARE OPEN BY DATE: block, surroundings, gap (points)")
t = p.groupby(["name", "spray", "date", "period", "inside"]).open.mean().unstack("inside").rename(columns={0: "outside", 1: "block"}).reset_index()
t["gap"] = t.block - t.outside
for nme, g in t.groupby("name", sort=False):
    P(" ", nme)
    for _, r in g.iterrows(): P("     %s  %-17s block %5.1f%%  surroundings %5.1f%%  gap %+6.1f" % (r.date, r.period, 100 * r.block, 100 * r.outside, 100 * r.gap))
t.to_csv(os.path.join(OUT, "mss_five_blocks_by_date.csv"), index=False)

P("\nCHANGE IN THE GAP SINCE BEFORE SPRAYING (cell means by period; block minus surroundings; clustered by 10 km square)")
c = p.groupby(["blk", "key", "period"]).open.mean().unstack("period").reset_index().merge(e[["key", "blk", "inside", "sq", "x", "in_any", "rain", "elev", "rugged", "d_river", "d_town", "hyde1950", "side"]], on=["key", "blk"])
c["name"] = c.blk.map(ar.name)
def did(df, per, extra=""):
    df = df.dropna(subset=[per, "before"]).assign(dy=lambda q: q[per] - q["before"])
    if df.inside.nunique() < 2 or len(df) < 50: return None
    f = "dy ~ inside" + extra + (" + C(blk)" if df.blk.nunique() > 1 else "")
    m = smf.ols(f, df).fit(cov_type="cluster", cov_kwds={"groups": df.sq})
    return m.params["inside"], m.bse["inside"], len(df), df.sq.nunique()
CT = " + rain + elev + rugged + d_river + d_town + np.log1p(hyde1950)"
for per in ["spraying season", "1-2 years after", "9-13 years after"]:
    P("  " + per)
    for lab, df in [("all five blocks", c), ("four Bauchi blocks", c[c.blk != ar.index[ar.year == 1976][0]])] + [(n_, g) for n_, g in c.groupby("name", sort=False)]:
        r1, r2 = did(df, per), did(df, per, CT)
        if r1: P("     %-38s %+.3f (%.3f)   with controls %+.3f (%.3f)   cells %d, squares %d" % (lab, r1[0], r1[1], r2[0], r2[1], r1[2], r1[3]))
P("\nPLACEBO: change in the gap between two dates that are both before spraying")
for b, a_, b_ in [(ar.index[ar.year == 1976][0], "19721106", "19731119"), (None, "19721229", "19730221"), (None, "19721105", "19730116")]:
    q = p[p.date.isin([a_, b_]) & (p.rel < 0) & ((p.blk == b) if b else (p.blk != ar.index[ar.year == 1976][0]))]
    w = q.pivot_table(index=["blk", "key"], columns="date", values="open").dropna().reset_index().merge(e[["key", "blk", "inside", "sq"]], on=["key", "blk"])
    if len(w) < 50 or a_ not in w or b_ not in w: continue
    w["dy"] = w[b_] - w[a_]; m = smf.ols("dy ~ inside" + (" + C(blk)" if w.blk.nunique() > 1 else ""), w).fit(cov_type="cluster", cov_kwds={"groups": w.sq})
    P("  %s to %s, %s: %+.3f (%.3f)  cells %d" % (a_, b_, "south of Kaduna" if b else "Bauchi blocks", m.params["inside"], m.bse["inside"], len(w)))
P("\nSAME TIME OF YEAR ONLY (Bauchi blocks)")
for a_, b_ in [("19721105", "19841111"), ("19721229", "19841229"), ("19730116", "19850114"), ("19721229", "19751205"), ("19730116", "19760110")]:
    q = p[p.date.isin([a_, b_]) & (p.blk != ar.index[ar.year == 1976][0])]
    w = q.pivot_table(index=["blk", "key"], columns="date", values="open").dropna().reset_index().merge(e[["key", "blk", "inside", "sq"]], on=["key", "blk"])
    if len(w) < 50 or a_ not in w or b_ not in w: continue
    w["dy"] = w[b_] - w[a_]; m = smf.ols("dy ~ inside + C(blk)", w).fit(cov_type="cluster", cov_kwds={"groups": w.sq})
    P("  %s against %s: %+.3f (%.3f)  cells %d, blocks %d" % (b_, a_, m.params["inside"], m.bse["inside"], len(w), w.blk.nunique()))
P("\nLEAVING OUT THE TWO BLOCKS NORTH OF BAUCHI (rocky hills, where the measure does not track cropland)")
good = c[~c.name.str.contains("north of Bauchi")]
for per in ["1-2 years after", "9-13 years after"]:
    r1, r2 = did(good, per), did(good, per, CT)
    P("  %-17s %+.3f (%.3f)   with controls %+.3f (%.3f)   cells %d, squares %d" % (per, r1[0], r1[1], r2[0], r2[1], r1[2], r1[3]))
P("\nBY DISTANCE FROM THE EDGE, three blocks (not north of Bauchi): open share before, and change to 9-13 years after")
good = good.assign(bin=pd.cut(good.x, [-10, -6, -2, 2, 6, 10]), ch=good["9-13 years after"] - good["before"])
P((good.groupby("bin").agg(cells=("x", "size"), before=("before", "mean"), change=("ch", "mean")) * [1, 100, 100]).round(1).to_string())
p.to_parquet(os.path.join(W, "mss_panel.parquet"))
log.close()
