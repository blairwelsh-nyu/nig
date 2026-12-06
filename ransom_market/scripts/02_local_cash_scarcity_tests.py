"""
Ransom market, second build: can any measure of LOCAL cash scarcity that is public today separate places
where abductions fell more in the early-2023 cash shortage?  Four candidate measures, all fixed before the shortage
or set by geography:

  1. State share of adults without a bank account (DHS 2018, public API aggregates)
  2. Governors who told residents to keep using old notes (Zamfara, Kaduna, Kano, Kogi, Lagos, Ogun, Jigawa,
     Ondo, Ekiti; from news reports, not an official list)
  3. Mobile internet in use near the event (Ookla open data, mobile speed-test tiles, Q4 2022, 0.1 degree cells)
  4. Distance to the Niger border, where CFA francs were reported to replace naira

Inputs read only: ../nigeria_acled.csv, ../highway_kidnappings/data/derived/acled_abductions_classified.csv,
../highway_kidnappings/data/raw/gadm/gadm41_NGA_2.json.zip
Fetched once and kept in ransom_market/data/ (small public aggregates):
  dhs_ng_financial_2018.csv           api.dhsprogram.com, indicators CO_MOBB_*_BNK, CO_MOBB_*_MOB
  ookla_2022q4_mobile_cells_nga.csv   tiles summed to 0.1 degree cells (Ookla open data, CC BY-NC-SA 4.0); built from
                                      the global parquet if its path is given as the first argument

Run from ransom_market/:  python -I scripts/02_local_cash_scarcity_tests.py [PATH_TO_OOKLA_PARQUET]
Writes output/local_cash_scarcity_tests.txt
"""
import os
import sys
import warnings
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
from scipy.stats import binomtest
from shapely.geometry import Point
from shapely.ops import unary_union

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
ROOT = os.path.dirname(PROJ)
DATA = os.path.join(PROJ, "data")
OUT = os.path.join(PROJ, "output")
L = []
P = lambda *a: L.append(" ".join(str(x) for x in a))
WEEKS = pd.date_range("2021-01-03", "2025-05-18", freq="W-SUN")


def flags(w):
    w["runup"] = ((w.wkend >= "2023-01-08") & (w.wkend <= "2023-01-29")).astype(int)
    w["short"] = ((w.wkend >= "2023-02-05") & (w.wkend <= "2023-03-12")).astype(int)
    w["after"] = ((w.wkend >= "2023-03-19") & (w.wkend <= "2023-04-30")).astype(int)
    return w


# ---------- events
a = pd.read_csv(os.path.join(ROOT, "nigeria_acled.csv"), low_memory=False)
a["date"] = pd.to_datetime(a.event_date)
ab = pd.read_csv(os.path.join(ROOT, "highway_kidnappings", "data", "derived", "acled_abductions_classified.csv"),
                 usecols=["event_id_cnty"])
a["abd"] = a.event_id_cnty.isin(set(ab.event_id_cnty))
a = a[(a.date >= "2020-12-28") & (a.date <= "2025-05-18")].copy()
a["admin1"] = a.admin1.replace({"Nassarawa": "Nasarawa"})
a["wkend"] = a.date.dt.to_period("W-SUN").dt.end_time.dt.normalize()

# ---------- 1 and 2: state x week
f = os.path.join(DATA, "dhs_ng_financial_2018.csv")
if not os.path.exists(f):
    import requests
    rows, page = [], 1
    while True:
        j = requests.get("https://api.dhsprogram.com/rest/dhs/data", timeout=90, params=dict(
            countryIds="NG", surveyIds="NG2018DHS", breakdown="subnational", perpage=1000, page=page, f="json",
            indicatorIds="CO_MOBB_M_BNK,CO_MOBB_W_BNK,CO_MOBB_M_MOB,CO_MOBB_W_MOB")).json()
        rows += j["Data"]
        if page >= j.get("TotalPages", 1):
            break
        page += 1
    pd.DataFrame(rows)[["SurveyId", "IndicatorId", "Indicator", "CharacteristicLabel", "Value"]].to_csv(f, index=False)
d = pd.read_csv(f)
t = d[d.CharacteristicLabel.str.startswith("..")].pivot_table(index="CharacteristicLabel", columns="IndicatorId",
                                                              values="Value", aggfunc="first")
