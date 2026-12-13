"""Before and after spraying: open land from Landsat MSS on each side of the edge of the block sprayed in 1975-76.

Usage: python -I 07_mss_analysis.py <work dir> <repo root>
Measure. Red reflectance in the dry season is high on bare fields, fallow and open dry grass, low under trees and on
burnt ground. Sensors and haze differ between dates, so each date is turned into ranks: a pixel's rank (0-1) among all
pixels of the comparison area that are clear on every date. "open" = rank above 0.8. By construction the comparison
area as a whole has the same share open on every date; what is measured is whether the sprayed block's share of the
area's open land rose or fell. NDVI ranks (low NDVI = open or burnt) are reported beside it.
"""
import os, sys, warnings
import numpy as np, pandas as pd, rasterio
import statsmodels.formula.api as smf
warnings.filterwarnings("ignore")
W, R = sys.argv[1], sys.argv[2]
OUT = os.path.join(R, "tsetse_clearance", "output")
log = open(os.path.join(OUT, "mss_before_after_numbers.txt"), "w")


def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.write(s + "\n")


DATES = {"19721106": "before", "19731119": "before", "19731225": "before", "19740130": "before",
         "19751206": "spraying season", "19760111": "spraying season", "19760129": "spraying season",
         "19861226": "after", "19870111": "after", "19870127": "after"}
L, B, Rr, T = 6.65, 9.3, 8.35, 10.75; RES = 0.0006
z = np.load(os.path.join(W, "mss", "stack.npz")); ny, nx = z["19721106_red"].shape
with rasterio.open(os.path.join(W, "pop", "nga_ppp_2010_1km_Aggregated.tif")) as src: ptr = src.transform
lon = L + (np.arange(nx) + .5) * RES; lat = T - (np.arange(ny) + .5) * RES
key = (np.floor((lat - ptr.f) / ptr.e).astype("int64")[:, None] * 10000 + np.floor((lon - ptr.c) / ptr.a).astype("int64")[None, :])

