"""Tsetse: farmer-herder clashes measured with Nigeria Watch instead of ACLED.

Nigeria Watch (nigeriawatch.org, IFRA-Nigeria) records violent deaths from ten national dailies
since June 2006 and tags each event with causes. 'Cattle grazing' is one of the causes, so the
events are farmer-herder violence as the coders judged it, not anything with a Fulani actor.
Limits: only events with at least one death; the press is based in the south and covers the rural
north thinly (their own Q&A says so); an event can carry more than one cause.

Input (NOT in the repo: the site's legal notice forbids republishing its content without consent):
  a csv of detail pages for all events tagged 'cattle grazing', fetched from the public pages
  with the two small scripts kept in scripts/nigeria_watch/ (one request at a time).
Only group-level results are written to the repo. The LGA table goes to the path given as the
third argument, which should be outside the repo.

Run:  python -I scripts/08_nigeria_watch_clashes.py <details csv> <dir with unzipped DHS files> <where to write the LGA table>
"""
import io
import os
import re
import sys
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
from rapidfuzz import fuzz, process
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
SRC, DHS, LGA_OUT = sys.argv[1], sys.argv[2], sys.argv[3]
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

e = pd.read_csv(SRC)
e = e[e["Causes of violence"].fillna("").str.contains("cattle grazing")].copy()
e["year"] = pd.to_datetime(e["Start date"], errors="coerce").dt.year
e["deaths"] = pd.to_numeric(e["Number of death(s)"], errors="coerce").fillna(0)
e["state"] = e.Title.fillna("").str.rsplit(",", n=1).str[-1].map(norm)
e["state"] = e.state.map(lambda s: s if s in states else (process.extractOne(s, states, scorer=fuzz.ratio) or ("", 0))[0] if s and process.extractOne(s, states, scorer=fuzz.ratio)[1] >= 80 else "")
rows = []
for _, r in e.iterrows():
    parts = [p for p in re.split(r"[,;/]| and ", str(r.LGA) if pd.notna(r.LGA) else "") if norm(p)]
    hits = []
    for p in parts:
        st = norm(re.findall(r"\((.*?)\)", p)[0]) if re.findall(r"\((.*?)\)", p) else r.state
        cand = g[g.s == st] if st in states else g
        m = process.extractOne(norm(p), cand.l.tolist(), scorer=fuzz.ratio)
        if m and m[1] >= 80:
            hits.append(cand.GID_2.iloc[m[2]])
    for h in hits:
        rows.append({"GID_2": h, "evt_id": r.evt_id, "year": r.year, "w": 1 / len(hits), "deaths": r.deaths / len(hits),
                     "herder_named": bool(re.search(r"herd|fulani|pastoral|cattle|cow", str(r.Title) + " " + str(r.Description), re.I))})
m = pd.DataFrame(rows)
say("TSETSE: FARMER-HERDER CLASHES FROM NIGERIA WATCH (events tagged 'cattle grazing'; fatal events only)")
say(f"Events {len(e):,}, deaths {int(e.deaths.sum()):,}, {int(e.year.min())}-{int(e.year.max())}; placed in an LGA: {m.evt_id.nunique():,} ({m.evt_id.nunique() / len(e):.0%})")
say("Events by year: " + ", ".join(f"{int(k)} {v}" for k, v in e.year.value_counts().sort_index().items()))
say("Other causes on the same events: " + ", ".join(f"{k} {v}" for k, v in e["Causes of violence"].str.split(", ").explode().value_counts().head(6).items()))
say("Events by state (top 12): " + ", ".join(f"{k} {v}" for k, v in e.state.value_counts().head(12).items()))

d = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_other_outcomes.csv"))
for lab, q in [("nw", m), ("nw_1024", m[m.year.between(2010, 2024)])]:
    a = q.groupby("GID_2").agg(**{lab + "_events": ("w", "sum"), lab + "_deaths": ("deaths", "sum")}).reset_index()
    d = d.merge(a, on="GID_2", how="left").fillna({lab + "_events": 0, lab + "_deaths": 0})
d["nw_events_r"], d["nw_deaths_r"] = d.nw_events.round(), d.nw_deaths.round()
d.round(3)[["GID_2", "NAME_1", "NAME_2", "nw_events", "nw_deaths", "nw_1024_events", "nw_1024_deaths"]].to_csv(LGA_OUT, index=False)

# Muslim share, as in script 03
cl = []
for ir, ge in [("NGIR21DT/NGIR21FL.DTA", "NGGE23FL/NGGE23FL.shp"), ("NGIR4BDT/NGIR4BFL.DTA", "NGGE4BFL/NGGE4BFL.shp")]:
    w = pd.read_stata(os.path.join(DHS, ir), columns=["v001", "v130"]).dropna()
    w["muslim"] = (w.v130.astype(str).str.lower() == "islam").astype(float)
    c = w.groupby("v001").agg(muslim=("muslim", "mean"), n=("muslim", "size")).reset_index()
    c = c.merge(gpd.read_file(os.path.join(DHS, ge))[["DHSCLUST", "LATNUM", "LONGNUM"]], left_on="v001", right_on="DHSCLUST")
    cl.append(c[(c.LATNUM != 0) & (c.LONGNUM != 0)])
