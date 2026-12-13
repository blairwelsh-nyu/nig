"""Build the 1 km layers and the 5 km block table for the reserves first look.

Usage: python -I 01_build_layers.py <work dir> <repo root>
The work dir holds the raw inputs (not committed; see data/SOURCES.md for where each came from) and
receives layers_1km.npz, blocks.parquet, events.parquet, reserve_complexes.csv, boundary_cells.parquet.

Choices fixed before any result was seen:
  grid       WorldPop 1 km grid; blocks of 5 x 5 cells (about 4.6 km a side), called "5 km cells"
  reserves   WDPCA polygons, status Designated, designation Forest Reserve, Game Reserve, National Park,
             Strict Nature Reserve or Wildlife Sanctuary. Overlapping or touching polygons are merged
             into one "complex" (the database holds the same ground two or three times under different
             designations). Large = complex of 100 sq km or more.
  canopy     Hansen tree cover 2000 (percent canopy, mean of 30 m pixels)
  woodland   comparison patches: 1 km cells at least 2 km from any reserve whose 2000 canopy (3 x 3 mean)
             is at or above the median canopy inside large reserves of the same zone; connected patches
             of 100 sq km or more
  lost       large northern complexes in the top third of cropland share today (ESA WorldCover 2020) are
             "lost" (converted to farms); bottom third "intact". First drafted on tree-or-shrub share, changed
             before any outcome was looked at because that measure marks dry Sahel reserves as lost when
             they are grassland, not farms.
"""
import os, sys, glob, gzip, json, warnings
import numpy as np, pandas as pd, geopandas as gpd, rasterio, shapely
from rasterio import features
from rasterio.warp import reproject, Resampling
from rasterio.merge import merge
from rasterio.windows import from_bounds
from scipy import ndimage
warnings.filterwarnings("ignore")
os.environ.setdefault("CURL_CA_BUNDLE", "/root/.ccr/ca-bundle.crt")
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "4")

W, ROOT = sys.argv[1:3]
CACHE = os.path.join(W, "cache"); os.makedirs(CACHE, exist_ok=True)
KEEP = {"Forest Reserve", "Game Reserve", "National Park", "Strict Nature Reserve", "Wildlife Sanctuary"}
ZONES = {"NW": ["Jigawa", "Kaduna", "Kano", "Katsina", "Kebbi", "Sokoto", "Zamfara"],
         "NE": ["Adamawa", "Bauchi", "Borno", "Gombe", "Taraba", "Yobe"],
         "NC": ["Benue", "FederalCapitalTerritory", "Kogi", "Kwara", "Nasarawa", "Niger", "Plateau"]}
B = 5

with rasterio.open(os.path.join(W, "pop", "nga_ppp_2010_1km_Aggregated.tif")) as src:
    tr = src.transform; shape = (src.height, src.width); crs = src.crs; nod = src.nodata
    pop10 = src.read(1).astype("float32")
land = pop10 != nod
DY = abs(tr.e) * 110.57; DX = tr.a * 111.32 * np.cos(np.deg2rad(10.5))
left, top = tr.c, tr.f; right = left + tr.a * shape[1]; bottom = top + tr.e * shape[0]
print("grid", shape, "cell km", round(DY, 3), round(DX, 3), flush=True)


def cached(name, fn):
    p = os.path.join(CACHE, name + ".npy")
    if os.path.exists(p):
        return np.load(p)
    a = fn(); np.save(p, a); print("built", name, a.shape, flush=True); return a


def rast(geoms, touched=True, value=1, dtype="uint8"):
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    if not geoms:
        return np.zeros(shape, dtype)
    return features.rasterize(((g, value) for g in geoms), out_shape=shape, transform=tr, fill=0, all_touched=touched, dtype=dtype)


def edt(mask):
    return ndimage.distance_transform_edt(~mask.astype(bool), sampling=(DY, DX)).astype("float32")


