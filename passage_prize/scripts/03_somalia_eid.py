"""
Passage as prize, step 2: Somalia. Does violence on the livestock corridors to Berbera and Bosaso shift before Eid?

ACLED could not be used: no ACLED credential is set in this environment and acleddata.com is not reachable. This
script uses UCDP GED 26.1 instead, as the brief allows. That changes what can be measured:
  - UCDP records only events with at least one death, in organised violence, with a headline rather than a narrative.
    A three-tier checkpoint classifier cannot be built from it. The script counts events whose text mentions a
    checkpoint, roadblock, toll, tax or extortion, and writes a sample of 100 notes for checking.
  - The outcome used for the event-time model is therefore ALL deadly events within 25 km of a corridor.

Corridors are the lists in eidlib.py, fixed before any result was seen. Events within 15 km of the centre of
Mogadishu are left out of the road series (city fighting). Events must be located to within about 25 km and dated
to within a week.

Run from passage_prize/:  python -I scripts/03_somalia_eid.py
Writes output/eid_somalia.txt, output/eid_somalia.png, output/somalia_notes_sample.csv,
       data/derived/eid_somalia_event_weeks.csv
"""
import os
import sys

import numpy as np
import pandas as pd
import pyfixest as pf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder from the path
import eidlib as E  # noqa: E402

START, END = "1997-01-01", "2025-12-31"
L = []
p = lambda *a: L.append(" ".join(str(x) for x in a))

s = pd.read_csv(os.path.join(E.PROJ, "data", "raw", "ucdp", "ged261_somalia.csv.gz"), low_memory=False)
s["date"] = pd.to_datetime(s.date_start).dt.normalize()
s["text"] = s.source_headline.fillna("") + " | " + s.where_description.fillna("") + " | " + s.source_article.fillna("")
s["chk"] = s.text.str.contains(r"(?i)check-?\s?point|road-?\s?block|isbaaro|\btoll\b|extort|tax collect|taxation", regex=True)
s["ok"] = (s.where_prec <= 2) & (s.date_prec <= 2)
s["mog"] = E.km_to_route(s.latitude, s.longitude, {"m": [E.MOGADISHU, (E.MOGADISHU[0] + 0.001, E.MOGADISHU[1])]}) <= E.MOGADISHU_KM
s["live"] = (E.km_to_route(s.latitude, s.longitude, E.SOMALIA_LIVESTOCK) <= E.BUFFER_KM) & s.ok
s["other"] = (E.km_to_route(s.latitude, s.longitude, E.SOMALIA_OTHER) <= E.BUFFER_KM) & s.ok & ~s.mog & ~s.live
adha, fitr = E.holidays("eid_al_adha"), E.holidays("eid_al_fitr")

p("SOMALIA: deadly violence around Eid al-Adha, UCDP GED 26.1 (ACLED not available here)")
p(f"   {len(s)} events, {s.date.min():%Y} to {s.date.max():%Y}; located to within about 25 km and dated to within a week: {int(s.ok.sum())}")
p("\n1. CHECKPOINT EVENTS: what UCDP can and cannot show")
p(f"   Events whose text mentions a checkpoint, roadblock, toll, tax or extortion: {int(s.chk.sum())} of {len(s)}")
by = s.groupby("year").chk.sum()
p("   By year: " + "; ".join(f"{y} {int(v)}" for y, v in by.items() if v > 0))
p(f"   Before 2010: {int(by[by.index < 2010].sum())}. During the 2000-09 Saudi ban: {int(by[(by.index >= 2001) & (by.index <= 2009)].sum())}. "
  "So the first ban cannot be used with checkpoint events, and tiers A and B cannot be told apart from headlines.")
p("   A sample of 100 notes (50 that mention a checkpoint, 50 that do not) is in output/somalia_notes_sample.csv for checking.")
smp = pd.concat([s[s.chk].sample(50, random_state=1), s[~s.chk].sample(50, random_state=1)])
smp[["id", "date", "adm_1", "where_description", "dyad_name", "best", "chk", "live", "other", "source_headline"]].to_csv(
    os.path.join(E.OUT, "somalia_notes_sample.csv"), index=False)

p("\n2. CORRIDORS (fixed in advance; within 25 km)")
p("   Livestock: " + "; ".join(E.SOMALIA_LIVESTOCK))
p("   Other: " + "; ".join(E.SOMALIA_OTHER) + f" (events within {E.MOGADISHU_KM} km of central Mogadishu left out)")
t = s[(s.date >= START)]
p(f"   Events 1997-2025: livestock corridors {int(t.live.sum())}, other corridors {int(t.other.sum())}, of which mention a checkpoint: "
  f"{int((t.live & t.chk).sum())} and {int((t.other & t.chk).sum())}")
