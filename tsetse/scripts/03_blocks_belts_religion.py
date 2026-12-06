"""Tsetse: eradication blocks, fly belts and religion, to pull apart the jump at the edge of the reclaimed area.

Three additions to script 02, all at LGA level:

1. BLOCKS. Figure 1.3 of the thesis (after Jordan 1986) divides northern Nigeria into eradication
   blocks A to E. Traced by eye here. Blocks A, B and C turn out to be the area reclaimed by 1975
   (script 01); D (Zaria-Kaduna) and E (Bauchi-Benue) are blocks that were drawn up for eradication
   and lie just outside it.
2. FLY BELTS. The same figure shades the belts of the savanna tsetse (Glossina morsitans
   submorsitans). Traced by eye. An LGA is a "belt LGA" if 30% or more of its land is in a belt
   (threshold fixed before looking). This gives a like-for-like comparison: belts that were
   cleared (in A, B, C) against belts that were not (in D, E).
3. RELIGION. Share of women who are Muslim, by survey cluster, from the 1990 and 2003 DHS (the two
   rounds in the repo that come with cluster coordinates). LGA value = distance-weighted mean of
   clusters within 100 km. The 1990 coordinates come from a gazetteer and are rough. This stands in
   for the emirate / Middle Belt frontier; it is not a map of emirate boundaries.

The figure is a sketch map 606 pixels wide; tracing is good to perhaps 15-30 km. Descriptive only.
DHS microdata are not in the repo's committed files; cluster-level values are not written out.

Run:  python -I scripts/03_blocks_belts_religion.py <dir with unzipped DHS: NGIR21DT, NGGE23FL, NGIR4BDT, NGGE4BFL>
"""
import io
import os
import sys
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
from scipy.spatial import cKDTree
from shapely.geometry import Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
DHS = sys.argv[1]
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


# ---------------------------------------------------------------- georeference Figure 1.3
# control points: (pixel x, pixel y, lon, lat); towns from the map's dots, None where only one coordinate is known (tick marks)
CTRL = [(199, 109, 8.52, 12.00), (136, 159, 7.71, 11.08), (123, 189, 7.44, 10.52), (209, 228, 8.89, 9.92),
        (281.5, 195, 9.84, 10.31), (354, 120, 11.03, 11.71), (487, 111, 13.15, 11.85),
        (32, 5, 6.0, None), (155, 5, 8.0, None), (285.5, 5, 10.0, None), (413, 5, 12.0, None),
        (5, 109, None, 12.0), (5, 164, None, 11.0), (5, 222, None, 10.0), (5, 278, None, 9.0)]
A = np.array([[c[0], c[1], 1.0] for c in CTRL])
klon = [i for i, c in enumerate(CTRL) if c[2] is not None]
klat = [i for i, c in enumerate(CTRL) if c[3] is not None]
clon, *_ = np.linalg.lstsq(A[klon], np.array([CTRL[i][2] for i in klon]), rcond=None)
clat, *_ = np.linalg.lstsq(A[klat], np.array([CTRL[i][3] for i in klat]), rcond=None)
err = [np.hypot((A[i] @ clon - CTRL[i][2]) * 109, (A[i] @ clat - CTRL[i][3]) * 111) for i in range(7)]


def geo(pts):
    p = np.c_[np.array(pts, float), np.ones(len(pts))]
    return Polygon(np.c_[p @ clon, p @ clat])


PLATEAU = [(205, 212), (222, 225), (240, 238), (255, 252), (250, 258), (232, 262), (222, 270), (205, 268), (200, 255), (201, 235), (203, 220)]
A_SOUTH = [(200, 110), (213, 124), (233, 135), (253, 138), (277, 139), (320, 144), (325, 140), (366, 127), (403, 117), (426, 115),
           (453, 113), (486, 112), (501, 117), (520, 128), (535, 145)]
