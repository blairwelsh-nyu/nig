"""
Sit-at-home satellite validation, step 2: does daily TROPOMI NO2 reproduce the 2021-22 Monday gap that the Meta
movement data show?  Follows docs/HANDOFF_sitathome_satellite_validation.md.

Inputs: data/derived/sitathome_no2_city_day.csv and sitathome_no2_zone_day.csv (script 40),
        data/derived/sitathome_lga_week.csv and sitathome_lga_summary.csv (script 31, the Meta benchmark),
        data/derived/sitathome_s2_monday_scenes.csv (script 42).
Outcome: log of mean tropospheric NO2 over the city footprint (micromol per sq m), on days when at least half the
         footprint (and at least two cells) passes the quality filter. Second outcome: city minus background ring.

Run from highway_kidnappings/:  python -I scripts/41_sitathome_satellite_validation.py
Writes output/sitathome_satellite_validation.txt and output/sitathome_satellite_no2.png
"""
import os
import warnings

import matplotlib
import numpy as np
import pandas as pd
import pyfixest as pf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DER, OUT = os.path.join(PROJ, "data", "derived"), os.path.join(PROJ, "output")
BLUE, GREY, LIGHT = "#257de0", "#6b7280", "#b6bcc6"
L = []
p = lambda *a: L.append(" ".join(str(x) for x in a))
START, ONE_DAY, GAP0 = pd.Timestamp("2021-08-09"), pd.Timestamp("2021-05-31"), pd.Timestamp("2021-05-29")
N = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# shutdowns on days other than Mondays, from part B of sitathome_compliance.txt (weekdays only)
SHUT = pd.to_datetime(["2021-09-09", "2021-09-14", "2021-10-01", "2021-10-21", "2021-11-05", "2021-11-10", "2022-01-18",
                       "2022-01-19", "2022-02-16", "2022-04-08", "2022-05-17", "2022-05-18"])
META = {"Onitsha": ["OnitshaNorth", "OnitshaSouth"], "Aba": ["AbaNorth", "AbaSouth", "OsisiomaNgwa"],
        "Enugu": ["EnuguEast", "EnuguNorth", "EnuguSouth"], "Owerri": ["OwerriMunicipal", "OwerriNorth", "OwerriWest"],
        "Umuahia": ["UmuahiaNorth", "UmuahiaSouth"], "Awka": ["AwkaSouth", "AwkaNorth"], "Nnewi": ["NnewiNorth", "NnewiSouth"],
        "Abakaliki": ["Abakaliki", "Ebonyi"], "Asaba": ["OshimiliSouth"], "Benin City": ["Oredo", "Egor", "Ikpoba-Okha"],
        "Port Harcourt": ["PortHarcourt", "Obio/Akpor"], "Uyo": ["Uyo"], "Calabar": ["Calabar"], "Makurdi": ["Makurdi"],
        "Warri": ["WarriSouth", "Uvwie"]}

a = pd.read_csv(os.path.join(DER, "sitathome_no2_city_day.csv"), parse_dates=["date"])
a["dow"] = a.date.dt.dayofweek
a["usable"] = (a.version == "RPRO020400") & (a.good_city >= np.maximum(2, np.ceil(a.cells_city / 2))) & (a.no2_city > 0)
d = a[a.usable].copy()
d["y"] = np.log(d.no2_city)
d["enh"] = np.where(d.good_ring >= 20, d.no2_city - d.no2_ring, np.nan)
d["cd"] = d.city + "_" + d.dow.astype(str)
d["ds"] = d.date.dt.strftime("%Y%m%d")
d["cym"] = d.city + "_" + d.date.dt.strftime("%Y%m")
d["week"] = (d.date - pd.to_timedelta(d.dow, unit="D")).dt.strftime("%Y%m%d")
d["cw"] = d.city + "_" + d.week
d["post"] = (d.date >= START).astype(int)
for i, n in enumerate(N):
    d[n] = (d.dow == i).astype(int)
    d["tp" + n] = d.treated * d.post * d[n]
d["tp"] = d.treated * d.post
d["pMon"] = d.post * d.Mon
YL = {"y": "log NO2", "enh": "city minus ring"}


