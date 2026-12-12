"""Forest reserves and banditry: descriptive first look. Nothing here is a causal estimate.

Question: is violence in the bandit states concentrated near state-protected forest, once the
thin population there is allowed for, and did that pattern appear only when banditry rose?

Fixed before any result was seen:
  reserves  WDPCA polygons for Nigeria designated Forest Reserve, Game Reserve, National Park,
            Strict Nature Reserve or Wildlife Sanctuary. "Large" = 100 sq km or more.
  bands     distance from a 1 km cell to the nearest reserve: inside, 0-5, 5-10, 10-20, 20-40, 40+ km
  states    bandit states = Zamfara, Katsina, Sokoto, Kebbi, Kaduna, Niger; and the whole country
  events    ACLED political violence; all, violence against civilians, abductions
  periods   2010-2017 and 2018-2025
  check     events with geo_precision 1 only

Usage: python -I 01_first_look.py <wdpca polygons geojson> <acled csv> <admin1 shapefile>
Inputs are not stored in the repo (WDPCA licence does not allow redistribution; ACLED likewise).
Population: WorldPop 2015, 1 km (highway_kidnappings/data/raw/worldpop).
Writes output/first_look.txt and data/derived/band_table.csv (band totals only).
"""
import os, sys, io
import numpy as np, pandas as pd, geopandas as gpd, rasterio
from rasterio import features
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); ROOT = os.path.dirname(PROJ)
wd_path, acled_path, adm_path = sys.argv[1:4]
POP = os.path.join(ROOT, "highway_kidnappings", "data", "raw", "worldpop", "nga_ppp_2015_1km_Aggregated.tif")
KEEP = {"Forest Reserve", "Game Reserve", "National Park", "Strict Nature Reserve", "Wildlife Sanctuary"}
BANDIT = ["Zamfara", "Katsina", "Sokoto", "Kebbi", "Kaduna", "Niger"]
EDGES = [0, 5, 10, 20, 40]; LABELS = ["inside", "0-5 km", "5-10 km", "10-20 km", "20-40 km", "40+ km"]
out = io.StringIO()
def P(*a): print(*a); print(*a, file=out)

with rasterio.open(POP) as src:
    pop = src.read(1).astype("float64"); tr = src.transform; shape = pop.shape; nodata = src.nodata
land = pop != nodata if nodata is not None else pop >= 0
pop[~land] = 0
dy = abs(tr.e) * 110.57; dx = tr.a * 111.32 * np.cos(np.deg2rad(9.5))

wd = gpd.read_file(wd_path)
wd = wd[wd["desig_eng"].isin(KEEP)].copy()
wd["geometry"] = wd.geometry.buffer(0)
P("FOREST RESERVES AND BANDITRY: FIRST LOOK (descriptive)")
P(f"Reserves kept: {len(wd)}; by type: {wd['desig_eng'].value_counts().to_dict()}")
P(f"  total mapped area {wd['gis_area'].sum():,.0f} sq km; 100 sq km or more: {(wd['gis_area']>=100).sum()} reserves, "
  f"{wd.loc[wd['gis_area']>=100,'gis_area'].sum():,.0f} sq km")
P(f"  with a designation year in the database: {(wd['status_yr']>0).sum()} of {len(wd)}")

adm = gpd.read_file(adm_path)
namecol = [c for c in adm.columns if c.lower() in ("adm1_en", "adm1_name", "admin1name", "name_1")][0]
adm = adm.reset_index(drop=True); adm["code"] = adm.index + 1
st = features.rasterize(zip(adm.geometry, adm["code"]), out_shape=shape, transform=tr, fill=0, dtype="int16")
code = dict(zip(adm[namecol], adm["code"]))
bandit_codes = [code[s] for s in BANDIT]

def dist_km(g):
    inside = features.rasterize(((geom, 1) for geom in g.geometry), out_shape=shape, transform=tr, fill=0,
                                all_touched=True, dtype="uint8").astype(bool)
    return ndimage.distance_transform_edt(~inside, sampling=(dy, dx)), inside

def band(d, inside):
    b = np.digitize(d, EDGES, right=True)          # 0 only where d == 0
    b = np.where(inside, 0, np.maximum(b, 1))
    return b

