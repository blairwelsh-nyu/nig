"""Tsetse: do dry years in the herding zone raise clashes more where the fly barrier was removed?

The idea (after McGuirk and Nunn, Review of Economic Studies 2025): herders based in the dry far
north move south after a poor wet season. The fly belts used to stop cattle. If the campaign opened
land, a northern drought should raise farmer-herder clashes more in belts that were cleared (or
faded) than in belts still infested in 1980. Place and year fixed effects take out everything fixed
about a place and everything common to a year.

Rules fixed before looking at any result:
  herder-year t     = November of year t to October of year t+1 (the dry season and the planting
                      season that follow the wet season of year t)
  wet-season rain   = May-October rainfall of year t per LGA (CHIRPS, from the WFP dekadal file),
                      as a z-score over 1981-2025
  herding zone      = LGAs at or north of 12N that were never in a fly belt
  drought for LGA i = minus the mean wet-season z-score of herding-zone LGAs within 1.5 degrees of
                      longitude of i (cattle move mostly north-south); positive = drier
  destination LGAs  = north of 7.3N and not in the herding zone
  belt class        = Bourn's (cleared by the programme / faded without spraying / still there in
                      1980 / never in a belt), at least 30% of the LGA's land, as in script 06;
                      'open' = cleared or faded
  outcomes          = Nigeria Watch events tagged 'cattle grazing' (herder-years 2006-2025; an event
                      naming several LGAs counts once in each); ACLED events with a herder actor and
                      farmers, farmland, crops or grazing in the note, any herder-actor event, and
                      violent events with no herder actor (herder-years 1999-2023)
Limits: the herding zone stops at the Nigerian border (no Niger); one drought series per longitude
band, so the effective number of independent shocks is small; ACLED coverage grows a lot over time.

Inputs outside the repo: the Nigeria Watch details csv (not republished), the WFP rainfall csv
(158 MB, see data/raw/wfp_rainfall/SOURCE.txt), the OCHA admin-2 boundaries (same note).

Run:  python -I scripts/10_drought_and_fly_barrier.py <NW details csv> <WFP rainfall csv> <OCHA nga_admin2.shp>
"""
import io
import os
import re
import sys
import warnings
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
from rapidfuzz import fuzz, process

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
NW, RAIN, COD = sys.argv[1], sys.argv[2], sys.argv[3]
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


def norm(s):
    s = re.sub(r"\(.*?\)", " ", str(s or "").lower())
    s = s.replace("federal capital territory", "fct").replace("abuja", "fct")
    return re.sub(r"[^a-z]", "", s)


z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
g["s"], g["l"] = g.NAME_1.map(norm), g.NAME_2.map(norm)
g.loc[g.s == "federalcapitalterritory", "s"] = "fct"
states = sorted(g.s.unique())
d = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_other_outcomes.csv"))

# ---------------------------------------------------------------- share of each LGA's land in each belt class
cls = gpd.read_file(os.path.join(HERE, "data", "derived", "bourn1983_belt_classes.geojson")).to_crs(32632)
cls["geometry"] = cls.buffer(0)
key = [c for c in cls.columns if c != "geometry"][0]
gm = g.to_crs(32632)
gm["geometry"] = gm.buffer(0)
for c in ["cleared", "vanished", "extant"]:
    u = cls[cls[key].astype(str).str.contains(c)].union_all()
    d = d.merge(pd.DataFrame({"GID_2": g.GID_2, "sh_" + c: (gm.intersection(u).area / gm.area).values}), on="GID_2")

# ---------------------------------------------------------------- rainfall: wet season per LGA and year
rain_csv = os.path.join(HERE, "data", "derived", "lga_wet_season_rain_1981_2026.csv")
if os.path.exists(rain_csv):
    r = pd.read_csv(rain_csv)