t.index = t.index.str.replace("..", "", regex=False).str.replace("FCT Abuja", "Federal Capital Territory")
t["unb"] = 100 - (t.CO_MOBB_M_BNK + t.CO_MOBB_W_BNK) / 2
DEFY = ["Zamfara", "Kaduna", "Kano", "Kogi", "Lagos", "Ogun", "Jigawa", "Ondo", "Ekiti"]


def panel(mask):
    g = a[mask].groupby(["admin1", "wkend"]).size().rename("n")
    p = g.reindex(pd.MultiIndex.from_product([t.index, WEEKS], names=["admin1", "wkend"]), fill_value=0).reset_index()
    p = flags(p).merge(t[["unb"]], left_on="admin1", right_index=True)
    p["unbz"] = (p.unb - t.unb.mean()) / t.unb.std()
    p["defy"] = p.admin1.isin(DEFY).astype(int)
    p["wid"] = p.wkend.dt.strftime("%Y%m%d")
    return p


P("LOCAL CASH SCARCITY: FOUR PUBLIC MEASURES AGAINST THE ABDUCTION FALL")
P("Shortage = weeks ending 5 Feb - 12 Mar 2023. Abductions in that window, all Nigeria:",
  int(a[a.abd & (a.wkend >= "2023-02-05") & (a.wkend <= "2023-03-12")].shape[0]))
P("")
P("1-2. STATE x WEEK, Poisson, state and week fixed effects, standard errors clustered by state (37 states, 229 weeks)")
P("     Coefficient = extra log change in the period per unit of the measure. Negative = fell more.")
P(f"     {'outcome':38s}{'measure':32s}{'run-up':>15s}{'shortage':>15s}{'after':>15s}")
for lab, mask in [("Abductions", a.abd),
                  ("Attacks without abduction (placebo)", (a.sub_event_type == "Attack") & ~a.abd),
                  ("Armed clashes w/o abduction (placebo)", (a.sub_event_type == "Armed clash") & ~a.abd)]:
    p = panel(mask)
    for x, xl in [("unbz", "no bank account, per 1 s.d."), ("defy", "governor kept old notes in use")]:
        m = pf.fepois(f"n ~ short:{x} + runup:{x} + after:{x} | admin1 + wid", data=p, vcov={"CRV1": "admin1"})
        c, s = m.coef(), m.se()
        P(f"     {lab:38s}{xl:32s}" + "".join(f"{c[k+':'+x]:+8.2f} ({s[k+':'+x]:.2f})" for k in ["runup", "short", "after"]))
P("     Share without a bank account, 2018: mean %.0f%%, s.d. %.0f points; lowest %s %.0f%%, highest %s %.0f%%"
  % (t.unb.mean(), t.unb.std(), t.unb.idxmin(), t.unb.min(), t.unb.idxmax(), t.unb.max()))

# ---------- 3 and 4: event-level groups, weekly series per group
e = a[a.abd & (a.geo_precision <= 2)].copy()
e["cx"] = np.floor(e.longitude / 0.1).astype(int)
e["cy"] = np.floor(e.latitude / 0.1).astype(int)

f = os.path.join(DATA, "ookla_2022q4_mobile_cells_nga.csv")
if not os.path.exists(f):
    o = pd.read_parquet(sys.argv[1], columns=["quadkey", "tests", "devices"])
    q = np.array([list(k) for k in o.quadkey.values], dtype="U1").astype(np.int8)
    x = np.zeros(len(o), dtype=np.int64)
    y = np.zeros(len(o), dtype=np.int64)
    for i in range(q.shape[1]):
        x = x * 2 + (q[:, i] & 1)
        y = y * 2 + (q[:, i] >> 1)
    n = 2 ** q.shape[1]
    o["lon"] = (x + 0.5) / n * 360 - 180
    o["lat"] = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + 0.5) / n))))
    o = o[(o.lon > 2.5) & (o.lon < 14.8) & (o.lat > 4.1) & (o.lat < 14)]
    o["cx"] = np.floor(o.lon / 0.1).astype(int)
    o["cy"] = np.floor(o.lat / 0.1).astype(int)
    o.groupby(["cx", "cy"]).agg(tiles=("tests", "size"), tests=("tests", "sum"), devices=("devices", "sum")).reset_index().to_csv(f, index=False)
ok = pd.read_csv(f)
e = e.merge(ok, on=["cx", "cy"], how="left").fillna({"tiles": 0})