ac = pd.read_csv(acled_path, low_memory=False, encoding="utf-8-sig")
ac = ac[(ac["disorder_type"].str.contains("Political violence", na=False)) & ac["year"].between(2010, 2025)].copy()
rows, cols = rasterio.transform.rowcol(tr, ac["longitude"].values, ac["latitude"].values)
rows = np.asarray(rows); cols = np.asarray(cols)
ok = (rows >= 0) & (rows < shape[0]) & (cols >= 0) & (cols < shape[1])
ac = ac[ok].copy(); ac["r"] = rows[ok]; ac["c"] = cols[ok]
ac["st"] = st[ac["r"], ac["c"]]
ac["period"] = np.where(ac["year"] <= 2017, "2010-17", "2018-25")
ac["vac"] = ac["event_type"].eq("Violence against civilians")
ac["abd"] = ac["sub_event_type"].eq("Abduction/forced disappearance")
P(f"ACLED political violence 2010-2025 placed on the grid: {len(ac):,}; in the six bandit states: {ac['st'].isin(bandit_codes).sum():,}")

tables = []
def table(title, d, inside, cellmask, evmask, tag):
    b = band(d, inside)
    ev = ac[evmask].copy(); ev["band"] = b[ev["r"], ev["c"]]
    area = np.array([(cellmask & (b == k)).sum() * dy * dx for k in range(6)])
    popb = np.array([pop[cellmask & (b == k)].sum() for k in range(6)])
    P("\n" + title)
    P(f"{'band':9s} {'land %':>7s} {'pop %':>7s} | " + " | ".join(f"{p+' '+m:>22s}" for p in ("2010-17", "2018-25") for m in ("events % (per 100k)",)) +
      " | abductions 2018-25 % (per 100k) | fatalities 2018-25 %")
    for k in range(6):
        cells = [f"{LABELS[k]:9s} {100*area[k]/area.sum():7.1f} {100*popb[k]/popb.sum():7.1f}"]
        rec = dict(table=tag, band=LABELS[k], land_share=area[k]/area.sum(), pop_share=popb[k]/popb.sum())
        for p in ("2010-17", "2018-25"):
            e = ev[ev["period"] == p]; n = (e["band"] == k).sum()
            cells.append(f"{100*n/max(len(e),1):9.1f} ({1e5*n/max(popb[k],1):7.1f})   ")
            rec[f"events_{p}"] = int(n)
        e = ev[(ev["period"] == "2018-25")]
        na = (e["abd"] & (e["band"] == k)).sum(); nat = e["abd"].sum()
        f_ = e.loc[e["band"] == k, "fatalities"].sum(); ft = e["fatalities"].sum()
        cells.append(f"{100*na/max(nat,1):12.1f} ({1e5*na/max(popb[k],1):7.1f})        ")
        cells.append(f"{100*f_/max(ft,1):10.1f}")
        rec.update(abductions_2018_25=int(na), fatalities_2018_25=int(f_), pop=float(popb[k]), area_km2=float(area[k]))
        tables.append(rec); P(" | ".join(cells))
    n1, n2 = (ev["period"] == "2010-17").sum(), (ev["period"] == "2018-25").sum()
    P(f"  events: {n1:,} in 2010-17, {n2:,} in 2018-25; abductions 2018-25: {int(ev.loc[ev['period']=='2018-25','abd'].sum()):,}")
    near = area[:3].sum() / area.sum(), popb[:3].sum() / popb.sum()
    for p in ("2010-17", "2018-25"):
        e = ev[ev["period"] == p]; s = (e["band"] <= 2).mean() if len(e) else float("nan")
        P(f"  within 10 km of a reserve (or inside): land {100*near[0]:.1f}%, population {100*near[1]:.1f}%, events {p} {100*s:.1f}%")

d_all, in_all = dist_km(wd); big = wd[wd["gis_area"] >= 100]; d_big, in_big = dist_km(big)
bm = land & np.isin(st, bandit_codes); nm = land & (st > 0)
eb = ac["st"].isin(bandit_codes); en = ac["st"] > 0
table("A. Six bandit states, all reserves", d_all, in_all, bm, eb, "A")
table("B. Six bandit states, reserves of 100 sq km or more", d_big, in_big, bm, eb, "B")
table("C. Six bandit states, large reserves, events located precisely (geo_precision 1)", d_big, in_big, bm, eb & ac["geo_precision"].eq(1), "C")
table("D. Whole country, large reserves", d_big, in_big, nm, en, "D")
table("E. Whole country outside the six states, large reserves", d_big, in_big, nm & ~bm, en & ~eb, "E")

P("\nNotes: events are placed where ACLED puts them, usually the nearest named settlement, so events in the bush are")
P("pulled toward towns. Population is 2015 and people have since left the worst areas. Rates per 100,000 are over")
P("the whole period. Reserve boundaries are the simplified shapes the database serves.")
os.makedirs(os.path.join(PROJ, "data", "derived"), exist_ok=True)
pd.DataFrame(tables).to_csv(os.path.join(PROJ, "data", "derived", "band_table.csv"), index=False)
open(os.path.join(PROJ, "output", "first_look.txt"), "w").write(out.getvalue())