else:
    w = pd.read_csv(RAIN, skiprows=[1], usecols=["date", "adm_level", "PCODE", "rfh"], low_memory=False)
    w = w[w.adm_level == 2].copy()
    w["date"] = pd.to_datetime(w.date)
    w["year"], w["month"] = w.date.dt.year, w.date.dt.month
    w = w[w.month.between(5, 10)].groupby(["PCODE", "year"]).agg(wet_mm=("rfh", "sum"), n=("rfh", "size")).reset_index()
    w = w[w.n == 18]                                               # all 18 dekads of May-October present
    cod = gpd.read_file(COD)[["adm2_pcode", "geometry"]].to_crs(32632)
    have = cod[cod.adm2_pcode.isin(w.PCODE.unique())]
    pts = gpd.GeoDataFrame(g[["GID_2"]], geometry=gm.representative_point(), crs=32632)
    link = gpd.sjoin_nearest(pts, have, how="left")[["GID_2", "adm2_pcode"]].drop_duplicates("GID_2")
    r = link.merge(w, left_on="adm2_pcode", right_on="PCODE")[["GID_2", "year", "wet_mm"]]
    r.round(1).to_csv(rain_csv, index=False)
r = r[r.year <= 2025].copy()
r["z"] = r.groupby("GID_2").wet_mm.transform(lambda s: (s - s.mean()) / s.std())
r = r.merge(d[["GID_2", "lat", "lon", "bourn_class"]], on="GID_2")
src = r[(r.lat >= 12) & (r.bourn_class == "none")]
years = sorted(r.year.unique())
D = {}
for gid, lon in d[["GID_2", "lon"]].itertuples(index=False):
    s = src[(src.lon - lon).abs() <= 1.5]
    if s.GID_2.nunique() < 3:
        s = src[(src.lon - lon).abs() <= 3]
    D[gid] = -s.groupby("year").z.mean()
D = pd.concat(D, names=["GID_2", "year"]).rename("drought").reset_index()
nat = (-src.groupby("year").z.mean()).rename("drought_nat").reset_index()

# ---------------------------------------------------------------- outcomes by LGA and herder-year
e = pd.read_csv(NW)
e = e[e["Causes of violence"].fillna("").str.contains("cattle grazing")].copy()
dt = pd.to_datetime(e["Start date"], errors="coerce")
e["hy"] = np.where(dt.dt.month >= 11, dt.dt.year, dt.dt.year - 1)
e["state"] = e.Title.fillna("").str.rsplit(",", n=1).str[-1].map(norm)


def fix(s):
    if s in states or not s:
        return s if s in states else ""
    m = process.extractOne(s, states, scorer=fuzz.ratio)
    return m[0] if m and m[1] >= 80 else ""


e["state"] = e.state.map(fix)
rows = []
for _, q in e.iterrows():
    hits = set()
    for p in [p for p in re.split(r"[,;/]| and ", str(q.LGA) if pd.notna(q.LGA) else "") if norm(p)]:
        st = norm(re.findall(r"\((.*?)\)", p)[0]) if re.findall(r"\((.*?)\)", p) else q.state
        cand = g[g.s == st] if st in states else g
        m = process.extractOne(norm(p), cand.l.tolist(), scorer=fuzz.ratio)
        if m and m[1] >= 80:
            hits.add(cand.GID_2.iloc[m[2]])
    rows += [{"GID_2": h, "hy": q.hy} for h in hits]
nw = pd.DataFrame(rows).groupby(["GID_2", "hy"]).size().rename("nw").reset_index()

a = pd.read_csv(os.path.join(ROOT, "nigeria_acled.csv"), low_memory=False)
dt = pd.to_datetime(a.event_date)
a["hy"] = np.where(dt.dt.month >= 11, dt.dt.year, dt.dt.year - 1)
actors = (a.actor1.fillna("") + "|" + a.actor2.fillna("") + "|" + a.assoc_actor_1.fillna("") + "|" + a.assoc_actor_2.fillna("")).str.lower()
notes = a.notes.fillna("").str.lower()
herd = actors.str.contains("fulani|pastoralist|herder")
violent = a.event_type.isin(["Battles", "Explosions/Remote violence", "Violence against civilians", "Riots"])
ev = gpd.GeoDataFrame({"hy": a.hy.values, "fh": (herd & notes.str.contains(r"farmer|farmland|farm land|crops?\b|graz")).values,
                       "herder_any": herd.values, "no_herder": (violent & ~herd).values},
                      geometry=gpd.points_from_xy(a.longitude, a.latitude), crs=4326)
j = gpd.sjoin(ev, g[["GID_2", "geometry"]], predicate="within")
ac = j.groupby(["GID_2", "hy"])[["fh", "herder_any", "no_herder"]].sum().reset_index()

