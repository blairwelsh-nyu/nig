"""Distance to the new capital: remoteness controls, timing, other outcomes.
Run from new_states/ after 01:  python -I code/04_more_outcomes.py <folder holding the unzipped DHS files>
Writes output/more_outcomes_numbers.txt.

All models are for clusters on the new side unless stated. dn = distance to the present capital and
do = distance to the old capital, both in 100 km. Standard errors clustered by present-day state.
"""
import glob, os, sys, warnings
import numpy as np, pandas as pd, pyfixest as pf
warnings.simplefilter("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = sys.argv[1]; L = []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import add_capital_distance
def say(s=""): print(s, flush=True); L.append(s)
cl = add_capital_distance(pd.read_csv(os.path.join(HERE, "data", "derived", "clusters.csv")))
cl["year0"] = np.where(cl.side == "new", cl.created, cl.border_year)
cl["dn"] = cl.d_new / 100; cl["do"] = cl.d_old / 100; cl["db"] = cl.d_big / 100
cl["cid"] = (cl.survey * 10000 + cl.cluster).astype(int)
STEM = {1990: "21", 2003: "4B", 2008: "53", 2013: "6A", 2018: "7B", 2023: "8B"}
def load(kind, y, cols):
    f = [x for x in glob.glob(os.path.join(D, "**", f"NG{kind}{STEM[y]}FL.*"), recursive=True) if "__MACOSX" not in x and x.lower().endswith(".dta")]
    if not f: return None
    it = pd.read_stata(f[0], iterator=True, convert_categoricals=False); nm = {c.lower(): c for c in it.variable_labels()}
    d = pd.read_stata(f[0], columns=[nm[c] for c in cols if c in nm], convert_categoricals=False)
    d.columns = [c.lower() for c in d.columns]
    for c in cols:
        if c not in d: d[c] = np.nan
    return d.astype(float).assign(survey=y)
def run(fml, d, lab, keep=None, scale=1.0, f="{:+.1f}"):
    try:
        m = pf.feols(fml, data=d, weights="w", vcov={"CRV1": "state"}); t = m.tidy()
    except Exception as e:
        say(f"  {lab:50s} failed: {str(e)[:60]}"); return
    ks = [k for k in t.index if keep is None or k in keep]
    say(f"  {lab:50s} " + "  ".join(f"{k} {f.format(t.loc[k,'Estimate']*scale)} ({f.format(t.loc[k,'Std. Error']*scale).lstrip('+')})" for k in ks) + f"  n={m._N}")

# ------------------------------------------------------------------ births
B = pd.concat([load("BR", y, ["v001", "v005", "v008", "b3", "b7", "m14", "m15", "m3a", "m3b", "h7", "h9", "b5"]) for y in STEM])
B = B.rename(columns={"v001": "cluster", "v005": "w"}).merge(cl, on=["survey", "cluster"])
B["age_m"] = B.v008 - B.b3; B["byear"] = (1900 + (B.b3 - 1) // 12).astype(int)
B["rel"] = B.byear - B.year0; B["post"] = (B.rel >= 0).astype(float)
B["imr"] = np.where(B.age_m >= 12, (B.b7 < 12) * 1000.0, np.nan)
B["nmr"] = np.where(B.age_m >= 1, (B.b7 < 1) * 1000.0, np.nan)
B["pnm"] = np.where((B.age_m >= 12) & ~(B.b7 < 1), (B.b7 < 12) * 1000.0, np.nan)
B["u5"] = np.where(B.age_m >= 60, (B.b7 < 60) * 1000.0, np.nan)
B["cell"] = B.state + "_" + B.survey.astype(str) + "_" + B.byear.astype(str)
for v in ("dn", "do", "db", "urban"): B[v + "_p"] = B[v] * B.post
N = B[(B.side == "new") & B.rel.between(-20, 25)].copy(); O = B[(B.side == "old") & B.rel.between(-20, 25)].copy()
say("A. INFANT DEATHS: DOES 'FAR FROM THE NEW CAPITAL' JUST MEAN 'REMOTE'?  (per 1,000 per 100 km, x after the split)")
run("imr ~ dn_p + do_p | cid + cell", N, "as before")
run("imr ~ dn_p + do_p + urban_p | cid + cell", N, "+ urban cluster x after")
run("imr ~ dn_p + do_p + urban_p + db_p | cid + cell", N, "+ distance to a large city x after")
run("imr ~ dn_p + do_p + urban_p + db_p | cid + cell", N[N.urban == 0], "rural clusters only", keep=["dn_p", "do_p"])
run("imr ~ dn_p + do_p + urban_p + db_p | cid + cell", N[N.created == 1991], "states of 1991", keep=["dn_p", "do_p"])
run("imr ~ dn_p + do_p + urban_p + db_p | cid + cell", N[N.created == 1996], "states of 1996", keep=["dn_p", "do_p"])
clean = ~N.state.isin(["Nasarawa", "Kogi"])
run("imr ~ dn_p + do_p + urban_p + db_p | cid + cell", N[clean], "without Nasarawa and Kogi", keep=["dn_p", "do_p"])
for s_ in sorted(N.survey.unique()):
    if s_ == 1990: continue
    run("imr ~ dn_p + do_p | cid + cell", N[N.survey == s_], f"survey {s_} alone", keep=["dn_p", "do_p"])
say("  leave one new state out, coefficient on dn_p (with urban and large-city controls):")
r = []
for st in sorted(N.state.unique()):
    m = pf.feols("imr ~ dn_p + do_p + urban_p + db_p | cid + cell", data=N[N.state != st], weights="w", vcov={"CRV1": "state"})
    r.append(f"{st} {m.coef()['dn_p']:+.0f}")
say("    " + ", ".join(r))
say("  old side, same model (distance to own capital):")
run("imr ~ do_p + urban_p + db_p | cid + cell", O, "old side")
say("  other mortality measures, new side, with controls")
for y_, lab in [("nmr", "deaths in first month"), ("pnm", "deaths in months 1-11, survivors of month 0"), ("u5", "deaths before age 5")]:
    run(f"{y_} ~ dn_p + do_p + urban_p + db_p | cid + cell", N, lab, keep=["dn_p", "do_p"])

say(); say("B. TIMING (dn x period relative to the split; reference 5 to 1 years before; with do, urban, large city x period)")
bins = [(-20, -16, "m20"), (-15, -11, "m15"), (-10, -6, "m10"), (0, 2, "p0"), (3, 5, "p3"), (6, 10, "p6"), (11, 15, "p11"), (16, 25, "p16")]
terms = []
for lo, hi, nm_ in bins:
    ind = N.rel.between(lo, hi).astype(float)
    for v in ("dn", "do", "urban", "db"): N[f"{v}_{nm_}"] = N[v] * ind; terms.append(f"{v}_{nm_}")
run("imr ~ " + " + ".join(terms) + " | cid + cell", N, "new side, infant deaths", keep=[f"dn_{b[2]}" for b in bins], f="{:+.0f}")
run("imr ~ " + " + ".join(terms) + " | cid + cell", N[N.created == 1991], "  states of 1991", keep=[f"dn_{b[2]}" for b in bins], f="{:+.0f}")
run("imr ~ " + " + ".join(terms) + " | cid + cell", N[N.created == 1996], "  states of 1996", keep=[f"dn_{b[2]}" for b in bins], f="{:+.0f}")
pre = N[N.rel < 0].copy(); pre["fake"] = (pre.rel >= -8).astype(float); pre["dn_f"] = pre.dn * pre.fake; pre["do_f"] = pre.do * pre.fake
run("imr ~ dn_f + do_f | cid + cell", pre, "placebo: split moved 8 years earlier, pre births only")

# ------------------------------------------------------------------ care at birth and vaccination (births in the 5 years before each survey)
say(); say("C. CARE AROUND BIRTH, BY SURVEY (new side; share, per 100 km from the present capital; controls: do, urban, large city; state effects)")
B["anc4"] = np.where(B.m14.notna() & (B.m14 < 98), (B.m14 >= 4) * 1.0, np.nan)
B["facility"] = np.where(B.m15.notna() & (B.m15 < 97), ((B.m15 >= 20) & (B.m15 < 40)) * 1.0, np.nan)
B["skilled"] = np.where(B.m3a.notna(), ((B.m3a == 1) | (B.m3b == 1)) * 1.0, np.nan)
B["dpt3"] = np.where(B.h7.isin([0, 1, 2, 3]) & (B.b5 == 1) & B.age_m.between(12, 35), B.h7.isin([1, 2, 3]) * 1.0, np.nan)
R = B[(B.side == "new") & (B.age_m < 60)]
for y_, lab in [("facility", "born in a health facility"), ("anc4", "four or more antenatal visits"), ("skilled", "doctor or nurse at birth"), ("dpt3", "DPT3, children 12-35 months")]:
    out = []
    for s_ in sorted(R.survey.unique()):
        d = R[(R.survey == s_) & R[y_].notna()]
        try:
            m = pf.feols(f"{y_} ~ dn + do + urban + db | state", data=d, weights="w", vcov={"CRV1": "cid"})
            out.append(f"{s_} {m.coef()['dn']:+.2f} ({m.se()['dn']:.2f})")
        except Exception: out.append(f"{s_} n/a")
    say(f"  {lab:32s} " + "   ".join(out))
say("  (1990 is before the splits: its coefficient is the gradient that was already there. Clustered by survey cluster.)")
R2 = R.copy(); R2["after"] = (R2.survey > 1990).astype(float)
for v in ("dn", "do", "urban", "db"): R2[v + "_a"] = R2[v] * R2.after
R2["ss"] = R2.state + "_" + R2.survey.astype(str)
for y_, lab in [("facility", "facility birth"), ("anc4", "four antenatal visits"), ("skilled", "skilled attendant"), ("dpt3", "DPT3")]:
    run(f"{y_} ~ dn_a + do_a + urban_a + db_a + dn + do + urban + db | ss", R2[R2.created == 1991], f"change after 1990, states of 1991: {lab}", keep=["dn_a", "do_a"], f="{:+.3f}")

# ------------------------------------------------------------------ women's schooling by cohort
say(); say("D. WOMEN'S SCHOOLING BY AGE AT THE SPLIT (women 20+, new side; years per 100 km from the present capital;")
say("   cluster effects and state x survey x cohort effects; reference: aged 16-25 at the split)")
W = pd.concat([load("IR", y, ["v001", "v005", "v010", "v012", "v133", "v106"]) for y in STEM]).rename(columns={"v001": "cluster", "v005": "w"}).merge(cl, on=["survey", "cluster"])
W["yob"] = np.where(W.v010 < 100, 1900 + W.v010, W.v010); W["school"] = W.v133.where(W.v133 < 30); W["noschool"] = (W.v106 == 0) * 1.0
W = W[(W.v012 >= 20)].copy(); W["age_at"] = W.year0 - W.yob
cb = [(26, 60, "a26"), (6, 15, "a6"), (0, 5, "a0"), (-10, -1, "b10"), (-40, -11, "b11")]
W["coh"] = pd.cut(W.age_at, [-41, -11, -1, 5, 15, 25, 60], labels=False)
W["cell"] = W.state + "_" + W.survey.astype(str) + "_" + W.coh.astype(str)
tw = []
for lo, hi, nm_ in cb:
    ind = W.age_at.between(lo, hi).astype(float)
    for v in ("dn", "do", "urban", "db"): W[f"{v}_{nm_}"] = W[v] * ind; tw.append(f"{v}_{nm_}")
WN, WO = W[W.side == "new"], W[W.side == "old"]
kk = [f"dn_{c[2]}" for c in cb]
say("   a26 = 26 or older; a6 = 6-15; a0 = 0-5; b10 = born up to 10 years after; b11 = born 11+ years after")
run("school ~ " + " + ".join(tw) + " | cid + cell", WN, "years of schooling", keep=kk, f="{:+.2f}")
run("noschool ~ " + " + ".join(tw) + " | cid + cell", WN, "no schooling (share)", keep=kk, f="{:+.3f}")
run("school ~ " + " + ".join(tw) + " | cid + cell", WN[WN.created == 1991], "years, states of 1991", keep=kk, f="{:+.2f}")
run("school ~ " + " + ".join(tw) + " | cid + cell", WN[WN.created == 1996], "years, states of 1996", keep=kk, f="{:+.2f}")
two = [t for t in tw if not t.startswith("dn_")]
run("school ~ " + " + ".join(two) + " | cid + cell", WO, "old side: distance to own capital", keep=[f"do_{c[2]}" for c in cb], f="{:+.2f}")
open(os.path.join(HERE, "output", "more_outcomes_numbers.txt"), "w").write("\n".join(L) + "\n")
