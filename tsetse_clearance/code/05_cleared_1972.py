"""Cleared land in November 1972 (KH-9 preview mosaic) on each side of the edge of the block sprayed in 1975-76.

Usage: python -I 05_cleared_1972.py <work dir> <repo root>
Needs corona/rect_<frame>.npy, corona/dem.npy, corona/ref2.npz (04_register_kh9.py) and fly_cells.parquet (01_build.py).
Measure per 33 m pixel: tone between two anchors taken within about 10 km in the same frame (0 = darkest 3%,
riverside forest; 1 = brightest 0.3%, bare ground). bright72_50/60/70 = tone above 0.5/0.6/0.7: open or cleared
land (fields, fallow, open grass, bare ground), as against wooded land.
Pixels on rough ground (relief over 20 m within 300 m) are left out: bare rock is bright too.
"""
import os, sys, warnings
import numpy as np, pandas as pd, cv2, rasterio
import statsmodels.formula.api as smf
warnings.filterwarnings("ignore")
W, R = sys.argv[1], sys.argv[2]
C = os.path.join(W, "corona"); OUT = os.path.join(R, "tsetse_clearance", "output")
L, B, Rr, T = 6.65, 9.3, 8.35, 10.75; RES = 0.0003
log = open(os.path.join(OUT, "kh9_1972_pilot_numbers.txt"), "w")


def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.write(s + "\n")


# tone of each rectified frame on fixed anchors: 0 = the darkest 3% within about 10 km (riverside forest, present
# everywhere), 1 = the brightest 0.3% (bare ground, sand, rock). Unlike a local z-score this keeps differences in level.
import json
infos = sorted([i for i in json.load(open(os.path.join(C, "rect_D3C1204-300372A.json"))) if not i.get("failed")], key=lambda i: i["median_err_m"])
tone = None
for i in infos:
    f = np.load(os.path.join(C, "rect_%s.npy" % i["id"])).astype("float32"); mk = f > 0
    if tone is None: tone = np.full(f.shape, np.nan, "float32")
    cols = np.nonzero(mk.any(0))[0]; f[:, :cols.min() + 300] = 0; mk = f > 0      # the film end is fogged: drop 10 km of it
    # the film is brighter along the middle of each strip than at its sides: take out the average profile across the strip
    top = np.where(mk.any(0), mk.argmax(0), 0).astype("float32"); bot = (f.shape[0] - 1 - np.where(mk.any(0), mk[::-1].argmax(0), 0)).astype("float32")
    pos = (np.arange(f.shape[0], dtype="float32")[:, None] - top[None, :]) / np.maximum(bot - top, 1)[None, :]
    bins = np.clip((pos * 50).astype(int), 0, 49); prof = np.array([np.median(f[mk & (bins == b_)]) if (mk & (bins == b_)).sum() > 500 else np.nan for b_ in range(50)])
    prof = np.where(np.isnan(prof), np.nanmedian(prof), prof); f = np.where(mk, f - (prof[bins] - np.median(prof)), 0).astype("float32"); f[mk] = np.maximum(f[mk], 1)
    ys, xs = np.nonzero(mk); S = 300
    gy = np.arange(ys.min(), ys.max() + S, S); gx = np.arange(xs.min(), xs.max() + S, S)
    lo = np.full((len(gy), len(gx)), np.nan, "float32"); hi = lo.copy()
    for a_, y0 in enumerate(gy):
        for b_, x0 in enumerate(gx):
            w = f[max(y0 - S, 0):y0 + S, max(x0 - S, 0):x0 + S]; w = w[w > 0]
            if len(w) > 20000: lo[a_, b_], hi[a_, b_] = np.percentile(w, [3, 99.7])
    for g in (lo, hi):
        g[np.isnan(g)] = np.nanmedian(g)
    up = lambda g: cv2.resize(cv2.GaussianBlur(g, (0, 0), 1), (len(gx) * S, len(gy) * S), interpolation=cv2.INTER_CUBIC)
    LO = np.zeros(f.shape, "float32"); HI = np.ones(f.shape, "float32")
    yy = slice(gy[0], min(gy[0] + len(gy) * S, f.shape[0])); xx = slice(gx[0], min(gx[0] + len(gx) * S, f.shape[1]))
    LO[yy, xx] = up(lo)[:yy.stop - yy.start, :xx.stop - xx.start]; HI[yy, xx] = up(hi)[:yy.stop - yy.start, :xx.stop - xx.start]
    t_ = (f - LO) / np.maximum(HI - LO, 5)
    put = cv2.erode(mk.astype("uint8"), np.ones((31, 31), "uint8")).astype(bool) & np.isnan(tone)
    tone[put] = t_[put]
