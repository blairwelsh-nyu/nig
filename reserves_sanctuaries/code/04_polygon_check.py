"""How well do the WDPCA reserve polygons sit on the ground? A check of 20 reserves against satellite land cover.

Usage: python -I 04_polygon_check.py <work dir> <repo root>
For each reserve, ESA WorldCover 2020 is read at about 80 m for the polygon plus 9 km. "Uncultivated" = not cropland
and not built-up. The polygon is slid east-west and north-south by up to 6 km in 0.4 km steps; at each position the
contrast is the uncultivated share inside the polygon minus the share in a 2 km band just outside it. If the polygon
is in the right place and farms stop at the reserve line, the contrast peaks at zero shift. The shift that gives the
highest contrast is an estimate of the mapping error, meaningful only where there is a clear edge on the ground
(peak contrast of 0.15 or more). The 20 were fixed in advance: reserves named in the literature as sanctuaries plus the
largest in Zamfara, Katsina, Kaduna, Niger and Borno. Writes output/polygon_check.csv and output/polygon_check.png.
"""
import os, sys, math, warnings
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio import features
from rasterio.merge import merge
from scipy import ndimage
warnings.filterwarnings("ignore")
os.environ.setdefault("CURL_CA_BUNDLE", "/root/.ccr/ca-bundle.crt"); os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif"); os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")
W, ROOT = sys.argv[1:3]; OUT = os.path.join(ROOT, "reserves_sanctuaries", "output")
WC = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v100/2020/map/ESA_WorldCover_10m_2020_v100_N{la:02d}E{lo:03d}_Map.tif"
PICK = [("Sambisa", "Game Reserve"), ("Kamuku", "National Park"), ("Kuyambana", "Game Reserve"), ("Ruma", "Forest Reserve"), ("Kogin Kano", "Forest Reserve"),
        ("Kainji Lake", "National Park"), ("Alawa", "Forest Reserve"), ("Zamfara", "Forest Reserve"), ("Gundumi", "Forest Reserve"), ("Birnin Gwari", "Forest Reserve"),
        ("Dagida", "Game Reserve"), ("Zugurma", "Forest Reserve"), ("Borgu", "Forest Reserve"), ("Isa Zurmi", "Forest Reserve"), ("Maru Bongudu", "Forest Reserve"),
        ("Marguba", "Forest Reserve"), ("Gujba", "Forest Reserve"), ("Lame-Burra", "Game Reserve"), ("Yankari", "Game Reserve"), ("Kogo", "National Park")]
wd = gpd.read_file(os.path.join(W, "wdpca", "wdpca_nga_poly.geojson")); wd["geometry"] = wd.geometry.buffer(0)
RES = 0.00072; PAD = 0.085; STEP = 5; MAXS = 15
rows = []; panels = []
for name, des in PICK:
    r = wd[(wd["name_eng"] == name) & (wd["desig_eng"] == des)]
    if not len(r): print("not found", name, des); continue
    r = r.iloc[0]; g = r.geometry; x0, y0, x1, y1 = g.bounds; b = (x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD)
    tiles = {(int(math.floor(la / 3) * 3), int(math.floor(lo / 3) * 3)) for la in (b[1], b[3]) for lo in (b[0], b[2])}
    srcs = []
    for la, lo in tiles:
        try: srcs.append(rasterio.open(WC.format(la=la, lo=lo)))
        except Exception: pass
    a, t = merge(srcs, bounds=b, res=RES, resampling=rasterio.enums.Resampling.nearest); a = a[0]
    for s in srcs: s.close()
    valid = a > 0; unc = ((a != 40) & (a != 50) & valid).astype("float32")
    m = features.rasterize([(g, 1)], out_shape=a.shape, transform=t, fill=0, dtype="uint8").astype(bool)
    kmpx = RES * 110.57; ring = ndimage.binary_dilation(m, iterations=int(round(2 / kmpx))) & ~m
    best = (-9, 0, 0); c0 = None; grid = np.zeros((2 * MAXS + 1, 2 * MAXS + 1))
    for i, sy in enumerate(range(-MAXS, MAXS + 1)):
        for j_, sx in enumerate(range(-MAXS, MAXS + 1)):
            mm = np.roll(m, (sy * STEP, sx * STEP), (0, 1)); rr = np.roll(ring, (sy * STEP, sx * STEP), (0, 1))
            c = unc[mm & valid].mean() - unc[rr & valid].mean(); grid[i, j_] = c
            if sy == 0 and sx == 0: c0 = c
            if c > best[0]: best = (c, sx, sy)
    dxk = best[1] * STEP * RES * 111.32 * math.cos(math.radians((y0 + y1) / 2)); dyk = -best[2] * STEP * kmpx
    rows.append(dict(name=name, designation=des, site_id=int(r["site_id"]), gis_area_km2=round(r["gis_area"], 1), reported_area_km2=r["rep_area"],
                     uncultivated_inside=round(float(unc[m & valid].mean()), 3), contrast_as_mapped=round(float(c0), 3), contrast_best=round(float(best[0]), 3),
                     shift_east_km=round(dxk, 1), shift_north_km=round(dyk, 1), shift_km=round(math.hypot(dxk, dyk), 1),
                     clear_edge=bool(best[0] >= 0.15), at_search_limit=bool(max(abs(best[1]), abs(best[2])) == MAXS)))
    edge = m ^ ndimage.binary_erosion(m, iterations=2)
    panels.append((name, unc, edge)); print(rows[-1], flush=True)
d = pd.DataFrame(rows); d.to_csv(os.path.join(OUT, "polygon_check.csv"), index=False)
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, axes = plt.subplots(4, 5, figsize=(15, 12))
for ax, (nm, unc, edge) in zip(axes.ravel(), panels):
    k = max(1, unc.shape[0] // 500); im = unc[::k, ::k].copy(); e = ndimage.maximum_filter(edge.astype("uint8"), size=3 * k)[::k, ::k].astype(bool)
    rgb = np.dstack([0.25 + 0.7 * (1 - im)] * 3); rgb[e] = (0, 0, 0)
    ax.imshow(rgb); ax.set_title(nm, fontsize=9); ax.axis("off")
fig.suptitle("Reserve polygons (black line) on WorldCover 2020: dark = uncultivated, light = cropland or built-up", fontsize=11)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "polygon_check.png"), dpi=110)
c = d[d["clear_edge"]]
print(f"\n{len(d)} checked; clear edge on the ground for {len(c)}; among those, shift median {c['shift_km'].median():.1f} km, "
      f"within 1 km for {(c['shift_km']<=1).sum()}, 1-3 km for {((c['shift_km']>1)&(c['shift_km']<=3)).sum()}, over 3 km for {(c['shift_km']>3).sum()}")
