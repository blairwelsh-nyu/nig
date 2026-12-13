"""Open land from Landsat MSS, 1972-1987, by 1 km cell, around the block sprayed in 1975-76 south of Kaduna.

Usage: python -I 06_landsat_mss.py <work dir> <repo root>
Downloads red and near-infrared bands and the quality band of ten terrain-corrected MSS scenes (path 203 row 53 for
Landsat 1-2, path 189 row 53 for Landsat 5) from the public bucket gcp-public-data-landsat into <work dir>/mss, puts
them on a 66 m grid and writes <work dir>/mss_cells.parquet: per cell and date, mean red reflectance, mean NDVI and
the share of pixels that are "open" (see below). Analysis is in 07_mss_analysis.py.
"""
import os, sys, re, json
import numpy as np, pandas as pd, rasterio, requests
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
W, R = sys.argv[1], sys.argv[2]
M = os.path.join(W, "mss"); os.makedirs(M, exist_ok=True)
SCENES = ["LM01_L1TP_203053_19721106_20180429_01_T2", "LM01_L1TP_203053_19731119_20180428_01_T2", "LM01_L1TP_203053_19731225_20180428_01_T2",
          "LM01_L1TP_203053_19740130_20180426_01_T2", "LM02_L1TP_203053_19751206_20180426_01_T2", "LM02_L1TP_203053_19760111_20180424_01_T2",
          "LM02_L1TP_203053_19760129_20180424_01_T2", "LM05_L1TP_189053_19861124_20180402_01_T2", "LM05_L1TP_189053_19861226_20180405_01_T2",
          "LM05_L1TP_189053_19870111_20180327_01_T2", "LM05_L1TP_189053_19870127_20180328_01_T2"]
L, B, Rr, T = 6.65, 9.3, 8.35, 10.75; RES = 0.0006
nx = int(round((Rr - L) / RES)); ny = int(round((T - B) / RES)); tr = from_origin(L, T, RES, RES)
s = requests.Session(); s.verify = "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True


def get(name, suffix):
    p = os.path.join(M, name + suffix)
    if not os.path.exists(p):
        sat, path, row = name[:4], name[10:13], name[13:16]
        r = s.get("https://storage.googleapis.com/gcp-public-data-landsat/%s/01/%s/%s/%s/%s%s" % (sat, path, row, name, name, suffix), timeout=600)
        r.raise_for_status(); open(p, "wb").write(r.content)
    return p


def grid(path, resampling):
    with rasterio.open(path) as src:
        out = np.zeros((ny, nx), "float32")
        reproject(rasterio.band(src, 1), out, dst_transform=tr, dst_crs="EPSG:4326", resampling=resampling, src_nodata=0, dst_nodata=0)
    return out


with rasterio.open(os.path.join(W, "pop", "nga_ppp_2010_1km_Aggregated.tif")) as src: ptr = src.transform
lon = L + (np.arange(nx) + .5) * RES; lat = T - (np.arange(ny) + .5) * RES
key = (np.floor((lat - ptr.f) / ptr.e).astype("int64")[:, None] * 10000 + np.floor((lon - ptr.c) / ptr.a).astype("int64")[None, :])
stack = {}
for name in SCENES:
    red_b, nir_b = ("B5", "B7") if name[:4] in ("LM01", "LM02", "LM03") else ("B2", "B4")
    mtl = open(get(name, "_MTL.txt")).read()
    g = lambda k: float(re.search(k + r" = ([-0-9.Ee+]+)", mtl).group(1))
    se = np.sin(np.deg2rad(g("SUN_ELEVATION")))
    refl = lambda b: (grid(get(name, "_%s.TIF" % b), Resampling.average), g("REFLECTANCE_MULT_BAND_%s" % b[1]), g("REFLECTANCE_ADD_BAND_%s" % b[1]))
    (dr, mr, ar), (dn, mn, an) = refl(red_b), refl(nir_b)
    ok = (dr > 0) & (dn > 0)
    qa = grid(get(name, "_BQA.TIF"), Resampling.nearest).astype("uint16")
    ok &= (qa & 16) == 0                      # cloud bit
    red = np.where(ok, (dr * mr + ar) / se, np.nan); nir = np.where(ok, (dn * mn + an) / se, np.nan)
    stack[name[17:25]] = (red.astype("float32"), ((nir - red) / (nir + red)).astype("float32"))
    print(name, "valid share", ok.mean().round(3), "red median %.3f ndvi median %.3f" % (np.nanmedian(red), np.nanmedian(stack[name[17:25]][1])), flush=True)
np.savez_compressed(os.path.join(M, "stack.npz"), **{k + "_red": v[0] for k, v in stack.items()}, **{k + "_ndvi": v[1] for k, v in stack.items()})
