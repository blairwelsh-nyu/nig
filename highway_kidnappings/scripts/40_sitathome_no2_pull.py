"""
Sit-at-home satellite validation, step 1: daily TROPOMI tropospheric NO2 over the cities.

Source: the public Sentinel-5P bucket on AWS (meeo-s5p), which holds each Level 2 orbit as cloud-optimised
GeoTIFFs on a 0.035 degree grid. No key, no quota. Only a small window over southern Nigeria is read from each file.
  - reprocessed collection (RPRO, processor 2.4.0) is used wherever it exists (30 Apr 2018 - 25 Jul 2022), so the
    whole validation window is one processor version; the offline stream (OFFL) fills in otherwise and is flagged.
  - quality: pixels with qa_value > 0.75, the value the product readme recommends for the tropospheric column.
  - the afternoon orbits (start or end between 11:30 and 14:30 UTC) are read; where two orbits see a cell, the one
    with the higher qa_value is kept. Overpass is about 13:30 local, same calendar day.
  - pixels were 7 x 3.5 km until 6 Aug 2019 and 5.5 x 3.5 km after; the bucket's grid is the same throughout.
  - the bucket's GeoTIFF set has no cloud-fraction layer, so the share of footprint pixels passing the quality
    filter is kept instead (the filter is largely a cloud filter).

City footprints: cells of the 0.035 degree grid with 1,500+ people per sq km (WorldPop 2015, 1 km), within 12 km
of the city centre, each cell given to its nearest city. Background ring: cells 25-50 km out with under 1,000 people
per sq km and more than 20 km from every city.

Run from highway_kidnappings/:  python -I scripts/40_sitathome_no2_pull.py 2019-01-01 2022-05-22
Writes data/raw/tropomi_no2/YYYYMMDD.npz (git-ignored), data/derived/sitathome_no2_footprints.csv,
       data/derived/sitathome_no2_city_day.csv, and data/derived/sitathome_no2_zone_day.csv (all populated cells of
       the five South-East states against all populated cells of the neighbouring states in the box, for pooling)
"""
import glob
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.windows import from_bounds

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW = os.path.join(PROJ, "data", "raw", "tropomi_no2")
POP = os.path.join(PROJ, "data", "raw", "worldpop", "nga_ppp_2015_1km_Aggregated.tif")
POP_URL = "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2015/NGA/nga_ppp_2015_1km_Aggregated.tif"
DER = os.path.join(PROJ, "data", "derived")
CA = "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True
if CA is not True:
    os.environ.setdefault("CURL_CA_BUNDLE", CA)
B = "https://meeo-s5p.s3.amazonaws.com"
LON0, LAT0, RES, NX, NY = 5.2, 8.3, 0.035, 110, 110          # box: 5.2-9.05 E, 4.45-8.3 N
LONC = LON0 + RES * (np.arange(NX) + 0.5)
LATC = LAT0 - RES * (np.arange(NY) + 0.5)
CITIES = {  # name: (lat, lon, treated)
    "Onitsha": (6.145, 6.785, 1), "Aba": (5.107, 7.367, 1), "Enugu": (6.452, 7.510, 1), "Owerri": (5.485, 7.035, 1),
    "Umuahia": (5.532, 7.486, 1), "Awka": (6.210, 7.072, 1), "Nnewi": (6.020, 6.917, 1), "Abakaliki": (6.325, 8.113, 1),
    "Asaba": (6.198, 6.734, 0), "Benin City": (6.335, 5.627, 0), "Port Harcourt": (4.815, 7.049, 0),
    "Uyo": (5.038, 7.909, 0), "Calabar": (4.958, 8.327, 0), "Makurdi": (7.732, 8.522, 0), "Warri": (5.517, 5.750, 0)}
S = requests.Session()


def keys(prefix):
    out, tok = [], None
    while True:
        p = {"list-type": "2", "prefix": prefix, "max-keys": "1000"}
        if tok:
            p["continuation-token"] = tok
        t = S.get(B + "/", params=p, timeout=60, verify=CA).text
        out += re.findall(r"<Key>([^<]+)</Key>", t)
        m = re.search(r"<NextContinuationToken>([^<]+)<", t)
        if not m:
            return out
        tok = m.group(1)


