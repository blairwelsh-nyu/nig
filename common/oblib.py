"""Read Google's Open Buildings 2.5D Temporal rasters (yearly, 2016-2023) for a box, straight from
the public bucket, at a coarser resolution using the files' overviews.

Index files (manifests) must first be copied to a local folder:
  gsutil cp gs://open-buildings-temporal-data/v1/manifests/11_EPSG_<zone>_<year>_06_30.json <dir>/11_<zone>_<year>.json
Zones for Nigeria: 32631 (west of 6E), 32632 (6E-12E), 32633 (east of 12E).
Bands: 1 building_fractional_count, 2 building_height, 3 building_presence. Each year is dated 30 June.
"""
import json
import os

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

os.environ.setdefault("CURL_CA_BUNDLE", "/root/.ccr/ca-bundle.crt")
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "2")
BASE = "/vsicurl/https://storage.googleapis.com/open-buildings-temporal-data/v1/geotiffs/1"
_idx = {}


def index(mandir, zone, year):
    key = (zone, year)
    if key not in _idx:
        m = json.load(open(os.path.join(mandir, f"11_{zone}_{year}.json")))
        out = []
        for s in m["tilesets"][0]["sources"]:
            t, d = s["affineTransform"], s["dimensions"]
            x0, y1 = t["translateX"], t["translateY"]
            out.append((s["uris"][0], x0, y1 + t["scaleY"] * d["height"], x0 + t["scaleX"] * d["width"], y1))
        _idx[key] = out
    return _idx[key]


def read_box(mandir, zone, year, bounds, res, band=3):
    """bounds = (left, bottom, right, top) in the zone's UTM metres. Returns array at `res` metres
    (cell means; NaN where no data) with its top-left origin (left, top)."""
    L, B, R, T = bounds
    nx, ny = int(round((R - L) / res)), int(round((T - B) / res))
    out = np.full((ny, nx), np.nan, dtype="float32")
    for uri, x0, y0, x1, y1 in index(mandir, zone, year):
        l, b, r, t = max(L, x0), max(B, y0), min(R, x1), min(T, y1)
        if r - l < res or t - b < res:
            continue
        c0, c1 = int(round((l - L) / res)), int(round((r - L) / res))
        r0, r1 = int(round((T - t) / res)), int(round((T - b) / res))
        if c1 <= c0 or r1 <= r0:
            continue
        with rasterio.open(f"{BASE}{uri}") as src:
            w = from_bounds(L + c0 * res, T - r1 * res, L + c1 * res, T - r0 * res, src.transform)
            a = src.read(band, window=w, out_shape=(r1 - r0, c1 - c0), resampling=Resampling.average,
                         masked=True, boundless=True)
        a = np.ma.filled(a.astype("float32"), np.nan)
        a[a < 0] = np.nan  # some tiles carry the -99 no-data value without declaring it
        cur = out[r0:r1, c0:c1]
        out[r0:r1, c0:c1] = np.where(np.isnan(cur), a, cur)
    return out
