"""Built-up area 1975, 1990, 2020 (GHSL GHS-BUILT-S R2023A, 30 arc-second) by spraying status and at the helicopter edge.

Usage: python -I 03_builtup_1975.py <work dir> <repo root>     (work dir holds ghsl/<year>/*.tif and fly_cells.parquet)
Appends nothing to numbers.txt; writes output/builtup_1975.txt.
"""
import os, sys, glob, warnings
import numpy as np, pandas as pd, rasterio
from rasterio.windows import from_bounds
import statsmodels.formula.api as smf
warnings.filterwarnings("ignore")
W, R = sys.argv[1], sys.argv[2]
log = open(os.path.join(R, "tsetse_clearance", "output", "builtup_1975.txt"), "w")


def P(*a):
    s = " ".join(str(x) for x in a); print(s); log.write(s + "\n")


d = pd.read_parquet(os.path.join(W, "fly_cells.parquet"))
for y in [1975, 1990, 2020]:
    with rasterio.open(glob.glob(os.path.join(W, "ghsl", str(y), "*.tif"))[0]) as s:
        v = np.array([x[0] for x in s.sample(zip(d.lon.values, d.lat.values))], dtype="float32")
    d["b%d" % y] = v / 1e4          # m2 built per cell -> hectares; a 30" cell is about 85 ha
    d["any%d" % y] = (v > 0).astype(float)
d["status"] = np.where(d.heli, "helicopter 1971-76", np.where(d.inf76, "still infested 1976", "fly-free or ground-sprayed by 1976"))
w = d[d.window]
P("BUILT-UP LAND (GHSL), Zaria-Bauchi window: hectares built per 1 km cell, and share of cells with any building")
t = w.groupby("status")[["b1975", "b1990", "b2020", "any1975", "any1990", "any2020"]].mean()
t["growth 1975-2020 (x)"] = t.b2020 / t.b1975
P(t.round(3).to_string())
g = d[d.ground].copy(); g["grp"] = pd.cut(g.spray_year, [1955, 1964, 1967, 1970], labels=["1956-64", "1965-67", "1968-70"])
P("\nGround-sprayed areas of the north-east by spraying year")
P(g.groupby("grp")[["b1975", "b1990", "b2020", "any1975", "any2020"]].mean().round(3).to_string())
e = d[((d.heli) & (d.d_inf <= 15)) | ((d.inf76) & (d.d_heli <= 15))].copy()
e["x"] = np.where(e.heli, -e.d_inf, e.d_heli); e["inside"] = e.heli.astype(int); e = e[e.x.abs() >= 2]
e["cell25"] = (e.r // 27).astype(str) + "_" + (e.c // 27).astype(str)
e["late"] = (e.spray_year >= 1975).astype(int)
P("\nEdge between helicopter blocks and land still infested in 1976 (within 15 km, 2 km left out, state fixed effects)")
for y in ["b1975", "any1975", "b1990", "any1990", "b2020", "any2020"]:
    m = smf.ols("%s ~ inside + x + inside:x + C(st)" % y, e).fit(cov_type="cluster", cov_kwds={"groups": e.cell25})
    P("  %-8s jump going into the helicopter block %+.3f (%.3f)   mean on the infested side %.3f" % (y, m.params["inside"], m.bse["inside"], e.loc[e.inside == 0, y].mean()))
P("\nGrowth by helicopter block: hectares built per cell in 1975 and 2020, inside and on the infested side within 15 km")
near = d.loc[d.heli, ["r", "c", "spray_id"]]
from scipy.spatial import cKDTree
_, ix = cKDTree(near[["r", "c"]].values).query(e[["r", "c"]].values); e["blk"] = near.spray_id.values[ix]
ar = pd.read_csv(os.path.join(W, "fly_areas.csv")).set_index("id").name
for k, q in e.groupby("blk"):
    a, o = q[q.inside == 1], q[q.inside == 0]
    if len(a) > 50 and len(o) > 50:
        P("  %-38s inside %.3f -> %.3f   infested side %.3f -> %.3f" % (ar[k], a.b1975.mean(), a.b2020.mean(), o.b1975.mean(), o.b2020.mean()))
log.close()