# ---------------------------------------------------------------- panel
dest = d[(d.lat >= 7.3) & ~((d.lat >= 12) & (d.bourn_class == "none"))].copy()
p = dest[["GID_2", "NAME_1", "bourn_class", "pop", "lpop", "sh_cleared", "sh_vanished", "sh_extant", "lat"]].merge(pd.DataFrame({"hy": range(1999, 2026)}), how="cross")
p = p.merge(D.rename(columns={"year": "hy"}), on=["GID_2", "hy"]).merge(nat.rename(columns={"year": "hy"}), on="hy")
p = p.merge(D.assign(hy=D.year - 1).rename(columns={"drought": "drought_lead"})[["GID_2", "hy", "drought_lead"]], on=["GID_2", "hy"], how="left")
p = p.merge(r[["GID_2", "year", "z"]].rename(columns={"year": "hy", "z": "own_z"}), on=["GID_2", "hy"], how="left")
p = p.merge(nw, on=["GID_2", "hy"], how="left").merge(ac, on=["GID_2", "hy"], how="left").fillna({"nw": 0, "fh": 0, "herder_any": 0, "no_herder": 0})
for c in ["cleared", "vanished", "extant"]:
    p["c_" + c] = (p.bourn_class == c).astype(int)
    p["d_" + c] = p.drought * p["c_" + c]
    p["ds_" + c] = p.drought * p["sh_" + c]
    p["lead_" + c] = p.drought_lead * p["c_" + c]
p["c_open"] = p.c_cleared + p.c_vanished
p["d_open"] = p.drought * p.c_open
p["sy"] = p.NAME_1 + "_" + p.hy.astype(str)
P = {"nw": p[p.hy.between(2006, 2025)].copy(), "fh": p[p.hy.between(1999, 2023)].copy()}
P["herder_any"] = P["no_herder"] = P["fh"]
LAB = {"nw": "Nigeria Watch cattle-grazing events, herder-years 2006-2025", "fh": "ACLED farmer-herder events (herder actor + farm words), 1999-2023",
       "herder_any": "ACLED any herder-actor event, 1999-2023", "no_herder": "ACLED violent events with no herder actor, 1999-2023 (should not respond)"}

say("TSETSE: DROUGHT IN THE HERDING ZONE x WHETHER THE FLY BARRIER WAS REMOVED")
say(f"Herding zone: {src.GID_2.nunique()} LGAs at or north of 12N never in a belt. Destination LGAs: {dest.GID_2.nunique()} "
    f"(cleared {int((dest.bourn_class == 'cleared').sum())}, faded {int((dest.bourn_class == 'vanished').sum())}, still there in 1980 {int((dest.bourn_class == 'extant').sum())}, never in a belt {int((dest.bourn_class == 'none').sum())})")
say(f"Drought index (minus the mean wet-season z-score in the herding zone, whole zone), by year: "
    + ", ".join(f"{int(y)} {v:+.1f}" for y, v in nat[nat.year >= 1999].itertuples(index=False)))
q = p[p.hy.between(2006, 2025)]
say(f"Spread of the drought index across longitude bands within a year (standard deviation): {q.groupby('hy').drought.std().mean():.2f}; over years within a band: {q.groupby('GID_2').drought.std().mean():.2f}")

say("\n1. RAW RATES: events per 100,000 people per year, after the driest third of herding-zone wet seasons and after the rest")
for k in ["nw", "fh"]:
    q = P[k]
    cut = q.groupby("hy").drought_nat.first().quantile(2 / 3)
    say(f"  {LAB[k]}")
    for c, lab in [("cleared", "cleared by programme"), ("vanished", "faded, no spraying  "), ("extant", "still there in 1980 "), ("none", "never in a belt     ")]:
        s = q[q.bourn_class == c]
        dry, oth = s[s.drought_nat >= cut], s[s.drought_nat < cut]
        say(f"    {lab}  n={s.GID_2.nunique():>3}   after dry years {1e5 * dry[k].sum() / dry['pop'].sum():.3f}   other years {1e5 * oth[k].sum() / oth['pop'].sum():.3f}   events {int(s[k].sum())}")
    say(f"    dry herder-years: {', '.join(str(int(y)) for y in sorted(q[q.drought_nat >= cut].hy.unique()))}")


