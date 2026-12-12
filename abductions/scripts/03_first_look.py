"""Task 3: first descriptive look at outcomes near large abductions. No causal claims.

Specification (written before the tables were run; not changed afterwards unless stated in FEASIBILITY.md)
  rounds      DHS 2018 (before) and 2023-24 (after)
  areas       cluster classes from script 02b, buffers 20, 30 and 40 km, window 1 Jan 2019 to interview:
                F  near a 15+ abduction with women or girls among the abducted
                M  near a 15+ abduction of males only (and no F)
                U  near a 15+ abduction with sex not stated (and no F or M)
                V  near lethal violence without abduction (10+ deaths) and near no 15+ abduction
              comparison clusters: no 15+ abduction within the buffer in the window (for V: and no such violence)
  outcomes    1 attended school this school year (hv121), usual residents 10-19, girls against boys
              2 ever married (hv115 not "never married"), usual residents 15-19, girls against boys
              3 has had a live birth, women 15-19 (usual residents who slept in the household, linked to the birth file)
              4 four or more antenatal visits, most recent birth in the 36 months before interview
              5 delivered in a health facility, births in the 36 months before interview
  model       linear probability. Outcomes 1-2: female x area x after, all lower terms; reported are the change for
              boys, the change for girls and the difference (triple difference). Outcomes 3-5: area x after.
              (a) no controls; (b) state-by-round fixed effects
  weights     household weight (outcomes 1-3) or woman's weight (4-5), rescaled so each round's weights sum to
              that round's number of observations in the analysis sample
  errors      clustered by survey cluster (each round's clusters are separate)

Inputs : <work dir> from scripts 02a and 02b; unzipped birth recodes in <dhs dir>
Output : output/first_look.txt (coefficients and cell means only)
Run    : python3 -I scripts/03_first_look.py <dhs dir> <work dir>
"""
import sys, os, glob
import numpy as np, pandas as pd

dhs, work = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
BUF = (20, 30, 40)
L = []
def P(s=""):
    L.append(s); print(s)

ex = pd.read_csv(os.path.join(work, "cluster_exposure.csv"))
mem = pd.read_csv(os.path.join(work, "dhs_members_10_19.csv"), low_memory=False)
mem = mem.merge(ex, on=["round", "hv001"], how="inner", suffixes=("", "_c"))
mem["female"] = (mem.hv104 == 2).astype(float)
mem["att"] = np.where(mem.hv121.isin([1, 2]), 1.0, np.where(mem.hv121 == 0, 0.0, np.nan))
mem["evermar"] = np.where(mem.hv115.notna() & (mem.hv115 <= 5), (mem.hv115 != 0).astype(float), np.nan)

def find(stem):
    return [x for x in glob.glob(os.path.join(dhs, "**", "*"), recursive=True) if os.path.basename(x).lower() == f"{stem}.dta".lower()][0]
births = []
for rnd, stem in ((2018, "NGBR7BFL"), (2024, "NGBR8BFL")):
    b = pd.read_stata(find(stem), columns=["caseid", "v001", "v002", "v003", "v005", "v008", "v012", "bidx", "b19", "m14", "m15"], convert_categoricals=False)
    b["round"] = rnd
    births.append(b)
br = pd.concat(births).rename(columns={"v001": "hv001"}).merge(ex, on=["round", "hv001"], how="inner")
moth = br[["round", "hv001", "v002", "v003"]].drop_duplicates().assign(anybirth=1.0)
w3 = mem[(mem.female == 1) & (mem.hv105 >= 15) & (mem.hv103 == 1)].merge(
    moth, left_on=["round", "hv001", "hv002", "hvidx"], right_on=["round", "hv001", "v002", "v003"], how="left")
w3["anybirth"] = w3.anybirth.fillna(0.0)
rec = br[br.b19 < 36].copy()
rec["fac"] = np.where(rec.m15.notna(), ((rec.m15 >= 20) & (rec.m15 < 50)).astype(float), np.nan)
last = rec[rec.bidx == 1].copy()
last["anc4"] = np.where(last.m14.notna() & (last.m14 < 98), (last.m14 >= 4).astype(float), np.nan)

def wls(y, X, w, cl):
    sw = np.sqrt(w)
    Xw, yw = X * sw[:, None], y * sw
    XtX = np.linalg.pinv(Xw.T @ Xw)
    b = XtX @ (Xw.T @ yw)
    e = (y - X @ b) * w
    ids, inv = np.unique(cl, return_inverse=True)
    S = np.zeros((len(ids), X.shape[1]))
    np.add.at(S, inv, X * e[:, None])
    G, N, K = len(ids), len(y), np.linalg.matrix_rank(X)
    V = XtX @ (S.T @ S) @ XtX * (G / (G - 1)) * ((N - 1) / (N - K))
    return b, V

def prep(d, yv, wv):
    d = d.dropna(subset=[yv]).copy()
    d["w"] = d[wv] / 1e6
    d["w"] = d.w * d.groupby("round").w.transform("size") / d.groupby("round").w.transform("sum")
    d["post"] = (d["round"] == 2024).astype(float)
    d["cl"] = d["round"].astype(str) + "_" + d.hv001.astype(str)
    d["sr"] = d["round"].astype(str) + "_" + d.ADM1NAME.astype(str)
    return d

def fe(d):
    return pd.get_dummies(d.sr, drop_first=True).values.astype(float)

