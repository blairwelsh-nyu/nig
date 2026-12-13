"""LGA-by-month outcome panel for Kaduna and for border LGAs of neighbouring states.

Run from kaduna_chiefs/:  python -I code/01_build_panel.py
Inputs (none are committed here):
  ../nigeria.csv.zip                      ACLED export at the repo root (to 6 Dec 2025)
  highway_kidnappings abduction coding    read from branch claude/sleepy-pasteur-g7ivtc with git show
  data/raw/nga_admin2.geojson             HDX COD-AB Nigeria (downloaded below if missing)
Writes data/derived/lga_month_panel.csv and data/derived/lga_units.csv (counts only, no event text).
"""
import io, os, subprocess, sys, zipfile, urllib.request
import numpy as np, pandas as pd, geopandas as gpd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DER = os.path.join(HERE, "data", "raw"), os.path.join(HERE, "data", "derived")
HDX = ("https://data.humdata.org/dataset/81ac1d38-f603-4a98-804d-325c658599a3/resource/"
       "f585538a-34c4-4f75-8f4c-4e7f6dd32dca/download/nga_admin_boundaries.geojson.zip")
BRANCH = "origin/claude/sleepy-pasteur-g7ivtc"
NEIGHBOURS = ["Katsina", "Zamfara", "Niger", "Plateau", "Nasarawa", "Kano"]

os.makedirs(RAW, exist_ok=True); os.makedirs(DER, exist_ok=True)
adm2_path = os.path.join(RAW, "nga_admin2.geojson")
if not os.path.exists(adm2_path):
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(HDX, timeout=180).read()))
    for n in ("nga_admin2.geojson", "nga_admin3.geojson"):
        z.extract(n, RAW)

# ---- units: 23 Kaduna LGAs plus LGAs of the six named states that touch Kaduna
g = gpd.read_file(adm2_path)[["adm2_pcode", "adm2_name", "adm1_name", "area_sqkm", "geometry"]]
kad = g[g.adm1_name == "Kaduna"]
kad_shape = kad.to_crs(32632).union_all().buffer(500)          # 500 m tolerance for slivers
nb = g[g.adm1_name.isin(NEIGHBOURS)]
nb = nb[nb.to_crs(32632).intersects(kad_shape)]
units = pd.concat([kad.assign(group="Kaduna"), nb.assign(group="border")])
units[["adm2_pcode", "adm2_name", "adm1_name", "group", "area_sqkm"]].to_csv(
    os.path.join(DER, "lga_units.csv"), index=False)

# ---- events
with zipfile.ZipFile(os.path.join(HERE, "..", "nigeria.csv.zip")) as z:
    a = pd.read_csv(z.open("nigeria.csv"), low_memory=False)
a["date"] = pd.to_datetime(a.event_date)
a = a[(a.date >= "2010-01-01")]
n_all = len(a)
n_kad_all = (a.admin1 == "Kaduna").sum()
a = a[a.geo_precision.isin([1, 2])]                              # 3 = located only to a wider region
n_prec = len(a)
pts = gpd.GeoDataFrame(a, geometry=gpd.points_from_xy(a.longitude, a.latitude), crs=4326)
pts = gpd.sjoin(pts, units[["adm2_pcode", "geometry"]], predicate="within", how="inner")

abd = subprocess.run(["git", "show", f"{BRANCH}:highway_kidnappings/data/derived/acled_abductions_classified.csv"],
                     capture_output=True, cwd=HERE).stdout
abd_ids = set()
if abd:
    ab = pd.read_csv(io.BytesIO(abd), low_memory=False)
    abd_ids = set(ab[ab.exclusion != "rescue_or_hideout"].event_id_cnty)
else:
    print("abduction coding not found on", BRANCH, "- using ACLED sub-event type only", file=sys.stderr)

txt = (pts.actor1.fillna("") + " | " + pts.assoc_actor_1.fillna("") + " | " + pts.actor2.fillna("") + " | "
       + pts.assoc_actor_2.fillna(""))
violent = pts.event_type.isin(["Battles", "Explosions/Remote violence", "Violence against civilians"]) | \
          (pts.sub_event_type == "Mob violence")
pts["violent"] = violent.astype(int)
pts["fatalities_v"] = np.where(violent, pts.fatalities, 0)
pts["abduction"] = ((pts.sub_event_type == "Abduction/forced disappearance") |
                    pts.event_id_cnty.isin(abd_ids)).astype(int)
# communal / farmer-herder: an ethnic or pastoralist militia is a named party
pts["communal"] = (violent & txt.str.contains(r"Ethnic Militia|Pastoralists|Farmers \(|Ethnic Group", regex=True)).astype(int)
# banditry: ACLED's "<State> Communal Militia" label, an unidentified armed group, or "bandit" in the note
pts["bandit"] = (violent & (txt.str.contains(r"(?:Kaduna|Zamfara|Katsina|Niger|Kano|Sokoto|Kebbi|Plateau|Nasarawa) Communal Militia")
                            | pts.notes.fillna("").str.contains("bandit", case=False))).astype(int)
pts["protest"] = (pts.event_type == "Protests").astype(int)
pts["month"] = pts.date.dt.to_period("M").astype(str)

cols = ["violent", "fatalities_v", "abduction", "communal", "bandit", "protest"]
agg = pts.groupby(["adm2_pcode", "month"])[cols].sum().reset_index()
months = pd.period_range("2010-01", "2025-11", freq="M").astype(str)
full = pd.MultiIndex.from_product([units.adm2_pcode, months], names=["adm2_pcode", "month"]).to_frame(index=False)
panel = full.merge(agg, how="left").fillna(0)
panel[cols] = panel[cols].astype(int)
panel = panel.merge(units[["adm2_pcode", "adm2_name", "adm1_name", "group"]])
panel.to_csv(os.path.join(DER, "lga_month_panel.csv"), index=False)

k = a[a.admin1 == "Kaduna"]
print(f"ACLED rows 2010 on: {n_all}; kept with geo_precision 1 or 2: {n_prec}")
print(f"Kaduna rows 2010 on: {n_kad_all}; kept: {len(k)}")
print("units:", units.group.value_counts().to_dict())
print("border LGAs:", ", ".join(sorted(nb.adm1_name + ":" + nb.adm2_name)))
print(panel.groupby("group")[cols].sum())
