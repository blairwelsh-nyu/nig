"""Tsetse: a climate-based index of how well the fly can live in each LGA, after Alsan (2015).

Alsan's TseTse suitability index (TSI) is the steady-state fly population implied by temperature and
humidity, from laboratory physiology:
    birth rate        B  = -0.0058 t^2 + 0.2847 t - 2.467                (t = mean temperature, C)
    saturation deficit sd = (1 - RH) * 4.9463 * exp(0.0621 t)             (mm Hg; RH as a fraction)
    adult mortality   M  = -0.0003 sd^2 + 0.0236 sd + 0.3810
    steady state      N* = ((B - M) / 0.025) ^ (1 / 1.25), zero if B < M
The birth-rate formula and the two parameters (0.025, 1.25) are confirmed by the paper itself
(footnotes 18 and 26). The mortality and saturation-deficit formulas are in her online Appendix
Table C.I, which could not be opened from here; they are written from memory and MUST be checked
against the appendix before any use beyond a first look.

A second measure needs no formula from the appendix: Rogers and Randolph's optimum, quoted in
Alsan's footnote 27: temperature between 22 and 27 C and saturation deficit between 6 and 14 mm Hg.
Reported here as the share of sampled days that meet both conditions.

Climate: ERA5 day-of-year climatology 1990-2019 (WeatherBench 2, public Google bucket) at 0.25
degrees, four times a day: 2 m temperature, specific humidity at 1000 hPa and surface pressure.
The surface dewpoint field in that archive is empty, so relative humidity is worked out from
specific humidity near the ground, surface pressure and 2 m temperature. Every fourth block of
three days was downloaded (93 days spread over the year). This is today's climate, not the 1950s.

Input: a folder with the downloaded chunk files (t2m/, q1000/, sp/, lat0, lon0, and .zarray files).
Output: data/derived/lga_climate_tsi.csv

Run:  python -I scripts/05_climate_tsi.py <folder with ERA5 chunks>
"""
import glob
import io
import json
import os
import sys
import zipfile

import geopandas as gpd
import numcodecs
import numpy as np
import pandas as pd
from scipy.interpolate import RegularGridInterpolator

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
SRC = sys.argv[1]


def coord(name):
    meta = json.load(open(os.path.join(SRC, name + ".zarray")))
    raw = open(os.path.join(SRC, name + "0"), "rb").read()
    if meta.get("compressor"):
        raw = numcodecs.get_codec(meta["compressor"]).decode(raw)
    return np.frombuffer(raw, dtype=meta["dtype"])


lat, lon = coord("lat"), coord("lon")
la = np.where((lat >= 3.5) & (lat <= 14.5))[0]
lo = np.where((lon >= 2.0) & (lon <= 15.5))[0]


def fields(var):
    """Every sampled (hour, day) field for the Nigeria window: dict (hour, day) -> 2-D array."""
    meta = json.load(open(os.path.join(SRC, var, ".zarray")))
    codec = numcodecs.get_codec(meta["compressor"])
    ch = meta["chunks"]
    out = {}
    for f in sorted(glob.glob(os.path.join(SRC, var, "*.0.0"))):
        h, j = [int(v) for v in os.path.basename(f).split(".")[:2]]
        a = np.frombuffer(codec.decode(open(f, "rb").read()), dtype=meta["dtype"]).reshape(ch)
        a = a.reshape(ch[0], ch[1], ch[-2], ch[-1])
        nh = min(ch[0], meta["shape"][0] - h * ch[0])
        nd = min(ch[1], meta["shape"][1] - j * ch[1])
        for hh in range(nh):
            for k in range(nd):
                out[(h * ch[0] + hh, j * ch[1] + k)] = a[hh, k][la][:, lo]
    return out


def es(tc):  # saturation vapour pressure, mm Hg, the form used in the index
    return 4.9463 * np.exp(0.0621 * tc)


TT, QQ, PP = fields("t2m"), fields("q1000"), fields("sp")
keys = sorted(set(TT) & set(QQ) & set(PP))
mag = lambda x: 6.112 * np.exp(17.62 * x / (243.12 + x))  # saturation vapour pressure, hPa (Magnus)  # noqa: E731
days = sorted({k[1] for k in keys if all((h, k[1]) in keys for h in range(4))})
t = np.stack([np.mean([TT[(h, d)] - 273.15 for h in range(4)], axis=0) for d in days])
rh = np.stack([np.mean([np.clip((QQ[(h, d)] * PP[(h, d)] / 100 / (0.622 + 0.378 * QQ[(h, d)])) / mag(TT[(h, d)] - 273.15), 0, 1)
                        for h in range(4)], axis=0) for d in days])
tbar, rhbar = t.mean(axis=0), rh.mean(axis=0)
sd_day = (1 - rh) * es(t)
rr = ((t >= 22) & (t <= 27) & (sd_day >= 6) & (sd_day <= 14)).mean(axis=0)
B = -0.0058 * tbar ** 2 + 0.2847 * tbar - 2.467
sd = (1 - rhbar) * es(tbar)
M = -0.0003 * sd ** 2 + 0.0236 * sd + 0.3810
lam = B - M
nstar = np.where(lam > 0, (np.clip(lam, 0, None) / 0.025) ** (1 / 1.25), 0.0)

z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
pt = g.representative_point()
out = pd.DataFrame({"GID_2": g.GID_2})
order = np.argsort(lat[la])
for name, arr in [("temp_c", tbar), ("rel_humidity", rhbar), ("sat_deficit_mmhg", sd), ("fly_growth", lam), ("fly_steady_state", nstar), ("rr_optimum_days", rr)]:
    f = RegularGridInterpolator((lat[la][order], lon[lo]), arr[order], bounds_error=False, fill_value=None)
    out[name] = f(np.c_[pt.y, pt.x])
out["tsi"] = (out.fly_steady_state - out.fly_steady_state.mean()) / out.fly_steady_state.std()
out.round(4).to_csv(os.path.join(HERE, "data", "derived", "lga_climate_tsi.csv"), index=False)
m = out.merge(g[["GID_2", "NAME_1"]], on="GID_2")
print(f"days sampled {len(days)}; grid {len(la)} x {len(lo)}")
print(m.groupby("NAME_1")[["temp_c", "rel_humidity", "sat_deficit_mmhg", "fly_growth", "tsi", "rr_optimum_days"]].mean().round(2).sort_values("tsi").to_string())
