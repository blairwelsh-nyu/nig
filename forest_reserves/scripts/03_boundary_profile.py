"""Is there a break in woodland and population at reserve boundaries? Descriptive.

Added after script 02, which found that within districts violence follows bush of any kind. If reserves
are what kept the bush, land just inside a reserve line should be more wooded and emptier than land just
outside it. Bins fixed before looking: 1 km steps of distance to the boundary of large reserves
(100 sq km or more), from 10 km inside to 10 km outside, 1 km cells in the six bandit states.

Usage: python -I 03_boundary_profile.py <wdpca polygons geojson> <admin1 shp> <work dir with woodland_1km.npy>
Writes output/boundary_profile.txt.
"""
import os, sys, io
import numpy as np, geopandas as gpd, rasterio
from rasterio import features
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); ROOT = os.path.dirname(PROJ)
wd_path, adm1_path, WORK = sys.argv[1:4]
POP = os.path.join(ROOT, "highway_kidnappings", "data", "raw", "worldpop", "nga_ppp_2015_1km_Aggregated.tif")
KEEP = {"Forest Reserve", "Game Reserve", "National Park", "Strict Nature Reserve", "Wildlife Sanctuary"}
BANDIT = ["Zamfara", "Katsina", "Sokoto", "Kebbi", "Kaduna", "Niger"]
out = io.StringIO()
def P(*a): print(*a); print(*a, file=out)
with rasterio.open(POP) as src:
    pop = src.read(1).astype("float64"); tr = src.transform; shape = pop.shape; nodata = src.nodata
land = pop != nodata; pop[~land] = 0
dy = abs(tr.e) * 110.57; dx = tr.a * 111.32 * np.cos(np.deg2rad(11.0))
a1 = gpd.read_file(adm1_path).reset_index(drop=True); n1 = [c for c in a1.columns if c.lower() in ("adm1_en", "adm1_name")][0]
a1["code"] = a1.index + 1
st = features.rasterize(zip(a1.geometry, a1["code"]), out_shape=shape, transform=tr, fill=0, dtype="int16")
six = land & np.isin(st, [int(a1.loc[a1[n1] == s, "code"].iloc[0]) for s in BANDIT])
wd = gpd.read_file(wd_path); wd = wd[wd["desig_eng"].isin(KEEP) & (wd["gis_area"] >= 100)].copy(); wd["geometry"] = wd.geometry.buffer(0)
inside = features.rasterize(((g, 1) for g in wd.geometry), out_shape=shape, transform=tr, fill=0, all_touched=False, dtype="uint8").astype(bool)
d = np.where(inside, -ndimage.distance_transform_edt(inside, sampling=(dy, dx)), ndimage.distance_transform_edt(~inside, sampling=(dy, dx)))
wood = np.nan_to_num(np.load(os.path.join(WORK, "woodland_1km.npy")), nan=0.0)
P("WOODLAND AND POPULATION BY DISTANCE TO THE BOUNDARY OF LARGE RESERVES (six bandit states; descriptive)")
P("negative = inside the reserve. Woodland: tree cover or shrubland, ESA WorldCover 2020. Population: WorldPop 2015.\n")
P(f"{'km from line':>13s} {'cells':>7s} {'woodland %':>11s} {'people per sq km':>17s}")
for lo in range(-10, 10):
    m = six & (d > lo) & (d <= lo + 1) if lo >= 0 else six & (d >= lo) & (d < lo + 1)
    P(f"{lo:>5d} to {lo+1:>3d} {m.sum():7d} {100*wood[m].mean():11.1f} {pop[m].sum()/(m.sum()*dy*dx):17.1f}")
i3 = six & (d >= -3) & (d < 0); o3 = six & (d > 0) & (d <= 3)
P(f"\nWithin 3 km inside the line: woodland {100*wood[i3].mean():.1f}%, {pop[i3].sum()/(i3.sum()*dy*dx):.1f} people per sq km")
P(f"Within 3 km outside the line: woodland {100*wood[o3].mean():.1f}%, {pop[o3].sum()/(o3.sum()*dy*dx):.1f} people per sq km")
P("\nNotes: boundaries are the simplified shapes the database serves and may be off by a kilometre or more, which")
P("blurs any break. The population map is modelled partly from land cover, so the two columns are not independent.")
open(os.path.join(PROJ, "output", "boundary_profile.txt"), "w").write(out.getvalue())