def est(f, k):
    return f"{f.coef()[k]:+.3f} ({f.se()[k]:.3f})"


# ------------------------------------------------------------------ coverage
p("0. DATA")
p(f"   {a.date.nunique()} days, 1 Jan 2019 - 22 May 2022; {a.city.nunique()} cities (8 treated, 7 control); one orbit a day, about 13:30 local")
p(f"   City-days: {len(a)}; usable (half the footprint passes the quality filter): {len(d)} ({len(d) / len(a):.0%})")
p(f"   Mean NO2 over cities {d.no2_city.mean():.1f}, over background rings {d.no2_ring.mean():.1f} micromol per sq m: "
  f"the city adds about {d.enh.mean():.0f} on a background of {d.no2_ring.mean():.0f}")
p(f"   Day-to-day noise: standard deviation of log NO2 within a city and month = {d.groupby('cym').y.transform(lambda x: x - x.mean()).std():.2f}")
p(f"   Processor: {(a.version == 'RPRO020400').mean():.1%} of city-days are the reprocessed version 2.4.0; the rest "
  f"({a[a.version != 'RPRO020400'].date.nunique()} days with no orbit or another version) are dropped")

# ------------------------------------------------------------------ 1 positive control
pre = d[d.date < GAP0]
p("\n1. POSITIVE CONTROL: the ordinary Sunday dip, 1 Jan 2019 - 28 May 2021 (before any sit-at-home)")
p("   Day relative to Tuesday-Friday, city-by-month fixed effects, standard errors clustered by date")
for lab, s in [("all 15 cities", pre), ("all, before COVID (to 15 Mar 2020)", pre[pre.date < "2020-03-16"]),
               ("treated cities", pre[pre.treated == 1]), ("control cities", pre[pre.treated == 0])]:
    for y in ["y", "enh"]:
        f = pf.feols(f"{y} ~ Mon + Sat + Sun | cym", data=s, vcov={"CRV1": "ds"})
        p(f"   {lab:36s}{YL[y]:16s} Sunday {est(f, 'Sun')}  Saturday {est(f, 'Sat')}  Monday {est(f, 'Mon')}  n={f._N}")
sun = {c: pf.feols("y ~ Mon + Sat + Sun | cym", data=s, vcov="hetero") for c, s in pre.groupby("city")}
p("   Sunday, log NO2, by city: " + "; ".join(f"{c} {f.coef()['Sun']:+.2f}" for c, f in sun.items()))
p(f"   Cities with a negative Sunday coefficient: {sum(f.coef()['Sun'] < 0 for f in sun.values())} of {len(sun)}; "
  f"with |t| above 2: {sum(f.tstat()['Sun'] < -2 for f in sun.values())}")
f0 = pf.feols("y ~ Mon + Sat + Sun | cym", data=pre, vcov={"CRV1": "ds"})
SUN = f0.coef()["Sun"]

# ------------------------------------------------------------------ 2 main test
m = d[((d.date < GAP0) | (d.date >= START)) & (d.dow < 5)]
p("\n2. MAIN TEST: treated x after 9 Aug 2021 x Monday, weekdays only")
p("   Pre-period 1 Jan 2019 - 28 May 2021, post 9 Aug 2021 - 22 May 2022. Monday is measured against Tuesday-Friday")
p("   in the same cities and period (treated x after is in the model). City-by-weekday and date fixed effects.")
p(f"   {'outcome':17s}{'fixed effects':28s}{'Monday (s.e. by city)':>24s}{'t':>7s}{'s.e. by date':>14s}{'n':>7s}")
MAIN = {}
for y in ["y", "enh"]:
    for fe, lab in [("cd + ds", "city-weekday, date"), ("cd + ds + cw", "  + city-week")]:
        f = pf.feols(f"{y} ~ tpMon + tp | {fe}" if fe == "cd + ds" else f"{y} ~ tpMon | {fe}", data=m, vcov={"CRV1": "city"})
        g = pf.feols(f"{y} ~ tpMon + tp | {fe}" if fe == "cd + ds" else f"{y} ~ tpMon | {fe}", data=m, vcov={"CRV1": "ds"})
        MAIN[(y, fe)] = f
        p(f"   {YL[y]:17s}{lab:28s}{est(f, 'tpMon'):>24s}{f.tstat()['tpMon']:7.2f}{g.se()['tpMon']:14.3f}{f._N:7d}")