z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
ng = unary_union(gpd.read_file(z.open(z.namelist()[0])).geometry.values)
ring = np.array((max(ng.geoms, key=lambda g: g.area) if ng.geom_type == "MultiPolygon" else ng).exterior.coords)
ring = ring[(ring[:, 1] > 11.6) & (ring[:, 0] > 3.6) & (ring[:, 0] < 13.7)]      # the northern edge = border with Niger
border = unary_union(gpd.GeoSeries([Point(p) for p in ring], crs=4326).to_crs(32632).values)
e["d_niger"] = gpd.GeoSeries(gpd.points_from_xy(e.longitude, e.latitude), crs=4326).to_crs(32632).distance(border).values / 1000


def two(ev, flag, lab):
    w = pd.concat([flags(ev[flag == g].groupby("wkend").size().reindex(WEEKS, fill_value=0).rename("n")
                         .rename_axis("wkend").reset_index()).assign(g=g) for g in [0, 1]])
    w["yr"] = w.wkend.dt.isocalendar().year.astype(int).astype(str) + "_" + w.g.astype(str)
    w["wk"] = w.wkend.dt.isocalendar().week.astype(int).astype(str) + "_" + w.g.astype(str)
    m = pf.fepois("n ~ short + short:g + runup + runup:g + after + after:g | yr + wk", data=w, vcov="hetero")
    c, s = m.coef(), m.se()
    k = [k for k in c.index if k.startswith("short:")][0]
    n0, n1 = (int(w[(w.short == 1) & (w.g == g)].n.sum()) for g in [0, 1])
    P(f"     {lab:62s}{n1:4d}{n0:5d}   {c['short']+c[k]:+.2f}   {c['short']:+.2f} ({s['short']:.2f})   {c[k]:+.2f} ({s[k]:.2f})")


P("")
P("3-4. EVENT GROUPS: weekly Poisson with group-specific year and week-of-year effects, robust standard errors")
P(f"     {'group A versus the rest (B)':62s}{'nA':>4s}{'nB':>5s}   {'A':>5s}   {'B (s.e.)':>12s}   {'A - B (s.e.)':>12s}")
P("     (nA, nB = abductions in the six shortage weeks; A, B = log change in the shortage)")
two(e, (e.tiles > 0).astype(int), "Mobile internet in use in the 0.1 degree cell (Ookla Q4 2022)")
two(e, (e.tiles >= 5).astype(int), "Five or more Ookla tiles in the cell")
B4 = e[e.admin1.isin(["Sokoto", "Zamfara", "Katsina", "Kebbi"])].copy()
for km in [30, 50, 75, 100]:
    two(B4, (B4.d_niger <= km).astype(int), f"Sokoto/Zamfara/Katsina/Kebbi: within {km} km of the Niger border")
P("     Ookla coverage: %d cells in Nigeria have any mobile tile; %d%% of abductions 2021-25 are in such a cell"
  % (len(ok), round(100 * (e.tiles > 0).mean())))

P("")
P("     Border result against placebo six-week windows (four border states):")
P("     double difference = log change near the border minus log change further away, each against the prior 14 weeks")
for km in [30, 50, 75, 100]:
    B4["near"] = (B4.d_niger <= km).astype(int)
    w = B4.groupby("wkend").agg(n=("near", "size"), near=("near", "sum")).reindex(WEEKS, fill_value=0)
    r = w.rolling(6).sum()
    pre = w.rolling(14).sum().shift(6)
    r["far"], r["pn"], r["pf"] = r.n - r.near, pre.near, pre.n - pre.near
    r = r.dropna()
    r = r[(r.pn > 0) & (r.pf > 0)]
    r["dd"] = np.log((r.near + 0.5) / 6) - np.log(r.pn / 14) - np.log((r.far + 0.5) / 6) + np.log(r.pf / 14)
    x = r.loc["2023-03-12"]
    base = B4[(B4.wkend >= "2022-01-01") & (B4.wkend < "2023-01-08")].near.mean()
    pv = binomtest(int(x.near), int(x.n), base, alternative="greater").pvalue
    P(f"     {km:3d} km: near {int(x.near)}, far {int(x.far)} (prior 14 weeks: {int(x.pn)}, {int(x.pf)}); double difference {x.dd:+.2f}, "
      f"rank {int((r.dd >= x.dd).sum())} of {len(r)} windows; share near {x.near/x.n:.2f} against {base:.2f} in 2022, binomial p = {pv:.3f}")

open(os.path.join(OUT, "local_cash_scarcity_tests.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