def window(url):
    """Read the box from one orbit file and sample it onto the fixed grid (nearest cell)."""
    with rasterio.open("/vsicurl/" + url) as r:
        w = from_bounds(LON0 - 0.1, LAT0 - RES * NY - 0.1, LON0 + RES * NX + 0.1, LAT0 + 0.1, r.transform)
        a = r.read(1, window=w, boundless=True, fill_value=r.nodata)
        tr = r.window_transform(w)
        cols = np.clip(np.floor((LONC - tr.c) / tr.a).astype(int), 0, a.shape[1] - 1)
        rows = np.clip(np.floor((LATC - tr.f) / tr.e).astype(int), 0, a.shape[0] - 1)
        return a[np.ix_(rows, cols)]


def day(d):
    f = os.path.join(RAW, f"{d:%Y%m%d}.npz")
    if os.path.exists(f):
        return "have"
    err = ""
    for attempt in range(3):
        try:
            best_q = np.zeros((NY, NX), np.uint8)
            best_v = np.full((NY, NX), np.nan, np.float32)
            used, cand = [], {}
            lo, hi = d + pd.Timedelta(hours=11.5), d + pd.Timedelta(hours=14.5)
            for coll in ["RPRO", "OFFL"]:                      # RPRO first, so it wins where both exist
                for k in keys(f"COGT/{coll}/L2__NO2___/{d:%Y/%m/%d}/"):
                    if not k.endswith("_PRODUCT_qa_value_4326.tif"):
                        continue
                    m = re.search(r"NO2____(\d{8}T\d{6})_(\d{8}T\d{6})_(\d{5})_(\d\d)_(\d{6})_", k)
                    if pd.Timestamp(m.group(2)) < lo or pd.Timestamp(m.group(1)) > hi:
                        continue
                    cand.setdefault(m.group(3), (coll, m.group(5), k))
            for orb, (coll, ver, k) in sorted(cand.items()):
                q = window(B + "/" + k)
                ok = (q != 255) & (q >= 50)
                if not ok.any():
                    continue
                v = window(B + "/" + k.replace("_PRODUCT_qa_value_4326.tif",
                                               "_PRODUCT_nitrogendioxide_tropospheric_column_4326.tif"))
                take = ok & (v > -9000) & (q > best_q)
                best_q[take], best_v[take] = q[take], v[take]
                used.append(f"{orb}:{coll}:{ver}")
            np.savez_compressed(f, no2=best_v, qa=best_q, used=np.array(used), ncand=len(cand))
            return f"ok, {len(used)} orbit(s), {int((best_q > 75).sum())} good cells"
        except Exception as ex:  # network hiccup: wait and retry
            err = repr(ex)[:200]
            time.sleep(3 * (attempt + 1))
    return "FAIL " + err


def footprints():
    if not os.path.exists(POP):
        os.makedirs(os.path.dirname(POP), exist_ok=True)
        open(POP, "wb").write(requests.get(POP_URL, timeout=300, verify=CA).content)
    with rasterio.open(POP) as r:
        w = from_bounds(LON0, LAT0 - RES * NY, LON0 + RES * NX, LAT0, r.transform)
        a = r.read(1, window=w)
        tr = r.window_transform(w)
    a = np.where(a < 0, 0, a)
    rows, cols = np.indices(a.shape)
    ix = np.floor((tr.c + tr.a * (cols + 0.5) - LON0) / RES).astype(int)
    iy = np.floor((LAT0 - (tr.f + tr.e * (rows + 0.5))) / RES).astype(int)
    ok = (ix >= 0) & (ix < NX) & (iy >= 0) & (iy < NY)
    pop = np.zeros((NY, NX))
    np.add.at(pop, (iy[ok], ix[ok]), a[ok])
    dens = pop / ((RES * 111.32 * np.cos(np.radians(LATC)))[:, None] * (RES * 110.57))
    LL, LA = np.meshgrid(LONC, LATC)
    names = list(CITIES)
    D = np.stack([np.hypot((LL - CITIES[c][1]) * 111.32 * np.cos(np.radians(CITIES[c][0])), (LA - CITIES[c][0]) * 110.57)
                  for c in names])
    near, out = D.argmin(0), []
    for i, c in enumerate(names):
        m = (D[i] <= 12) & (dens >= 1500) & (near == i)
        if m.sum() < 4:                                      # small towns: the four nearest cells
            cand = np.where(near == i, D[i], np.inf)
            m = cand <= np.sort(cand.ravel())[3]
        ring = (D[i] > 25) & (D[i] <= 50) & (dens < 1000) & (D.min(0) > 20)
        for part, mask in [("city", m), ("ring", ring)]:
            out += [(c, CITIES[c][2], part, y, x, round(LATC[y], 4), round(LONC[x], 4), round(pop[y, x])) for y, x in zip(*np.where(mask))]
    fp = pd.DataFrame(out, columns=["city", "treated", "part", "iy", "ix", "lat", "lon", "pop"])
    fp.to_csv(os.path.join(DER, "sitathome_no2_footprints.csv"), index=False)
    return fp, dens