cl = pd.concat(cl, ignore_index=True)
cg = gpd.GeoSeries(gpd.points_from_xy(cl.LONGNUM, cl.LATNUM), crs=4326).to_crs(32632)
cxy = np.c_[cg.x, cg.y]
tree = cKDTree(cxy)
pt = g.to_crs(32632).representative_point()
ms = []
for p in np.c_[pt.x, pt.y]:
    idx = tree.query_ball_point(p, 100000)
    if not idx:
        ms.append(np.nan)
        continue
    w = cl.n.values[idx] / (np.hypot(*(cxy[idx] - p).T) / 1000 + 10) ** 2
    ms.append(float(np.sum(w * cl.muslim.values[idx]) / w.sum()))
d = d.merge(pd.DataFrame({"GID_2": g.GID_2, "muslim": ms}), on="GID_2")
d["rain"] = d.rain_mm / 1000
d["abc_in"] = (d.dist_abc_km > 0).astype(int)
north = d.lat >= 7.3

say("\n1. HOW IT COMPARES WITH ACLED, across the 774 LGAs (2010-2024 for both)")
for k in ["farmer_herder", "raid", "herder_any", "rustling", "kidnap", "communal"]:
    say(f"  correlation of Nigeria Watch cattle-grazing events with ACLED {k:<14} {np.corrcoef(d.nw_1024_events, d[k])[0, 1]:.2f}   (rank correlation {d.nw_1024_events.corr(d[k], method='spearman'):.2f})")
say(f"  LGAs with any Nigeria Watch cattle-grazing event: {int((d.nw_events > 0).sum())}; with any ACLED farmer-herder event by the note: {int((d.farmer_herder > 0).sum())}")


def rate(s):
    p = s["pop"].sum()
    return f"n={len(s):>3}  events {1e5 * s.nw_events.sum() / p:>5.2f}  deaths {1e5 * s.nw_deaths.sum() / p:>6.2f}  (ACLED farmer-herder {1e5 * s.farmer_herder.sum() / p:>5.2f}, raids {1e5 * s.raid.sum() / p:>5.2f})"


say("\n2. PER 100,000 PEOPLE, 2006-2026 (ACLED columns are 2010-2024)")
say("  By block (Na'isa):")
for b in ["A", "B", "C", "D", "E"]:
    say(f"    block {b}                  {rate(d[d.block == b])}")
say(f"    north of 7.3N, no block  {rate(d[north & (d.block == 'none')])}")
say("  By Bourn's belt class, LGAs north of 7.3N:")
for c, lab in [("cleared", "cleared by programme"), ("vanished", "faded, no spraying  "), ("extant", "still there in 1980 "), ("none", "never in a belt     ")]:
    say(f"    {lab}     {rate(d[north & (d.bourn_class == c)])}")
say("  Within 100 km of the edge of blocks A-C:")
s1 = d[(d.dist_abc_km.abs() <= 100) & d.muslim.notna()].copy()
say(f"    outside                  {rate(s1[s1.abc_in == 0])}")
say(f"    inside                   {rate(s1[s1.abc_in == 1])}")
say("  The belt west of Zaria:")
for h in ["cleared half", "extant half"]:
    say(f"    {h:<24} {rate(d[d.belt27_half == h])}")

say("\n3. REGRESSIONS (Poisson, population offset, clustered by state; log points)")
s2 = d[north & d.muslim.notna()].copy()
for c in ["cleared", "vanished", "extant"]:
    s2["b_" + c] = (s2.bourn_class == c).astype(int)
for dep, lab in [("nw_events_r", "events"), ("nw_deaths_r", "deaths")]:
    say(f"  Nigeria Watch cattle-grazing {lab}")
    for lab2, rhs in [("no controls", "abc_in"), ("rainfall, Muslim share, state fixed effects", "abc_in + rain + muslim | NAME_1"),
                      ("+ suitability index", "abc_in + rain + muslim + tsi | NAME_1")]:
        mm = pf.fepois(f"{dep} ~ {rhs}", data=s1, offset="lpop", vcov={"CRV1": "NAME_1"})
        say(f"    edge of blocks A-C, within 100 km: {lab2:<44} inside {mm.coef()['abc_in']:+.2f} ({mm.se()['abc_in']:.2f})   n={mm._N}")
    mm = pf.fepois(f"{dep} ~ b_cleared + b_vanished + b_extant + rain + muslim | NAME_1", data=s2, offset="lpop", vcov={"CRV1": "NAME_1"})
    say("    belt class against never in a belt, rainfall, Muslim share, state fixed effects: "
        + "   ".join(f"{c} {mm.coef()['b_' + c]:+.2f} ({mm.se()['b_' + c]:.2f})" for c in ["cleared", "vanished", "extant"]) + f"   n={mm._N}")
say("  Same edge regression by period (events), rainfall, Muslim share, state fixed effects")
for lo, hi in [(2006, 2016), (2017, 2026)]:
    a = m[m.year.between(lo, hi)].groupby("GID_2").w.sum().round().rename("y").reset_index()
    q = s1.merge(a, on="GID_2", how="left").fillna({"y": 0})
    mm = pf.fepois("y ~ abc_in + rain + muslim | NAME_1", data=q, offset="lpop", vcov={"CRV1": "NAME_1"})
    say(f"    {lo}-{hi}: inside {mm.coef()['abc_in']:+.2f} ({mm.se()['abc_in']:.2f})   events in sample {int(q.y.sum())}   n={mm._N}")

open(os.path.join(HERE, "output", "nigeria_watch_clashes.txt"), "w").write("\n".join(OUT) + "\n")