def to_grid(arr, t, resampling=Resampling.average, src_nodata=None):
    dst = np.full(shape, np.nan, "float32")
    reproject(arr, dst, src_transform=t, src_crs="EPSG:4326", dst_transform=tr, dst_crs=crs, resampling=resampling,
              src_nodata=src_nodata, dst_nodata=np.nan)
    return dst


# ---------------------------------------------------------------- population, admin
def popyear(y):
    with rasterio.open(os.path.join(W, "pop", f"nga_ppp_{y}_1km_Aggregated.tif")) as s:
        a = s.read(1).astype("float32")
    a[a == nod] = 0; return a
pop = {y: popyear(y) for y in (2000, 2010, 2020)}

a1 = gpd.read_file("zip://" + os.path.join(W, "adm", "gadm41_NGA_1.json.zip")).reset_index(drop=True); a1["code"] = a1.index + 1
a2 = gpd.read_file("zip://" + os.path.join(W, "adm", "gadm41_NGA_2.json.zip")).reset_index(drop=True); a2["code"] = a2.index + 1
st = features.rasterize(zip(a1.geometry, a1["code"]), out_shape=shape, transform=tr, fill=0, dtype="int16")
lga = features.rasterize(zip(a2.geometry, a2["code"]), out_shape=shape, transform=tr, fill=0, dtype="int16")
zone_of = {s: z for z, ss in ZONES.items() for s in ss}
a1["zone"] = a1["NAME_1"].map(zone_of).fillna("S")
zcode = {"S": 0, "NW": 1, "NE": 2, "NC": 3}
zone = np.zeros(shape, "int8")
for _, r in a1.iterrows():
    zone[st == r["code"]] = zcode[r["zone"]]
a1[["code", "NAME_1", "zone"]].to_csv(os.path.join(W, "state_codes.csv"), index=False)

def f_border():
    nb = pd.concat([gpd.read_file("zip://" + os.path.join(W, "adm", f"gadm41_{c}_0.json.zip")) for c in ("BEN", "NER", "TCD", "CMR")])
    return edt(rast(nb.geometry))
d_border = cached("d_border", f_border)
def f_stateb():
    e = np.zeros(shape, bool)
    e[:-1] |= (st[:-1] != st[1:]) & (st[:-1] > 0) & (st[1:] > 0); e[:, :-1] |= (st[:, :-1] != st[:, 1:]) & (st[:, :-1] > 0) & (st[:, 1:] > 0)
    return edt(e)
d_stateb = cached("d_stateb", f_stateb)

# ---------------------------------------------------------------- reserves
wd = gpd.read_file(os.path.join(W, "wdpca", "wdpca_nga_poly.geojson"))
wd = wd[wd["desig_eng"].isin(KEEP) & wd["status"].eq("Designated")].copy()
wd["geometry"] = wd.geometry.buffer(0)
un = shapely.union_all(wd.geometry.buffer(0.0005).values)           # about 50 m, so touching polygons merge
cx = gpd.GeoDataFrame(geometry=list(un.geoms), crs=4326).reset_index(drop=True); cx["cid"] = cx.index + 1
j = gpd.sjoin(wd[["site_id", "name_eng", "desig_eng", "status_yr", "gis_area", "geometry"]].assign(geometry=wd.geometry.representative_point()), cx, predicate="within")
cx["area_km2"] = cx.to_crs(6933).area / 1e6
agg = j.groupby("cid").agg(n_polygons=("site_id", "size"), site_ids=("site_id", lambda s: ";".join(str(int(x)) for x in sorted(set(s)))),
                           names=("name_eng", lambda s: "; ".join(sorted(set(x for x in s if isinstance(x, str))))),
                           designations=("desig_eng", lambda s: "; ".join(sorted(set(s)))),
                           wdpca_status_years=("status_yr", lambda s: ";".join(str(int(x)) for x in sorted(set(s)) if x > 0)))