d = pd.read_parquet(os.path.join(W, "fly_cells.parquet")); d["key"] = d.r.astype("int64") * 10000 + d.c
ar = pd.read_csv(os.path.join(W, "fly_areas.csv")); bid = int(ar.loc[ar.name.str.contains("south of Kaduna"), "id"].iloc[0])
from scipy.spatial import cKDTree
near = d.loc[d.heli, ["r", "c", "spray_id"]]
e = d[((d.heli) & (d.spray_id == bid) & (d.d_inf <= 15)) | ((d.inf76) & (d.d_heli <= 15))].copy()
_, ix = cKDTree(near[["r", "c"]].values).query(e[["r", "c"]].values); e = e[near.spray_id.values[ix] == bid]
e["x"] = np.where(e.heli, -e.d_inf, e.d_heli); e["inside"] = e.heli.astype(int)
e["sq"] = (e.r // 11).astype(str) + "_" + (e.c // 11).astype(str)

area = np.isin(key, e.key.values)
clear = area.copy()
for k in DATES: clear &= ~np.isnan(z[k + "_red"])
P("comparison area: %d pixels of 66 m, %d clear on all ten dates (%.0f%%)" % (area.sum(), clear.sum(), 100 * clear.mean() / area.mean()))
u, inv = np.unique(key[clear], return_inverse=True); n = np.bincount(inv)
cells = pd.DataFrame({"key": u, "npix": n})
for k in DATES:
    for band, sign in [("red", 1), ("ndvi", -1)]:
        v = sign * z[k + "_" + band][clear]
        rk = (np.argsort(np.argsort(v)) + .5) / len(v)
        cells["%s_rank_%s" % (band, k)] = np.bincount(inv, weights=rk) / n
        cells["%s_open_%s" % (band, k)] = np.bincount(inv, weights=(rk > .8).astype(float)) / n
e = e.merge(cells, on="key"); e = e[e.npix >= 100]           # at least about half the cell clear on every date
P("cells: %d inside the block, %d on the side still infested in 1976; 10 km squares: %d" % (e.inside.sum(), (1 - e.inside).sum(), e.sq.nunique()))

kh = pd.read_csv(os.path.join(OUT, "kh9_1972_cells.csv")); kh["key"] = kh.r.astype("int64") * 10000 + kh.c
v = e.merge(kh[["key", "tone72", "bright72_50"]], on="key")
ref = np.load(os.path.join(W, "corona", "ref2.npz"))
P("\nCHECKS ON THE MEASURE (correlation across 1 km cells)")
P("  MSS red, 6 November 1972, with the KH-9 photograph of 11 November 1972: rank with tone %.2f; open share with bright share %.2f  (n=%d)" % (
    v.red_rank_19721106.corr(v.tone72), v.red_open_19721106.corr(v.bright72_50), len(v)))
for a_, b_ in [("19721106", "19731119"), ("19731225", "19740130"), ("19861226", "19870127"), ("19731225", "19861226")]:
    P("  red open share %s with %s: %.2f" % (a_, b_, e["red_open_" + a_].corr(e["red_open_" + b_])))
for per in ["before", "spraying season", "after"]:
    ks = [k for k, p in DATES.items() if p == per]
    for band in ["red", "ndvi"]:
        e["%s_open_%s" % (band, per)] = e[["%s_open_%s" % (band, k) for k in ks]].mean(1)
        e["%s_rank_%s" % (band, per)] = e[["%s_rank_%s" % (band, k) for k in ks]].mean(1)
P("  red open share after (1986-87) with cropland 1985 (GLC_FCS30D) %.2f, with cropland 2020 (WorldCover, 1 km) %.2f; before (1972-74): %.2f and %.2f" % (
    e["red_open_after"].corr(e.crop1985), e["red_open_after"].corr(e.wc_crop == 1) if e.wc_crop.nunique() < 3 else e["red_open_after"].corr(e.wc_crop),
    e["red_open_before"].corr(e.crop1985), e["red_open_before"].corr(e.wc_crop)))

P("\nSHARE OF PIXELS OPEN (red rank above 0.8), by date; cells within 10 km of the edge, 2 km left out each side")
w = e[(e.x.abs() >= 2) & (e.x.abs() <= 10)]
rows = []
for k, per in DATES.items():
    a, o = w.loc[w.inside == 1, "red_open_" + k].mean(), w.loc[w.inside == 0, "red_open_" + k].mean()
    a2, o2 = w.loc[w.inside == 1, "ndvi_open_" + k].mean(), w.loc[w.inside == 0, "ndvi_open_" + k].mean()
    rows.append((k, per, a, o, a - o, a2, o2, a2 - o2))
    P("  %s  %-16s red: inside %5.1f%%  infested side %5.1f%%  gap %+5.1f   |  low NDVI: inside %5.1f%%  infested side %5.1f%%  gap %+5.1f" % (
        k, per, 100 * a, 100 * o, 100 * (a - o), 100 * a2, 100 * o2, 100 * (a2 - o2)))
pd.DataFrame(rows, columns=["date", "period", "red_inside", "red_infested", "red_gap", "ndvi_inside", "ndvi_infested", "ndvi_gap"]).to_csv(os.path.join(OUT, "mss_by_date.csv"), index=False)

P("\nCHANGE IN THE GAP (sprayed block minus infested side), cell by cell, clustered by 10 km square")
def did(df, y1, y0, extra=""):
    df = df.assign(dy=df[y1] - df[y0])
    m = smf.ols("dy ~ inside" + extra, df).fit(cov_type="cluster", cov_kwds={"groups": df.sq})
    return m.params["inside"], m.bse["inside"], m.params["Intercept"]
for band in ["red", "ndvi"]:
    for lab, y1, y0 in [("after minus before (period means)", "%s_open_after", "%s_open_before"),
                        ("spraying season minus before", "%s_open_spraying season", "%s_open_before"),
                        ("26 Dec 1986 minus 25 Dec 1973", "%s_open_19861226", "%s_open_19731225"),
                        ("27 Jan 1987 minus 30 Jan 1974", "%s_open_19870127", "%s_open_19740130"),
                        ("placebo: Nov 1973 minus Nov 1972", "%s_open_19731119", "%s_open_19721106")]:
        b, se, c = did(w, y1 % band, y0 % band)
        b2, se2, _ = did(w[w.in_any == 0], y1 % band, y0 % band)
        b3, se3, _ = did(w, y1 % band, y0 % band, " + rain + elev + rugged + d_river + d_town + np.log1p(hyde1950)")
        P("  %-5s %-36s %+.3f (%.3f)   outside reserves %+.3f (%.3f)   with controls %+.3f (%.3f)" % (band, lab, b, se, b2, se2, b3, se3))
P("\nBY DISTANCE FROM THE EDGE: red open share, before and after (negative = inside the sprayed block)")
e["bin"] = pd.cut(e.x, [-15, -10, -5, -2, 0, 2, 5, 10, 15])
t = e.groupby("bin").agg(cells=("x", "size"), before=("red_open_before", "mean"), spraying=("red_open_spraying season", "mean"), after=("red_open_after", "mean"),
                         crop2020=("wc_crop", "mean"), dist_new_road=("d_road", "mean"))
t["change"] = t.after - t.before
P((t * [1, 100, 100, 100, 100, 1, 100]).round(1).to_string()); t.to_csv(os.path.join(OUT, "mss_edge_bins.csv"))
m = smf.ols("I(Q('red_open_after') - Q('red_open_before')) ~ inside + x + inside:x", e[e.x.abs() >= 2]).fit(cov_type="cluster", cov_kwds={"groups": e[e.x.abs() >= 2].sq})
P("jump in the change at the edge itself (local linear): %+.3f (%.3f)" % (m.params["inside"], m.bse["inside"]))
e[["r", "c", "lon", "lat", "inside", "x"] + [c for c in e.columns if c.startswith("red_open_")]].round(4).to_csv(os.path.join(OUT, "mss_cells.csv"), index=False)
log.close()
