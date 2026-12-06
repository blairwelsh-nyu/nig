"""Lagos data inventory: what can be counted from public sources reachable here.

Reads (raw, untouched):
  1. A clone of github.com/mykeels/inec-presidential-elections-2023 (commit a57689c, 4 Mar 2023),
     path given as argv[1]. This is metadata saved from INEC's results portal for the
     25 Feb 2023 presidential election: unit codes, unit names, result-sheet links and upload
     times. It holds no vote counts, no registered voters and no accredited voters.
  2. data/raw/osm/points_of_interest.parquet (HOT export of OpenStreetMap for Nigeria, ODbL).
  3. ../nigeria_acled.csv at the repo root (counts only; event text is not read into the output).

Writes:
  data/derived/lagos_units_feb2023_portal.csv   (not committed: source repo has an empty licence file)
  data/derived/lagos_osm_bus_stations.csv
  output/inventory_counts.txt
  output/colocation_50_random.txt

Run:  python -I scripts/01_inventory.py /path/to/inec-presidential-elections-2023
"""
import glob
import json
import os
import re
import sys

import geopandas as gpd
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1]
OUT = []


def say(*a):
    line = " ".join(str(x) for x in a)
    OUT.append(line)
    print(line)


# ---------------------------------------------------------------- units
rows = []
for f in glob.glob(os.path.join(SRC, "results", "25-lagos", "*", "*", "polling-units.json")):
    for u in json.load(open(f)):
        doc = u.get("document") or {}
        old = u.get("old_documents") or []
        ts = []
        for dd in [doc] + old:
            m = re.search(r"[-_](\d{10})(?:_thumb)?\.(?:pdf|jpg|jpeg|png)", dd.get("url", "") or "")
            if m:
                ts.append(int(m.group(1)))
        rows.append(dict(
            pu_code=u.get("pu_code"), unit=u.get("name"), lga=u.get("lga_name"), ward=u.get("ward_name"),
            has_sheet=bool(doc.get("url")), n_replaced=len(old),
            first_upload=min(ts) if ts else np.nan, last_upload=max(ts) if ts else np.nan,
            record_created=u.get("created_at")))
d = pd.DataFrame(rows)
d["new_unit"] = pd.to_datetime(d.record_created).dt.year == 2023

say("PRESIDENTIAL PORTAL METADATA, LAGOS (snapshot of 4 Mar 2023)")
say(f"  units {len(d):,} | distinct unit codes {d.pu_code.nunique():,} | wards {d.groupby(['lga', 'ward']).ngroups} | LGAs {d.lga.nunique()}")
say(f"  units per ward: median {d.groupby(['lga', 'ward']).size().median():.0f}, min {d.groupby(['lga', 'ward']).size().min()}, max {d.groupby(['lga', 'ward']).size().max()}")
say(f"  portal records created in 2023 (taken here as units added in the 2021 expansion): {d.new_unit.sum():,}; earlier: {(~d.new_unit).sum():,}")
say(f"  units with a result sheet on the portal by 4 Mar 2023: {d.has_sheet.sum():,} ({d.has_sheet.mean():.1%}); without: {(~d.has_sheet).sum():,}")
say(f"  units whose sheet was replaced at least once: {(d.n_replaced > 0).sum():,}")

# ---------------------------------------------------------------- upload timing
d["first"] = pd.to_datetime(d.first_upload, unit="s")
say("\nUPLOAD TIMING (Unix time in the sheet's file name, UTC; polls were 25 Feb)")
say(f"  units with a readable time: {d['first'].notna().sum():,}")
for day, n in d["first"].dt.floor("D").value_counts().sort_index().items():
    say(f"    {day.date()}  {n:>6,}")
say(f"  median first upload: {d['first'].median()}")

# ---------------------------------------------------------------- co-location
ROM = r"(?:X{0,2}(?:IX|IV|V?I{1,3}|V|X))"
KEEP = (r"(?:\bNO\.?|\bNO:|\bHOUSE|\bH/N\.?|\bBLK\.?|\bBLOCK|\bPLOT|\bKM|\bPHASE|\bZONE|\bGATE|\bAVENUE|\bCLOSE"
        r"|\bLANE|\bSTREET|\bST\.?|\bRD\.?|\bROAD)$")


def base(s):
    """Unit name with a trailing unit number (I, II, 3 ...) removed, unless it reads as a house number."""
    t = re.sub(r"\s+", " ", str(s).upper().replace("Â", " ")).strip()
    m = re.search(r"^(.*?)[\s\-–,]*\(?\b(%s|\d{1,2})\)?\.?$" % ROM, t)
    if m:
        stem = m.group(1).strip(" -–,.(")
        if not re.search(KEEP, stem) and len(stem) >= 5 and not re.fullmatch(r"[\d ,/&]+", stem):
            t = stem
    return re.sub(r"[^A-Z0-9]+", " ", t).strip()


