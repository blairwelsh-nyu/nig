"""First look. Run from kaduna_chiefs/ after 01:  python -I code/02_first_look.py
Writes output/first_look_numbers.txt (the numbers quoted in output/kaduna_first_look.txt) and
output/event_study_zone_standin.png.

The dose (districts lost) exists for 3 of 23 LGAs, so the event study in the brief cannot be run.
event_study() takes any LGA-level column; here it is run with the Southern Kaduna zone indicator as a
stand-in, to show what a dose that tracked the zone would pick up. That is not an estimate of the effect.
"""
import os, warnings, numpy as np, pandas as pd
warnings.simplefilter("ignore")
import statsmodels.api as sm
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "output")
rng = np.random.default_rng(20170612)
L = []
def say(s=""): print(s); L.append(s)

p = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_month_panel.csv"))
cw = pd.read_csv(os.path.join(HERE, "data", "lga_crosswalk.csv")).rename(columns={"lga": "adm2_name"})
ch = pd.read_csv(os.path.join(HERE, "data", "chiefdoms.csv"))
p["q"] = pd.PeriodIndex(p.month, freq="M").asfreq("Q").astype(str)
p["year"] = p.month.str[:4].astype(int)
OUTC = ["violent", "fatalities_v", "abduction", "communal", "bandit"]

# ---------- A. dose coverage
say("A. DOSE COVERAGE")
dl = pd.read_csv(os.path.join(HERE, "data", "districts_2018.csv"))
f = ch[ch.districts_2016.notna()]
say(f"  chiefdoms: {len(ch)}; retained districts listed: {len(dl)} of 77, in {ch.districts_2017.notna().sum()} chiefdoms; "
    f"district counts before the removal: {len(f)} chiefdoms, {int(f.districts_2016.sum())} of 390 districts")
for _, r in f.iterrows():
    weak = "  (weak source for the before count)" if "aggregator" in str(r.source_2016) else ""
    say(f"    {r['name'][:22]:22s} {r['class']:6s} {int(r.districts_2016):3d} -> {int(r.districts_2017):2d}   lost {int(r.districts_2016-r.districts_2017):2d}   share lost {1-r.districts_2017/r.districts_2016:.2f}{weak}")
g_ = f[f.existed_before_2001 == "yes"]
say(f"  six oldest: {int(g_.districts_2016.sum())} -> {int(g_.districts_2017.sum())}; the other 26 by subtraction: {390-int(g_.districts_2016.sum())} -> {77-int(g_.districts_2017.sum())}")
say("  dose units that can be placed on the map, with ACLED violent events per LGA per year")
pp = p.merge(cw[["adm2_name", "dose_unit", "districts_2016", "districts_2017_listed", "southern_kaduna_narrow"]])
pp = pp[pp.group == "Kaduna"]
units = {"Zazzau block (11 LGAs)": (86, 23)}
for _, r in cw[cw.districts_2016.notna()].iterrows(): units[r.adm2_name] = (int(r.districts_2016), int(r.districts_2017_listed))
say("    unit                     LGAs  before after  share lost  lost per LGA  zone   events 2013-16  2018-22")
tab = []
for u, (b, a) in units.items():
    d = pp[pp.dose_unit == u]; n = d.adm2_pcode.nunique()
    e1 = d[d.year.between(2013, 2016)].violent.sum() / n / 4; e2 = d[d.year.between(2018, 2022)].violent.sum() / n / 5
    sk = int(d.southern_kaduna_narrow.max())
    tab.append((1 - a / b, (b - a) / n, sk, e1, e2, n))
    say(f"    {u[:24]:24s} {n:3d}   {b:4d}  {a:4d}     {1-a/b:.2f}        {(b-a)/n:5.1f}      {'South' if sk else 'other'}       {e1:5.1f}       {e2:5.1f}")
t = np.array(tab)
w = t[:, 5]
def wcorr(x, y): 
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    return np.average((x-mx)*(y-my), weights=w) / np.sqrt(np.average((x-mx)**2, weights=w) * np.average((y-my)**2, weights=w))
say(f"  across these 15 LGAs (Zazzau's 11 share one value): correlation of districts lost per LGA with the Southern zone "
    f"{wcorr(t[:,1], t[:,2]):+.2f}; of share lost with the Southern zone {wcorr(t[:,0], t[:,2]):+.2f}")
say("  LGAs with no before count: Chikun, Kajuru (part), Lere, Jema'a (part), Kagarko, Kaura (part), Kauru, Sanga")

# ---------- B. Kaduna and the border LGAs, events per LGA per year
say(); say("B. VIOLENT EVENTS PER LGA PER YEAR (ACLED, geo-precision 1-2)")
p = p.merge(cw[["adm2_name", "senatorial_zone", "southern_kaduna_narrow", "southern_kaduna_broad"]], how="left")
p["grp"] = np.where(p.group == "border", "border LGAs (6 states)", "Kaduna " + p.senatorial_zone.fillna(""))
t = p.groupby(["grp", "year"]).violent.sum().unstack("year")
n = p.groupby("grp").adm2_pcode.nunique()
t = t.div(n, axis=0)
say("  " + "group".ljust(24) + "n  " + " ".join(f"{y:>5d}" for y in range(2012, 2025)))
for g_ in t.index:
    say("  " + g_.ljust(24) + f"{n[g_]:<3d}" + " ".join(f"{t.loc[g_, y]:5.1f}" for y in range(2012, 2025)))
