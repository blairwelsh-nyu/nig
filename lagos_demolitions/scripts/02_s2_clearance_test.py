"""Lagos: can Sentinel-2 see clearances, so the measure can continue past June 2023?

Step 1 (validation). Clearances found in the building maps (script 01) are taken as known. For each,
compare dry-season Sentinel-2 composites before and after and ask whether the spectral change inside
the cleared cells stands out from built cells that were not cleared.
Step 2 (extension). Apply the same change measure between the 2023 and 2026 dry seasons to cells
that were built in the June 2023 building map, and list the largest clusters of change.

Dry season = December to February (named by the January year). Up to four clearest scenes per
season from tile 31NEH on the public sentinel-cogs bucket. Composite = median of clear pixels
(scene classification 4, 5, 6, 7, 11) for bands B03, B04, B08, B11, read at 25 m on the same grid
as the building stack. Change = Euclidean distance between seasons across the four bands after
dividing each band by its median over built cells.

Run:  python -I scripts/02_s2_clearance_test.py     (needs data/derived/_stack_25m.npy from script 01)
"""
import io
import os
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from scipy import ndimage

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("CURL_CA_BUNDLE", "/root/.ccr/ca-bundle.crt")
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")
BKT = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
CA = "/root/.ccr/ca-bundle.crt"
S = requests.Session()
RES, ZONE = 25, 32631
SEASONS = [2019, 2021, 2023, 2026]
BANDS = ["B03", "B04", "B08", "B11"]
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


# ---------------------------------------------------------------- grid (same as script 01), urban box only
z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))
lg = g[g.NAME_1 == "Lagos"].to_crs(ZONE).reset_index(drop=True)
L, B, R, T = [RES * (np.floor(v / RES) if i < 2 else np.ceil(v / RES)) for i, v in enumerate(lg.total_bounds)]
st = np.load(os.path.join(HERE, "data", "derived", "_stack_25m.npy"))
X0, X1 = 505000.0, 585000.0  # about 3.05E to 3.77E: the built-up core, inside tile 31NEH
c0, c1 = int((X0 - L) / RES), int((X1 - L) / RES)
st = st[:, :, c0:c1]
ny, nx = st.shape[1:]
bounds = (L + c0 * RES, T - ny * RES, L + c1 * RES, T)


def listing(prefix):
    t = S.get(BKT + "/", params={"list-type": "2", "prefix": prefix, "delimiter": "/", "max-keys": "1000"}, timeout=60, verify=CA).text
    return re.findall(r"<CommonPrefixes><Prefix>([^<]+)</Prefix>", t)


def cloud(prefix):
    name = prefix.rstrip("/").split("/")[-1]
    try:
        return S.get(f"{BKT}/{prefix}{name}.json", timeout=60, verify=CA).json()["properties"].get("eo:cloud_cover")
    except Exception:
        return None


def read(prefix, band):
    name = prefix.rstrip("/").split("/")[-1]
    with rasterio.open(f"/vsicurl/{BKT}/{prefix}{band}.tif") as src:
        w = from_bounds(*bounds, src.transform)
        rs = Resampling.nearest if band == "SCL" else Resampling.average
        return src.read(1, window=w, out_shape=(ny, nx), resampling=rs).astype("float32")


def composite(season):
    cache = os.path.join(HERE, "data", "derived", f"_s2_{season}.npy")
    if os.path.exists(cache):
        return np.load(cache), None
    pf = []
    for y, mo in [(season - 1, 12), (season, 1), (season, 2)]:
        pf += listing(f"sentinel-s2-l2a-cogs/31/N/EH/{y}/{mo}/")
    with ThreadPoolExecutor(12) as ex:
        cc = list(ex.map(cloud, pf))
    d = pd.DataFrame({"p": pf, "cloud": cc}).dropna()
    d["date"] = d.p.str.extract(r"_(\d{8})_")[0]
    d = d.sort_values("cloud").drop_duplicates("date").head(4)
    jobs = [(p, b) for p in d.p for b in BANDS + ["SCL"]]
    with ThreadPoolExecutor(10) as ex:
        arrs = dict(zip(jobs, ex.map(lambda j: read(*j), jobs)))
    stack = np.full((len(d), len(BANDS), ny, nx), np.nan, dtype="float32")
    for i, p in enumerate(d.p):
        ok = np.isin(arrs[(p, "SCL")], [4, 5, 6, 7, 11])
        for k, b in enumerate(BANDS):
            a = arrs[(p, b)]
            stack[i, k] = np.where(ok & (a > 0), a, np.nan)
    comp = np.nanmedian(stack, axis=0)
    np.save(cache, comp)
    return comp, d


say("LAGOS: SENTINEL-2 TEST FOR SEEING CLEARANCES (first look)")
comp = {}
for s in SEASONS:
    comp[s], d = composite(s)
    if d is not None:
        say(f"  dry season {s}: scenes " + ", ".join(f"{a} ({b:.0f}% cloud)" for a, b in zip(d.date, d.cloud)))
    say(f"  dry season {s}: share of grid with a clear composite {np.isfinite(comp[s]).all(axis=0).mean():.0%}")