cx = cx.merge(agg, on="cid", how="left")
c = cx.geometry.representative_point(); cx["lon"] = c.x.round(3); cx["lat"] = c.y.round(3)
cx["state"] = gpd.sjoin(gpd.GeoDataFrame(cx[["cid"]], geometry=c, crs=4326), a1[["NAME_1", "geometry"]], how="left", predicate="within").drop_duplicates("cid")["NAME_1"].values
cx["zone"] = cx["state"].map(zone_of).fillna("S")
cx["large"] = cx["area_km2"] >= 100
order = cx.sort_values("area_km2", ascending=False)
res_id = features.rasterize(zip(order.geometry, order["cid"]), out_shape=shape, transform=tr, fill=0, all_touched=True, dtype="int32")
in_any = res_id > 0
big_ids = set(cx.loc[cx["large"], "cid"])
in_big = np.isin(res_id, list(big_ids))
in_big_strict = features.rasterize(((g, 1) for g in cx.loc[cx["large"], "geometry"]), out_shape=shape, transform=tr, fill=0, all_touched=False, dtype="uint8").astype(bool)

def dist_and_nearest(mask, ids):
    d, idx = ndimage.distance_transform_edt(~mask, sampling=(DY, DX), return_indices=True)
    return d.astype("float32"), ids[idx[0], idx[1]]
d_big, near_big = dist_and_nearest(in_big, res_id)
d_any, near_any = dist_and_nearest(in_any, res_id)
# signed distance to the boundary of large complexes (negative inside), on the strict (cell-centre) mask
sd_big = np.where(in_big_strict, -ndimage.distance_transform_edt(in_big_strict, sampling=(DY, DX)), ndimage.distance_transform_edt(~in_big_strict, sampling=(DY, DX))).astype("float32")

# straight surveyed boundary segments: polygon edges of 2 km or more between consecutive vertices
def long_edges(poly_gdf, minlen_km=2.0):
    out_long, out_all = [], []
    for g in poly_gdf.geometry:
        for p in (g.geoms if g.geom_type == "MultiPolygon" else [g]):
            for ring in [p.exterior] + list(p.interiors):
                xy = np.asarray(ring.coords)
                dxk = (xy[1:, 0] - xy[:-1, 0]) * 111.32 * np.cos(np.deg2rad(xy[:-1, 1])); dyk = (xy[1:, 1] - xy[:-1, 1]) * 110.57
                L = np.hypot(dxk, dyk)
                out_all.append(shapely.LineString(xy))
                for i in np.where(L >= minlen_km)[0]:
                    out_long.append(shapely.LineString(xy[i:i + 2]))
    return out_long, out_all
# use the original (unbuffered) polygons of members of large complexes for edge geometry
mem = j[j["cid"].isin(big_ids)].index
le, al = long_edges(wd.loc[mem])
edge_long = rast(le).astype(bool); edge_all = rast(al).astype(bool)
print("reserve polygons kept", len(wd), "complexes", len(cx), "large", int(cx["large"].sum()),
      "| boundary cells", int(edge_all.sum()), "on long straight edges", int(edge_long.sum()), flush=True)