BLOCKS = {
    # A: the rivers running to Lake Chad, north of the Kano - Potiskum - Maiduguri line
    "A": [(200, 109), (225, 95), (260, 72), (300, 55), (340, 48), (400, 42), (440, 35), (480, 22), (500, 22), (497, 60), (490, 95)] + A_SOUTH[::-1][3:],
    # B: Gongola and Kilunga country, east of the Bauchi - Benue line
    "B": [(318, 143), (366, 127), (403, 117), (426, 115), (453, 113), (486, 112), (501, 117), (520, 128), (535, 147), (520, 173),
          (511, 197), (500, 213), (495, 230), (475, 255), (473, 263), (470, 290), (453, 298), (428, 312), (403, 293), (380, 273),
          (360, 258), (361, 233), (356, 207), (343, 187), (325, 170), (308, 163)],
    # C: Kano - Zaria - Jos - Bauchi
    "C": [(100, 71), (117, 74), (147, 80), (157, 90), (167, 98), (200, 109), (213, 124), (233, 135), (253, 138), (277, 139),
          (320, 144), (308, 163), (300, 180), (282, 195), (267, 200), (240, 213), (217, 218), (205, 212), (193, 197), (180, 182),
          (170, 170), (157, 163), (135, 159), (125, 150), (110, 133), (85, 112), (95, 90)],
    # D: west and south of the Zaria - Jos line
    "D": [(85, 112), (110, 133), (125, 150), (135, 159), (157, 163), (170, 170), (180, 182), (193, 197), (205, 212), (203, 220),
          (201, 235), (200, 248), (173, 245), (140, 240), (110, 233), (100, 222), (97, 208), (88, 203), (67, 200), (40, 193),
          (20, 182), (13, 167), (15, 157), (30, 140), (60, 125)],
    # E: south of Bauchi down to the Benue, east of the plateau
    "E": [(217, 218), (240, 213), (267, 200), (282, 195), (300, 180), (308, 163), (325, 170), (343, 187), (356, 207), (361, 233),
          (360, 258), (353, 267), (333, 273), (300, 293), (267, 312), (253, 313), (240, 302), (233, 287), (230, 267), (232, 262),
          (250, 258), (255, 252), (240, 238), (222, 225)],
}
BELTS = [
    [(205, 115), (230, 97), (262, 78), (300, 62), (340, 53), (345, 58), (335, 70), (300, 85), (280, 100), (260, 110), (250, 128),
     (240, 135), (232, 128), (245, 110), (225, 117)],                                                   # Hadejia and Katagum
    [(318, 128), (330, 105), (350, 90), (385, 75), (392, 78), (370, 92), (345, 108), (330, 128)],       # Komadugu Gana
    [(180, 152), (193, 143), (217, 142), (253, 140), (277, 147), (280, 167), (277, 187), (267, 203), (247, 210), (233, 200),
     (230, 183), (213, 177), (190, 173), (180, 163)],                                                   # between Kano and Bauchi
    [(15, 157), (30, 140), (60, 125), (83, 113), (100, 120), (110, 137), (120, 150), (113, 160), (110, 177), (100, 187),
     (97, 200), (67, 200), (40, 193), (20, 182), (13, 167)],                                            # west of Zaria
    [(100, 200), (117, 192), (133, 193), (143, 207), (140, 227), (127, 233), (110, 230), (102, 217)],   # south of Kaduna
    [(158, 170), (170, 173), (168, 185), (160, 185)],
    [(150, 193), (173, 192), (178, 213), (167, 223), (153, 217)],
    [(0, 207), (20, 208), (37, 220), (33, 240), (13, 260), (0, 263)],                                   # Kaduna river, far west
    [(113, 310), (140, 300), (173, 310), (200, 293), (227, 300), (240, 313), (233, 329), (113, 329)],   # south of the Benue
    [(0, 287), (50, 293), (83, 329), (0, 329)],
    [(303, 205), (323, 200), (335, 213), (333, 240), (316, 250), (303, 240), (298, 223)],               # Yankari
    [(353, 133), (370, 128), (396, 133), (410, 150), (410, 173), (396, 190), (376, 197), (360, 190), (356, 177), (366, 167),
     (370, 153), (353, 147)],                                                                           # upper Gongola
    [(338, 147), (350, 147), (350, 158), (340, 158)],
    [(370, 207), (390, 203), (403, 213), (396, 223), (376, 222)],
    [(428, 165), (443, 162), (453, 173), (450, 187), (435, 185)],
    [(443, 200), (456, 192), (473, 200), (486, 207), (493, 227), (486, 247), (470, 253), (460, 240), (450, 227), (440, 213)],  # Kilunga
    [(313, 300), (336, 277), (353, 283), (350, 317), (320, 329), (310, 317)],
    [(253, 290), (270, 280), (273, 300), (260, 329), (253, 329)],
]

