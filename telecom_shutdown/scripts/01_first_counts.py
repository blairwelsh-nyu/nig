"""Phone shutdown in north-west Nigeria, September-December 2021: how much is there to work with?

Mobile networks were switched off in all of Zamfara from 3 September 2021 (Gusau restored after
about a month, the rest in late November), in 13 of Katsina's 34 LGAs from about 9 September (the
last seven restored at the end of December), in 14 of Sokoto's 23 LGAs from about 20 September, and
in unnamed parts of Kaduna from 30 September to late November. Dates are from press reports and
need checking against the regulator's letters.

A. ACLED events and abduction events per month, by state (file at the repo root).
B. Mobile speed tests per quarter by state and LGA, Ookla open data (CC BY-NC-SA 4.0), as a possible
   direct measure of where the signal went off. The four global tile files are not stored here:
   https://ookla-open-data.s3.amazonaws.com/parquet/performance/type=mobile/year=YYYY/quarter=Q/YYYY-MM-01_performance_mobile_tiles.parquet

Run:  python -I scripts/01_first_counts.py <dir holding m_2021q2.parquet, m_2021q3.parquet, m_2021q4.parquet, m_2022q1.parquet>
"""
import io
import os
import sys
import warnings
import zipfile

import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
OOKLA = sys.argv[1]
OUT = []
STATES = ["Zamfara", "Katsina", "Sokoto", "Kaduna", "Niger", "Kebbi"]


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


say("PHONE SHUTDOWN, NORTH-WEST NIGERIA, SEPTEMBER-DECEMBER 2021: FIRST COUNTS")
a = pd.read_csv(os.path.join(ROOT, "nigeria_acled.csv"), low_memory=False)
a["d"] = pd.to_datetime(a.event_date)
a = a[(a.d >= "2021-03-01") & (a.d <= "2022-04-30")].copy()
a["m"] = a.d.dt.to_period("M").astype(str)
a["kid"] = a.sub_event_type == "Abduction/forced disappearance"
months = sorted(a.m.unique())
say("\nA. ACLED events per month (second line: abduction events)")
say(" " * 10 + " ".join(m[2:] for m in months))
for st in STATES:
    t = a[a.admin1 == st].groupby("m").agg(ev=("kid", "size"), kid=("kid", "sum")).reindex(months, fill_value=0)
    say(f"{st:<10}" + " ".join(f"{v:>5}" for v in t.ev.values))
    say(" " * 10 + " ".join(f"{v:>5}" for v in t.kid.values))

z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "geometry"]]
res = []
for q in ["2021q2", "2021q3", "2021q4", "2022q1"]:
    t = pq.read_table(os.path.join(OOKLA, f"m_{q}.parquet"), columns=["tile", "tests"]).to_pandas()
    xy = t.tile.str.extract(r"POLYGON\(\(([-\d.]+) ([-\d.]+)").astype(float)
    t["x"], t["y"] = xy[0], xy[1]
    t = t[t.x.between(2.5, 15) & t.y.between(4, 14)]
    j = gpd.sjoin(gpd.GeoDataFrame(t[["tests"]], geometry=gpd.points_from_xy(t.x, t.y), crs=4326), g, predicate="within")
    j["q"] = q
    res.append(j[["q", "NAME_1", "NAME_2", "tests"]])
r = pd.concat(res)
say("\nB. Mobile speed tests per quarter (Ookla open data), by state")
say(r[r.NAME_1.isin(STATES + ["Kano"])].groupby(["NAME_1", "q"]).tests.sum().unstack().fillna(0).astype(int).to_string())
for st in ["Zamfara", "Katsina"]:
    say(f"\n   {st}, by LGA (LGAs with no test in any quarter are not listed)")
    say(r[r.NAME_1 == st].groupby(["NAME_2", "q"]).tests.sum().unstack().fillna(0).astype(int).to_string())
n = g[g.NAME_1.isin(["Zamfara", "Katsina", "Sokoto"])].shape[0]
k = r[r.NAME_1.isin(["Zamfara", "Katsina", "Sokoto"])].NAME_2.nunique()
say(f"\n   LGAs in Zamfara, Katsina and Sokoto with any test in the four quarters: {k} of {n}")

open(os.path.join(HERE, "output", "first_counts.txt"), "w").write("\n".join(OUT) + "\n")