def zone_day(dens):
    import geopandas as gpd
    G = gpd.read_file("zip://" + os.path.join(PROJ, "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))[["NAME_1", "geometry"]]
    LL, LA = np.meshgrid(LONC, LATC)
    pts = gpd.GeoDataFrame({"iy": np.repeat(np.arange(NY), NX), "ix": np.tile(np.arange(NX), NY)},
                           geometry=gpd.points_from_xy(LL.ravel(), LA.ravel()), crs=4326)
    pts = gpd.sjoin(pts, G.dissolve("NAME_1").reset_index(), how="left", predicate="within").drop_duplicates(["iy", "ix"])
    st = np.full((NY, NX), "", dtype=object)
    st[pts.iy.values, pts.ix.values] = pts.NAME_1.fillna("").values
    se = np.isin(st, ["Abia", "Anambra", "Ebonyi", "Enugu", "Imo"])
    nb = np.isin(st, ["Delta", "Rivers", "AkwaIbom", "CrossRiver", "Benue", "Kogi", "Edo", "Bayelsa"])
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW, "*.npz"))):
        z = np.load(f)
        v, good = z["no2"].astype(float) * 1e6, z["qa"] > 75
        r = dict(date=os.path.basename(f)[:8], version="|".join(sorted({u.split(":")[1] + u.split(":")[2] for u in z["used"]})))
        for thr in [300, 1000]:
            for lab, zone in [("se", se), ("nb", nb)]:
                m = zone & (dens >= thr)
                r[f"cells_{lab}_{thr}"], r[f"good_{lab}_{thr}"] = int(m.sum()), int((m & good).sum())
                r[f"no2_{lab}_{thr}"] = round(v[m & good].mean(), 3) if (m & good).any() else np.nan
        rows.append(r)
    pd.DataFrame(rows).to_csv(os.path.join(DER, "sitathome_no2_zone_day.csv"), index=False)


def city_day(fp):
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW, "*.npz"))):
        z = np.load(f)
        v, q = z["no2"].astype(float) * 1e6, z["qa"]             # micromol per sq m
        ver = "|".join(sorted({u.split(":")[1] + u.split(":")[2] for u in z["used"]}))
        for (c, t), g in fp.groupby(["city", "treated"]):
            r = dict(date=os.path.basename(f)[:8], city=c, treated=t, version=ver)
            for part in ["city", "ring"]:
                gg = g[g.part == part]
                vals, good = v[gg.iy.values, gg.ix.values], q[gg.iy.values, gg.ix.values] > 75
                r[f"cells_{part}"], r[f"good_{part}"] = len(gg), int(good.sum())
                r[f"no2_{part}"] = round(vals[good].mean(), 3) if good.any() else np.nan
            rows.append(r)
    d = pd.DataFrame(rows)
    d["date"] = pd.to_datetime(d.date)
    d.to_csv(os.path.join(DER, "sitathome_no2_city_day.csv"), index=False)
    return d


if __name__ == "__main__":
    os.makedirs(RAW, exist_ok=True)
    days = pd.date_range(sys.argv[1], sys.argv[2], freq="D")
    t0 = time.time()
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                      GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2"):
        with ThreadPoolExecutor(12) as ex:
            for i, (d, r) in enumerate(zip(days, ex.map(day, days))):
                if i % 100 == 0 or r.startswith("FAIL"):
                    print(f"{d:%Y-%m-%d} {r}  [{i + 1}/{len(days)}, {time.time() - t0:.0f}s]", flush=True)
    fp, dens = footprints()
    cd = city_day(fp)
    zone_day(dens)
    print(f"{cd.date.nunique()} days, {len(cd)} city-days, {(cd.good_city > 0).mean():.0%} with a usable pixel")
    print(cd.version.value_counts().to_string())