z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
nga = unary_union(g.geometry.buffer(0))
blocks = gpd.GeoDataFrame({"kind": "block", "name": list(BLOCKS)}, geometry=[geo(v).buffer(0).intersection(nga) for v in BLOCKS.values()], crs=4326)
belt = unary_union([geo(v).buffer(0) for v in BELTS]).intersection(nga)
plateau = geo(PLATEAU).buffer(0)
layers = pd.concat([blocks, gpd.GeoDataFrame({"kind": ["belts", "plateau"], "name": ["G. m. submorsitans belts", "Jos plateau (tsetse-free)"]},
                                              geometry=[belt, plateau], crs=4326)])
layers.to_file(os.path.join(HERE, "data", "derived", "blocks_belts_fig1_3.geojson"), driver="GeoJSON")

say("TSETSE: BLOCKS, FLY BELTS AND RELIGION (descriptive)")
say(f"Figure 1.3 placed with 7 towns and 8 tick marks: mean town error {np.mean(err):.0f} km, largest {np.max(err):.0f} km")
ea = layers.to_crs(32632)
say("Traced areas, km2: " + ", ".join(f"{n} {a / 1e6:,.0f}" for n, a in zip(ea.name, ea.area)))

# ---------------------------------------------------------------- LGA table
f = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_frontier.csv"))
gm = g.to_crs(32632)
pt = gm.representative_point()
bl = blocks.to_crs(32632)
g["block"] = "none"
for n, geom in zip(bl.name, bl.geometry):
    g.loc[pt.within(geom).values & (g.block == "none"), "block"] = n
g["belt_share"] = gm.intersection(gpd.GeoSeries([belt], crs=4326).to_crs(32632).iloc[0]).area.values / gm.area.values
g["belt"] = (g.belt_share >= 0.30).astype(int)
d = f.merge(g[["GID_2", "block", "belt_share", "belt"]], on="GID_2")
d["lpop"] = np.log(d["pop"].clip(lower=1))


def rate(s):
    return f"n={len(s):>3}  herder {1e5 * s.herder.sum() / s['pop'].sum():>5.2f}  other {1e5 * s.other.sum() / s['pop'].sum():>6.2f}"


say("\n1. BLOCKS AGAINST THE AREA RECLAIMED BY 1975 (LGA counts)")
ct = pd.crosstab(d.block, d.inside.map({1: "inside reclaimed", 0: "outside"}))
for line in ct.to_string().splitlines():
    say("  " + line)

say("\n2. EVENTS PER 100,000 PEOPLE 2010-2024, BY BLOCK")
for b in ["A", "B", "C", "D", "E"]:
    s = d[d.block == b]
    say(f"  block {b}  {rate(s)}   states: " + ", ".join(f"{k} {v}" for k, v in s.NAME_1.value_counts().head(4).items()))
s = d[(d.block == "none") & (d.lat >= 8.5)]
say(f"  no block, north of 8.5N  {rate(s)}")