fm = MAIN[("y", "cd + ds")]
B, SE = fm.coef()["tpMon"], fm.se()["tpMon"]
f = pf.feols("y ~ tpMon + tp | cd + ds", data=m[m.city != "Asaba"], vcov={"CRV1": "city"})
p(f"   log NO2 without Asaba (6 km from Onitsha, so the two cannot be told apart from orbit): {est(f, 'tpMon')}")
nm = m[(m.treated == 1) & (m.post == 1) & (m.Mon == 1)]
p(f"   Usable treated city-Mondays after 9 Aug 2021: {len(nm)} of {8 * 41} ({len(nm) / (8 * 41):.0%}), on {nm.date.nunique()} of 41 Mondays")
p(f"   Reading: a Monday effect of {B:+.3f} is a {100 * (np.exp(B) - 1):+.1f}% change in the NO2 column. The ordinary Sunday dip is {100 * (np.exp(SUN) - 1):+.1f}%.")

# ------------------------------------------------------------------ 3 placebos
p("\n3. PLACEBOS (log NO2)")
p("   a. Other weekdays, same model, each against the remaining Tuesday-Friday days:")
p("      " + "  ".join(f"{x} {est(pf.feols(f'y ~ tpMon + tp{x} + tp | cd + ds', data=m, vcov={'CRV1': 'city'}), 'tp' + x)}"
                      for x in ["Tue", "Wed", "Thu", "Fri"]))
p("   b. Monday x after 9 Aug 2021 within each group (city-weekday and city-week fixed effects):")
for lab, s in [("treated cities", m[m.treated == 1]), ("control cities", m[m.treated == 0])]:
    f = pf.feols("y ~ pMon | cd + cw", data=s, vcov={"CRV1": "ds"})
    p(f"      {lab:16s} {est(f, 'pMon')}  t={f.tstat()['pMon']:.2f}  (s.e. by date)")
q = d[(d.date < GAP0) & (d.dow < 5)].copy()
q["fp"] = ((q.date >= "2019-08-09") & (q.date <= "2020-05-22")).astype(int)
q["ftp"], q["ftpMon"] = q.treated * q.fp, q.treated * q.fp * q.Mon
f = pf.feols("y ~ ftpMon + ftp | cd + ds", data=q, vcov={"CRV1": "city"})
p(f"   c. False start two years early (9 Aug 2019 - 22 May 2020 against the rest of the pre-period): {est(f, 'ftpMon')}  t={f.tstat()['ftpMon']:.2f}")

# ------------------------------------------------------------------ 4 agreement with the Meta benchmark
wk = pd.read_csv(os.path.join(DER, "sitathome_lga_week.csv"))
nm2 = pd.read_csv(os.path.join(DER, "sitathome_lga_summary.csv"))[["lga", "NAME_2"]]
wk = wk.merge(nm2, on="lga")
lg = {n: c for c, ns in META.items() for n in ns}
wk["city"] = wk.NAME_2.map(lg)
mg = wk.dropna(subset=["city"]).groupby(["city", "week"]).gap_mv.mean().rename("meta").reset_index()
mg["week"] = mg.week.str.replace("-", "")
wd = d[d.dow < 5]
sg = (wd[wd.Mon == 1].set_index("cw").y - wd[wd.Mon == 0].groupby("cw").y.mean()).rename("sat").dropna().reset_index()
sg["n_other"] = sg.cw.map(wd[wd.Mon == 0].groupby("cw").size())
sg[["city", "week"]] = sg.cw.str.rsplit("_", n=1, expand=True)
sg = sg[sg.n_other >= 2].merge(mg, on=["city", "week"])
sg["treated"] = sg.city.map(d.groupby("city").treated.first())
sg["post"] = (sg.week >= "20210809").astype(int)
p("\n4. AGREEMENT WITH THE META BENCHMARK, city-weeks from March 2020 with a usable Monday and 2+ other weekdays")
p(f"   Satellite gap = Monday minus mean of Tuesday-Friday, log NO2. Meta gap = same for movement (pp), LGAs of the city.")
p(f"   Cities matched to Meta LGAs: {sg.city.nunique()} of 15 (" + ", ".join(sorted(set(META) - set(sg.city))) + " not covered by Meta)")
for lab, s in [("all city-weeks", sg), ("treated cities, after 9 Aug 2021", sg[(sg.treated == 1) & (sg.post == 1)]),
               ("everything else", sg[~((sg.treated == 1) & (sg.post == 1))])]:
    p(f"   {lab:36s} n={len(s):4d}  correlation {s.sat.corr(s.meta):+.3f}  mean Meta gap {s.meta.mean():+6.1f} pp  mean satellite gap {s.sat.mean():+.3f}")