def triple(d, yv, T, ctrl, fx):
    s = d[T | ctrl]
    t = T[s.index].values.astype(float)
    f, p = s.female.values, s.post.values
    X = np.column_stack([np.ones(len(s)), f, t, p, f * t, f * p, t * p, f * t * p])
    if fx: X = np.column_stack([X, fe(s)])
    b, V = wls(s[yv].values, X, s.w.values, s.cl.values)
    girls = b[6] + b[7]; se_g = (V[6, 6] + V[7, 7] + 2 * V[6, 7]) ** .5
    return (b[6], V[6, 6] ** .5, girls, se_g, b[7], V[7, 7] ** .5, len(s), int(((t == 1) & (f == 1)).sum()))

def double(d, yv, T, ctrl, fx):
    s = d[T | ctrl]
    t, p = T[s.index].values.astype(float), s.post.values
    X = np.column_stack([np.ones(len(s)), t, p, t * p])
    if fx: X = np.column_stack([X, fe(s)])
    b, V = wls(s[yv].values, X, s.w.values, s.cl.values)
    return b[3], V[3, 3] ** .5, len(s), int((t == 1).sum())

D = {"att": prep(mem, "att", "hv005"), "evermar": prep(mem[mem.hv105 >= 15], "evermar", "hv005"),
     "anybirth": prep(w3, "anybirth", "hv005"), "anc4": prep(last, "anc4", "v005"), "fac": prep(rec, "fac", "v005")}
NAMES = {"att": "1 school attendance, 10-19", "evermar": "2 ever married, 15-19", "anybirth": "3 any birth, women 15-19",
         "anc4": "4 four or more antenatal visits", "fac": "5 facility delivery"}
P("Sample sizes and weighted means, per cent (all clusters with coordinates)")
for k, d in D.items():
    mm = d.groupby("round").apply(lambda x: 100 * np.average(x[k], weights=x.w))
    extra = ""
    if k in ("att", "evermar"):
        gm = d.groupby(["round", "female"]).apply(lambda x: 100 * np.average(x[k], weights=x.w))
        extra = f" | boys {gm[(2018, 0.0)]:.1f} -> {gm[(2024, 0.0)]:.1f}, girls {gm[(2018, 1.0)]:.1f} -> {gm[(2024, 1.0)]:.1f}"
    P(f"  {NAMES[k]:34s} n = {d.groupby('round').size().to_dict()}  mean 2018 {mm[2018]:.1f}, 2023-24 {mm[2024]:.1f}{extra}")

P()
P("A. Cell means for the main case: F areas against comparison clusters, 30 km (weighted, per cent)")
for k in ("att", "evermar"):
    d = D[k]; c = d["class_30"]
    d2 = d[c.isin(["F: women or girls", "none in window", "not yet treated"])].assign(area=np.where(c[c.isin(["F: women or girls", "none in window", "not yet treated"])] == "F: women or girls", "F area", "comparison"))
    t = d2.groupby(["area", "female", "round"]).apply(lambda x: 100 * np.average(x[k], weights=x.w)).unstack()
    t["change"] = t[2024] - t[2018]
    t.index = [f"{a}, {'girls' if f == 1 else 'boys'}" for a, f in t.index]
    P(f"  {NAMES[k]}"); P("    " + t.round(1).to_string().replace("\n", "\n    "))

for b in BUF:
    P()
    P(f"B. Buffer {b} km. Changes 2018 to 2023-24 in each kind of area relative to comparison clusters, percentage points (standard error)")
    for lab, tsel, csel in (
        ("F women or girls among abducted", lambda d: d[f"class_{b}"] == "F: women or girls", lambda d: d[f"class_{b}"].isin(["none in window", "not yet treated"])),
        ("M all male", lambda d: d[f"class_{b}"] == "M: all male (no F)", lambda d: d[f"class_{b}"].isin(["none in window", "not yet treated"])),
        ("U sex not stated", lambda d: d[f"class_{b}"] == "U: sex not stated only", lambda d: d[f"class_{b}"].isin(["none in window", "not yet treated"])),
        ("V lethal violence, no abduction", lambda d: d[f"Vonly_{b}"] == 1, lambda d: d[f"class_{b}"].isin(["none in window", "not yet treated"]) & (d[f"V_{b}"] == 0)),
    ):
        P(f"  {lab}")
        for k in ("att", "evermar"):
            d = D[k]
            for fx in (False, True):
                r = triple(d, k, tsel(d), csel(d), fx)
                P(f"    {NAMES[k]:34s} {'state-by-round FE' if fx else 'no controls':18s} boys {100*r[0]:+5.1f} ({100*r[1]:.1f})  girls {100*r[2]:+5.1f} ({100*r[3]:.1f})  "
                  f"girls minus boys {100*r[4]:+5.1f} ({100*r[5]:.1f})   n={r[6]}, girls in area={r[7]}")
        for k in ("anybirth", "anc4", "fac"):
            d = D[k]
            for fx in (False, True):
                r = double(d, k, tsel(d), csel(d), fx)
                P(f"    {NAMES[k]:34s} {'state-by-round FE' if fx else 'no controls':18s} change {100*r[0]:+5.1f} ({100*r[1]:.1f})   n={r[2]}, in area={r[3]}")
open(os.path.join(HERE, "..", "output", "first_look.txt"), "w").write("\n".join(L) + "\n")
