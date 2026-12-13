"""The pre-specified LGA-level tests (lga/PRESPECIFICATION.md). Nothing else belongs in this file.

Run from new_states/ after 01:  python -I lga/code/02_prespecified.py <folder with unzipped DHS files>
Needs lga/data/lga_history.csv: pcode, created (year; 0 = existed before 1989), parent (pcode, blank if old).
Writes lga/output/prespecified_numbers.txt.
"""
import glob, os, sys, warnings
import numpy as np, pandas as pd, pyfixest as pf
warnings.simplefilter("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = sys.argv[1]; L = []
def say(s=""): print(s, flush=True); L.append(s)
def km(a, b, c, d):
    a, b, c, d = map(np.radians, (a, b, c, d))
    return 6371 * 2 * np.arcsin(np.sqrt(np.sin((c - a) / 2) ** 2 + np.cos(a) * np.cos(c) * np.sin((d - b) / 2) ** 2))

hq = pd.read_csv(os.path.join(HERE, "data", "lga_hq.csv")).set_index("pcode")
h = pd.read_csv(os.path.join(HERE, "data", "lga_history.csv")).set_index("pcode")
h = h[h.created.notna()]; cr = h.created.astype(int).to_dict(); par = h.parent.dropna().to_dict()
def root(p, seen=()):
    if cr.get(p) == 0: return p
    q = par.get(p)
    return root(q, seen + (p,)) if q in cr and q not in seen else None
fam = {p: root(p) for p in cr}; fam = {p: r for p, r in fam.items() if r}
f0 = pd.Series({p: cr[p] for p in fam if cr[p] > 0}).groupby(pd.Series(fam)).min().to_dict()   # family's first creation
say(f"LGAs with history: {len(cr)} of 774; traced to a pre-1989 parent: {len(fam)}; new since 1989: {sum(cr[p]>0 for p in fam)}; "
    f"families with a creation: {len(f0)}; by year: {pd.Series([cr[p] for p in fam if cr[p]>0]).value_counts().sort_index().to_dict()}")

cl = pd.read_csv(os.path.join(HERE, "data", "derived", "clusters_lga.csv"))
cl = cl[cl.pcode.map(lambda p: fam.get(p) in f0)].copy()
cl["family"] = cl.pcode.map(fam); cl["created"] = cl.pcode.map(cr); cl["f0"] = cl.family.map(f0); cl["new"] = (cl.created > 0).astype(float)
def serving(p, y):                                   # LGA whose headquarters served LGA p in year y
    while cr[p] > y: p = par[p]
    return p
def dist(r, y):
    s = serving(r.pcode, y); return km(r.lat, r.lon, hq.hq_lat.get(s, np.nan), hq.hq_lon.get(s, np.nan))
cl["d_now"] = [dist(r, 2100) for r in cl.itertuples()]; cl["d_then"] = [dist(r, 1988) for r in cl.itertuples()]
cl["fall"] = (cl.d_then - cl.d_now) / 10
n = cl[cl.new == 1]
say(f"clusters in those families: {len(cl)} ({int(cl.new.sum())} in new LGAs); headquarters point missing for {int(cl[['d_now','d_then']].isna().any(axis=1).sum())}")
say(f"new-LGA clusters: km to headquarters before {n.d_then.mean():.1f}, after {n.d_now.mean():.1f}; fall quartiles {10*n.fall.quantile(.25):.1f}, {10*n.fall.median():.1f}, {10*n.fall.quantile(.75):.1f}")

def stata(stem, cols):
    f = [x for x in glob.glob(os.path.join(D, "**", stem + ".*"), recursive=True) if "__MACOSX" not in x and x.lower().endswith(".dta")][0]
    nm = {c.lower(): c for c in pd.read_stata(f, iterator=True, convert_categoricals=False).variable_labels()}
    d = pd.read_stata(f, columns=[nm[c] for c in cols], convert_categoricals=False).astype(float); d.columns = cols; return d
B = []
for y, stem in {1990: "NGBR21FL", 2003: "NGBR4BFL", 2008: "NGBR53FL", 2013: "NGBR6AFL", 2018: "NGBR7BFL", 2023: "NGBR8BFL"}.items():
    d = stata(stem, ["v001", "v005", "v008", "b3", "b7"]); d = d[d.v008 - d.b3 >= 12]
    B.append(pd.DataFrame({"cluster": d.v001, "w": d.v005, "died": (d.b7 < 12) * 1000.0, "byear": (1900 + (d.b3 - 1) // 12).astype(int), "survey": y}))
B = pd.concat(B).merge(cl, on=["survey", "cluster"])
B = B[(B.byear - B.f0).between(-20, 25)].copy()
B["cid"] = B.survey * 10000 + B.cluster.astype(int); B["cell"] = B.family + "_" + B.survey.astype(str) + "_" + B.byear.astype(str)
B["after"] = ((B.new == 1) & (B.byear >= B.created)).astype(float)
B["dist10"] = np.where(B.after == 1, B.d_now, B.d_then) / 10
B["rel"] = np.where(B.new == 1, B.byear - B.created, np.nan)
B["bin"] = pd.cut(B.rel, [-99, -11, -6, -1, 4, 9, 14, 99], labels=["m20", "m10", "ref", "p0", "p5", "p10", "p15"]).astype(str)
BINS = ["m20", "m10", "p0", "p5", "p10", "p15"]
for b in BINS: B["e_" + b] = (B.bin == b) * 1.0; B["f_" + b] = (B.bin == b) * B.fall.fillna(0)
say(f"births: {len(B)}; in new LGAs {int(B.new.sum())}, of which before creation {int(((B.new==1)&(B.after==0)).sum())}; clusters {B.cid.nunique()}; families {B.family.nunique()}")

def run(fml, d, lab, joint=None):
    d = d.dropna(subset=["dist10", "fall"]) if ("dist10" in fml or "f_" in fml) else d
    try:
        m = pf.feols(fml, data=d, weights="w", vcov={"CRV1": "family"}); t = m.tidy()
    except Exception as e:
        say(f"  {lab:44s} not estimable ({type(e).__name__})"); return
    s = f"  {lab:44s} " + "  ".join(f"{k} {t.loc[k,'Estimate']:+.1f} ({t.loc[k,'Std. Error']:.1f}) p={t.loc[k,'Pr(>|t|)']:.3f}" for k in t.index) + f"  n={m._N}"
    if joint:
        from scipy import stats
        bb = m.coef()[joint].values; V = pd.DataFrame(m._vcov, index=t.index, columns=t.index).loc[joint, joint].values
        s += f"  | bins before creation jointly p={1 - stats.chi2.cdf(bb @ np.linalg.solve(V, bb), len(joint)):.3f}"
    say(s)
FE = " | cid + cell"
say("\nPRIMARY (infant deaths per 1,000; a finding needs p < 0.025)")
run("died ~ after" + FE, B, "P1 new LGA x born after creation")
run("died ~ dist10" + FE, B, "P2 distance to serving headquarters, 10 km")
say("\nC1 timing (reference: 5 to 1 years before creation)")
run("died ~ " + " + ".join("e_" + b for b in BINS) + FE, B, "P1 by bin", joint=["e_m20", "e_m10"])
run("died ~ " + " + ".join("f_" + b for b in BINS) + FE, B, "P2 (fall in distance, 10 km) by bin", joint=["f_m20", "f_m10"])
say("\nC2 placebo: births before the family's first creation, creation pretended 8 years earlier")
P = B[B.byear < B.f0].copy(); P["after"] = ((P.new == 1) & (P.byear >= P.created - 8)).astype(float); P["fa"] = P.after * P.fall
run("died ~ after" + FE, P, "P1 placebo"); run("died ~ fa" + FE, P, "P2 placebo (fall x pretended after)")
say("\nC3 by wave (new LGAs of other years dropped)")
for y in sorted(B.created[B.created > 0].unique()):
    W = B[(B.created == 0) | (B.created == y)]; run("died ~ after" + FE, W, f"P1, created {int(y)}"); run("died ~ dist10" + FE, W, f"P2, created {int(y)}")
say("\nC4 rural clusters only")
run("died ~ after" + FE, B[B.urban == 0], "P1"); run("died ~ dist10" + FE, B[B.urban == 0], "P2")
say("\nC5 without families lying in more than one present-day state")
one = B.groupby("family").state.transform("nunique") == 1
run("died ~ after" + FE, B[one], "P1"); run("died ~ dist10" + FE, B[one], "P2")

say("\nS1 women's years of schooling: new LGA x aged 6 or under at creation (against 15 or over)")
W = []
for y, stem in {1990: "NGIR21FL", 2003: "NGIR4BFL", 2008: "NGIR53FL", 2013: "NGIR6AFL", 2018: "NGIR7BFL", 2023: "NGIR8BFL"}.items():
    d = stata(stem, ["v001", "v005", "v010", "v133"]); d = d[d.v133 < 90]
    W.append(pd.DataFrame({"cluster": d.v001, "w": d.v005, "school": d.v133, "byear": np.where(d.v010 < 100, d.v010 + 1900, d.v010).astype(int), "survey": y}))
W = pd.concat(W).merge(cl, on=["survey", "cluster"])
W["age_at"] = np.where(W.new == 1, W.created, W.f0) - W.byear; W = W[(W.age_at <= 6) | (W.age_at >= 15)].copy()
W["ny"] = W.new * (W.age_at <= 6); W["cid"] = W.survey * 10000 + W.cluster.astype(int); W["cell"] = W.family + "_" + W.survey.astype(str) + "_" + W.byear.astype(str)
run("school ~ ny" + FE, W, "S1")
say("\nNOT PRE-SPECIFIED, added because parents are stated in a source for only part of the new LGAs (see README)")
basis = h.parent_basis.to_dict(); st91 = h.state91.to_dict()
B["sure"] = B.pcode.map(lambda p: cr[p] == 0 or basis.get(p) in ("stated", "shared name")); B["cell91"] = B.pcode.map(st91) + "_" + B.survey.astype(str) + "_" + B.byear.astype(str)
run("died ~ after | cid + cell91", B, "P1, 1991-state x survey x birth-year cells")
run("died ~ dist10 | cid + cell91", B, "P2, same cells")
run("died ~ dist10 | cid + cell91", B[B.sure], "P2, parent stated or shared name only")
run("died ~ " + " + ".join("f_" + b for b in BINS) + " | cid + cell91", B[B.sure], "same, by bin", joint=["f_m20", "f_m10"])
open(os.path.join(HERE, "output", "prespecified_numbers.txt"), "w").write("\n".join(L) + "\n")
