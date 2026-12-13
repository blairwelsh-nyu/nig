"""First look at the borders of states created in 1991 and 1996.
Run from new_states/ after 01:  python -I code/02_first_look.py <folder holding the unzipped DHS files>
Writes output/first_look_numbers.txt. No survey microdata are written anywhere.

Every estimate is a jump at the border: outcome on new-state side, distance to the border on each side,
and border effects, within a band (50 km unless stated), survey weights, standard errors clustered by
survey cluster and, in brackets, by border-side (32 groups).
"""
import glob, os, sys, warnings
import numpy as np, pandas as pd, statsmodels.api as sm
warnings.simplefilter("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]; L = []
def say(s=""): print(s, flush=True); L.append(s)
def find(stem):
    f = [x for x in glob.glob(os.path.join(D, "**", stem + ".*"), recursive=True) if "__MACOSX" not in x and x.lower().endswith(".dta")]
    return f[0] if f else None
cl = pd.read_csv(os.path.join(HERE, "data", "derived", "clusters.csv"))

def load(stem, cols):
    f = find(stem)
    if not f: return None
    it = pd.read_stata(f, iterator=True, convert_categoricals=False)
    names = {c.lower(): c for c in it.variable_labels()}
    use = [names[c] for c in cols if c in names]
    d = pd.read_stata(f, columns=use, convert_categoricals=False); d.columns = [c.lower() for c in d.columns]
    vl = {k.lower(): v for k, v in it.value_labels().items()}
    return d, vl

IR = {1990: "NGIR21FL", 2003: "NGIR4BFL", 2008: "NGIR53FL", 2013: "NGIR6AFL", 2018: "NGIR7BFL", 2023: "NGIR8BFL"}
BR = {1990: "NGBR21FL", 2003: "NGBR4BFL", 2008: "NGBR53FL", 2013: "NGBR6AFL", 2018: "NGBR7BFL", 2023: "NGBR8BFL"}
W = []
for y, stem in IR.items():
    r = load(stem, ["v001", "v005", "v010", "v012", "v130", "v133", "v511", "v119", "v104", "v106"])
    if r is None: say(f"  women's file {y}: not in hand"); continue
    d, vl = r
    d = d.astype(float)
    isl = [k for k, v in vl.get("v130", {}).items() if "islam" in str(v).lower() or "muslim" in str(v).lower()]
    d["muslim"] = d.v130.isin(isl).astype(float).where(d.v130.notna())
    d["yob"] = np.where(d.v010 < 100, 1900 + d.v010, d.v010)
    d["school"] = d.v133.where(d.v133 < 30); d["noschool"] = (d.v106 == 0).astype(float)
    d["married_by_18"] = ((d.v511 < 18) & d.v511.notna()).astype(float)
    d["electricity"] = (d.v119 == 1).astype(float).where(d.v119.isin([0, 1]))
    d["always_here"] = (d.v104 == 95).astype(float).where(d.v104.notna() & (d.v104 < 96)) if "v104" in d else np.nan
    d["survey"] = y; W.append(d)
W = pd.concat(W).merge(cl, left_on=["survey", "v001"], right_on=["survey", "cluster"])
B = []
for y, stem in BR.items():
    r = load(stem, ["v001", "v005", "v008", "b3", "b7"])
    if r is None: continue
    d = r[0].astype(float); d = d[d.v008 - d.b3 >= 12].copy()
    d["imr"] = (d.b7 < 12).astype(float) * 1000
    d["byear"] = 1900 + (d.b3 - 1) // 12; d["survey"] = y; B.append(d[["v001", "v005", "imr", "byear", "survey"]])
B = pd.concat(B).merge(cl, left_on=["survey", "v001"], right_on=["survey", "cluster"])
for X in (W, B):
    X["new"] = (X.side == "new").astype(float); X["cid"] = X.survey * 10000 + X.v001; X["bs"] = X.border + X.side

def rd(d, y, h=50, extra_fe=None):
    d = d[(d.dist_km.abs() <= h) & d[y].notna()]
    if d.new.nunique() < 2 or len(d) < 50: return None
    fe = d.border if extra_fe is None else d.border + "_" + d[extra_fe].astype(str)
    X = pd.concat([d[["new"]], d.dist_km.rename("d"), (d.dist_km * d.new).rename("dn"),
                   pd.get_dummies(fe, drop_first=True, dtype=float)], axis=1)
    X = sm.add_constant(X); m = sm.WLS(d[y], X, weights=d.v005)
    a = m.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.cid)[0]})
    b = m.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.bs)[0]})
    return a.params["new"], a.bse["new"], b.bse["new"], len(d), d.cid.nunique(), np.average(d[y][d.new == 0], weights=d.v005[d.new == 0])
def line(lab, r, f="{:+.2f}"):
    if r is None: say(f"    {lab:44s} too few observations"); return
    say(f"    {lab:44s} jump {f.format(r[0])} ({f.format(r[1]).lstrip('+')}) [{f.format(r[2]).lstrip('+')}]   old-side mean {r[5]:.2f}   n={r[3]}, clusters={r[4]}")

