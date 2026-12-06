"""
Passage as prize: assemble output/eid_first_look.txt (verdict, dates and bans, then the two country reports).
Run scripts 01, 02 and 03 first.  Run from passage_prize/:  python -I scripts/04_first_look.py
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DER, OUT = os.path.join(PROJ, "data", "derived"), os.path.join(PROJ, "output")
N = json.load(open(os.path.join(DER, "eid_nigeria_key.json")))
S = json.load(open(os.path.join(DER, "eid_somalia_key.json")))
pct = lambda b: 100 * (np.exp(b) - 1)
t = lambda v: v[0] / v[1]

L = ["IS PASSAGE THE PRIZE?  First look with the Eid al-Adha calendar (Nigeria: ACLED 2011-25; Somalia: UCDP 1997-2025)",
     f"VERDICT: WEAK in Nigeria, FLAT in Somalia on the data available here. Not a go.",
     f"Nigeria: road abductions rise {pct(N['road_all'][0]):+.0f}% in the eight weeks before Eid al-Adha (t = {t(N['road_all']):.1f}), with nothing before Eid al-Fitr "
     f"({pct(N['fitr_road'][0]):+.0f}%) and nothing in other abductions ({pct(N['other_abd'][0]):+.0f}%). "
     f"But the rise is the same on and off the three livestock highways (difference {pct(N['road_diff'][0]):+.0f}%, s.e. {N['road_diff'][1]:.2f}), "
     f"and without the seasonal adjustment it is {pct(N['raw_only_year_fe'][0]):+.0f}%.",
     f"Somalia: ACLED was not available, and UCDP has only {S['chk_total']} events that mention a checkpoint ({S['chk_pre2010']} before 2010). All deadly events on the "
     f"livestock corridors: {pct(S['live'][0]):+.0f}% before Eid (t = {t(S['live']):.1f}); other corridors {pct(S['other'][0]):+.0f}%; "
     f"difference {pct(S['diff'][0]):+.0f}% (s.e. {S['diff'][1]:.2f}). The checkpoint test needs an ACLED export for Somalia.",
     "", "STEP 0. DATES AND BANS", ""]
h = pd.read_csv(os.path.join(DER, "holiday_dates.csv"), parse_dates=["date"])
L.append("Source: Saudi Umm al-Qura calendar (hijridate package). Checks are listed in scripts/01_dates_and_bans.py and in the last column.")
L.append(f"{'year':6s}{'Eid al-Adha':14s}{'Eid al-Fitr':14s}{'Mawlid':14s}check on Eid al-Adha")
for y in range(1997, 2027):
    g = lambda n: ", ".join(d.strftime("%d %b") for d in h[(h.holiday == n) & (h.date.dt.year == y)].date) or "-"
    c = "; ".join(h[(h.holiday == "eid_al_adha") & (h.date.dt.year == y)].check)
    L.append(f"{y:<6d}{g('eid_al_adha'):14s}{g('eid_al_fitr'):14s}{g('mawlid'):14s}{c}")
L.append("(2006 has two Eid al-Adha dates, 10 January and 31 December; 2000 has two Eid al-Fitr dates.)")
L.append("")
b = pd.read_csv(os.path.join(DER, "saudi_bans_and_hajj.csv"))
for r in b.itertuples():
    L.append(f"{r.item:10s} {r.start} to {r.end}")
    L.append(f"           {r.what}")
    L.append(f"           Sources: {r.sources}")
L += ["", "STEP 1. " + open(os.path.join(OUT, "eid_nigeria.txt")).read(), "", "STEP 2. " + open(os.path.join(OUT, "eid_somalia.txt")).read(),
      "Figures: output/eid_nigeria.png, output/eid_somalia.png"]
open(os.path.join(OUT, "eid_first_look.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L[:8]))
