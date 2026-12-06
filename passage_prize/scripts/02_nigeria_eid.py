"""
Passage as prize, step 1: Nigeria. Do abductions on the livestock highways shift in the weeks before Eid al-Adha?

Inputs (read only): ../nigeria_acled.csv, ../highway_kidnappings/data/derived/acled_abductions_classified.csv and
road_kidnappings_v2_combined.csv, data/derived/holiday_dates.csv (script 01).
Model: daily counts, Poisson, year and week-of-year fixed effects, standard errors clustered by year-week.
Event week is measured from the nearest Eid al-Adha; week 0 is Eid day and the six days after. 2011 to 19 May 2025.

Run from passage_prize/:  python -I scripts/02_nigeria_eid.py
Writes output/eid_nigeria.txt, output/eid_nigeria.png, data/derived/eid_nigeria_event_weeks.csv
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder from the path
import eidlib as E  # noqa: E402

START, END = "2011-01-01", "2025-05-19"
L = []
p = lambda *a: L.append(" ".join(str(x) for x in a))

a = pd.read_csv(os.path.join(E.ROOT, "nigeria_acled.csv"), low_memory=False)
a["date"] = pd.to_datetime(a.event_date)
a = a[(a.date >= START) & (a.date <= END)].copy()
ab = pd.read_csv(os.path.join(E.ROOT, "highway_kidnappings", "data", "derived", "acled_abductions_classified.csv"), usecols=["event_id_cnty"])
rd = pd.read_csv(os.path.join(E.ROOT, "highway_kidnappings", "data", "derived", "road_kidnappings_v2_combined.csv"), low_memory=False)
rd = rd[rd.source_db == "ACLED"]
a["abd"] = a.event_id_cnty.isin(set(ab.event_id_cnty))
a["road_ab"] = a.event_id_cnty.isin(set(rd[rd.tier.isin(["A_named_corridor", "B_generic_road"])].event_id_cnty))
a["road_all"] = a.event_id_cnty.isin(set(rd.event_id_cnty))
a["trade"] = a.notes.fillna("").str.contains(r"(?i)\btrader|\bcattle|\blivestock|\brams?\b|\bmarket", regex=True)
a["on_corr"] = (E.km_to_route(a.latitude, a.longitude, E.NIGERIA_LIVESTOCK) <= E.BUFFER_KM) & (a.geo_precision <= 2)
adha, fitr = E.holidays("eid_al_adha"), E.holidays("eid_al_fitr")
xmas = pd.to_datetime([f"{y}-12-25" for y in range(2009, 2027)]).values

S = {
    "Road abductions, tiers A and B": a.road_ab,
    "Road abductions, all tiers": a.road_all,
    "Abductions mentioning traders, cattle, rams or markets": a.abd & a.trade,
    "All other abductions": a.abd & ~a.trade,
    "Attacks on civilians without abduction": (a.sub_event_type == "Attack") & ~a.abd,
}
P = {k: E.daily_panel(a[m].date, START, END, adha) for k, m in S.items()}

p("NIGERIA: abductions around Eid al-Adha, 2011 - 19 May 2025 (ACLED)")
p(f"   Eid al-Adha moved from {pd.Timestamp(adha[adha >= np.datetime64('2011-01-01')][0]):%d %b %Y} to 6 Jun 2025 over the sample. "
  f"Most abductions are from 2018 on, when Eid ran from 21 Aug back to 6 Jun,")
p("   so in the years that carry the data Eid always fell in the rainy season. Week-of-year effects are identified, but only from an 11-day shift a year.")
p("\n1. PRE-EID WINDOW (weeks -8 to -1) against other weeks of the same year and season")
p(f"   {'series':58s}{'change':>7s}   {'log (s.e.)':>12s}   {'t':>6s}   {'events in window':>14s}")
for k, pp in P.items():
    b, se, n, _ = E.pooled(pp)
    p(E.line(k, b, se, n, int(pp.n.sum())))

p("\n2. CORRIDOR SPLIT: within 25 km of the three livestock highways (fixed in advance) against everywhere else")
p("   Livestock highways: " + "; ".join(E.NIGERIA_LIVESTOCK))
C = {}
for lab, m in [("Road abductions, all tiers", a.road_all), ("All abductions", a.abd)]:
    pa, pb = E.daily_panel(a[m & a.on_corr].date, START, END, adha), E.daily_panel(a[m & ~a.on_corr].date, START, END, adha)
    C[lab] = (pa, pb)
    for g, pp in [("on the livestock highways", pa), ("elsewhere", pb)]:
        b, se, n, _ = E.pooled(pp)
        p(E.line(f"{lab}, {g}", b, se, n, int(pp.n.sum())))
    db, dse = E.diff_pre(pa, pb)
    p(f"   {'   difference, highways minus elsewhere':58s}{E.pct(db):+6.0f}%   {db:+.2f} ({dse:.2f})   t={db / dse:+.1f}")

p("\n3. PLACEBO WINDOWS (road abductions, all tiers; then all abductions on the livestock highways)")
for lab, anchors in [("Eid al-Fitr, weeks -8 to -1", fitr)]:
    for s, m in [("road abductions, all tiers", a.road_all), ("all abductions on livestock highways", a.abd & a.on_corr)]:
        pp = E.daily_panel(a[m].date, START, END, anchors)
        b, se, n, _ = E.pooled(pp)
        p(E.line(f"{lab}: {s}", b, se, n, int(pp.n.sum())))
p("   Christmas (fixed date, so description only: events per day in the eight weeks before 25 Dec against the rest of the same year)")
for s, m in [("road abductions, all tiers", a.road_all), ("all abductions on livestock highways", a.abd & a.on_corr)]:
    pp = E.daily_panel(a[m].date, START, END, xmas)
    r = pp.groupby("yr").apply(lambda g: pd.Series({"w": g[g.pre == 1].n.mean(), "o": g[g.pre == 0].n.mean()}))
    p(f"   {'   ' + s:58s} {r.w.mean() / r.o.mean():.2f} times the rate in the rest of the year")

p("\n4. WITHOUT 2023 (cash shortage and elections)")
for k in ["Road abductions, all tiers", "All other abductions"]:
    b, se, n, _ = E.pooled(P[k], drop_year=2023)
    p(E.line(k, b, se, n, int(P[k][P[k].yr != 2023].n.sum())))
pa, pb = C["All abductions"]
db, dse = E.diff_pre(pa[pa.yr != 2023], pb[pb.yr != 2023])
p(f"   {'All abductions: highways minus elsewhere':58s}{E.pct(db):+6.0f}%   {db:+.2f} ({dse:.2f})   t={db / dse:+.1f}")

p("\n5. HOW MUCH THE ROAD-ABDUCTION RESULT LEANS ON THE SEASONAL ADJUSTMENT (road abductions, all tiers)")
pr = P["Road abductions, all tiers"].copy()
import pyfixest as pf  # noqa: E402
pr["yq"] = pr.yr.astype(str) + "_" + ((pr.date.dt.month - 1) // 3).astype(str)
for lab, fml, dat in [("year effects only (no season)", "n ~ pre + wk0 + post | yr", pr),
                      ("year and week-of-year effects (main model)", "n ~ pre + wk0 + post | yr + woy", pr),
                      ("year-by-quarter and week-of-year effects", "n ~ pre + wk0 + post | yq + woy", pr),
                      ("main model, 2018 on only", "n ~ pre + wk0 + post | yr + woy", pr[pr.yr >= 2018])]:
    f = pf.fepois(fml, data=dat, vcov={"CRV1": "yw"})
    p(f"   {lab:58s}{E.pct(f.coef()['pre']):+6.0f}%   {f.coef()['pre']:+.2f} ({f.se()['pre']:.2f})")
r = pr[pr.yr.between(2019, 2024)].groupby("yr").apply(lambda g: g[g.pre == 1].n.mean() / g[g.pre == 0].n.mean())
p("   Raw rate in the window over the rate in the rest of the same year: " + "; ".join(f"{y} {v:.2f}" for y, v in r.items()))
sh = []
for w in range(-24, 26, 2):
    b, se, n, _ = E.pooled(E.daily_panel(a[a.road_all].date, START, END, (pd.to_datetime(adha) + pd.Timedelta(weeks=w)).values))
    sh.append((w, b, b / se))
sh = pd.DataFrame(sh, columns=["w", "b", "t"])
p("   Eid date moved by a number of weeks (log change): " + "  ".join(f"{w:+d}: {b:+.2f}" for w, b in zip(sh.w, sh.b) if w % 4 == 0))
far = sh[sh.w.abs() >= 10]
p(f"   Of {len(far)} false dates ten or more weeks away, {int((far.t.abs() >= abs(sh[sh.w == 0].t.iloc[0])).sum())} give a t-statistic as large as the true date's "
  f"({sh[sh.w == 0].t.iloc[0]:.1f}); the largest is {far.t.abs().max():.1f}")
p("   Reading: the raw rise is small (between -2% and +27% a year in 2019-24). The +50% appears once the season is taken out, because the window fell in")
p("   the rainy months, when road abductions are otherwise low. Eid stayed between June and August in every year with real counts, so this")
p("   rests on seven or eight years and an 11-day shift a year.")

p("\n6. WEEK BY WEEK, all abductions (log change, s.e., events)")
wa, wb = E.by_week(C["All abductions"][0]), E.by_week(C["All abductions"][1])
p("   week      " + " ".join(f"{k:>6d}" for k in E.KS))
p("   highways  " + " ".join(f"{b:+6.2f}" for b in wa.b))
p("     s.e.    " + " ".join(f"{s:6.2f}" for s in wa.se))
p("     events  " + " ".join(f"{n:6d}" for n in wa.n))
p("   elsewhere " + " ".join(f"{b:+6.2f}" for b in wb.b))
p("     s.e.    " + " ".join(f"{s:6.2f}" for s in wb.se))
p("     events  " + " ".join(f"{n:6d}" for n in wb.n))
pd.concat([wa.assign(series="livestock highways"), wb.assign(series="elsewhere")]).to_csv(os.path.join(E.DER, "eid_nigeria_event_weeks.csv"), index=False)
wr, wo = E.by_week(P["Road abductions, all tiers"]), E.by_week(P["All other abductions"])
p("   road abductions, all tiers " + " ".join(f"{b:+6.2f}" for b in wr.b))
p("     events                   " + " ".join(f"{n:6d}" for n in wr.n))
pd.concat([wr.assign(series="road abductions, all tiers"), wo.assign(series="all other abductions")]).to_csv(
    os.path.join(E.DER, "eid_nigeria_event_weeks_road.csv"), index=False)
E.event_figure([("Road abductions (travellers and named roads)", wr, E.BLUE), ("All other abductions", wo, E.GREY)],
               "Nigeria: abductions around Eid al-Adha, 2011–2025", os.path.join(E.OUT, "eid_nigeria.png"))
import json  # noqa: E402
K = {}
for key, lab in [("road_all", "Road abductions, all tiers"), ("road_ab", "Road abductions, tiers A and B"), ("other_abd", "All other abductions"),
                 ("attacks", "Attacks on civilians without abduction")]:
    b, se, n, _ = E.pooled(P[lab])
    K[key] = [b, se, n]
pa, pb = C["Road abductions, all tiers"]
K["road_on"], K["road_off"], K["road_diff"] = E.pooled(pa)[:3], E.pooled(pb)[:3], E.diff_pre(pa, pb)
K["fitr_road"] = E.pooled(E.daily_panel(a[a.road_all].date, START, END, fitr))[:3]
K["raw_only_year_fe"] = [float(pf.fepois("n ~ pre + wk0 + post | yr", data=pr, vcov={"CRV1": "yw"}).coef()["pre"])]
json.dump({k: [float(x) for x in v] for k, v in K.items()}, open(os.path.join(E.DER, "eid_nigeria_key.json"), "w"), indent=1)
open(os.path.join(E.OUT, "eid_nigeria.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