say("\n3. FLY BELTS: belt LGAs (30% or more of land in a savanna-tsetse belt) and the rest, by block group")
for lab, m in [("cleared blocks A, B, C", d.block.isin(["A", "B", "C"])), ("blocks D, E (not reclaimed by 1975)", d.block.isin(["D", "E"]))]:
    for bv, bl_ in [(1, "belt"), (0, "not belt")]:
        say(f"  {lab:<36} {bl_:<9} {rate(d[m & (d.belt == bv)])}")
for b in ["C", "D", "E", "B"]:
    for bv, bl_ in [(1, "belt"), (0, "not belt")]:
        s = d[(d.block == b) & (d.belt == bv)]
        if len(s):
            say(f"    block {b} {bl_:<9} {rate(s)}")
s = d[d.block.isin(list("ABCDE"))].copy()
s["cleared"] = s.block.isin(["A", "B", "C"]).astype(int)
for v in ["lat", "lon"]:
    s[v + "c"] = s[v] - s[v].mean()
say("  Poisson on LGAs in the five blocks, population offset, clustered by state. Coefficients (log points):")
for dep in ["herder", "other"]:
    m = pf.fepois(f"{dep} ~ cleared + belt + cleared:belt", data=s, offset="lpop", vcov={"CRV1": "NAME_1"})
    co, se = m.coef(), m.se()
    say(f"    {dep:<6} cleared {co['cleared']:+.2f} ({se['cleared']:.2f})   belt {co['belt']:+.2f} ({se['belt']:.2f})   cleared x belt {co['cleared:belt']:+.2f} ({se['cleared:belt']:.2f})   n={len(s)}")
sb = s[s.belt == 1]
for dep in ["herder", "other"]:
    for lab, rhs in [("belt LGAs only, no controls", "cleared"), ("belt LGAs only, latitude and longitude", "cleared + latc + lonc")]:
        m = pf.fepois(f"{dep} ~ {rhs}", data=sb, offset="lpop", vcov={"CRV1": "NAME_1"})
        say(f"    {dep:<6} {lab:<40} cleared {m.coef()['cleared']:+.2f} ({m.se()['cleared']:.2f})   n={len(sb)} ({int(sb.cleared.sum())} cleared)")

# ---------------------------------------------------------------- religion from DHS clusters
cl = []
for tag, ir, ge in [("1990", "NGIR21DT/NGIR21FL.DTA", "NGGE23FL/NGGE23FL.shp"), ("2003", "NGIR4BDT/NGIR4BFL.DTA", "NGGE4BFL/NGGE4BFL.shp")]:
    w = pd.read_stata(os.path.join(DHS, ir), columns=["v001", "v130"]).dropna()
    w["muslim"] = (w.v130.astype(str).str.lower() == "islam").astype(float)
    c = w.groupby("v001").agg(muslim=("muslim", "mean"), n=("muslim", "size")).reset_index()
    xy = gpd.read_file(os.path.join(DHS, ge))[["DHSCLUST", "LATNUM", "LONGNUM"]]
    c = c.merge(xy, left_on="v001", right_on="DHSCLUST")
    c = c[(c.LATNUM != 0) & (c.LONGNUM != 0)]
    c["round"] = tag
    cl.append(c)
cl = pd.concat(cl, ignore_index=True)
cg = gpd.GeoDataFrame(cl, geometry=gpd.points_from_xy(cl.LONGNUM, cl.LATNUM), crs=4326).to_crs(32632)
cxy = np.c_[cg.geometry.x, cg.geometry.y]
tree = cKDTree(cxy)
lxy = np.c_[pt.x, pt.y]
ms, nn = [], []
for p in lxy:
    idx = tree.query_ball_point(p, 100000)
    if not idx:
        ms.append(np.nan); nn.append(0); continue
    dd = np.hypot(*(cxy[idx] - p).T) / 1000
    w = cl.n.values[idx] / (dd + 10) ** 2
    ms.append(float(np.sum(w * cl.muslim.values[idx]) / w.sum())); nn.append(len(idx))
g["muslim"], g["n_clusters"] = ms, nn
d = d.merge(g[["GID_2", "muslim", "n_clusters"]], on="GID_2")