def change(sa, sb, built):
    a, b = comp[sa], comp[sb]
    out = np.zeros((ny, nx), dtype="float32")
    for k in range(len(BANDS)):
        sc = np.nanmedian(a[k][built])
        out += ((b[k] - a[k]) / sc) ** 2
    return np.sqrt(out)


YEARS = list(range(2016, 2024))


def cleared(i):
    cl = (st[i] >= 0.25) & (st[i + 1] <= 0.10)
    if i + 2 < len(YEARS):
        cl &= st[i + 2] <= 0.15
    lab, n = ndimage.label(cl, structure=np.ones((3, 3), int))
    sizes = ndimage.sum(cl, lab, index=np.arange(1, n + 1))
    return np.isin(lab, np.where(sizes >= 8)[0] + 1)


say("\nSTEP 1. Clearances known from the building maps: does Sentinel-2 change stand out?")
thr = {}
for (sa, sb), yrs in [((2019, 2021), [2019]), ((2021, 2023), [2021])]:
    # cells cleared between June of the listed year and the following June fall inside the season pair
    cl = np.zeros((ny, nx), bool)
    for y in yrs:
        cl |= cleared(YEARS.index(y))
    ia, ib = YEARS.index(sa), YEARS.index(sb)
    stable = (st[ia] >= 0.25) & (st[ib] >= 0.25) & (np.abs(st[ib] - st[ia]) < 0.10)
    ch = change(sa, sb, stable)
    v_cl, v_st = ch[cl & np.isfinite(ch)], ch[stable & np.isfinite(ch)]
    q = np.quantile(v_st, [0.5, 0.9, 0.95, 0.99])
    say(f"  seasons {sa} to {sb}: cleared cells {len(v_cl)}, stable built cells {len(v_st):,}")
    say(f"    change in stable built cells: median {q[0]:.2f}, 90th {q[1]:.2f}, 95th {q[2]:.2f}, 99th {q[3]:.2f}")
    say(f"    change in cleared cells: median {np.median(v_cl):.2f}; share above the stable 95th percentile {np.mean(v_cl > q[2]):.0%}, above the 99th {np.mean(v_cl > q[3]):.0%}")
    thr[(sa, sb)] = q

say("\nSTEP 2. Dry season 2023 to dry season 2026, cells built in the June 2023 map")
built23 = st[7] >= 0.25
ch = change(2023, 2026, built23)
q99 = np.nanquantile(ch[built23], 0.99)
hot = built23 & (ch > q99)
hot = ndimage.binary_opening(hot, structure=np.ones((2, 2), bool))
lab, n = ndimage.label(hot, structure=np.ones((3, 3), int))
sizes = ndimage.sum(hot, lab, index=np.arange(1, n + 1))
say(f"  cells built in 2023 with a clear composite in both seasons: {int((built23 & np.isfinite(ch)).sum()):,}")
say(f"  99th percentile of change: {q99:.2f} (compare with the stable-cell percentiles above)")
say(f"  clusters of 1 ha or more above it: {(sizes >= 16).sum()}, covering {sizes[sizes >= 16].sum() * RES * RES / 1e4:,.0f} ha")
lga_id = np.zeros((ny, nx), int)
from rasterio import features  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402

lga_id = features.rasterize(((geom, i + 1) for i, geom in enumerate(lg.geometry)), out_shape=(ny, nx),
                            transform=from_origin(bounds[0], T, RES, RES), fill=0)
rows = []
for j in np.where(sizes >= 16)[0] + 1:
    yy, xx = np.where(lab == j)
    rows.append(dict(hectares=len(yy) * RES * RES / 1e4, x=bounds[0] + (xx.mean() + 0.5) * RES, y=T - (yy.mean() + 0.5) * RES,
                     lga=lg.NAME_2[np.bincount(lga_id[yy, xx]).argmax() - 1] if lga_id[yy, xx].max() > 0 else "",
                     ndvi_change=float(np.nanmean(((comp[2026][2] - comp[2026][1]) / (comp[2026][2] + comp[2026][1]))[yy, xx]
                                                  - ((comp[2023][2] - comp[2023][1]) / (comp[2023][2] + comp[2023][1]))[yy, xx]))))
c = pd.DataFrame(rows).sort_values("hectares", ascending=False)
ll = gpd.GeoSeries(gpd.points_from_xy(c.x, c.y), crs=ZONE).to_crs(4326)
c["lat"], c["lon"] = ll.y.round(4).values, ll.x.round(4).values
c.drop(columns=["x", "y"]).to_csv(os.path.join(HERE, "data", "derived", "s2_change_clusters_2023_2026.csv"), index=False)
say("  twenty largest (hectares, centre, LGA, change in greenness):")
for _, r in c.head(20).iterrows():
    say(f"    {r.hectares:>5.1f} ha  {r.lat:.4f}N {r.lon:.4f}E  {r.lga:<16} {r.ndvi_change:+.2f}")
say("  by LGA, hectares in clusters: " + ", ".join(f"{k} {v:.0f}" for k, v in c.groupby("lga").hectares.sum().sort_values(ascending=False).items()))

open(os.path.join(HERE, "output", "s2_clearance_test.txt"), "w").write("\n".join(OUT) + "\n")
