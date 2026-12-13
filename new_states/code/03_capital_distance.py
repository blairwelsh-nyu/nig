"""Births before and after the split within the same survey cluster, by how much nearer the capital came.
Run from new_states/ after 01:  python -I code/03_capital_distance.py <folder holding the unzipped DHS files>
Writes output/capital_distance_numbers.txt.

Infant death (per 1,000) on new-state side x born after the split, with survey-cluster effects and
birth-year x group x survey effects; weights; clustered by present-day state. "Gain" is the fall in
straight-line distance to the state capital, in 100 km, zero on the old side.
Capital coordinates are typed in by hand (approximate). JUDGEMENT: for Kogi the old capital is taken as
Makurdi east of 6.75E and Ilorin west of it.
"""
import glob, os, sys, warnings
import numpy as np, pandas as pd, pyfixest as pf
warnings.simplefilter("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = sys.argv[1]; L = []
def say(s=""): print(s, flush=True); L.append(s)
OLD = {"Imo": (5.485, 7.035), "Anambra": (6.44, 7.50), "Bendel": (6.335, 5.627), "Kano": (12.0, 8.52), "Sokoto": (13.06, 5.24),
       "Oyo": (7.39, 3.90), "Gongola": (9.21, 12.48), "Borno": (11.85, 13.16), "Rivers": (4.78, 7.01), "Ondo": (7.25, 5.20),
       "Bauchi": (10.31, 9.84), "Plateau": (9.92, 8.89)}
NEW = {"Abia": (5.53, 7.49), "Anambra": (6.21, 7.07), "Ebonyi": (6.32, 8.11), "Delta": (6.20, 6.73), "Jigawa": (11.76, 9.34),
       "Kebbi": (12.45, 4.20), "Zamfara": (12.17, 6.66), "Kogi": (7.80, 6.74), "Osun": (7.77, 4.56), "Taraba": (8.89, 11.37),
       "Yobe": (11.75, 11.96), "Bayelsa": (4.92, 6.26), "Ekiti": (7.62, 5.22), "Gombe": (10.29, 11.17), "Nasarawa": (8.49, 8.52)}
def km(lat1, lon1, lat2, lon2):
    p = np.pi / 180; a = np.sin((lat2-lat1)*p/2)**2 + np.cos(lat1*p)*np.cos(lat2*p)*np.sin((lon2-lon1)*p/2)**2
    return 12742 * np.arcsin(np.sqrt(a))
cl = pd.read_csv(os.path.join(HERE, "data", "derived", "clusters.csv"))
def old_cap(r):
    if r.group == "Kwara-Benue": return (7.73, 8.54) if r.lon > 6.75 else (8.50, 4.55)
    return OLD[r.group]
oc = cl.apply(old_cap, axis=1)
cl["d_old"] = km(cl.lat, cl.lon, oc.str[0], oc.str[1])
nc = cl.state.map(NEW)
cl["d_new"] = np.where(cl.side == "new", km(cl.lat, cl.lon, nc.str[0].astype(float), nc.str[1].astype(float)), cl.d_old)
cl["gain"] = (cl.d_old - cl.d_new) / 100
n = cl[cl.side == "new"]
say(f"new-side clusters: distance to capital before {n.d_old.mean():.0f} km, after {n.d_new.mean():.0f} km; gain quartiles (km) "
    f"{(n.gain*100).quantile(.25):.0f}, {(n.gain*100).quantile(.5):.0f}, {(n.gain*100).quantile(.75):.0f}; share with a gain {100*(n.gain>0).mean():.0f}%")
BR = {1990: "NGBR21FL", 2003: "NGBR4BFL", 2008: "NGBR53FL", 2013: "NGBR6AFL", 2018: "NGBR7BFL", 2023: "NGBR8BFL"}
B = []
for y, stem in BR.items():
    f = [x for x in glob.glob(os.path.join(D, "**", stem + ".*"), recursive=True) if "__MACOSX" not in x and x.lower().endswith(".dta")][0]
    it = pd.read_stata(f, iterator=True, convert_categoricals=False); nm = {c.lower(): c for c in it.variable_labels()}
    d = pd.read_stata(f, columns=[nm[c] for c in ["v001", "v005", "v008", "b3", "b7"]], convert_categoricals=False).astype(float)
    d.columns = ["v001", "v005", "v008", "b3", "b7"]; d = d[d.v008 - d.b3 >= 12]
    B.append(pd.DataFrame({"cluster": d.v001, "w": d.v005, "imr": (d.b7 < 12) * 1000.0, "byear": 1900 + (d.b3 - 1) // 12, "survey": y}))
B = pd.concat(B).merge(cl, on=["survey", "cluster"])
B["year0"] = np.where(B.side == "new", B.created, B.border_year)        # split year that applies to this cluster
B["rel"] = B.byear - B.year0; B["post"] = (B.rel >= 0).astype(float); B["new"] = (B.side == "new").astype(float)
B["cid"] = (B.survey * 10000 + B.cluster).astype(int); B["cell"] = B.group + "_" + B.survey.astype(str) + "_" + B.byear.astype(int).astype(str)
B["np_"] = B.new * B.post; B["gp"] = B.gain * B.post; B["near"] = (B.dist_km.abs() <= 50)
B["gain_hi"] = ((B.gain > n.gain.median()) & (B.new == 1)).astype(float); B["hp"] = B.gain_hi * B.post
B = B[B.rel.between(-20, 25)]
say(f"births: {len(B)}; before the split {int((B.post==0).sum())}; clusters {B.cid.nunique()}; states {B.state.nunique()}")
def run(fml, d, lab):
    m = pf.feols(fml, data=d, weights="w", vcov={"CRV1": "state"}); t = m.tidy()
    say(f"  {lab:52s} " + "   ".join(f"{k} {t.loc[k,'Estimate']:+.1f} ({t.loc[k,'Std. Error']:.1f})" for k in t.index) + f"   n={m._N}")
say("infant deaths per 1,000; np_ = new side x after; gp = gain (100 km) x after; hp = above-median gain x after")
run("imr ~ np_ | cid + cell", B, "all clusters in the split groups")
run("imr ~ np_ | cid + cell", B[B.near], "within 50 km of the border")
run("imr ~ np_ + gp | cid + cell", B, "all clusters, with gain")
run("imr ~ np_ + hp | cid + cell", B, "all clusters, above-median gain")
run("imr ~ gp | cid + cell", B[B.new == 1], "new side only: gain x after")
run("imr ~ np_ | cid + cell", B[B.border_year == 1991], "1991 splits")
run("imr ~ np_ | cid + cell", B[B.border_year == 1996], "1996 splits")
B["bin"] = pd.cut(B.rel, [-21, -11, -6, -1, 4, 9, 14, 19, 25], labels=["m20", "m10", "ref", "p0", "p5", "p10", "p15", "p20"]).astype(str)
for b in ["m20", "m10", "p0", "p5", "p10", "p15", "p20"]: B["e_" + b] = B.new * (B.bin == b)
run("imr ~ e_m20 + e_m10 + e_p0 + e_p5 + e_p10 + e_p15 + e_p20 | cid + cell", B, "by 5-year bin (reference: 5 to 1 years before)")
for b in ["m20", "m10", "p0", "p5", "p10", "p15", "p20"]: B["g_" + b] = B.gain * (B.bin == b)
say("gain (100 km) by 5-year bin, new side only, reference 5 to 1 years before")
run("imr ~ g_m20 + g_m10 + g_p0 + g_p5 + g_p10 + g_p15 + g_p20 | cid + cell", B[B.new == 1], "new side only")
B["cell2"] = B.state + "_" + B.survey.astype(str) + "_" + B.byear.astype(int).astype(str)
run("imr ~ gp | cid + cell2", B[B.new == 1], "new side, birth-year x state x survey effects")
run("imr ~ g_m20 + g_m10 + g_p0 + g_p5 + g_p10 + g_p15 + g_p20 | cid + cell2", B[B.new == 1], "same, by bin")
B["dnp"] = (B.d_new / 100) * B.post; B["dop"] = (B.d_old / 100) * B.post
run("imr ~ dnp + dop | cid + cell2", B[B.new == 1], "new side: distance to new and to old capital x after")
run("imr ~ dop | cid + cell2", B[B.new == 0], "old side placebo: distance to own capital x after")
open(os.path.join(HERE, "output", "capital_distance_numbers.txt"), "w").write("\n".join(L) + "\n")