for o in ["abduction", "bandit", "communal"]:
    t2 = p.groupby(["grp", "year"])[o].sum().unstack("year").div(n, axis=0)
    say(f"  {o}, per LGA per year: " + "; ".join(
        f"{g_.replace('Kaduna ','K-').replace('border LGAs (6 states)','border')} 2013-16 {t2.loc[g_, 2013:2016].mean():.1f}, 2018-22 {t2.loc[g_, 2018:2022].mean():.1f}"
        for g_ in t2.index))

# ---------- C. how thin the pre-period is
k = p[p.group == "Kaduna"]
kq = k.groupby(["adm2_name", "q", "senatorial_zone", "southern_kaduna_narrow", "southern_kaduna_broad"], as_index=False)[OUTC + ["protest"]].sum()
kq = kq[(kq.q >= "2013Q1") & (kq.q <= "2022Q4")]
pre = kq[kq.q <= "2017Q1"]
say(); say("C. PRE-PERIOD (2013Q1-2017Q1), 23 KADUNA LGAs BY QUARTER")
for o in OUTC:
    say(f"  {o:13s} total {int(pre[o].sum()):5d}   LGA-quarters with none {100*(pre[o]==0).mean():3.0f}%   LGAs with none at all {int((pre.groupby('adm2_name')[o].sum()==0).sum())}")
lg = pre.groupby(["adm2_name", "senatorial_zone"]).violent.sum().reset_index().sort_values("violent", ascending=False)
say("  pre-period violent events by LGA: " + ", ".join(f"{r.adm2_name} {r.violent}" for r in lg.itertuples()))

# ---------- D. regressions with the zone stand-in
def twfe(d, y, x):
    """Two-way demeaned (balanced panel) arrays."""
    w = d.pivot(index="adm2_name", columns="q", values=y)
    def dm(v):
        m = d.assign(v=v).pivot(index="adm2_name", columns="q", values="v")
        return (m - m.mean(1).values[:, None] - m.mean(0).values[None, :] + m.values.mean()).stack().reindex(
            pd.MultiIndex.from_frame(d[["adm2_name", "q"]])).values
    return dm(d[y].values), dm(x)

def did(d, y, dose, post, reps=1999):
    """log(1+y) on dose x post with LGA and quarter effects; cluster by LGA; wild cluster (restricted) p."""
    d = d.sort_values(["adm2_name", "q"]).reset_index(drop=True)
    ly = np.log1p(d[y]); d = d.assign(ly=ly)
    yy, xx = twfe(d, "ly", (d[dose] * post(d)).values)
    b = (xx @ yy) / (xx @ xx)
    g = d.adm2_name.values; ug = np.unique(g)
    e = yy - b * xx
    G = len(ug)
    def tstat(yv):
        bb = (xx @ yv) / (xx @ xx); ee = yv - bb * xx
        s = sum((xx[g == c] @ ee[g == c]) ** 2 for c in ug)
        return bb, bb / (np.sqrt(s * G / (G - 1)) / (xx @ xx))
    b, t0 = tstat(yy)
    ts = []
    idx = {c: np.where(g == c)[0] for c in ug}
    for _ in range(reps):
        w = rng.choice([-1.0, 1.0], G)
        ystar = yy.copy()                       # null imposed: residual under b=0 is yy itself
        for j, c in enumerate(ug): ystar[idx[c]] = yy[idx[c]] * w[j]
        ts.append(tstat(ystar)[1])
    return b, b / t0, float((np.abs(ts) >= abs(t0)).mean())

def poisson(d, y, dose, post):
    d = d.sort_values(["adm2_name", "q"]).reset_index(drop=True)
    keep = d.groupby("adm2_name")[y].transform("sum") > 0
    d = d[keep]
    X = pd.concat([pd.Series((d[dose] * post(d)).values, index=d.index, name="x"),
                   pd.get_dummies(d.adm2_name, drop_first=True, dtype=float),
                   pd.get_dummies(d.q, drop_first=True, dtype=float)], axis=1)
    X = sm.add_constant(X)
    try:
        m = sm.GLM(d[y], X, family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.adm2_name)[0]}, maxiter=200)
        return m.params["x"], m.bse["x"]
    except Exception:
        return np.nan, np.nan

post17 = lambda d: (d.q >= "2017Q3").astype(float).values
say(); say("D. STAND-IN: SOUTHERN KADUNA ZONE (8 LGAs) x AFTER JUNE 2017. NOT THE DOSE.")
say("   2013Q1-2022Q4, LGA and quarter effects, 23 clusters; 2017Q2 dropped as the transition quarter")
say("   outcome        log(1+y) coef (cluster s.e.) [wild p]     Poisson coef (s.e.)")
d0 = kq[kq.q != "2017Q2"]
for o in OUTC:
    b, se, pw = did(d0, o, "southern_kaduna_narrow", post17)
    pb, pse = poisson(d0, o, "southern_kaduna_narrow", post17)
    ptxt = f"{pb:+.2f} ({pse:.2f})" if abs(pb) < 10 else "not estimable (almost no events before 2017)"
    say(f"   {o:13s}  {b:+.3f} ({se:.3f}) [{pw:.3f}]                   {ptxt}")
