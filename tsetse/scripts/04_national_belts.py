"""Tsetse: all the savanna-tsetse belts in Nigeria, cleared and not cleared, against violence today.

Figure 1.1a of the thesis (after Davies 1977) draws the "approximate limits of G. morsitans
infestation" for the whole country as numbered belts. It includes the north-eastern belts that
were sprayed out, so it is the map of the belts before the campaign. Traced by eye here from an
image 332 pixels wide, so each belt is good to perhaps 20-30 km and small belts are very rough.

A belt counts as CLEARED if most of its traced area lies inside the area reclaimed by 1975
(script 01). An LGA is a belt LGA if 30% or more of its land is in a belt (fixed before looking),
and is given the belt with the largest overlap.

Religion (Muslim share from DHS 1990 and 2003 clusters) is built as in script 03.

Run:  python -I scripts/04_national_belts.py <dir with unzipped DHS files>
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
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
DHS = sys.argv[1]
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


# town dots on the figure: pixel x, pixel y, lon, lat
TOWNS = {"Sokoto": (68, 24, 5.24, 13.06), "Katsina": (124, 25, 7.60, 12.99), "Kano": (144, 51, 8.52, 12.00), "Zaria": (124, 74, 7.71, 11.08),
         "Kaduna": (115, 86, 7.44, 10.52), "Jos": (154, 104, 8.89, 9.92), "Bauchi": (177, 91, 9.84, 10.31), "Potiskum": (206, 57, 11.03, 11.71),
         "Maiduguri": (251, 53, 13.15, 11.85), "Gaidam": (223, 25, 11.93, 12.89), "Yola": (248, 121, 12.46, 9.21), "Minna": (97, 109, 6.56, 9.61),
         "Kontagora": (52, 87, 5.47, 10.40), "Ilorin": (52, 138, 4.55, 8.50), "Lokoja": (101, 157, 6.74, 7.80), "Makurdi": (146, 157, 8.54, 7.73),
         "Ibadan": (33, 162, 3.90, 7.38), "Enugu": (119, 188, 7.50, 6.45), "Benin": (76, 184, 5.63, 6.34), "Lagos": (21, 181, 3.40, 6.45),
         "Calabar": (156, 226, 8.33, 4.95), "Azare": (184, 61, 10.19, 11.68)}
P = np.array([[v[0], v[1], 1.0] for v in TOWNS.values()])
LL = np.array([[v[2], v[3]] for v in TOWNS.values()])
coef, *_ = np.linalg.lstsq(P, LL, rcond=None)
res = P @ coef - LL
km = np.hypot(res[:, 0] * 109, res[:, 1] * 111)


def geo(pts):
    p = np.c_[np.array(pts, float), np.ones(len(pts))]
    return Polygon(p @ coef).buffer(0)


def blob(x, y, r):
    return [(x + r * np.cos(t), y + r * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 9)[:-1]]


# belt name (Davies' number where legible, and a place) -> pixel outline
BELTS = {
    "1 Borgu": [(23, 65), (40, 65), (50, 80), (52, 97), (50, 110), (47, 128), (20, 128), (17, 110), (25, 100), (27, 80)],
    "24 Kontagora-Kainji": [(55, 97), (67, 92), (83, 97), (83, 113), (92, 105), (87, 115), (73, 122), (60, 122), (53, 115), (52, 103)],
    "25 near Minna": blob(94, 113, 3),
    "27B west of Zaria": [(80, 72.5), (84, 67.5), (93, 63), (102, 62.5), (106, 67), (108, 71), (116, 72.5), (118, 77), (117, 82.5), (113, 87),
                          (105, 87.5), (95, 87), (88, 84), (82.5, 82), (80, 77)],
    "south of Kaduna": [(112, 91), (115, 89), (118, 95), (121, 102), (119, 107), (113, 107.5), (110, 103), (111, 97)],
    "Kaduna-Jos small belts": [(126, 76), (136, 76), (144, 85), (143, 91), (139, 101), (135, 105), (131, 102.5), (130, 97), (126, 88)],
    "27A Kano-Bauchi": [(141, 73), (146, 71), (150, 73), (157, 69), (165, 69), (173, 75), (174, 83), (178, 89), (179, 92), (178, 98), (170, 102.5),
                        (166, 98), (167, 91), (158, 94), (152, 93), (148, 87), (143, 82), (141, 77.5)],
    "5 east of Kano": [(150, 61), (151, 52.5), (154, 50), (157, 52.5), (154, 61), (152, 63)],
    "7 Hadejia": [(158, 47), (165, 41), (177, 39), (182, 41), (179, 44), (167, 47.5), (160, 48)],
    "Katagum belts near Azare": [(172, 55), (178, 49), (183, 41), (190, 40), (193, 47), (190, 56), (182, 59), (177, 61), (173, 59)],
    "6 south-west of Azare": blob(169, 64, 2.5),
    "8 near Gaidam": [(180, 37), (187, 30), (197, 30), (199, 33), (195, 40), (187, 42), (182, 41)],
    "10 Komadugu Gana": [(192.5, 57), (206, 38), (212.5, 36), (214, 38), (202, 57), (195, 60)],
    "30 south of Potiskum": blob(196, 71.5, 2.5),
    "12 Gongola": [(220, 59), (227, 60), (229, 65), (229, 85), (227, 89), (220, 90), (211, 89), (209, 87), (214, 82), (216, 77), (212, 72.5),
                   (207.5, 70), (206, 67), (212, 65), (218, 62.5)],
    "13 east of the Gongola": [(234, 79), (242, 74), (253, 73), (258, 77), (257, 79), (248, 81), (243, 86), (238, 86), (236, 82)],
    "33": [(212, 96), (218, 95), (221, 98), (218, 102), (212.5, 102), (211, 98)],
    "north of Yola": [(241, 93), (247, 92), (253, 95), (257.5, 100), (257, 108), (250, 111), (244, 108), (240, 103), (239, 97.5)],
    "29 Yankari": [(182, 98), (188, 94), (195, 95), (197.5, 102), (197, 110), (192, 117), (185, 117), (181, 110), (180, 103)],
    "43 Benue valley, north bank": [(117, 137), (120, 145), (140, 147), (157, 142), (173, 133), (180, 128), (175, 127), (167, 132), (157, 133),
                                    (147, 132), (140, 137), (132, 135), (123, 135)],
    "44 south of the Benue (Taraba)": [(191, 127), (200, 121), (207.5, 123), (210, 132), (212.5, 143), (210, 150), (205, 153), (202, 157.5),
                                       (193, 159), (188, 157), (190, 148), (192, 138)],
    "45": blob(187, 167, 2.5),
    "Cameroon border, south-east": [(224, 152), (230, 146), (234, 145), (233, 150), (228, 155), (225, 155)],
    "41 Kwara-Kogi": [(64, 130), (77, 131), (88, 134), (93, 137), (100, 150), (101, 161), (97, 162.5), (90, 155), (82, 150), (74, 147), (71, 140), (65, 135)],
    "60 near Ilorin": blob(57.5, 145, 2.5),
    "Niger valley west of Ilorin": [(32.5, 155), (50, 140), (52, 142), (37, 156)],
}

z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
nga = unary_union(g.geometry.buffer(0))
rec = gpd.read_file(os.path.join(HERE, "data", "derived", "reclaimed_1975.geojson")).to_crs(32632).geometry.iloc[0]
b = gpd.GeoDataFrame({"belt": list(BELTS)}, geometry=[geo(v).intersection(nga) for v in BELTS.values()], crs=4326)
bm = b.to_crs(32632)
b["km2"] = bm.area.values / 1e6
b["share_in_reclaimed"] = bm.intersection(rec).area.values / bm.area.values
b["cleared"] = (b.share_in_reclaimed > 0.5).astype(int)
b.to_file(os.path.join(HERE, "data", "derived", "morsitans_belts_fig1_1a.geojson"), driver="GeoJSON")

say("TSETSE: ALL SAVANNA-TSETSE BELTS, CLEARED AND NOT, AGAINST VIOLENCE 2010-2024 (descriptive)")
say(f"Figure 1.1a placed with {len(TOWNS)} towns: mean error {km.mean():.0f} km, largest {km.max():.0f} km ({list(TOWNS)[km.argmax()]})")
say(f"Belts traced: {len(b)}, {b.km2.sum():,.0f} km2 ({b.km2.sum() / 9237.68:.0f}% of Nigeria); counted as cleared by 1975: {int(b.cleared.sum())} belts, {b[b.cleared == 1].km2.sum():,.0f} km2")

# ---------------------------------------------------------------- LGAs
f = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_frontier.csv"))
gm = g.to_crs(32632)
ov = np.column_stack([gm.intersection(geom).area.values for geom in bm.geometry]) / gm.area.values[:, None]
g["belt_share"] = ov.sum(axis=1)
g["belt_name"] = np.where(g.belt_share >= 0.30, np.array(list(BELTS))[ov.argmax(axis=1)], "")
d = f.merge(g[["GID_2", "belt_share", "belt_name"]], on="GID_2")
d["belt"] = (d.belt_name != "").astype(int)
d = d.merge(b[["belt", "cleared"]].rename(columns={"belt": "belt_name", "cleared": "belt_cleared"}), on="belt_name", how="left")
d["lpop"] = np.log(d["pop"].clip(lower=1))

# religion, as in script 03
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


def rate(s):
    return f"n={len(s):>3}  herder {1e5 * s.herder.sum() / max(s['pop'].sum(), 1):>5.2f}  other {1e5 * s.other.sum() / max(s['pop'].sum(), 1):>6.2f}"


north = d.lat >= 7.3
say("\n1. LGAs north of 7.3N: events per 100,000 people")
say(f"  in a belt that was cleared by 1975       {rate(d[north & (d.belt == 1) & (d.belt_cleared == 1)])}")
say(f"  in a belt that was not cleared           {rate(d[north & (d.belt == 1) & (d.belt_cleared == 0)])}")
say(f"  not in a belt, inside the reclaimed area {rate(d[north & (d.belt == 0) & (d.inside == 1)])}")
say(f"  not in a belt, outside it                {rate(d[north & (d.belt == 0) & (d.inside == 0)])}")

say("\n2. BELT BY BELT (belts with at least one LGA): share of the belt inside the reclaimed area, LGAs, events per 100,000, Muslim share, main states")
for _, r in b.sort_values(["cleared", "km2"], ascending=[False, False]).iterrows():
    s = d[d.belt_name == r.belt]
    if len(s) == 0:
        continue
    mu = s.dropna(subset=["muslim"])
    say(f"  {'cleared    ' if r.cleared else 'not cleared'} {r.belt:<32} {r.share_in_reclaimed:>4.0%}  {rate(s)}  Muslim {np.average(mu.muslim, weights=mu['pop']) if len(mu) else float('nan'):.2f}  "
        + ", ".join(f"{k} {v}" for k, v in s.NAME_1.value_counts().head(3).items()))

say("\n3. Poisson on LGAs north of 7.3N, population offset, clustered by state (log points)")
s = d[north & d.muslim.notna()].copy()
s["belt_c"] = ((s.belt == 1) & (s.belt_cleared == 1)).astype(int)
s["belt_u"] = ((s.belt == 1) & (s.belt_cleared == 0)).astype(int)
for v in ["lat", "lon"]:
    s[v + "c"] = s[v] - s[v].mean()
for dep in ["herder", "other"]:
    for lab, rhs in [("no controls", "belt_c + belt_u"), ("Muslim share and square", "belt_c + belt_u + muslim + I(muslim**2)"),
                     ("+ latitude, longitude (quadratic)", "belt_c + belt_u + muslim + I(muslim**2) + latc + lonc + I(latc**2) + I(lonc**2) + latc:lonc"),
                     ("+ state fixed effects", "belt_c + belt_u + muslim + I(muslim**2) | NAME_1")]:
        m = pf.fepois(f"{dep} ~ {rhs}", data=s, offset="lpop", vcov={"CRV1": "NAME_1"})
        co, se = m.coef(), m.se()
        say(f"    {dep:<6} {lab:<36} cleared belt {co['belt_c']:+.2f} ({se['belt_c']:.2f})   uncleared belt {co['belt_u']:+.2f} ({se['belt_u']:.2f})   n={m._N}")
say("  (reference group: LGAs north of 7.3N that are not in a belt)")

say("\n4. Leaving out one uncleared belt at a time: events per 100,000 in the remaining uncleared-belt LGAs")
u = d[north & (d.belt == 1) & (d.belt_cleared == 0)]
for name in u.belt_name.value_counts().index:
    say(f"  without {name:<32} {rate(u[u.belt_name != name])}")

d.drop(columns=["muslim"]).to_csv(os.path.join(HERE, "data", "derived", "lga_national_belts.csv"), index=False)
open(os.path.join(HERE, "output", "national_belts.txt"), "w").write("\n".join(OUT) + "\n")
