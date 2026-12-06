"""
Ransom market, first build: did Nigeria's early-2023 cash shortage reduce kidnapping, and what else moved?

Inputs (already in this repo, read only):
  ../nigeria_acled.csv                                         ACLED Nigeria, all event types, to 2025-05-19
  ../highway_kidnappings/data/derived/acled_abductions_classified.csv   abduction events (script 01 of that project)

Shortage window: weeks ending 5 Feb - 12 Mar 2023 (old notes were to lapse 31 Jan, then 10 Feb; the Supreme
Court ruled on 3 Mar; the central bank complied on 13 Mar). "Run-up" = four weeks before (withdrawal limits),
"after" = seven weeks after. Elections fell on 25 Feb and 18 Mar 2023.

Model: weekly counts, Poisson, year and week-of-year fixed effects, robust standard errors, Jan 2021 - May 2025.

Run from ransom_market/:  python -I scripts/01_cash_shortage_event_study.py
Writes output/cash_shortage_event_study.txt, output/cash_shortage_weekly.png, output/ransom_amounts.csv
"""
import os
import re
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as md
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyfixest as pf

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(os.path.dirname(HERE), "output")
os.makedirs(OUT, exist_ok=True)
L = []
P = lambda *a: L.append(" ".join(str(x) for x in a))

a = pd.read_csv(os.path.join(ROOT, "nigeria_acled.csv"), low_memory=False)
a["date"] = pd.to_datetime(a.event_date)
ab = pd.read_csv(os.path.join(ROOT, "highway_kidnappings", "data", "derived", "acled_abductions_classified.csv"),
                 usecols=["event_id_cnty"])
a["abd"] = a.event_id_cnty.isin(set(ab.event_id_cnty))
n = a.notes.fillna("")
NE = ["Borno", "Yobe", "Adamawa"]
NW = ["Zamfara", "Katsina", "Sokoto", "Kaduna", "Kebbi", "Niger"]
cash_words = n.str.contains(r"(?i)naira|new notes|old notes|cash scarcity|cash crunch|currency redesign|scarcity of cash")

S = {
    "Abductions": a.abd,
    "Abductions, six north-west states": a.abd & a.admin1.isin(NW),
    "Abductions, Borno/Yobe/Adamawa": a.abd & a.admin1.isin(NE),
    "Abductions, rest of Nigeria": a.abd & ~a.admin1.isin(NW + NE),
    "Abductions by rebel groups (Boko Haram, ISWAP)": a.abd & (a.inter1 == "Rebel group"),
    "Abductions by militias and unidentified gunmen": a.abd & a.inter1.isin(["Political militia", "Identity militia"]),
    "Attacks on civilians without abduction": (a.sub_event_type == "Attack") & ~a.abd,
    "Armed clashes without abduction": (a.sub_event_type == "Armed clash") & ~a.abd,
    "Reported deaths (all events)": None,
    "Livestock theft mentioned, no abduction": n.str.contains(r"(?i)rustl|cattle|cows|livestock") & ~a.abd
                                               & a.event_type.isin(["Violence against civilians", "Battles", "Strategic developments"]),
    "Looting / property destruction": a.sub_event_type == "Looting/property destruction",
    "Armed robbery mentioned, no abduction": n.str.contains(r"(?i)\brobb") & ~a.abd,
    "Protests and riots mentioning cash or naira": a.event_type.isin(["Protests", "Riots"]) & cash_words,
    "Other protests and riots": a.event_type.isin(["Protests", "Riots"]) & ~cash_words,
}
WEEKS = pd.date_range("2021-01-03", "2025-05-18", freq="W-SUN")