f = pf.feols("sat ~ meta", data=sg, vcov={"CRV1": "city"})
p(f"   Slope: satellite gap per 10 pp of Meta gap = {10 * f.coef()['meta']:+.4f} ({10 * f.se()['meta']:.4f}); "
  f"a 33 pp fall in movement goes with a {100 * (np.exp(-33 * f.coef()['meta']) - 1):+.1f}% change in NO2")

# ------------------------------------------------------------------ 5 known single days
e = d[d.dow < 5].copy()
e["shut"] = e.date.isin(SHUT).astype(int) * e.treated
e["may31"] = (e.date == ONE_DAY).astype(int) * e.treated
f = pf.feols("y ~ shut + tpMon + tp | cd + ds", data=e[e.date != ONE_DAY], vcov={"CRV1": "ds"})
SHUT_B, SHUT_T = f.coef()["shut"], f.tstat()["shut"]
p("\n5. KNOWN SINGLE DAYS (log NO2, treated cities against control cities on the day, same model, s.e. clustered by date)")
p(f"   Twelve weekday shutdowns other than Mondays, pooled: {est(f, 'shut')}  t={SHUT_T:.2f}; "
  f"usable treated city-days {int(e.shut.sum())} of {8 * len(SHUT)}, on {e[e.shut == 1].date.nunique()} of {len(SHUT)} dates")
p(f"   That is {100 * (np.exp(SHUT_B) - 1):+.0f}%, four times the Sunday dip and more than the city's whole share of the column "
  f"(about {100 * d.enh.mean() / d.no2_city.mean():.0f}%), so part of it is noise from a dozen dates. Right sign, not a size to rely on.")
p(f"   Monday 31 May 2021: usable in {int(e.may31.sum())} of 8 treated cities (rainy season), so no test")
byd = e[e.date.isin(SHUT)].groupby("date").treated.agg(["sum", "size"])
p("   Usable treated / all cities by date: " + "; ".join(f"{k:%d %b %y} {int(v['sum'])}/{int(v['size'])}" for k, v in byd.iterrows()))

# ------------------------------------------------------------------ 6 missing data
mon = a[(a.dow == 0)].assign(mo=lambda x: x.date.dt.month)
lost = 1 - mon.groupby("mo").usable.mean()
p("\n6. MISSING DATA: share of city-Mondays with no usable reading, by calendar month (2019-22)")
p("   " + "  ".join(f"{pd.Timestamp(2021, k, 1):%b} {v:.0%}" for k, v in lost.items()))
p(f"   Dry season (Nov-Mar) {1 - mon[mon.mo.isin([11, 12, 1, 2, 3])].usable.mean():.0%} lost; rainy season (Apr-Oct) {1 - mon[mon.mo.isin([4, 5, 6, 7, 8, 9, 10])].usable.mean():.0%} lost")

