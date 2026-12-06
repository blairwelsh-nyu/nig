"""Super camps: land that is green in the dry season (March-April) around each town, 2017-2026.

Added AFTER seeing that the cropland classifier of script 02 mostly follows rainfall. In the dry
season almost nothing is green in Borno except irrigated plots, river and lake margins and marsh,
so this does not depend on that year's rain. It cannot tell an irrigated field from natural
vegetation at the water's edge, and Lake Chad's level changes from year to year.
Exploratory; uses the composites cached by script 02.

Run:  python -I scripts/03_dry_season_green.py
"""
import importlib.util
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("s2", os.path.join(HERE, "scripts", "02_cropland_first_look.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
N, RES, HALF, CUT = m.N, m.RES, m.HALF, 0.35
yy, xx = np.mgrid[0:N, 0:N]
D = np.hypot((xx + 0.5) * RES - HALF, (yy + 0.5) * RES - HALF)
rows = []
for n, t in m.TOWNS.items():
    for y in m.YEARS:
        v = m.composite(n, y)
        nd = (v[1] - v[0]) / (v[1] + v[0])
        ok = np.isfinite(nd)
        rows.append(dict(town=n, group=t["group"], year=y,
                         green_0_5km=float((nd[ok & (D < 5000)] > CUT).mean()),
                         green_0_15km=float((nd[ok & (D < HALF)] > CUT).mean())))
d = pd.DataFrame(rows)
d.to_csv(os.path.join(HERE, "data", "derived", "town_dry_season_green.csv"), index=False)
out = ["SUPER CAMPS: LAND GREEN IN THE DRY SEASON (March-April), percent of cells with greenness index above 0.35",
       "Exploratory, added after script 02. Town lists provisional."]
for col, lab in [("green_0_5km", "within 5 km of the town"), ("green_0_15km", "within 15 km of the town")]:
    out.append(f"\n{lab}")
    w = (d.pivot(index="town", columns="year", values=col) * 100).round(1)
    w.insert(0, "group", [m.TOWNS[n]["group"] for n in w.index])
    out += ["  " + line for line in w.sort_values(["group", "town"]).to_string().splitlines()]
print("\n".join(out))
open(os.path.join(HERE, "output", "dry_season_green.txt"), "w").write("\n".join(out) + "\n")