def weekly(mask, value=None):
    d = a if mask is None else a[mask]
    s = d.set_index("date")
    w = (s.fatalities.resample("W-SUN").sum() if value == "deaths" else s.resample("W-SUN").size())
    w = w.reindex(WEEKS, fill_value=0).rename("n").reset_index().rename(columns={"index": "date"})
    w["wk"] = w.date.dt.isocalendar().week.astype(int)
    w["yr"] = w.date.dt.isocalendar().year.astype(int)
    w["runup"] = ((w.date >= "2023-01-08") & (w.date <= "2023-01-29")).astype(int)
    w["short"] = ((w.date >= "2023-02-05") & (w.date <= "2023-03-12")).astype(int)
    w["after"] = ((w.date >= "2023-03-19") & (w.date <= "2023-04-30")).astype(int)
    return w


pct = lambda b: 100 * (np.exp(b) - 1)
P("ACLED Nigeria events:", len(a), "| abduction events:", int(a.abd.sum()), "| weeks in model:", len(WEEKS))
P("")
P("A. Change during the cash shortage, relative to the usual level for that year and week of year")
P(f"   {'series':50s} {'shortage':>22s} {'run-up':>10s} {'after':>10s}  events in shortage weeks")
for lab, mask in S.items():
    w = weekly(mask, "deaths" if mask is None else None)
    f = pf.fepois("n ~ runup + short + after | yr + wk", data=w, vcov="hetero")
    c, s = f.coef(), f.se()
    P(f"   {lab:50s} {pct(c['short']):6.0f}% ({c['short']:5.2f}, SE {s['short']:.2f}) {pct(c['runup']):8.0f}% {pct(c['after']):8.0f}%"
      f"   {int(w.n[w.short == 1].sum())}")

P("")
P("B. Election placebo: abduction events in the six weeks around the 2019 elections (23 Feb, 9 Mar 2019)")
for y in (2019, 2023):
    cur = int((a.abd & (a.date >= f"{y}-01-30") & (a.date <= f"{y}-03-12")).sum())
    bef = int((a.abd & (a.date >= f"{y-1}-11-07") & (a.date <= f"{y}-01-29")).sum())
    P(f"   {y}: {cur} events in 30 Jan-12 Mar ({cur/6:.1f} a week) against {bef} in the 12 weeks before ({bef/12:.1f} a week):"
      f" {100*((cur/6)/(bef/12)-1):.0f}%")

P("")
P("C. Where cash protests and riots happened (30 Jan-12 Mar 2023), by state, and the abduction drop there")
cr = a[a.event_type.isin(["Protests", "Riots"]) & cash_words & (a.date >= "2023-01-09") & (a.date <= "2023-03-19")]
bystate = cr.groupby("admin1").size().sort_values(ascending=False)
P("   cash protest/riot events:", int(len(cr)), "in", bystate.size, "states; top:", bystate.head(8).to_dict())
hit = set(bystate[bystate >= 3].index)
for lab, m in [("states with 3+ cash protests/riots", a.abd & a.admin1.isin(hit)),
               ("other states", a.abd & ~a.admin1.isin(hit))]:
    w = weekly(m)
    f = pf.fepois("n ~ runup + short + after | yr + wk", data=w, vcov="hetero")
    P(f"   abductions, {lab:36s} {pct(f.coef()['short']):5.0f}% (SE {f.se()['short']:.2f})")

# ---- ransom amounts from narratives
AMT = re.compile(r"(?i)(?:N|NGN|₦)?\s?(\d[\d,]*(?:\.\d+)?)\s?(million|billion|thousand|m\b|k\b)?\s?(naira|NGN)?")


def amounts(s):
    out = []
    for seg in re.split(r"(?<=[.;])\s", s):
        if not re.search(r"(?i)ransom", seg):
            continue
        for m in AMT.finditer(seg):
            v = float(m.group(1).replace(",", ""))
            u = (m.group(2) or "").lower()
            if u in ("million", "m"):
                v *= 1e6
            elif u == "billion":
                v *= 1e9
            elif u in ("thousand", "k"):
                v *= 1e3
            elif not m.group(3):
                continue
            if v >= 1e4:
                kind = "paid" if re.search(r"(?i)\bpaid\b|payment of|after paying|was paid|were paid", seg) else "demanded"
                out.append((v, kind))
    return out


