"""Lagos: can demolitions be measured from the yearly building maps, and where did they fall before 2023?

Reads Google Open Buildings 2.5D Temporal (30 June each year, 2016-2023) for Lagos State at 25 m.
A cell is "cleared" between year t and t+1 if its built share falls from 0.25 or more to 0.10 or
less, and (when a later year exists) is still 0.15 or less the year after. Cleared cells are
grouped into clusters of touching cells.

The first version used 0.40 as the starting threshold, fixed in advance. It missed known waterfront
clearances because dense informal housing reads as a built share of 0.3 to 0.5 at 25 m. The
threshold was lowered to 0.25 after that check. This change was made after seeing the first LGA
table, so the LGA comparison below is not a pre-specified test.

Outputs:
  data/derived/cleared_clusters.csv   every cluster of 0.5 ha or more: year pair, centre, hectares, LGA
  data/derived/lga_year_cleared.csv   cleared area and built area by LGA and year pair
  output/building_loss_first_look.txt

The vote side uses LGA results for 25 Feb 2023 copied from Wikipedia (20 LGAs). That is far too
coarse to test anything; it only shows whether Labour-voting LGAs were already cleared more often
before the election. The last building layer is 30 June 2023, so nothing after that is seen.

Run:  python -I scripts/01_building_loss.py <dir with manifest json files>
"""
import io
import os
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
from rasterio import features
from rasterio.transform import from_origin
from scipy import ndimage

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "common"))
import oblib  # noqa: E402

MAN = sys.argv[1]
ZONE, RES = 32631, 25
YEARS = list(range(2016, 2024))
HI, LO, STAY = 0.25, 0.10, 0.15
MINCELLS = 8  # 0.5 ha
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


# ---------------------------------------------------------------- boundaries
z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))
lg = g[g.NAME_1 == "Lagos"].to_crs(ZONE).reset_index(drop=True)
L, B, R, T = [RES * (np.floor(v / RES) if i < 2 else np.ceil(v / RES)) for i, v in enumerate(lg.total_bounds)]
ny, nx = int((T - B) / RES), int((R - L) / RES)
tr = from_origin(L, T, RES, RES)
lga_id = features.rasterize(((geom, i + 1) for i, geom in enumerate(lg.geometry)), out_shape=(ny, nx), transform=tr, fill=0)

# ---------------------------------------------------------------- read
cache = os.path.join(HERE, "data", "derived", "_stack_25m.npy")
if os.path.exists(cache):
    st = np.load(cache)
else:
    with ThreadPoolExecutor(8) as ex:
        st = np.stack(list(ex.map(lambda yr: oblib.read_box(MAN, ZONE, yr, (L, B, R, T), RES, 3), YEARS)))
    np.save(cache, st)
ok = np.isfinite(st).all(axis=0) & (lga_id > 0)
ha = RES * RES / 1e4

say("LAGOS: BUILDINGS CLEARED, 2016-2023, FROM YEARLY BUILDING MAPS (first look, descriptive)")
say(f"Grid {nx} x {ny} cells of {RES} m. Cells inside Lagos State with data in all eight years: "
    f"{ok.sum():,} of {(lga_id > 0).sum():,} ({ok.sum() / (lga_id > 0).sum():.0%})")
say("Built area (cells with built share 0.25 or more), hectares, by year: " +
    ", ".join(f"{yr} {int(((st[i] >= HI) & ok).sum() * ha):,}" for i, yr in enumerate(YEARS)))

# ---------------------------------------------------------------- cleared cells and clusters
rows, lrows = [], []
s8 = np.ones((3, 3), int)
for i in range(len(YEARS) - 1):
    built = (st[i] >= HI) & ok
    cl = built & (st[i + 1] <= LO)
    if i + 2 < len(YEARS):
        cl &= st[i + 2] <= STAY
    # the reverse, as a noise check: empty, then built, then empty again is not expected to be real
    lab, n = ndimage.label(cl, structure=s8)
    sizes = ndimage.sum(cl, lab, index=np.arange(1, n + 1))
    big = np.isin(lab, np.where(sizes >= MINCELLS)[0] + 1)
    for j in np.where(sizes >= MINCELLS)[0] + 1:
        yy, xx = np.where(lab == j)
        cx, cy = L + (xx.mean() + 0.5) * RES, T - (yy.mean() + 0.5) * RES
        rows.append(dict(period=f"{YEARS[i]}-{YEARS[i + 1]}", x=cx, y=cy, hectares=len(yy) * ha,
                         lga=lg.NAME_2[np.bincount(lga_id[yy, xx]).argmax() - 1],
                         built_share_before=float(st[i][yy, xx].mean())))
    for k in range(len(lg)):
        m = lga_id == k + 1
        lrows.append(dict(lga=lg.NAME_2[k], period=f"{YEARS[i]}-{YEARS[i + 1]}", built_ha=(built & m).sum() * ha,
                          cleared_ha=(cl & m).sum() * ha, cleared_cluster_ha=(big & m).sum() * ha))
c = pd.DataFrame(rows)
ll = gpd.GeoSeries(gpd.points_from_xy(c.x, c.y), crs=ZONE).to_crs(4326)
c["lon"], c["lat"] = ll.x.round(5), ll.y.round(5)
c = c.drop(columns=["x", "y"]).sort_values(["period", "hectares"], ascending=[True, False])
c.to_csv(os.path.join(HERE, "data", "derived", "cleared_clusters.csv"), index=False)
lt = pd.DataFrame(lrows)
lt.to_csv(os.path.join(HERE, "data", "derived", "lga_year_cleared.csv"), index=False)