m = ~np.isnan(tone); ny, nx = tone.shape; tone = np.where(m, tone, 0).astype("float32")
dem = np.load(os.path.join(C, "dem.npy")); dem = np.where(dem < 0, np.nanmedian(dem[dem > 0]), dem).astype("float32")
k = np.ones((9, 9), np.uint8); rough = (cv2.dilate(dem, k) - cv2.erode(dem, k)) >= 20
ref = np.load(os.path.join(C, "ref2.npz"))
ok = m & ~rough
lay = {"tone72": tone, "bright72_50": tone > 0.5, "bright72_60": tone > 0.6, "bright72_70": tone > 0.7,
       "crop20": ref["crop"], "tree20": ref["tree"], "built20": ref["built"], "rough": rough}

# 1 km cells
with rasterio.open(os.path.join(W, "pop", "nga_ppp_2010_1km_Aggregated.tif")) as s: tr = s.transform
lon = L + (np.arange(nx) + .5) * RES; lat = T - (np.arange(ny) + .5) * RES
cc = np.floor((lon - tr.c) / tr.a).astype(int); rr = np.floor((lat - tr.f) / tr.e).astype(int)
key = (rr[:, None].astype("int64") * 10000 + cc[None, :])
flat = key[ok]; u, inv = np.unique(flat, return_inverse=True)
cell = pd.DataFrame({"key": u, "n": np.bincount(inv)})
for nm, x in lay.items():
    if nm == "rough": continue
    cell[nm] = np.bincount(inv, weights=x[ok].astype("float64")) / cell.n
ua, inva = np.unique(key[m], return_inverse=True)
cell = cell.merge(pd.DataFrame({"key": ua, "n_all": np.bincount(inva), "rough": np.bincount(inva, weights=rough[m].astype("float64"))}), on="key")
cell["rough"] /= cell.n_all
d = pd.read_parquet(os.path.join(W, "fly_cells.parquet")); d["key"] = d.r.astype("int64") * 10000 + d.c
ar = pd.read_csv(os.path.join(W, "fly_areas.csv")); bid = int(ar.loc[ar.name.str.contains("south of Kaduna"), "id"].iloc[0])
d = d.merge(cell, on="key"); d = d[d.n >= 400]            # at least about half the cell seen and not rough
P("1 km cells with the 1972 mosaic over at least half their area: %d" % len(d))
P("Checks on the measure, all cells: correlation of 1972 measures with cropland and tree cover in 2020 (WorldCover)")
P(d[["tone72", "bright72_50", "bright72_60", "bright72_70", "crop20", "tree20", "woody1985", "crop1985", "hyde1950"]].corr().round(2).loc[["tone72", "bright72_50", "bright72_60", "bright72_70"]].to_string())

