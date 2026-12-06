"""Tsetse: (A) is there recorded violence around the 2006-13 campaigns in Ghana and Burkina Faso?
(B) can survey recall date arrivals in Nigeria's sprayed blocks back to before spraying?

A. The African Union campaign (PATTEC) sprayed 6,745 km2 from the air along the Black Volta,
   Kulpawn and Sissili in Ghana's Upper West Region on 3 April - 5 May 2010, inside an intervention
   area of about 18,000 km2 (9.62-11.00 N, 1.40-2.76 W), with one more block of 1,940 km2 across the
   border in Burkina Faso (Adam et al. 2013, PLoS Negl Trop Dis, doi:10.1371/journal.pntd.0002135,
   read through PubMed Central). Burkina Faso's campaign worked in the Boucle du Mouhoun region from
   about 2006-09 to 2013. Counts here come from ACLED's public monthly summaries on HDX (country
   level for Ghana, province level for Burkina Faso; not stored in the repo, see
   data/raw/acled_hdx/SOURCE.txt) and from UCDP GED 26.1 (events with deaths, by coordinates).
B. The 2003 Nigeria DHS records ethnicity (s118) and years lived in the place of residence (v104).
   Women in clusters inside Na'isa's blocks A-C, by whether they moved in before 1976. Only group
   totals are written out.

Run:  python -I scripts/11_ghana_burkina_and_recall.py <Ghana ACLED xlsx> <Burkina ACLED xlsx> <UCDP GED csv> <dir with unzipped DHS files>
"""
import os
import sys
import warnings

import geopandas as gpd
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GHA, BFA, GED, DHS = sys.argv[1:5]
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


say("TSETSE: GHANA AND BURKINA FASO FIRST LOOK, AND A RECALL CHECK FOR NIGERIA")
say("\nA1. ACLED political violence events per year (battles, explosions, violence against civilians)")
g = pd.read_excel(GHA, sheet_name="Data").groupby("Year").Events.sum()
b = pd.read_excel(BFA, sheet_name="Data")
say("  Ghana, whole country:        " + ", ".join(f"{y} {v}" for y, v in g.loc[2003:2016].items()))
say("  Burkina Faso, whole country: " + ", ".join(f"{y} {v}" for y, v in b.groupby("Year").Events.sum().loc[2003:2016].items()))
b["per"] = pd.cut(b.Year, [1996, 2005, 2008, 2013, 2017, 2026], labels=["1997-2005", "2006-08", "2009-13", "2014-17", "2018-26"])
m = b[b.Admin1 == "Boucle du Mouhoun"].groupby("per", observed=True).Events.sum()
say("  Boucle du Mouhoun region (the campaign area), events by period: " + ", ".join(f"{k} {v}" for k, v in m.items()))
say("  rest of Burkina Faso:                                           " + ", ".join(f"{k} {v}" for k, v in b[b.Admin1 != "Boucle du Mouhoun"].groupby("per", observed=True).Events.sum().items()))

say("\nA2. UCDP GED 26.1 (events with at least one death)")
u = pd.read_csv(GED, usecols=["country", "year", "latitude", "longitude"], low_memory=False)
gh = u[u.country == "Ghana"]
box = gh[gh.latitude.between(9.62, 11.0) & gh.longitude.between(-2.76, -1.40)]
say(f"  Ghana: {len(gh)} events {int(gh.year.min())}-{int(gh.year.max())}; inside the Upper West intervention area: {len(box)}")
bf = u[u.country == "Burkina Faso"]
say(f"  Burkina Faso: first event in {int(bf.year.min())}; events before 2014: {int((bf.year < 2014).sum())}")

say("\nB. NIGERIA, 2003 DHS: women in clusters inside blocks A-C, by when they came to live there")
w = pd.read_stata(os.path.join(DHS, "NGIR4BDT/NGIR4BFL.DTA"), columns=["v001", "v104", "s118"])
c = gpd.read_file(os.path.join(DHS, "NGGE4BFL/NGGE4BFL.shp"))[["DHSCLUST", "LATNUM", "geometry"]]
c = c[c.LATNUM != 0]
blk = gpd.read_file(os.path.join(HERE, "data", "derived", "naisa1979_blocks_belts.geojson")).to_crs(4326)
c["abc"] = c.within(blk[blk.name.isin(["A", "B", "C"])].union_all())
w = w.merge(c[["DHSCLUST", "abc", "LATNUM"]], left_on="v001", right_on="DHSCLUST")
w["fulani"] = w.s118.astype(str) == "fulani"
yrs = pd.to_numeric(w.v104.astype(str), errors="coerce")
w["arr"] = np.where(w.v104.astype(str) == "always", "always lived there", np.where(yrs.isna(), "visitor or missing", np.where(2003 - yrs < 1976, "moved in before 1976", "moved in 1976 or later")))
for lab, s in [("inside blocks A-C", w[w.abc]), ("north of 7.3N, outside blocks A-C", w[~w.abc & (w.LATNUM >= 7.3)])]:
    t = pd.crosstab(s.arr, s.fulani)
    say(f"  {lab}: {s.v001.nunique()} clusters, {len(s)} women, {int(s.fulani.sum())} Fulani")
    for k in ["always lived there", "moved in before 1976", "moved in 1976 or later"]:
        say(f"    {k:<24} Fulani {int(t.loc[k, True]):>4}   others {int(t.loc[k, False]):>5}")

open(os.path.join(HERE, "output", "ghana_burkina_and_recall.txt"), "w").write("\n".join(OUT) + "\n")