# ---------------------------------------------------------------- canopy (Hansen)
def hansen(var, fn):
    num = np.zeros(shape, "float32"); den = np.zeros(shape, "float32")
    for f in sorted(glob.glob(os.path.join(W, "tiles", f"*_{var}_*.tif"))):
        with rasterio.open(f) as s:
            k = 40; H, Wd = s.height // k, s.width // k; out = np.zeros((H, Wd), "float32")
            step = 4000
            for r0 in range(0, s.height, step):
                a = fn(s.read(1, window=((r0, r0 + step), (0, s.width))))
                out[r0 // k:(r0 + step) // k] = a.reshape(step // k, k, Wd, k).mean((1, 3))
            t2 = s.transform * s.transform.scale(k, k)
        g = to_grid(out, t2, Resampling.bilinear)
        ok = ~np.isnan(g); num[ok] += g[ok]; den[ok] += 1
        print("  hansen", var, os.path.basename(f), flush=True)
    return np.where(den > 0, num / np.maximum(den, 1), np.nan).astype("float32")
tc2000 = cached("tc2000", lambda: hansen("treecover2000", lambda a: a.astype("float32")))
tc30 = cached("tc30", lambda: hansen("treecover2000", lambda a: (a >= 30).astype("float32")))      # share of pixels with 30%+ canopy
loss = cached("loss", lambda: hansen("lossyear", lambda a: (a > 0).astype("float32")))               # share of pixels with loss 2001-23

# ---------------------------------------------------------------- land cover today (WorldCover 2020)
def worldcover():
    acc = {k: np.zeros(shape, "float32") for k in ("tree", "shrub", "grass", "crop", "built", "den")}
    cls = {"tree": 10, "shrub": 20, "grass": 30, "crop": 40, "built": 50}
    for url in open(os.path.join(W, "wc", "list.txt")).read().split():
        try:
            with rasterio.Env(CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
                with rasterio.open("/vsicurl/" + url) as s:
                    f = 16; h, w = s.height // f, s.width // f
                    a = s.read(1, out_shape=(h, w), resampling=Resampling.nearest)
                    t2 = s.transform * s.transform.scale(s.width / w, s.height / h)
        except Exception as e:
            print("  worldcover tile missing", url.split("_")[-2], str(e)[:60], flush=True); continue
        for k, v in list(cls.items()) + [("den", None)]:
            arr = (a == v).astype("float32") if v else (a > 0).astype("float32")
            dst = np.zeros(shape, "float32")
            reproject(arr, dst, src_transform=t2, src_crs="EPSG:4326", dst_transform=tr, dst_crs=crs, resampling=Resampling.average)
            acc[k] += dst
        print("  worldcover", url.split("_")[-2], flush=True)
    return np.stack([np.where(acc["den"] > 0.5, acc[k] / np.maximum(acc["den"], 1e-6), np.nan) for k in ("tree", "shrub", "grass", "crop", "built")]).astype("float32")
wc = cached("worldcover", worldcover)
wc_wood = np.nan_to_num(wc[0] + wc[1]); wc_crop = np.nan_to_num(wc[3]); wc_built = np.nan_to_num(wc[4]); wc_tree = np.nan_to_num(wc[0])

# ---------------------------------------------------------------- terrain
def dem():
    srcs = [rasterio.open(f) for f in sorted(glob.glob(os.path.join(W, "dem", "*.tif")))]
    m, mt = merge(srcs); mcrs = srcs[0].crs
    for s in srcs: s.close()
    k = 3; fine_tr = rasterio.Affine(tr.a / k, 0, tr.c, 0, tr.e / k, tr.f)
    fine = np.full((shape[0] * k, shape[1] * k), np.nan, "float32")
    reproject(m[0].astype("float32"), fine, src_transform=mt, src_crs=mcrs, dst_transform=fine_tr, dst_crs=crs, resampling=Resampling.bilinear, dst_nodata=np.nan)
    x = fine.reshape(shape[0], k, shape[1], k)
    return np.stack([np.nanmean(x, axis=(1, 3)), np.nanstd(x, axis=(1, 3))]).astype("float32")
elev, rugged = cached("dem", dem)

# ---------------------------------------------------------------- rainfall (CHIRPS 2005-18, already in the repo)
def chirps():
    tot = None; n = 0
    for f in sorted(glob.glob(os.path.join(ROOT, "chirps-v2.0.*.tif.gz"))):
        with rasterio.open("/vsigzip/" + f) as s:
            w = from_bounds(left - 0.5, bottom - 0.5, right + 0.5, top + 0.5, s.transform)
            a = s.read(1, window=w).astype("float32"); t2 = s.window_transform(w)
        a[a < 0] = np.nan; tot = a if tot is None else tot + a; n += 1
    return to_grid(tot / (n / 12.0), t2, Resampling.bilinear)
rain = cached("rain", chirps)

# ---------------------------------------------------------------- historical population (HYDE 3.3)
def hyde():
    import xarray as xr
    d = xr.open_dataset(os.path.join(W, "hyde", "population_density.nc"), decode_times=False)
    years = {}
    import cftime
    tt = xr.open_dataset(os.path.join(W, "hyde", "population_density.nc"))["time"].values
    out = []
    for y in (1900, 1950):
        i = [k for k, t in enumerate(tt) if t.year == y][0]
        a = d["population_density"].isel(time=i).sel(lat=slice(top + 1, bottom - 1), lon=slice(left - 1, right + 1))
        lat = a["lat"].values; lon = a["lon"].values; res = float(abs(lat[1] - lat[0]))
        t2 = rasterio.Affine(res, 0, lon[0] - res / 2, 0, -res, lat[0] + res / 2)
        out.append(to_grid(np.nan_to_num(a.values.astype("float32")), t2, Resampling.bilinear))
    return np.stack(out)
hyde1900, hyde1950 = cached("hyde", hyde)

# ---------------------------------------------------------------- OSM roads, rivers, rail, towns
import pyarrow.parquet as pq
def osm(name, col, vals):
    t = pq.read_table(os.path.join(W, "osm", name + ".parquet"), columns=[col, "name", "geom"], filters=[(col, "in", vals)]).to_pandas()
    return t, shapely.from_wkb(t["geom"].values)
MAJOR = ["motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"]
MINOR = ["tertiary", "tertiary_link", "unclassified", "residential", "track", "service", "road", "living_street"]
road_major = cached("road_major", lambda: rast(osm("roads", "highway", MAJOR)[1]))
road_any = cached("road_any", lambda: np.maximum(road_major, rast(osm("roads", "highway", MINOR)[1])))
river = cached("river", lambda: rast(osm("waterways", "waterway", ["river"])[1]))
stream = cached("stream", lambda: rast(osm("waterways", "waterway", ["river", "stream", "canal"])[1]))
def f_rail():
    t, g = osm("railways", "railway", ["rail"])
    new = t["name"].fillna("").str.contains("standard gauge|abuja|maradi|sgr|itakpe|lagos-ibadan|lagos–ibadan", case=False)
    return rast(g[~new.values])
rail = cached("rail", f_rail)
town = cached("town", lambda: rast(osm("populated_places", "place", ["town", "city"])[1]))
d_road = cached("d_road", lambda: edt(road_major)); d_river = cached("d_river", lambda: edt(river))
d_rail = cached("d_rail", lambda: edt(rail)); d_town = cached("d_town", lambda: edt(town))
caps = pd.read_csv(os.path.join(ROOT, "reserves_sanctuaries", "data", "provincial_capitals_1950s.csv"))
d_cap = cached("d_cap", lambda: edt(rast([shapely.Point(x, y) for x, y in zip(caps["lon"], caps["lat"])])))

# ---------------------------------------------------------------- tsetse belts (Davies 1977, digitised earlier in this repo)
tsetse = cached("tsetse", lambda: rast(gpd.read_file(os.path.join(W, "misc", "morsitans_belts.geojson")).geometry.buffer(0), touched=False))

# ---------------------------------------------------------------- settlements, schools, clinics (GRID3), night lights
def cellcount(x, y, wgt=None):
    r, c = rasterio.transform.rowcol(tr, np.asarray(x), np.asarray(y)); r = np.asarray(r); c = np.asarray(c)
    ok = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1]); g = np.zeros(shape, "float32")
    np.add.at(g, (r[ok], c[ok]), 1 if wgt is None else np.asarray(wgt)[ok]); return g
