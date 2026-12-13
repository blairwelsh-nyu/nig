"""Lay the dated tsetse-spraying maps over land cover 1985-2022 and the 1 km layers built for reserves_sanctuaries.

Usage: python -I 01_build.py <work dir> <tsetse map dir>
  <work dir>        the work folder of reserves_sanctuaries/code/01_build_layers.py (layers_1km.npz, events.parquet,
                    pop/, glc/ with the GLC_FCS30D tiles E5N10, E5N15, E10N10, E10N15, see data/SOURCES.md)
  <tsetse map dir>  the traced maps from tsetse/data/derived on branch claude/sleepy-pasteur-g7ivtc, and the
                    GLW4 cattle clip saved as cattle.tif
Writes <work dir>/fly_cells.parquet (one row per 1 km land cell north of 8.5N) and fly_events.parquet.
"""
import os, sys, glob
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio import features
from rasterio.warp import reproject, Resampling
from scipy import ndimage

W, T = sys.argv[1], sys.argv[2]
with rasterio.open(os.path.join(W, "pop", "nga_ppp_2010_1km_Aggregated.tif")) as src:
    tr = src.transform; shape = (src.height, src.width); crs = src.crs
DY = abs(tr.e) * 110.57; DX = tr.a * 111.32 * np.cos(np.deg2rad(10.5))
L = np.load(os.path.join(W, "layers_1km.npz"))
land = L["land"].astype(bool)


def rast(geoms, value=1, dtype="uint8"):
    return features.rasterize(((g, value) for g in geoms), out_shape=shape, transform=tr, fill=0, all_touched=False, dtype=dtype)


def sdist(mask):  # km, negative inside
    return np.where(mask, -ndimage.distance_transform_edt(mask, sampling=(DY, DX)),
                    ndimage.distance_transform_edt(~mask, sampling=(DY, DX))).astype("float32")


# --- the maps
sp = gpd.read_file(os.path.join(T, "spraying_dated.geojson")).sort_values("year", ascending=False)
spray_year = rast(sp.geometry, 0, "int16") * 0
for _, r in sp.iterrows():  # earliest year wins where areas overlap
    spray_year = np.where(rast([r.geometry]) == 1, r.year, spray_year)
spray_id = np.zeros(shape, "int16")
for i, r in sp.reset_index(drop=True).iterrows():
    spray_id = np.where((rast([r.geometry]) == 1) & (spray_year == r.year), i + 1, spray_id)
sp.reset_index(drop=True).assign(id=lambda d: d.index + 1)[["id", "name", "year", "method"]].to_csv(os.path.join(W, "fly_areas.csv"), index=False)
heli = (spray_year >= 1971)
ground = (spray_year > 0) & ~heli
win = gpd.read_file(os.path.join(T, "spielberger1977_window.geojson")).set_index("name")
window = rast([win.loc["map window", "geometry"]]).astype(bool)
inf76 = rast([win.loc["still infested in 1976", "geometry"]]).astype(bool) & ~heli
bc = gpd.read_file(os.path.join(T, "bourn1983_belt_classes.geojson")).set_index("class")
bourn = np.zeros(shape, "uint8")
for k, name in enumerate(["cleared", "vanished", "extant"], 1):
    bourn = np.where(rast([bc.loc[name, "geometry"]]) == 1, k, bourn)
nb = gpd.read_file(os.path.join(T, "naisa1979_blocks_belts.geojson"))
block = np.zeros(shape, "uint8")
for k, name in enumerate("ABCDE", 1):
    block = np.where(rast(nb.loc[nb["name"] == name, "geometry"]) == 1, k, block)

# edge between helicopter blocks and land still infested in 1976: signed distance to the helicopter blocks
# (negative inside), kept only where the nearest land on the other side is of the other kind
sd_heli = sdist(heli)
d_inf = ndimage.distance_transform_edt(~inf76, sampling=(DY, DX)).astype("float32")
d_heli = ndimage.distance_transform_edt(~heli, sampling=(DY, DX)).astype("float32")
sd_inf = sdist(inf76)
sd_ground = sdist(ground)

# --- land cover 1985-2022 (GLC_FCS30D, 30 m classes averaged to shares per 1 km cell)
CROP = [10, 11, 12, 20]; BUILT = [190]
WOODY = [51, 52, 61, 62, 71, 72, 81, 82, 91, 92, 120, 121, 122]
YEARS = {"19852000": {1985: 1, 1990: 2, 1995: 3}, "20002022": {2000: 1, 2010: 11, 2022: 23}}
lc = {}
for kind, bands in YEARS.items():
    for yr, b in bands.items():
        for nm in ["crop", "built", "woody"]:
            lc[(nm, yr)] = np.full(shape, np.nan, "float32")
        for f in sorted(glob.glob(os.path.join(W, "glc", "GLC_FCS30D_%s_*.tif" % kind))):
            with rasterio.open(f) as s:
                a = s.read(b); t = s.transform
            for nm, cl in [("crop", CROP), ("built", BUILT), ("woody", WOODY)]:
                m = np.isin(a, cl).astype("float32"); m[a == 0] = np.nan
                dst = np.full(shape, np.nan, "float32")
                reproject(m, dst, src_transform=t, src_crs="EPSG:4326", dst_transform=tr, dst_crs=crs,
                          resampling=Resampling.average, src_nodata=np.nan, dst_nodata=np.nan)
                lc[(nm, yr)] = np.where(np.isnan(lc[(nm, yr)]), dst, lc[(nm, yr)])
        print("land cover", yr, {nm: round(float(np.nanmean(lc[(nm, yr)][land & window])), 3) for nm in ["crop", "built", "woody"]}, flush=True)

with rasterio.open(os.path.join(T, "cattle.tif")) as s:
    cat = np.full(shape, np.nan, "float32")
    reproject(s.read(1).astype("float32"), cat, src_transform=s.transform, src_crs=s.crs, dst_transform=tr, dst_crs=crs,
              resampling=Resampling.bilinear, src_nodata=s.nodata, dst_nodata=np.nan)

rr, cc = np.nonzero(land)
lat = tr.f + tr.e * (rr + 0.5); lon = tr.c + tr.a * (cc + 0.5)
keep = lat >= 8.5
rr, cc, lat, lon = rr[keep], cc[keep], lat[keep], lon[keep]
d = pd.DataFrame({"r": rr, "c": cc, "lat": lat, "lon": lon})
for nm, a in [("spray_year", spray_year), ("spray_id", spray_id), ("heli", heli), ("ground", ground), ("window", window),
              ("inf76", inf76), ("bourn", bourn), ("block", block), ("sd_heli", sd_heli), ("sd_inf", sd_inf),
              ("sd_ground", sd_ground), ("d_inf", d_inf), ("d_heli", d_heli), ("cattle", cat)]:
    d[nm] = a[rr, cc]
for (nm, yr), a in lc.items():
    d["%s%d" % (nm, yr)] = a[rr, cc]
for nm in ["st", "lga", "zone", "pop2000", "pop2010", "pop2020", "res_id", "in_big", "d_big", "in_any", "tc2000", "wc_crop",
           "wc_built", "elev", "rugged", "rain", "hyde1900", "hyde1950", "d_road", "d_river", "d_town", "d_cap", "tsetse",
           "sett_n", "sett_bld", "clinics", "school", "ntl20", "river"]:
    d[nm] = L[nm][rr, cc]
d.to_parquet(os.path.join(W, "fly_cells.parquet"))
print(d.shape, "window cells", int(d.window.sum()), "heli", int(d.heli.sum()), "ground", int(d.ground.sum()), "inf76", int(d.inf76.sum()))