say("A. 1990, BEFORE ANY OF THE SPLITS: IS THERE ALREADY A JUMP AT THE FUTURE BORDER?")
w90 = W[W.survey == 1990]; b90 = B[(B.survey == 1990)]
for h in (50, 100):
    say(f"  band {h} km")
    line("Muslim (share)", rd(w90, "muslim", h)); line("years of schooling, women 15-49", rd(w90, "school", h))
    line("no schooling (share)", rd(w90, "noschool", h)); line("married by 18 (share)", rd(w90, "married_by_18", h))
    line("urban cluster (share)", rd(w90, "urban", h)); line("electricity (share)", rd(w90, "electricity", h))
    line("infant deaths per 1,000, births 1975-89", rd(b90[b90.byear.between(1975, 1989)], "imr", h), "{:+.1f}")
say("  1990 by border, 50 km, raw weighted means old side then new side (women; clusters old/new)")
x = w90[w90.dist_km.abs() <= 50]
for bd, d in x.groupby("border"):
    o, n = d[d.new == 0], d[d.new == 1]
    if len(o) < 20 or len(n) < 20: continue
    wm = lambda q, v: np.average(q[v].dropna(), weights=q.v005[q[v].notna()])
    say(f"    {bd:18s} Muslim {wm(o,'muslim'):.2f} {wm(n,'muslim'):.2f}   schooling {wm(o,'school'):.1f} {wm(n,'school'):.1f}   clusters {o.cid.nunique()}/{n.cid.nunique()}")

say(); say("B. RELIGION AT THE BORDER IN LATER ROUNDS (a trait the split should not move)")
for y in sorted(W.survey.unique()):
    line(f"Muslim (share), {y}", rd(W[W.survey == y], "muslim"))
line("Muslim (share), all rounds, survey x border effects", rd(W, "muslim", extra_fe="survey"))
say("  by border, all rounds, 50 km: Muslim share old side, new side")
x = W[W.dist_km.abs() <= 50]
say("    " + "; ".join(f"{bd} {np.average(d.muslim[d.new==0].fillna(0), weights=d.v005[d.new==0]):.2f}/{np.average(d.muslim[d.new==1].fillna(0), weights=d.v005[d.new==1]):.2f}"
                       for bd, d in x.groupby("border") if d.new.nunique() == 2))

say(); say("C. WOMEN'S SCHOOLING BY AGE WHEN THE STATE WAS CREATED (women 20+, all rounds, survey x border effects)")
A = W[W.v012 >= 20].copy(); A["age_at"] = A.border_year - A.yob
grp = [("16 or older (schooling over)", A.age_at >= 16), ("6 to 15 (in school age)", A.age_at.between(6, 15)),
       ("0 to 5", A.age_at.between(0, 5)), ("born after, up to 10 years", A.age_at.between(-10, -1)), ("born 11+ years after", A.age_at <= -11)]
for lab, m in grp: line(lab, rd(A[m], "school", extra_fe="survey"))
for lab, m in grp[:1] + grp[3:]: line(lab + ", no schooling", rd(A[m], "noschool", extra_fe="survey"))
say("  same, 1991 borders only, then 1996 borders only (years of schooling)")
for yr in (1991, 1996):
    for lab, m in (grp[0], grp[3], grp[4]): line(f"{yr}: {lab}", rd(A[m & (A.border_year == yr)], "school", extra_fe="survey"))
say("  women who have always lived where interviewed (rounds that ask it), years of schooling")
for lab, m in (grp[0], grp[4]): line(lab, rd(A[m & (A.always_here == 1)], "school", extra_fe="survey"))
say(f"  share always lived there: old side {np.average(A.always_here[(A.new==0)&A.always_here.notna()]):.2f}, new side {np.average(A.always_here[(A.new==1)&A.always_here.notna()]):.2f}")

say(); say("D. INFANT DEATHS PER 1,000 BY BIRTH YEAR RELATIVE TO THE SPLIT (all rounds, survey x border effects)")
B["rel"] = B.byear - B.border_year
for lo, hi in [(-25, -11), (-10, -6), (-5, -1), (0, 4), (5, 9), (10, 14), (15, 19), (20, 32)]:
    line(f"born {lo:+d} to {hi:+d} years", rd(B[B.rel.between(lo, hi)], "imr", extra_fe="survey"), "{:+.1f}")
line("before the split, all", rd(B[B.rel < 0], "imr", extra_fe="survey"), "{:+.1f}")
line("after the split, all", rd(B[B.rel >= 0], "imr", extra_fe="survey"), "{:+.1f}")
line("after, band 100 km", rd(B[B.rel >= 0], "imr", 100, extra_fe="survey"), "{:+.1f}")
line("before, band 100 km", rd(B[B.rel < 0], "imr", 100, extra_fe="survey"), "{:+.1f}")
open(os.path.join(HERE, "output", "first_look_numbers.txt"), "w").write("\n".join(L) + "\n")