dec = lambda m: "; ".join(f"{a}-{min(a + 4, 2025)}: {int(v)}" for a, v in t[m].groupby((t.year // 5) * 5).size().items())
p("   Livestock corridors by five years: " + dec(t.live))
p("   Other corridors by five years:     " + dec(t.other))

PL, PO = E.daily_panel(t[t.live].date, START, END, adha), E.daily_panel(t[t.other].date, START, END, adha)
p("\n3. PRE-EID WINDOW (weeks -8 to -1), all deadly events, Poisson with year and week-of-year effects")
p(f"   {'series':58s}{'change':>7s}   {'log (s.e.)':>12s}   {'t':>6s}   {'events in window':>14s}")
for lab, pp in [("Livestock corridors", PL), ("Other corridors", PO)]:
    b, se, n, _ = E.pooled(pp)
    p(E.line(lab, b, se, n, int(pp.n.sum())))
db, dse = E.diff_pre(PL, PO)
p(f"   {'   difference, livestock minus other':58s}{E.pct(db):+6.0f}%   {db:+.2f} ({dse:.2f})   t={db / dse:+.1f}")
for lab, anchors in [("Placebo, Eid al-Fitr: livestock corridors", fitr)]:
    b, se, n, _ = E.pooled(E.daily_panel(t[t.live].date, START, END, anchors))
    p(E.line(lab, b, se, n, int(t.live.sum())))
pc = E.daily_panel(t[t.chk & s.ok.reindex(t.index)].date, START, END, adha)
b, se, n, _ = E.pooled(pc)
p(E.line("Checkpoint mentions, anywhere in Somalia", b, se, n, int(pc.n.sum())))

p("\n4. BAN YEARS AND HAJJ RESTRICTIONS (livestock corridors; pre-Eid window interacted with the period)")
p("   Full ban = Eid seasons 1998-1999 and 2001-2009. The ban from 2016 was suspended for the Hajj season on some accounts, so 2017-2019")
p("   are shown separately and are not a clean test. 2020-2021 = Hajj closed to foreign pilgrims.")
for lab, yrs in [("full ban (1998-99, 2001-09)", list(range(1998, 2000)) + list(range(2001, 2010))),
                 ("second ban, Hajj exemptions (2017-19)", [2017, 2018, 2019]), ("Hajj restricted (2020-21)", [2020, 2021])]:
    q = PL.copy()
    # the season belongs to the year of its Eid: use the Eid nearest to each day
    eid_year = pd.to_datetime(adha)[np.abs(q.date.values[:, None] - adha[None, :]).argmin(1)].year
    q["z"] = np.isin(eid_year, yrs).astype(int)
    q["prez"] = q.pre * q.z
    n1 = int(q[(q.pre == 1) & (q.z == 1)].n.sum())
    try:
        f = pf.fepois("n ~ pre + prez + wk0 + post | yr + woy", data=q, vcov={"CRV1": "yw"})
        p(f"   {lab:40s} pre-Eid in other years {f.coef()['pre']:+.2f} ({f.se()['pre']:.2f}); extra in these years {f.coef()['prez']:+.2f} "
          f"({f.se()['prez']:.2f}); events in the window in these years: {n1}")
    except Exception as ex:
        p(f"   {lab:40s} not estimable ({n1} events in the window in these years)")

p("   The full-ban years show MORE violence before Eid, the opposite of the prediction, but on 28 events. I have not checked which episodes")
p("   they are; with so few, a single outbreak of fighting that happened to fall before Eid could produce this. Not a test of the idea.")
p("   Checkpoint study (Rift Valley Institute, IPIS, DIIS; report October 2023, maps dated 20 December 2023; 204 checkpoints): the report and")
p("   map pages are not reachable from this environment, and no dataset download link was found in a search. Nothing was saved.")

p("\n5. WEEK BY WEEK (log change, s.e., events)")
wa, wb = E.by_week(PL), E.by_week(PO)
p("   week       " + " ".join(f"{k:>6d}" for k in E.KS))
for lab, w in [("livestock ", wa), ("other     ", wb)]:
    p(f"   {lab} " + " ".join(f"{b:+6.2f}" for b in w.b))
    p("     s.e.     " + " ".join(f"{x:6.2f}" for x in w.se))
    p("     events   " + " ".join(f"{n:6d}" for n in w.n))
pd.concat([wa.assign(series="livestock corridors"), wb.assign(series="other corridors")]).to_csv(
    os.path.join(E.DER, "eid_somalia_event_weeks.csv"), index=False)
E.event_figure([("Within 25 km of the livestock corridors", wa, E.BLUE), ("Mogadishu–Baidoa and Mogadishu–Kismayo roads", wb, E.GREY)],
               "Somalia: deadly events around Eid al-Adha, 1997–2025 (UCDP)", os.path.join(E.OUT, "eid_somalia.png"))
import json  # noqa: E402
json.dump({"live": [float(x) for x in E.pooled(PL)[:3]], "other": [float(x) for x in E.pooled(PO)[:3]], "diff": [float(db), float(dse)],
           "chk_total": int(s.chk.sum()), "chk_pre2010": int(by[by.index < 2010].sum()), "n_live": int(t.live.sum())},
          open(os.path.join(E.DER, "eid_somalia_key.json"), "w"), indent=1)
open(os.path.join(E.OUT, "eid_somalia.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