# ------------------------------------------------------------------ 7 power
p("\n7. POWER AND POOLING")
p(f"   Standard error on the Monday effect {SE:.3f}, so the smallest effect detectable at t = 3 is {100 * (np.exp(-3 * SE) - 1):.0f}%;")
p(f"   with 80% power at the 5% level, {100 * (np.exp(-2.8 * SE) - 1):.0f}%. A Monday as quiet as a Sunday would be {100 * (np.exp(SUN) - 1):+.0f}%.")
k = np.sqrt((1 / 235 + 1 / 125) / (1 / 41 + 1 / 125))
p(f"   Extending to February 2026 (235 Mondays instead of 41) would cut the standard error on the AVERAGE effect to about {SE * k:.3f}.")
p(f"   One calendar year on its own (about 52 Mondays) would have a standard error of about {SE * np.sqrt((1 / 52 + 1 / 125) / (1 / 41 + 1 / 125)):.3f}.")

zd = pd.read_csv(os.path.join(DER, "sitathome_no2_zone_day.csv"), dtype={"date": str})
zd["date"] = pd.to_datetime(zd.date)
zd = zd[zd.version == "RPRO020400"]
p("   Pooling over space instead: every populated cell of the five states against every populated cell of the")
p("   neighbouring states (log ratio by day, month fixed effects, weekdays, robust s.e.; days with 30%+ of cells usable)")
ZONE = {}
for thr in [300, 1000]:
    z = zd[(zd[f"good_se_{thr}"] >= 0.3 * zd[f"cells_se_{thr}"]) & (zd[f"good_nb_{thr}"] >= 0.3 * zd[f"cells_nb_{thr}"])].copy()
    z = z[(z[f"no2_se_{thr}"] > 0) & (z[f"no2_nb_{thr}"] > 0)]
    z["dl"] = np.log(z[f"no2_se_{thr}"]) - np.log(z[f"no2_nb_{thr}"])
    z["dow"], z["ym"] = z.date.dt.dayofweek, z.date.dt.strftime("%Y%m")
    z["post"] = (z.date >= START).astype(int)
    z["pMon"] = z.post * (z.dow == 0)
    zz = z[((z.date < GAP0) | (z.date >= START)) & (z.dow < 5)]
    f = pf.feols("dl ~ pMon + post + C(dow) | ym", data=zz, vcov="hetero")
    ZONE[thr] = f
    p(f"   cells with {thr}+ people per sq km ({int(zd[f'cells_se_{thr}'].iloc[0])} inside, {int(zd[f'cells_nb_{thr}'].iloc[0])} outside): "
      f"Monday x after {est(f, 'pMon')}  t={f.tstat()['pMon']:.2f}; usable post Mondays {int(zz.pMon.sum())} of 41")

s2 = pd.read_csv(os.path.join(DER, "sitathome_s2_monday_scenes.csv"), parse_dates=["date"])
s2 = s2[s2.date.dt.year <= 2025]
p("\n8. OTHER PRODUCTS")
p("   VIIRS Black Marble night lights (VNP46A2): not tested. NASA's download hosts are not reachable from this environment and")
p("   need a NASA Earthdata login; Google Earth Engine is reachable but needs a credential.")
p("   Sentinel-2, Monday passes (tile-level cloud cover from scene metadata, no imagery read), yearly average 2021-25:")
for c, g in s2.groupby("city"):
    n = g.date.dt.year.nunique()
    p(f"     {c:8s} {len(g) / n:.0f} Monday passes a year; {(g.cloud_pct < 50).sum() / n:.0f} under 50% cloud; {(g.cloud_pct < 20).sum() / n:.0f} under 20% cloud")
p("   Too few to follow a weekly behaviour. Truck detection was not attempted.")
p("   Google Community Mobility Reports: the download host is not reachable from this environment. Not checked.")
p("   Meta: a draft request is in docs/DRAFT_meta_data_request.md. It has not been sent.")

# ------------------------------------------------------------------ verdict
t = fm.tstat()["tpMon"]
fz = ZONE[300]
head = [
    "CAN SATELLITES SEE THE MONDAY SIT-AT-HOME?  TROPOMI NO2, validation window 1 Jan 2019 - 22 May 2022",
    f"VERDICT: DOES NOT PASS. NO2 sees the ordinary Sunday dip ({100 * (np.exp(SUN) - 1):+.0f}%, t = {f0.tstat()['Sun']:.1f}) but not the Monday sit-at-home.",
    f"Across city footprints the Monday effect is {100 * (np.exp(B) - 1):+.0f}% (t = {t:.1f}), the same size as a false start two years early; "
    f"pooled over the whole zone it is {100 * (np.exp(fz.coef()['pMon']) - 1):+.0f}% (t = {fz.tstat()['pMon']:.1f}); "
    f"the correlation with the Meta gap across city-weeks is {sg.sat.corr(sg.meta):+.2f}.",
    "Night lights and Google mobility could not be reached here; Sentinel-2 has about 5 Monday passes a year under 50% cloud. The paper depends on Meta access.",
    ""]