say("   variants, violent events, log(1+y):")
for lab, dd, dose, post in [
    ("broad zone (adds Chikun, Kajuru)", d0, "southern_kaduna_broad", post17),
    ("drop Birnin Gwari", d0[d0.adm2_name != "Birnin-Gwari"], "southern_kaduna_narrow", post17),
    ("placebo date June 2015, data to 2017Q1", kq[kq.q <= "2017Q1"], "southern_kaduna_narrow", lambda d: (d.q >= "2015Q3").astype(float).values),
    ("after May 2018 only (2017Q3-2018Q2 dropped)", d0[(d0.q < "2017Q3") | (d0.q > "2018Q2")], "southern_kaduna_narrow", post17),
]:
    b, se, pw = did(dd, "violent", dose, post)
    say(f"     {lab:44s} {b:+.3f} ({se:.3f}) [{pw:.3f}]")
city = ["Kaduna North", "Kaduna South"]
cq = kq.assign(city=kq.adm2_name.isin(city).astype(int))
say(f"   protests in Kaduna North and South: {int(cq[(cq.city==1)&(cq.q<='2017Q1')].protest.sum())} in 2013Q1-2017Q1, "
    f"{int(cq[(cq.city==1)&(cq.q>='2017Q3')].protest.sum())} in 2017Q3-2022Q4 (outcome placebo is feasible once a dose exists)")

# ---------- event-study coefficients, stand-in, quarterly
def event_study(d, y, dose, ref="2017Q1"):
    d = d.sort_values(["adm2_name", "q"]).reset_index(drop=True)
    qs = [q for q in sorted(d.q.unique()) if q != ref]
    X = pd.DataFrame({q: (d.q == q).astype(float) * d[dose] for q in qs})
    X = pd.concat([X, pd.get_dummies(d.adm2_name, drop_first=True, dtype=float),
                   pd.get_dummies(d.q, drop_first=True, dtype=float).add_prefix("t_")], axis=1)
    m = sm.OLS(np.log1p(d[y]), sm.add_constant(X)).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.adm2_name)[0]})
    return pd.DataFrame({"q": qs, "b": m.params[qs].values, "se": m.bse[qs].values})

es = event_study(kq, "violent", "southern_kaduna_narrow")
es.to_csv(os.path.join(HERE, "data", "derived", "event_study_zone_standin.csv"), index=False)
prec, postc = es[es.q < "2017Q1"], es[es.q > "2017Q2"]
say(f"   quarterly coefficients, violent events: mean before 2017Q1 {prec.b.mean():+.3f} (2013-14 {es[es.q<'2015Q1'].b.mean():+.3f}, 2015-16 {es[(es.q>='2015Q1')&(es.q<'2017Q1')].b.mean():+.3f}); "
    f"2017Q3-2018Q4 {es[(es.q>'2017Q2')&(es.q<='2018Q4')].b.mean():+.3f}; 2019-20 {es[(es.q>='2019Q1')&(es.q<='2020Q4')].b.mean():+.3f}; 2021-22 {es[es.q>='2021Q1'].b.mean():+.3f}")

allq = sorted(kq.q.unique()); x = {q: i for i, q in enumerate(allq)}
fig, ax = plt.subplots(figsize=(9, 4.2))
ax.axhline(0, color="0.6", lw=0.8)
ax.axvline(x["2017Q2"], color="0.3", lw=0.8, ls="--"); ax.axvline(x["2018Q2"], color="0.3", lw=0.8, ls=":")
ax.errorbar([x[q] for q in es.q], es.b, yerr=1.96 * es.se, fmt="o", color="0.15", ecolor="0.55", ms=4, lw=1, capsize=0)
ax.plot([x["2017Q1"]], [0], "o", mfc="white", mec="0.15", ms=5)
ax.set_xticks([x[q] for q in allq if q.endswith("Q1")]); ax.set_xticklabels([q[:4] for q in allq if q.endswith("Q1")])
ymax = ax.get_ylim()[1]
ax.text(x["2017Q2"] - 0.4, ymax, "removal, June 2017", ha="right", va="top", fontsize=8, color="0.2")
ax.text(x["2018Q2"] + 0.4, ymax, "new heads, May 2018", ha="left", va="top", fontsize=8, color="0.2")
ax.set_ylabel("coefficient, log(1 + violent events)")
ax.set_title("Stand-in only: Southern Kaduna zone x quarter (not the districts-lost dose)\n"
             "23 LGAs, LGA and quarter effects, reference 2017Q1, 95% intervals clustered by LGA", fontsize=10, loc="left")
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "event_study_zone_standin.png"), dpi=200)
open(os.path.join(OUT, "first_look_numbers.txt"), "w").write("\n".join(L) + "\n")