rows = []
for _, r in a[a.abd].iterrows():
    for v, kind in amounts(str(r.notes)):
        rows.append((r.event_id_cnty, r.event_date, r.admin1, kind, v))
ra = pd.DataFrame(rows, columns=["event_id_cnty", "event_date", "admin1", "kind", "naira"])
ra.to_csv(os.path.join(OUT, "ransom_amounts.csv"), index=False)
ra["date"] = pd.to_datetime(ra.event_date)
top = ra.sort_values("naira", ascending=False).drop_duplicates(["event_id_cnty", "kind"])
P("")
P("D. Ransom amounts parsed from abduction narratives (largest figure per event and kind), millions of naira")
P("   events with a demanded amount:", int((top.kind == "demanded").sum()), "| with a paid amount:", int((top.kind == "paid").sum()))
dem = top[top.kind == "demanded"].copy()
dem["half"] = dem.date.dt.year.astype(str) + np.where(dem.date.dt.month <= 6, " H1", " H2")
t = dem[dem.date >= "2021-01-01"].groupby("half").naira.agg(n="size", median=lambda s: s.median() / 1e6,
                                                            p25=lambda s: s.quantile(.25) / 1e6, p75=lambda s: s.quantile(.75) / 1e6)
P(t.round(1).to_string())
sh = dem[(dem.date >= "2023-01-30") & (dem.date <= "2023-03-12")]
P(f"   demanded amounts inside the shortage window: n={len(sh)}, median {sh.naira.median()/1e6 if len(sh) else float('nan'):.1f}")
kind_words = n.str.contains(r"(?i)foodstuff|food items|bags of rice|recharge card|motorcycles?\b.{0,40}ransom|ransom.{0,60}motorcycle")
P("   abduction narratives mentioning ransom in kind (food, motorcycles, phone credit), by year:",
  {y: int((a.abd & kind_words & (a.date.dt.year == y)).sum()) for y in range(2020, 2026)})

open(os.path.join(OUT, "cash_shortage_event_study.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))

# ---- chart: abductions and attacks without abduction, four-week averages indexed to Sep-Dec 2022
fig, ax = plt.subplots(figsize=(8, 4.4), dpi=200)
ax.axvspan(pd.Timestamp("2023-01-30"), pd.Timestamp("2023-03-13"), color="#f1f3f5", zorder=0)
for lab, col in [("Abductions", "#257de0"), ("Attacks on civilians without abduction", "#6b7280")]:
    w = weekly(S[lab]).set_index("date").n
    base = w["2022-09-01":"2022-12-31"].mean()
    s = (w.rolling(3, center=True).mean() / base * 100)["2022-09-01":"2023-07-31"]
    ax.plot(s.index, s.values, color=col, lw=2)
    ax.text(s.index[-1] + pd.Timedelta(days=4), s.values[-1], lab.replace(" without", "\nwithout").replace("Attacks on civilians", "Attacks on\ncivilians"),
            color=col, fontsize=8.5, va="center")
ax.axhline(100, color="#b6bcc6", lw=0.8)
ax.text(pd.Timestamp("2023-02-20"), 172, "Severe cash\nshortage", ha="center", va="top", fontsize=9, color="#4b5563")
ax.set_ylim(0, 180)
ax.set_xlim(pd.Timestamp("2022-09-01"), pd.Timestamp("2023-09-25"))
ax.set_ylabel("Events per week, Sep-Dec 2022 = 100\n(three-week average)")
ax.set_title("Abductions fell during the cash shortage; other attacks on civilians did not", loc="left", fontsize=11)
ax.xaxis.set_major_formatter(md.DateFormatter("%b\n%Y"))
ax.xaxis.set_major_locator(md.MonthLocator(bymonth=[10, 12, 2, 4, 6, 8]))
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.grid(axis="y", color="#e5e7eb", lw=0.6)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "cash_shortage_weekly.png"))