d["loc"] = d.lga + "|" + d.ward + "|" + d.unit.map(base)
d["n_at_loc"] = d.groupby("loc").pu_code.transform("size")
m = d[d.n_at_loc >= 2]
say("\nCO-LOCATION (same ward and same name once the trailing unit number is removed; names only, no coordinates)")
say(f"  locations {d['loc'].nunique():,} | locations hosting 2+ units {m['loc'].nunique():,} | units at those locations {len(m):,} ({len(m) / len(d):.1%})")
say("  units per multi-unit location: " + ", ".join(f"{k} units: {v}" for k, v in m.groupby("loc").size().value_counts().sort_index().items()))
say(f"  wards with at least one multi-unit location: {m.groupby(['lga', 'ward']).ngroups} of {d.groupby(['lga', 'ward']).ngroups}")
say(f"  multi-unit locations that mix an older unit and a 2021-expansion unit: {(m.groupby('loc').new_unit.nunique() == 2).sum()}")
say(f"  share of older units at a multi-unit location: {(d[~d.new_unit].n_at_loc >= 2).mean():.1%}; of expansion units: {(d[d.new_unit].n_at_loc >= 2).mean():.1%}")
school = m.unit.str.upper().str.contains(r"SCH|COLLEGE|PRY|PRIMARY|GRAMMAR")
say(f"  multi-unit locations that are schools: {m[school]['loc'].nunique()} ({school.sum()} units)")

rng = np.random.default_rng(20230318)
pick = rng.choice(sorted(m["loc"].unique()), 50, replace=False)
with open(os.path.join(HERE, "output", "colocation_50_random.txt"), "w") as fh:
    fh.write("50 random multi-unit locations for a manual check (seed 20230318)\n\n")
    for l in pick:
        g = m[m["loc"] == l].sort_values("pu_code")
        fh.write(f"{g.lga.iloc[0]} / {g.ward.iloc[0]}\n")
        for a, b in zip(g.pu_code, g.unit):
            fh.write(f"    {a}  {b}\n")

# ---------------------------------------------------------------- by LGA
say("\nBY LGA: units, units without a February sheet, units at a multi-unit location")
t = d.groupby("lga").agg(units=("pu_code", "size"), no_sheet=("has_sheet", lambda s: int((~s).sum())),
                         multi=("n_at_loc", lambda s: int((s >= 2).sum())))
t["no_sheet_share"] = (t.no_sheet / t.units).round(3)
for line in t.to_string().splitlines():
    say("  " + line)

d.drop(columns=["first"]).to_csv(os.path.join(HERE, "data", "derived", "lagos_units_feb2023_portal.csv"), index=False)

# ---------------------------------------------------------------- OSM motor parks
g = gpd.read_parquet(os.path.join(HERE, "data", "raw", "osm", "points_of_interest.parquet"))
L = g[g.adm1_name.astype(str).str.contains("Lagos", case=False)]
bs = L[(L.amenity == "bus_station") | L.name.astype(str).str.contains(r"motor park|bus park|taxi park|\bgarage\b", case=False, regex=True)].copy()
pt = bs.geom.representative_point()
bs["lon"], bs["lat"] = pt.x.round(5), pt.y.round(5)
bs[["id", "name", "amenity", "adm2_name", "lon", "lat"]].to_csv(
    os.path.join(HERE, "data", "derived", "lagos_osm_bus_stations.csv"), index=False)
say("\nOPENSTREETMAP (HOT export dated 1 Dec 2026), LAGOS STATE")
say(f"  bus stations, motor parks and garages: {len(bs)} ({bs.name.notna().sum()} named), in {bs.adm2_name.nunique()} of 20 LGAs")
say("  by LGA: " + ", ".join(f"{k} {v}" for k, v in bs.adm2_name.value_counts().items()))

# ---------------------------------------------------------------- ACLED
a = pd.read_csv(os.path.join(os.path.dirname(HERE), "nigeria_acled.csv"), low_memory=False)
a["d"] = pd.to_datetime(a.event_date)
A = a[a.admin1 == "Lagos"]
say("\nACLED, LAGOS STATE (file at repo root; counts only)")
for lab, lo, hi in [("25 Feb 2023", "2023-02-25", "2023-02-25"), ("18 Mar 2023", "2023-03-18", "2023-03-18"),
                    ("11 to 25 Mar 2023", "2023-03-11", "2023-03-25"), ("23 Feb 2019", "2019-02-23", "2019-02-23"),
                    ("9 Mar 2019", "2019-03-09", "2019-03-09")]:
    s = A[(A.d >= lo) & (A.d <= hi)]
    say(f"  {lab:<18} events {len(s):>3} | LGAs {s.admin2.nunique():>2} | located to a town or site (precision 1): {(s.geo_precision == 1).sum()}")

open(os.path.join(HERE, "output", "inventory_counts.txt"), "w").write("\n".join(OUT) + "\n")