say(f"\n4. RELIGION. DHS clusters with coordinates: 1990 {int((cl['round'] == '1990').sum())}, 2003 {int((cl['round'] == '2003').sum())}; "
    f"women {int(cl.n.sum()):,}. LGAs with no cluster within 100 km: {int(d.muslim.isna().sum())}")
bins = [-1e4, -200, -150, -100, -50, 0, 50, 100, 150, 200, 1e4]
labs = ["outside >200", "outside 150-200", "outside 100-150", "outside 50-100", "outside 0-50",
        "inside 0-50", "inside 50-100", "inside 100-150", "inside 150-200", "inside >200"]
d["band"] = pd.cut(d.dist_km, bins, labels=labs)
say("  Muslim share by distance to the southern and western edge of the reclaimed area (LGA mean, population-weighted), and events per 100,000")
for k, s in d.groupby("band", observed=True):
    s2 = s.dropna(subset=["muslim"])
    say(f"    {k:<16} Muslim {np.average(s2.muslim, weights=s2['pop']):.2f}   {rate(s)}")
# the same profile from the clusters themselves, with no smoothing (the LGA value averages over 100 km)
exec(open(os.path.join(HERE, "scripts", "01_reclaimed_area.py")).read().split("px = np.array")[0].split("TOWNS = {")[1].join(["TOWNS = {", ""]), ns := {})
from shapely.geometry import LineString  # noqa: E402
tp = np.array([[v[0], v[1], 1.0] for v in ns["TOWNS"].values()])
tc, *_ = np.linalg.lstsq(tp, np.array([[v[2], v[3]] for v in ns["TOWNS"].values()]), rcond=None)
bb = np.array(ns["BOUNDARY"], float)
i0 = ns["BOUNDARY"].index((424, 217))
ep = np.vstack([bb[i0:], bb[:1]])
edge = gpd.GeoSeries([LineString(np.c_[ep, np.ones(len(ep))] @ tc)], crs=4326).to_crs(32632).iloc[0]
recp = gpd.read_file(os.path.join(HERE, "data", "derived", "reclaimed_1975.geojson")).to_crs(32632).geometry.iloc[0]
cl["dist_km"] = cg.distance(edge).values / 1000 * np.where(cg.within(recp).values, 1, -1)
cl["band"] = pd.cut(cl.dist_km, [-200, -100, -50, -25, 0, 25, 50, 100, 200],
                    labels=["outside 100-200", "outside 50-100", "outside 25-50", "outside 0-25", "inside 0-25", "inside 25-50", "inside 50-100", "inside 100-200"])
say("  The same from the survey clusters themselves (no smoothing): clusters, women, Muslim share, share of clusters that are mixed (10-90% Muslim)")
for k, s0 in cl.dropna(subset=["band"]).groupby("band", observed=True):
    say(f"    {k:<16} clusters {len(s0):>3}  women {int(s0.n.sum()):>5}  Muslim {np.average(s0.muslim, weights=s0.n):.2f}  mixed {((s0.muslim > 0.1) & (s0.muslim < 0.9)).mean():.0%}")
say("  By block: " + ", ".join(f"{b} {np.average(s.dropna(subset=['muslim']).muslim, weights=s.dropna(subset=['muslim'])['pop']):.2f}"
                               for b, s in d[d.block != 'none'].groupby("block")))