def settle():
    import pyogrio
    g = pyogrio.read_dataframe(glob.glob(os.path.join(W, "grid3", "GRID3_NGA_settlement_extents*.gpkg"))[0], columns=["building_count", "type"])
    p = g.geometry.representative_point()
    return np.stack([cellcount(p.x, p.y), cellcount(p.x, p.y, g["building_count"].fillna(0).values)])
sett_n, sett_bld = cached("settle", settle)
def health():
    g = gpd.read_file(os.path.join(W, "grid3", "grid3_nga_health_facility_v4.gpkg"), columns=["functional", "facility_ownership"])
    return cellcount(g.geometry.x, g.geometry.y)
clinics = cached("clinics", health)
def schools():
    import pyogrio
    g = pyogrio.read_dataframe(os.path.join(W, "grid3", "edu", "NGA_Education.shp"), columns=[])
    g = g[~g.geometry.is_empty & g.geometry.notna()]
    return cellcount(g.geometry.x, g.geometry.y)
school = cached("schools", schools)
def ntl(y):
    with rasterio.open(os.path.join(W, "ntl", f"nppviirs_like_V2_{y}.tif")) as s:
        w = from_bounds(left - 0.1, bottom - 0.1, right + 0.1, top + 0.1, s.transform).round_offsets().round_lengths()
        a = s.read(1, window=w).astype("float32"); t2 = s.window_transform(w)
    a[(a < 0) | (a > 1e6)] = 0
    return to_grid(a, t2, Resampling.average)