open(os.path.join(OUT, "sitathome_satellite_validation.txt"), "w").write("\n".join(head + L) + "\n")
print("\n".join(head + L))

# ------------------------------------------------------------------ figure
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.25, 1]})
for ax in axes:
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#c9ced6")
    ax.grid(axis="y", color="#e6e9ee", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors="#4b5563", labelsize=9, length=0)
ax = axes[0]
g = (wd[wd.Mon == 1].set_index("cw").y - wd[wd.Mon == 0].groupby("cw").y.mean()).rename("gap").dropna().reset_index()
g[["city", "week"]] = g.cw.str.rsplit("_", n=1, expand=True)
g["treated"] = g.city.map(d.groupby("city").treated.first())
g["half"] = pd.to_datetime(g.week).dt.to_period("2Q").dt.start_time + pd.Timedelta(days=91)
hh = g.groupby(["half", "treated"]).gap.agg(["mean", "sem"]).unstack()
ax.axhline(0, color="#9aa1ab", lw=0.8)
for tr, col, lab in [(0, GREY, "Control cities"), (1, BLUE, "South-East cities")]:
    ax.errorbar(hh.index + pd.Timedelta(days=-8 + 16 * tr), 100 * hh[("mean", tr)], yerr=100 * hh[("sem", tr)], color=col, lw=1.8,
                marker="o", ms=4, capsize=0, elinewidth=1)
    ax.text(hh.index[-1] + pd.Timedelta(days=40), 100 * hh[("mean", tr)].iloc[-1], lab, color=col, fontsize=9, va="center",
            fontweight="bold" if tr else "normal")
ax.axvline(START, color="#9aa1ab", lw=0.8, ls=(0, (3, 3)))
ax.text(START - pd.Timedelta(days=8), ax.get_ylim()[0], "Weekly order starts\n9 Aug 2021", fontsize=8, color="#4b5563", ha="right", va="bottom")
ax.set_xlim(hh.index[0] - pd.Timedelta(days=60), hh.index[-1] + pd.Timedelta(days=330))
ax.set_xticks(pd.to_datetime(["2019-01-01", "2020-01-01", "2021-01-01", "2022-01-01"]))
ax.set_xticklabels(["2019", "2020", "2021", "2022"])
ax.set_ylabel("Monday minus Tue–Fri NO$_2$ (%, half-year means)", fontsize=9, color="#4b5563")
ax.set_title("NO$_2$ on Mondays against other weekdays", fontsize=10.5, loc="left", color="#111827")
ax = axes[1]
for sel, col, al in [(~((sg.treated == 1) & (sg.post == 1)), LIGHT, 0.6), ((sg.treated == 1) & (sg.post == 1), BLUE, 0.8)]:
    ax.scatter(sg.meta[sel], 100 * sg.sat[sel], s=10, color=col, alpha=al, lw=0)
ax.axhline(0, color="#9aa1ab", lw=0.8)
ax.set_xlabel("Meta: Monday minus Tue–Fri movement (pp)", fontsize=9, color="#4b5563")
ax.set_ylabel("NO$_2$: Monday minus Tue–Fri (%)", fontsize=9, color="#4b5563")
ax.set_ylim(-150, 150)
ax.set_title(f"Same city and week in both sources (correlation {sg.sat.corr(sg.meta):+.2f})", fontsize=10.5, loc="left", color="#111827")
ax.text(-58, 128, "South-East cities after 9 Aug 2021", color=BLUE, fontsize=9, fontweight="bold")
ax.text(-58, 108, "All other city-weeks", color="#8b929c", fontsize=9)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "sitathome_satellite_no2.png"), dpi=200)