from scipy.spatial import cKDTree
near = pd.read_parquet(os.path.join(W, "fly_cells.parquet"), columns=["r", "c", "heli", "spray_id"]); near = near[near.heli]
e = d[((d.heli) & (d.spray_id == bid) & (d.d_inf <= 15)) | ((d.inf76) & (d.d_heli <= 15))].copy()
_, ix = cKDTree(near[["r", "c"]].values).query(e[["r", "c"]].values); e = e[near.spray_id.values[ix] == bid]
e["x"] = np.where(e.heli, -e.d_inf, e.d_heli); e["inside"] = e.heli.astype(int)
e["cell10"] = (e.r // 11).astype(str) + "_" + (e.c // 11).astype(str)
P("\nBLOCK SPRAYED 1975-76 (south of Kaduna) AGAINST LAND STILL INFESTED IN 1976, within 15 km of the edge")
P("cells: inside %d, infested side %d (of %d and %d in the full comparison; the rest is outside the mosaic or rough)" % (
    e.inside.sum(), (1 - e.inside).sum(), 2969 + 0, 4237 + 0))
e["bin"] = pd.cut(e.x, [-15, -10, -5, -2, 0, 2, 5, 10, 15])
t = e.groupby("bin").agg(cells=("x", "size"), tone72=("tone72", "mean"), bright72_50=("bright72_50", "mean"), bright72_60=("bright72_60", "mean"), crop20=("crop20", "mean"), tree20=("tree20", "mean"),
                         crop1985=("crop1985", "mean"), rough=("rough", "mean"), pop_km2_2020=("pop2020", lambda s: s.mean() / .84))
P((t * [1, 100, 100, 100, 100, 100, 100, 100, 1]).round(1).to_string()); t.to_csv(os.path.join(OUT, "kh9_1972_edge_bins.csv"))
P("\nJump going into the sprayed block (local linear in distance, 2 km left out each side, clustered by 10 km square)")
e2 = e[e.x.abs() >= 2].copy(); rows = []
for y in ["tone72", "bright72_50", "bright72_60", "bright72_70", "crop20", "tree20", "crop1985", "rough", "elev", "d_river"]:
    mo = smf.ols("%s ~ inside + x + inside:x" % y, e2).fit(cov_type="cluster", cov_kwds={"groups": e2.cell10})
    m2 = smf.ols("%s ~ inside" % y, e2[e2.x.abs() <= 10]).fit(cov_type="cluster", cov_kwds={"groups": e2[e2.x.abs() <= 10].cell10})
    rows.append((y, mo.params["inside"], mo.bse["inside"], m2.params["inside"], m2.bse["inside"], e2.loc[e2.inside == 0, y].mean()))
    P("  %-15s at the edge %+.3f (%.3f)   simple difference within 10 km %+.3f (%.3f)   mean on the infested side %.3f" % rows[-1])
pd.DataFrame(rows, columns=["outcome", "jump", "se", "diff10", "se10", "mean_infested_side"]).to_csv(os.path.join(OUT, "kh9_1972_edge_jumps.csv"), index=False)
P("  squares: %d" % e2.cell10.nunique())
P("\nFrom 1972 to 2020, cell by cell: cropland share in 2020 on the 1972 measures, with a shift for the sprayed block")
for y72 in ["bright72_50", "bright72_60"]:
    mo = smf.ols("crop20 ~ inside + %s + rough + elev + d_river" % y72, e2).fit(cov_type="cluster", cov_kwds={"groups": e2.cell10})
    P("  crop20 on %s: slope %.2f (%.2f); sprayed block %+.3f (%.3f)" % (y72, mo.params[y72], mo.bse[y72], mo.params["inside"], mo.bse["inside"]))
w10 = e[e.x.abs() <= 10]
P("\nReserves and settlement, within 10 km of the edge (shares of cells; people per km2)")
P(w10.groupby("inside").agg(cells=("x", "size"), in_large_reserve=("in_big", "mean"), in_any_reserve=("in_any", "mean"), pop_km2_1950_hyde=("hyde1950", "mean"),
    pop_km2_2020=("pop2020", lambda s: s.mean() / .84), dist_town_km=("d_town", "mean"), dist_road_km=("d_road", "mean")).round(2).rename(index={0: "infested side", 1: "sprayed block"}).to_string())
for lab, q in [("outside any reserve", e2[(e2.in_any == 0) & (e2.x.abs() <= 10)]), ("outside any reserve and within 5 km of a road", e2[(e2.in_any == 0) & (e2.x.abs() <= 10) & (e2.d_road <= 5)])]:
    for y in ["bright72_50", "bright72_60", "crop20"]:
        mo = smf.ols("%s ~ inside" % y, q).fit(cov_type="cluster", cov_kwds={"groups": q.cell10})
        P("  %-46s %-12s sprayed block minus infested side %+.3f (%.3f)   n=%d" % (lab, y, mo.params["inside"], mo.bse["inside"], len(q)))
d[["r", "c", "lon", "lat", "n", "tone72", "bright72_50", "bright72_60", "bright72_70", "rough"]].round(4).to_csv(os.path.join(OUT, "kh9_1972_cells.csv"), index=False)
log.close()