ntl12 = cached("ntl2012", lambda: ntl(2012)); ntl20 = cached("ntl2020", lambda: ntl(2020))

# ---------------------------------------------------------------- classify complexes by canopy today; woodland comparison patches
lab_idx = np.arange(1, int(cx["cid"].max()) + 1)
strict_id = features.rasterize(zip(order.geometry, order["cid"]), out_shape=shape, transform=tr, fill=0, all_touched=False, dtype="int32")
def zmean(a): return ndimage.mean(np.nan_to_num(a), strict_id, index=lab_idx)
cx = cx.set_index("cid")
cx["cells"] = ndimage.sum(np.ones(shape), strict_id, index=lab_idx)
for nm, a in (("tc2000", tc2000), ("loss_share", loss), ("wood2020", wc_wood), ("crop2020", wc_crop), ("pop2010_km2", pop[2010] / (DY * DX)), ("rugged", rugged)):
    cx[nm] = zmean(a)
northbig = cx[cx["large"] & (cx["zone"] != "S")]
northbig = northbig.assign(conv=northbig["crop2020"])
q1, q2 = northbig["conv"].quantile([1 / 3, 2 / 3])
cx["canopy_class"] = ""
cx.loc[northbig.index, "canopy_class"] = np.where(northbig["conv"] >= q2, "lost", np.where(northbig["conv"] <= q1, "intact", "middle"))
print("canopy class cut points (cropland share 2020):", round(q1, 3), round(q2, 3), cx["canopy_class"].value_counts().to_dict(), flush=True)
cx = cx.reset_index()
d_lost = edt(np.isin(res_id, list(cx.loc[cx["canopy_class"] == "lost", "cid"])))
d_intact = edt(np.isin(res_id, list(cx.loc[cx["canopy_class"] == "intact", "cid"])))
d_mid = edt(np.isin(res_id, list(cx.loc[cx["canopy_class"] == "middle", "cid"])))
in_lost = np.isin(res_id, list(cx.loc[cx["canopy_class"] == "lost", "cid"])); in_intact = np.isin(res_id, list(cx.loc[cx["canopy_class"] == "intact", "cid"]))

tcs = ndimage.uniform_filter(np.nan_to_num(tc2000), size=3, mode="nearest")
thr = {}
wood_patch = np.zeros(shape, bool)
for z, zc in zcode.items():
    m = (zone == zc) & in_big_strict
    thr[z] = float(np.median(tcs[m])) if m.sum() else np.nan
    wood_patch |= (zone == zc) & land & (d_any >= 2.0) & (tcs >= thr[z])
labp, n = ndimage.label(wood_patch, structure=np.ones((3, 3)))
sizes = ndimage.sum(wood_patch, labp, index=np.arange(1, n + 1)) * DY * DX
keep = np.where(sizes >= 100)[0] + 1
in_wood = np.isin(labp, keep); wood_id = np.where(in_wood, labp, 0)
d_wood, near_wood = dist_and_nearest(in_wood, wood_id)
print("canopy thresholds by zone", {k: round(v, 1) for k, v in thr.items()}, "| woodland patches of 100 sq km+:", len(keep), flush=True)
wp = pd.DataFrame({"patch": keep, "area_km2": sizes[keep - 1], "tc2000": ndimage.mean(np.nan_to_num(tc2000), labp, index=keep),
                   "wood2020": ndimage.mean(wc_wood, labp, index=keep), "zone": [int(np.bincount(zone[labp == k].astype(int)).argmax()) for k in keep]})