def co(m, k):
    return f"{m.coef()[k]:+.2f} ({m.se()[k]:.2f})"


say("\n2. REGRESSIONS (Poisson, LGA fixed effects, clustered by state; coefficient = change in log events per one standard deviation drier)")
for k in ["nw", "fh", "herder_any", "no_herder"]:
    q = P[k]
    say(f"  {LAB[k]}; events {int(q[k].sum())}")
    m = pf.fepois(f"{k} ~ drought | GID_2 + hy", data=q, vcov={"CRV1": "NAME_1"})
    say(f"    a. drought alone, year fixed effects:                 {co(m, 'drought')}   n={m._N}")
    m = pf.fepois(f"{k} ~ drought + d_cleared + d_vanished + d_extant | GID_2 + hy", data=q, vcov={"CRV1": "NAME_1"})
    say(f"    b. year fixed effects:         drought {co(m, 'drought')}   x cleared {co(m, 'd_cleared')}   x faded {co(m, 'd_vanished')}   x still there {co(m, 'd_extant')}   n={m._N}")
    m2 = pf.fepois(f"{k} ~ drought + d_cleared + d_vanished + d_extant | GID_2 + hy", data=q, vcov={"CRV1": "NAME_1 + hy"})
    say(f"       same, clustered by state and year:                x cleared {co(m2, 'd_cleared')}   x faded {co(m2, 'd_vanished')}   x still there {co(m2, 'd_extant')}")
    try:
        m = pf.fepois(f"{k} ~ drought + d_cleared + d_vanished + d_extant | GID_2 + sy", data=q, vcov={"CRV1": "NAME_1"})
        say(f"    c. state-by-year fixed effects: drought {co(m, 'drought')}   x cleared {co(m, 'd_cleared')}   x faded {co(m, 'd_vanished')}   x still there {co(m, 'd_extant')}   n={m._N}")
    except Exception as ex:
        say(f"    c. state-by-year fixed effects: did not run ({type(ex).__name__})")
    m = pf.fepois(f"{k} ~ drought + ds_cleared + ds_vanished + ds_extant + own_z | GID_2 + hy", data=q, vcov={"CRV1": "NAME_1"})
    say(f"    d. share of land in each class, own rainfall controlled: x cleared {co(m, 'ds_cleared')}   x faded {co(m, 'ds_vanished')}   x still there {co(m, 'ds_extant')}   own rain z {co(m, 'own_z')}")
    b = q[q.bourn_class != "none"]
    try:
        m = pf.fepois(f"{k} ~ drought + d_open | GID_2 + hy", data=b, vcov={"CRV1": "NAME_1"})
        say(f"    e. belt LGAs only, open (cleared or faded) against still there: drought {co(m, 'drought')}   x open {co(m, 'd_open')}   n={m._N}, LGAs with any event {b[b[k] > 0].GID_2.nunique()}")
    except Exception as ex:
        say(f"    e. belt LGAs only: did not run ({type(ex).__name__})")
    m = pf.fepois(f"{k} ~ drought + d_cleared + d_vanished + d_extant + drought_lead + lead_cleared + lead_vanished + lead_extant | GID_2 + hy", data=q.dropna(subset=["drought_lead"]), vcov={"CRV1": "NAME_1"})
    say(f"    f. next year's drought (should be zero):              lead {co(m, 'drought_lead')}   x cleared {co(m, 'lead_cleared')}   x faded {co(m, 'lead_vanished')}   x still there {co(m, 'lead_extant')}")

say("\n3. HOW MUCH THERE IS TO WORK WITH")
for k in ["nw", "fh"]:
    q = P[k]
    say(f"  {LAB[k]}: " + "; ".join(f"{lab} {int(q[q.bourn_class == c][k].sum())} events in {q[(q.bourn_class == c) & (q[k] > 0)].GID_2.nunique()} LGAs"
                                   for c, lab in [("cleared", "cleared"), ("vanished", "faded"), ("extant", "still there"), ("none", "never in a belt")]))

open(os.path.join(HERE, "output", "drought_and_fly_barrier.txt"), "w").write("\n".join(OUT) + "\n")
