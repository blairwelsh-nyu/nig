"""Super camps: a first look at settlement around towns the army left in 2019 and towns it kept.

Outcome: built share (mean building presence, Google Open Buildings 2.5D Temporal, dated 30 June each
year 2016-2023) in three rings around each town: 0-2 km (town), 2-5 km, 5-15 km (hinterland).
The 2019 layer (30 June 2019) is just before the consolidation of August-September 2019.

Town lists are PROVISIONAL. The army never published its camps. Lists were fixed before reading
any building data, from two kinds of evidence:
  LEFT  - press reports of withdrawal (Gubio, Magumeri), ACLED notes saying troops withdrew in 2019
          (Gajiram, Kirenawa, Kareto Town), and places with attacks on an army base before August
          2019 and none after (Arege, Gashigar, Kukawa, Gudumbali).
  KEPT  - called a "Super Camp" in ACLED notes (Malam Fatori, Ngamdu, Gamboru, Cross Kauwa, Damboa)
          or with attacks on an army base in 2020-21 (Damasak, Monguno, Baga, Rann, Ngwom).
Known problems: troops later went back to Magumeri and Gubio; "none after" can also mean a base
that was kept but not attacked. Descriptive only.

Run:  python -I scripts/01_buildings_first_look.py <dir with manifest json files>
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from pyproj import Transformer

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "common"))
import oblib  # noqa: E402

MAN = sys.argv[1]
LEFT = ["Gubio", "Magumeri", "Gajiram", "Kirenawa", "Kareto Town", "Arege", "Gashigar", "Kukawa", "Gudumbali"]
KEPT = ["Malam Fatori", "Ngamdu", "Gamboru", "Cross Kauwa", "Damboa", "Damasak", "Monguno", "Baga", "Rann", "Ngwom"]
YEARS = list(range(2016, 2024))
RES, HALF = 50, 15000
RINGS = [("town_0_2km", 0, 2000), ("near_2_5km", 2000, 5000), ("hinter_5_15km", 5000, 15000)]

a = pd.read_csv(os.path.join(os.path.dirname(HERE), "nigeria_acled.csv"), low_memory=False)
a = a[a.admin1.isin(["Borno", "Yobe"]) & (a.geo_precision == 1)]
xy = a.groupby("location")[["latitude", "longitude"]].agg(lambda s: s.mode().iloc[0])
sites = [(n, "left") for n in LEFT] + [(n, "kept") for n in KEPT]
missing = [n for n, _ in sites if n not in xy.index]
assert not missing, missing


def one(site):
    """All years for one town; only cells with data in every year are used."""
    name, grp = site
    lat, lon = xy.loc[name]
    zone = 32633 if lon >= 12 else 32632
    x, y = Transformer.from_crs(4326, zone, always_xy=True).transform(lon, lat)
    st = np.stack([oblib.read_box(MAN, zone, yr, (x - HALF, y - HALF, x + HALF, y + HALF), RES, 3) for yr in YEARS])
    ok = np.isfinite(st).all(axis=0)
    n = st.shape[1]
    yy, xx = np.mgrid[0:n, 0:n]
    dist = np.hypot((xx + 0.5) * RES - HALF, (yy + 0.5) * RES - HALF)
    rows = []
    for i, yr in enumerate(YEARS):
        out = dict(town=name, group=grp, year=yr, lat=lat, lon=lon)
        for lab, lo, hi in RINGS:
            ring = (dist >= lo) & (dist < hi)
            m = ring & ok
            out[lab] = float(st[i][m].mean()) if m.any() else np.nan
            out[lab + "_valid"] = float(m.sum() / ring.sum())
        rows.append(out)
    return rows


with ThreadPoolExecutor(6) as ex:
    rows = [r for rs in ex.map(one, sites) for r in rs]
d = pd.DataFrame(rows).sort_values(["group", "town", "year"])
d.to_csv(os.path.join(HERE, "data", "derived", "town_ring_built_share.csv"), index=False)

OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


say("SUPER CAMPS: BUILT AREA AROUND TOWNS THE ARMY LEFT IN 2019 AND TOWNS IT KEPT (first look, descriptive)")
say(f"Towns: {len(LEFT)} left, {len(KEPT)} kept. Lists are provisional; see the script header.")
v = d[d.year == 2019].set_index("town")
say("Share of each ring with data in all eight years, by town (town / 2-5 km / 5-15 km):")
for t, r in v.iterrows():
    say(f"  {r['group']:<5} {t:<13} {r.town_0_2km_valid:.2f} {r.near_2_5km_valid:.2f} {r.hinter_5_15km_valid:.2f}")
for lab, lo, hi in RINGS:
    w = d.pivot(index=["group", "town"], columns="year", values=lab)
    w = w[(w[2019] > 0) & w.notna().all(axis=1)]
    nl, nk = len(w.loc["left"]), len(w.loc["kept"])
    say(f"\n{lab}: built share, each town indexed to 2019 = 100; median across towns (left n={nl}, kept n={nk})")
    idx = w.div(w[2019], axis=0) * 100
    for g in ["left", "kept"]:
        say(f"  {g:<5}" + "".join(f"{yr}: {idx.loc[g][yr].median():>4.0f}  " for yr in YEARS))
    say("  pooled (sum over towns), 2019 = 100")
    for g in ["left", "kept"]:
        tot = w.loc[g].sum()
        say(f"  {g:<5}" + "".join(f"{yr}: {100 * tot[yr] / tot[2019]:>4.0f}  " for yr in YEARS))
    ch = np.log((w[2023] + 1e-5) / (w[2019] + 1e-5))
    pre = np.log((w[2019] + 1e-5) / (w[2016] + 1e-5))
    for nm, s_ in [("2019-23", ch), ("2016-19", pre)]:
        diff = s_.loc["left"].mean() - s_.loc["kept"].mean()
        se = np.sqrt(s_.loc["left"].var() / nl + s_.loc["kept"].var() / nk)
        say(f"  log change {nm}, left minus kept: {diff:+.2f} (se {se:.2f})")

say("\nBy town: built share in the town ring (per cent) in 2016, 2019, 2023; hinterland ring in 2019 and 2023")
for _, r in d.pivot(index=["group", "town"], columns="year", values="town_0_2km").iterrows():
    h = d[(d.town == r.name[1])].set_index("year").hinter_5_15km
    say(f"  {r.name[0]:<5} {r.name[1]:<13} town {100 * r[2016]:>5.2f} {100 * r[2019]:>5.2f} {100 * r[2023]:>5.2f}   hinterland {100 * h[2019]:>5.3f} {100 * h[2023]:>5.3f}")

open(os.path.join(HERE, "output", "buildings_first_look.txt"), "w").write("\n".join(OUT) + "\n")