wp.to_csv(os.path.join(W, "woodland_patches.csv"), index=False)
cx.drop(columns="geometry").to_csv(os.path.join(W, "reserve_complexes.csv"), index=False)
cx[["cid", "geometry"]].to_file(os.path.join(W, "reserve_complexes.gpkg"), driver="GPKG")

# ---------------------------------------------------------------- events
ac = pd.read_csv(os.path.join(W, "acled", "nigeria.csv"), low_memory=False, encoding="utf-8-sig")
ac = ac[ac["disorder_type"].str.contains("Political violence", na=False) & ac["year"].between(2010, 2025)].copy()
ab = pd.read_csv(os.path.join(W, "misc", "abd_events.csv"), usecols=["acled_id", "abduction", "perp"])
ac = ac.merge(ab, left_on="event_id_cnty", right_on="acled_id", how="left")
ac["abd"] = ac["abduction"].eq("Y") | (ac["abduction"].isna() & ac["sub_event_type"].eq("Abduction/forced disappearance"))
r, c = rasterio.transform.rowcol(tr, ac["longitude"].values, ac["latitude"].values); r = np.asarray(r); c = np.asarray(c)
ok = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1]); ac = ac[ok].copy(); ac["r"] = r[ok]; ac["c"] = c[ok]
ac = ac[st[ac["r"], ac["c"]] > 0]
a = ac["actor1"].fillna("") + " | " + ac["actor2"].fillna("")
ac["jihadist"] = a.str.contains("Boko Haram|Islamic State|ISWAP|JAS|Ansaru|Lakurawa", case=False)
ac["bandit"] = (~ac["jihadist"]) & (a.str.contains("Militia|Bandit|Unidentified Armed Group", case=False))
ev = ac[["event_id_cnty", "year", "geo_precision", "fatalities", "abd", "jihadist", "bandit", "event_type", "r", "c"]].copy()
ev["br"] = ev["r"] // B; ev["bc"] = ev["c"] // B
ev.to_parquet(os.path.join(W, "events.parquet"))
print("events placed", len(ev), "precision", ev["geo_precision"].value_counts().to_dict(), "abductions", int(ev["abd"].sum()), flush=True)

# ---------------------------------------------------------------- 1 km stack and boundary cells
L = dict(land=land, st=st, lga=lga, zone=zone, pop2000=pop[2000], pop2010=pop[2010], pop2020=pop[2020], res_id=res_id, in_any=in_any, in_big=in_big,
         in_big_strict=in_big_strict, d_big=d_big, near_big=near_big, d_any=d_any, near_any=near_any, sd_big=sd_big, edge_long=edge_long, edge_all=edge_all,
         tc2000=tc2000, tc30=tc30, loss=loss, wc_wood=wc_wood, wc_tree=wc_tree, wc_crop=wc_crop, wc_built=wc_built, elev=elev, rugged=rugged, rain=rain,
         hyde1900=hyde1900, hyde1950=hyde1950, road_major=road_major, road_any=road_any, d_road=d_road, d_river=d_river, d_rail=d_rail, d_town=d_town,
         d_cap=d_cap, d_border=d_border, d_stateb=d_stateb, tsetse=tsetse, sett_n=sett_n, sett_bld=sett_bld, clinics=clinics, school=school,
         ntl12=ntl12, ntl20=ntl20, in_wood=in_wood, d_wood=d_wood, near_wood=near_wood, d_lost=d_lost, d_intact=d_intact, d_mid=d_mid,
         in_lost=in_lost, in_intact=in_intact, river=river, stream=stream)