# rainfall: mean annual total 2005-2018 from the CHIRPS monthly files at the repo root (the edge may simply be where it is
# dry enough to spray, so rain is the obvious thing the edge could stand for)
rf = os.path.join(HERE, "data", "derived", "lga_rainfall.csv")
if not os.path.exists(rf):
    import glob
    import rasterio
    from rasterio import features
    from rasterio.windows import from_bounds
    tot, nfile = None, 0
    for fn in sorted(glob.glob(os.path.join(ROOT, "chirps-v2.0.*.tif.gz"))):
        with rasterio.open("/vsigzip/" + fn) as r:
            w = from_bounds(2.5, 4.0, 15.0, 14.0, r.transform).round_offsets().round_lengths()
            a = r.read(1, window=w).astype("float32")
            tr = r.window_transform(w)
        a[a < 0] = np.nan
        tot = a if tot is None else tot + a
        nfile += 1
    ids = features.rasterize(((geom, i + 1) for i, geom in enumerate(g.geometry)), out_shape=tot.shape, transform=tr, fill=0, all_touched=True)
    ok = np.isfinite(tot) & (ids > 0)
    mm = np.bincount(ids[ok], weights=tot[ok], minlength=len(g) + 1)[1:] / np.maximum(np.bincount(ids[ok], minlength=len(g) + 1)[1:], 1) / (nfile / 12)
    pd.DataFrame({"GID_2": g.GID_2, "rain_mm": mm}).to_csv(rf, index=False)
d = d.merge(pd.read_csv(rf), on="GID_2")
d["rain"] = d.rain_mm / 1000
say("\n   Mean annual rainfall (mm, CHIRPS 2005-2018) by distance to the edge: " +
    ", ".join(f"{k} {v:.0f}" for k, v in d.groupby("band", observed=True).rain_mm.mean().items() if "200" not in k or "150" in k))

say("\n5. DOES THE JUMP SURVIVE RELIGION, STATE AND RAINFALL? LGAs within 100 km of the edge")
s = d[(d.dist_km.abs() <= 100) & d.muslim.notna()].copy()
for v in ["lat", "lon"]:
    s[v + "c"] = s[v] - s[v].mean()
s["mixed"] = s.muslim * (1 - s.muslim) * 4  # 1 where half and half, 0 where all one religion
for dep in ["herder", "other"]:
    for lab, rhs in [("no controls", "inside"), ("Muslim share", "inside + muslim"), ("Muslim share and its square", "inside + muslim + I(muslim**2)"),
                     ("Muslim share, square, latitude, longitude", "inside + muslim + I(muslim**2) + latc + lonc"),
                     ("state fixed effects", "inside | NAME_1"), ("state fixed effects and Muslim share", "inside + muslim | NAME_1"),
                     ("rainfall", "inside + rain"), ("rainfall, Muslim share, state fixed effects", "inside + rain + muslim | NAME_1")]:
        m = pf.fepois(f"{dep} ~ {rhs}", data=s, offset="lpop", vcov={"CRV1": "NAME_1"})
        extra = f"   Muslim share {m.coef()['muslim']:+.2f} ({m.se()['muslim']:.2f})" if "muslim" in m.coef() else ""
        say(f"    {dep:<6} {lab:<44} inside {m.coef()['inside']:+.2f} ({m.se()['inside']:.2f}){extra}   n={m._N}")
say("  Same LGAs, split by Muslim share: events per 100,000")
s["mgrp"] = pd.cut(s.muslim, [-0.01, 0.5, 0.8, 0.95, 1.01], labels=["under 50%", "50-80%", "80-95%", "95% and over"])
for k, q in s.groupby("mgrp", observed=True):
    say(f"    {k:<13} outside: {rate(q[q.inside == 0])}    inside: {rate(q[q.inside == 1])}")

say("\n6. BELTS AND RELIGION TOGETHER: LGAs in blocks C, D, E with Muslim share of 80% or more")
q = d[d.block.isin(["C", "D", "E"]) & (d.muslim >= 0.8)]
for b in ["C", "D", "E"]:
    for bv, bl_ in [(1, "belt"), (0, "not belt")]:
        s3 = q[(q.block == b) & (q.belt == bv)]
        if len(s3):
            say(f"    block {b} {bl_:<9} {rate(s3)}")

d.drop(columns=["muslim", "n_clusters", "band", "rain"]).to_csv(os.path.join(HERE, "data", "derived", "lga_blocks_belts.csv"), index=False)
open(os.path.join(HERE, "output", "blocks_belts_religion.txt"), "w").write("\n".join(OUT) + "\n")