say("\nCleared area by year pair (hectares): all cleared cells / in clusters of 0.5 ha or more / number of clusters / share of built area")
for p, gp in lt.groupby("period"):
    say(f"  {p}: {gp.cleared_ha.sum():>7,.0f} / {gp.cleared_cluster_ha.sum():>6,.0f} / {(c.period == p).sum():>4} / {gp.cleared_cluster_ha.sum() / gp.built_ha.sum():.2%}")
say("  (the last pair, 2022-2023, has no later year to confirm that the land stayed cleared, so it is not comparable)")

say("\nTen largest clusters, for checking against known clearances")
for _, r in c.sort_values("hectares", ascending=False).head(10).iterrows():
    say(f"  {r.period}  {r.hectares:>5.1f} ha  {r.lat:.4f}N {r.lon:.4f}E  {r.lga}")

say("\nKnown clearances: cleared hectares within 1.5 km of the site, by year pair (site coordinates approximate, from memory)")
KNOWN = [("Otodo Gbame (cleared Nov 2016 to Apr 2017)", 6.4390, 3.4890), ("Tarkwa Bay (cleared Jan 2020)", 6.4040, 3.3960),
         ("Ilubirin (cleared 2016-17)", 6.4630, 3.4020), ("Oworonshoki waterfront (cleared from Jul 2023)", 6.5440, 3.4080)]
pts = gpd.GeoSeries(gpd.points_from_xy([k[2] for k in KNOWN], [k[1] for k in KNOWN]), crs=4326).to_crs(ZONE)
cc = gpd.GeoSeries(gpd.points_from_xy(*gpd.GeoSeries(gpd.points_from_xy(c.lon, c.lat), crs=4326).to_crs(ZONE).apply(lambda p: (p.x, p.y)).apply(pd.Series).values.T), crs=ZONE)
for (name, _, _), p in zip(KNOWN, pts):
    near = c[cc.distance(p).values <= 1500]
    say(f"  {name}: " + (", ".join(f"{k} {v:.1f} ha" for k, v in near.groupby('period').hectares.sum().items()) or "nothing detected"))

# ---------------------------------------------------------------- LGA table against the February 2023 vote
w = pd.read_html(io.StringIO(open(os.path.join(HERE, "data", "raw", "wikipedia", "lagos_pres_2023.html"), encoding="utf8").read()))[8]
w.columns = ["lga", "apc", "apc_pct", "pdp", "pdp_pct", "lp", "lp_pct", "nnpp", "nnpp_pct", "oth", "oth_pct", "valid", "turnout"]
w = w[~w.lga.str.contains("Total")].copy()
w["lga"] = w.lga.str.replace(r"\[.*?\]", "", regex=True).str.strip().replace(
    {"Ajeromi-Ifelodun": "Ajeromi/Ifelodun", "Ifako-Ijaiye": "Ifako/Ijaye", "Oshodi-Isolo": "Oshodi/Isolo",
     "Somolu": "Shomolu", "Amuwo-Odofin": "AmuwoOdofin", "Lagos Island": "LagosIsland", "Lagos Mainland": "Mainland"})
w["lp2"] = w.lp.astype(float) / (w.lp.astype(float) + w.apc.astype(float))
pre = lt[lt.period != "2022-2023"].groupby("lga").agg(built=("built_ha", "mean"), cleared=("cleared_cluster_ha", "sum"))
pre["rate_per_year"] = pre.cleared / pre.built / 6
last = lt[lt.period == "2022-2023"].set_index("lga")
pre["rate_2022_23"] = last.cleared_cluster_ha / last.built_ha
m = pre.join(w.set_index("lga")[["lp2"]], how="left")
say(f"\nLGA names not matched to the vote table: {sorted(m[m.lp2.isna()].index)}")
say("\nBy LGA: Labour share of the Labour + APC vote (Feb 2023, Wikipedia), built hectares, cleared share of built area")
say("per year 2016-2022, and cleared share 2022-2023")
for name, r in m.sort_values("lp2", ascending=False).iterrows():
    say(f"  {name:<18} {r.lp2:>5.2f}  {r.built:>7,.0f} ha  {r.rate_per_year:>7.3%}  {r.rate_2022_23:>7.3%}")
mm = m.dropna()
say(f"\nCorrelation across {len(mm)} LGAs of Labour share with the 2016-2022 cleared rate: {np.corrcoef(mm.lp2, mm.rate_per_year)[0, 1]:+.2f}; "
    f"with the 2022-2023 rate: {np.corrcoef(mm.lp2, mm.rate_2022_23)[0, 1]:+.2f}")
dd = mm.drop(index=[i for i in ["Ibeju-Lekki", "Ifako/Ijaye"] if i in mm.index])
say(f"Without Ibeju-Lekki and Ifako-Ijaiye (identical rows on Wikipedia, so one is wrong): "
    f"{np.corrcoef(dd.lp2, dd.rate_per_year)[0, 1]:+.2f} and {np.corrcoef(dd.lp2, dd.rate_2022_23)[0, 1]:+.2f}")

open(os.path.join(HERE, "output", "building_loss_first_look.txt"), "w").write("\n".join(OUT) + "\n")