np.savez(os.path.join(W, "layers_1km.npz"), **L)

# 1 km cells within 10 km of the boundary of a large complex, with the kind of boundary segment nearest to them
bmask = edge_all
_, idx = ndimage.distance_transform_edt(~bmask, sampling=(DY, DX), return_indices=True)
nr, nc = idx[0], idx[1]
near_long = edge_long[nr, nc]
near_riv = ndimage.maximum_filter(stream.astype("uint8"), size=3)[nr, nc].astype(bool)      # boundary cell within about 1 km of a river or stream
near_rd = ndimage.maximum_filter(road_major.astype("uint8"), size=3)[nr, nc].astype(bool)
sel = land & (np.abs(sd_big) <= 10) & (st > 0)
rr, cc = np.where(sel)
bc = pd.DataFrame({"r": rr, "c": cc})
for k in ("st", "lga", "zone", "pop2010", "pop2020", "sd_big", "tc2000", "tc30", "loss", "wc_wood", "wc_crop", "elev", "rugged", "rain", "hyde1900", "hyde1950",
          "road_major", "road_any", "d_road", "d_river", "d_rail", "d_cap", "d_town", "d_border", "tsetse", "sett_n", "sett_bld", "clinics", "school", "ntl12", "ntl20"):
    bc[k] = np.asarray(L[k])[rr, cc]
bc["cid"] = np.where(in_big_strict[rr, cc], strict_id[rr, cc], near_big[rr, cc])
bc["seg_long"] = near_long[rr, cc]; bc["seg_river"] = near_riv[rr, cc]; bc["seg_road"] = near_rd[rr, cc]
bc.to_parquet(os.path.join(W, "boundary_cells.parquet"))

# ---------------------------------------------------------------- 5 km blocks
H, Wd = (shape[0] // B) * B, (shape[1] // B) * B
def blk(a, how="mean"):
    x = np.asarray(a, "float32")[:H, :Wd].reshape(H // B, B, Wd // B, B)
    return (x.sum((1, 3)) if how == "sum" else np.nanmean(x, axis=(1, 3))).ravel()
ctr = (slice(B // 2, H, B), slice(B // 2, Wd, B))
def mid(a): return np.asarray(a)[ctr].ravel()
br, bcx = np.meshgrid(np.arange(H // B), np.arange(Wd // B), indexing="ij")
df = pd.DataFrame({"br": br.ravel(), "bc": bcx.ravel(), "st": mid(st), "lga": mid(lga), "zone": mid(zone), "land": blk(land),
                   "lon": tr.c + (bcx.ravel() * B + B / 2) * tr.a, "lat": tr.f + (br.ravel() * B + B / 2) * tr.e})
for k in ("pop2000", "pop2010", "pop2020", "sett_n", "sett_bld", "clinics", "school"):
    df[k] = blk(L[k], "sum")
for k in ("in_any", "in_big", "in_wood", "in_lost", "in_intact", "d_big", "d_any", "d_wood", "d_lost", "d_intact", "d_mid", "tc2000", "tc30", "loss", "wc_wood", "wc_tree",
          "wc_crop", "wc_built", "elev", "rugged", "rain", "hyde1900", "hyde1950", "road_major", "road_any", "d_road", "d_river", "d_rail", "d_town", "d_cap",
          "d_border", "d_stateb", "tsetse", "ntl12", "ntl20"):
    df[k] = blk(L[k])
df["near_big"] = mid(near_big); df["near_any"] = mid(near_any); df["near_wood"] = mid(near_wood)
k25 = int(round(25 / DY)); df["pop25"] = mid(ndimage.uniform_filter(pop[2010], size=2 * k25 + 1, mode="constant") * (2 * k25 + 1) ** 2)
df = df[(df["st"] > 0) & (df["land"] > 0.5)].reset_index(drop=True)
df.to_parquet(os.path.join(W, "blocks.parquet"))
print("blocks", len(df), "north", int((df["zone"] > 0).sum()), flush=True)
