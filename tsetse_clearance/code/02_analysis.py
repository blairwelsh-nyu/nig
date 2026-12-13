"""First look: land cleared of tsetse against land left infested, 1985-2022, and violence on the same grid.

Usage: python -I 02_analysis.py <work dir> <repo root>
Reads fly_cells.parquet and events.parquet from the work dir (built by 01_build.py and by
reserves_sanctuaries/code/01_build_layers.py). Writes tsetse_clearance/output/numbers.txt and the CSVs beside it.
"""
import os, sys, warnings
import numpy as np, pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
warnings.filterwarnings("ignore")
W, R = sys.argv[1], sys.argv[2]
OUT = os.path.join(R, "tsetse_clearance", "output")
log = open(os.path.join(OUT, "numbers.txt"), "w")


def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.write(s + "\n")


d = pd.read_parquet(os.path.join(W, "fly_cells.parquet"))
ev = pd.read_parquet(os.path.join(W, "events.parquet"))
ev = ev[ev.year >= 2011]
key = d.r.astype("int64") * 10000 + d.c
ev["key"] = ev.r.astype("int64") * 10000 + ev.c
for nm, m in [("ev", ev.index == ev.index), ("ev_p", ev.geo_precision == 1), ("abd", ev.abd == 1), ("bandit", ev.bandit == 1), ("jih", ev.jihadist == 1)]:
    d[nm] = key.map(ev[m].groupby("key").size()).fillna(0).values
d["status"] = np.where(d.heli, "helicopter 1971-76", np.where(d.inf76, "still infested 1976", np.where(d.ground, "ground 1955-70", "other")))
d["cell25"] = (d.r // 27).astype(str) + "_" + (d.c // 27).astype(str)
d["km2"] = 0.84
YRS = [1985, 1990, 1995, 2000, 2010, 2022]


def row(g):
    o = {"cells": len(g)}
    for y in YRS: o["crop%d" % y] = 100 * g["crop%d" % y].mean()
    o["woody1985"] = 100 * g.woody1985.mean(); o["woody2022"] = 100 * g.woody2022.mean()
    o["built2022"] = 100 * g.built2022.mean()
    o["pop/km2 2020"] = g.pop2020.sum() / (len(g) * 0.84); o["pop/km2 1950 (HYDE)"] = g.hyde1950.mean()
    o["cattle/km2"] = g.cattle.mean(); o["rain"] = g.rain.mean(); o["in large reserve %"] = 100 * g.in_big.mean()
    o["events/100k"] = 1e5 * g.ev.sum() / g.pop2020.sum(); o["abductions/100k"] = 1e5 * g["abd"].sum() / g.pop2020.sum()
    return pd.Series(o)


P("1. INSIDE SPIELBERGER'S MAP WINDOW (Zaria-Bauchi), 1 km cells")
w = d[d.window].copy()
w["status"] = w.status.replace({"other": "fly-free or ground-sprayed by 1976", "ground 1955-70": "fly-free or ground-sprayed by 1976"})
t1 = w.groupby("status").apply(row).T
P(t1.round(1).to_string()); t1.to_csv(os.path.join(OUT, "window_by_status.csv"))

P("\n2. GROUND-SPRAYED AREAS OF THE NORTH-EAST BY SPRAYING YEAR, with the unsprayed land within 20 km of them")
g = d[(d.lon > 9.5) & ((d.ground) | ((d.sd_ground > 0) & (d.sd_ground <= 20) & ~d.heli))].copy()
g["grp"] = np.where(~g.ground, "unsprayed, within 20 km", np.where(g.spray_year <= 1964, "sprayed 1956-64", np.where(g.spray_year <= 1967, "sprayed 1965-67", "sprayed 1968-70")))
t2 = g.groupby("grp").apply(row).T
P(t2.round(1).to_string()); t2.to_csv(os.path.join(OUT, "ground_by_year.csv"))
gg = d[d.ground].copy(); gg["yr"] = gg.spray_year - 1960
for y in ["crop1985", "crop2022", "woody1985"]:
    m = smf.ols("%s ~ yr + rain + lat + np.log1p(hyde1950)" % y, gg).fit(cov_type="cluster", cov_kwds={"groups": gg.spray_id})
    P("  ground-sprayed cells: %s on year sprayed (rain, latitude, 1950 density held fixed; clustered by the 16 areas): %+.4f (%.4f)" % (y, m.params["yr"], m.bse["yr"]))

P("\n3. THE EDGE BETWEEN HELICOPTER BLOCKS AND LAND STILL INFESTED IN 1976")
P("   cells within 15 km of the edge; negative distance = inside a helicopter block; 2 km left out each side for tracing error")
e = d[((d.heli) & (d.d_inf <= 15)) | ((d.inf76) & (d.d_heli <= 15))].copy()
e["x"] = np.where(e.heli, -e.d_inf, e.d_heli); e["inside"] = e.heli.astype(int)
e["bin"] = pd.cut(e.x, [-15, -10, -5, -2, 0, 2, 5, 10, 15])
tb = e.groupby("bin").apply(lambda g: pd.Series({"cells": len(g), "crop1985": 100 * g.crop1985.mean(), "crop2000": 100 * g.crop2000.mean(), "crop2022": 100 * g.crop2022.mean(),
     "woody1985": 100 * g.woody1985.mean(), "pop/km2 2020": g.pop2020.sum() / (len(g) * .84), "hyde1950": g.hyde1950.mean(), "rain": g.rain.mean(),
     "events/100k": 1e5 * g.ev.sum() / g.pop2020.sum(), "abd/100k": 1e5 * g["abd"].sum() / g.pop2020.sum()}))
P(tb.round(1).to_string()); tb.to_csv(os.path.join(OUT, "edge_bins.csv"))
e2 = e[e.x.abs() >= 2].copy(); e2["in_big"] = e2.in_big.astype(float); e2["lpop"] = np.log1p(e2.pop2020); e2["lh50"] = np.log1p(e2.hyde1950)
rows = []
for y in ["rain", "elev", "lh50", "d_river", "d_town", "crop1985", "crop1990", "crop1995", "crop2000", "crop2010", "crop2022", "woody1985", "woody2022", "lpop", "cattle", "in_big"]:
    s = e2.dropna(subset=[y])
    m = smf.ols("%s ~ inside + x + inside:x + C(st)" % y, s).fit(cov_type="cluster", cov_kwds={"groups": s.cell25})
    rows.append((y, m.params["inside"], m.bse["inside"], s.loc[s.inside == 0, y].mean(), len(s)))
    P("  %-10s jump going into the helicopter block %+8.3f (%.3f)   mean on the infested side %8.3f   n=%d" % rows[-1])
pd.DataFrame(rows, columns=["outcome", "jump", "se", "mean_infested_side", "n"]).to_csv(os.path.join(OUT, "edge_jumps.csv"), index=False)

P("   violence 2011-2025 at the same edge (Poisson, exposure 2020 population, state fixed effects, clustered by 25 km square)")
P("   rate ratio = helicopter side over infested side at the edge; then the same with simple means within 10 km and no slope")
ep = e[(e.pop2020 > 0)].copy(); ep["in_big"] = ep.in_big.astype(float)
for lab, s_ in [("2 km left out", ep[ep.x.abs() >= 2]), ("nothing left out", ep), ("5 km left out", ep[ep.x.abs() >= 5])]:
    for y in ["ev", "ev_p", "abd", "bandit"]:
        m = smf.glm("%s ~ inside + x + inside:x + C(st)" % y, s_, family=sm.families.Poisson(), offset=np.log(s_.pop2020)).fit(cov_type="cluster", cov_kwds={"groups": s_.cell25})
        s10 = s_[s_.x.abs() <= 10]
        m0 = smf.glm("%s ~ inside + C(st) + rain + elev + np.log1p(hyde1950) + d_town + d_road + in_big" % y, s10, family=sm.families.Poisson(), offset=np.log(s10.pop2020)).fit(cov_type="cluster", cov_kwds={"groups": s10.cell25})
        f = lambda m: "%.2f [%.2f-%.2f]" % (np.exp(m.params["inside"]), np.exp(m.params["inside"] - 1.96 * m.bse["inside"]), np.exp(m.params["inside"] + 1.96 * m.bse["inside"]))
        P("     %-16s %-7s local linear %s   means within 10 km, with controls %s   events %d in %d cells with any (of %d), %d squares" % (lab, y, f(m), f(m0), s_[y].sum(), (s_[y] > 0).sum(), len(s_), s_.cell25.nunique()))
P("   events by helicopter block (within 15 km of the edge): inside / infested side, per 100,000")
e["blk"] = e.spray_id.where(e.heli, np.nan)
near = d.loc[d.heli, ["r", "c", "spray_id"]]
from scipy.spatial import cKDTree
tr_ = cKDTree(near[["r", "c"]].values); _, ix = tr_.query(e[["r", "c"]].values); e["blk"] = near.spray_id.values[ix]
ar = pd.read_csv(os.path.join(W, "fly_areas.csv")).set_index("id").name
for k, g in e[e.x.abs() >= 2].groupby("blk"):
    a, o = g[g.inside == 1], g[g.inside == 0]
    if len(a) > 50 and len(o) > 50:
        P("     %-38s inside %5.1f (%3d events, %d cells)   infested side %5.1f (%3d events, %d cells)" % (ar[k], 1e5 * a.ev.sum() / a.pop2020.sum(), a.ev.sum(), len(a), 1e5 * o.ev.sum() / o.pop2020.sum(), o.ev.sum(), len(o)))

P("\n4. CHANGE IN CROPLAND 1985-2022 in the window (5 km blocks; state fixed effects; clustered by 25 km square)")
d["br"] = d.r // 5; d["bc"] = d.c // 5
agg = {k: "mean" for k in ["crop%d" % y for y in YRS] + ["woody1985", "rain", "elev", "rugged", "lat", "lon", "hyde1950", "d_river", "d_town", "d_road", "d_big", "tc2000", "cattle", "tsetse"]}
agg.update({k: "sum" for k in ["pop2000", "pop2020", "ev", "ev_p", "abd", "bandit", "jih", "heli", "inf76", "ground", "window", "in_big", "km2"]})
agg.update({"st": "first", "lga": "first", "zone": "first", "bourn": lambda s: s.mode().iloc[0], "spray_year": "max"})
b = d.groupby(["br", "bc"]).agg(agg).reset_index()
n = d.groupby(["br", "bc"]).size().values
for k in ["heli", "inf76", "ground", "window", "in_big"]: b[k] = b[k] / n
b["cell25"] = (b.br // 5).astype(str) + "_" + (b.bc // 5).astype(str)
b["lh50"] = np.log1p(b.hyde1950); b["dcrop"] = b.crop2022 - b.crop1985
b["S"] = np.where(b.heli > .5, "heli", np.where(b.inf76 > .5, "inf76", "free"))
bw = b[b.window > .5].copy()
for y, ctl in [("crop1985", "rain + elev + rugged + lh50 + d_river + d_town"), ("dcrop", "rain + elev + rugged + lh50 + d_river + d_town"), ("dcrop", "crop1985 + rain + elev + rugged + lh50 + d_river + d_town")]:
    m = smf.ols("%s ~ C(S, Treatment('inf76')) + %s + C(st)" % (y, ctl), bw).fit(cov_type="cluster", cov_kwds={"groups": bw.cell25})
    P("  %-8s [%s]: helicopter-sprayed against still infested %+.3f (%.3f); fly-free against still infested %+.3f (%.3f)  n=%d" % (
        y, "with 1985 level" if "crop1985 +" in ctl else "controls", m.params.filter(like="heli").iloc[0], m.bse.filter(like="heli").iloc[0], m.params.filter(like="free").iloc[0], m.bse.filter(like="free").iloc[0], len(bw)))

P("\n5. VIOLENCE 2011-2025 ON 5 km BLOCKS (Poisson, exposure = 2020 population, state fixed effects, clustered by 25 km square)")
P("   rate ratios; controls: rainfall, elevation, ruggedness, 1950 density, distance to river, town, road")
CT = "rain + elev + rugged + lh50 + d_river + d_town + d_road"


def pois(df, y, rhs, fe="C(st)"):
    s = df[df.pop2020 > 50]
    return smf.glm("%s ~ %s + %s + %s" % (y, rhs, CT, fe), s, family=sm.families.Poisson(), offset=np.log(s.pop2020)).fit(cov_type="cluster", cov_kwds={"groups": s.cell25})


def rr(m, like):
    k = [i for i in m.params.index if like in i][0]
    return "%.2f [%.2f-%.2f]" % (np.exp(m.params[k]), np.exp(m.params[k] - 1.96 * m.bse[k]), np.exp(m.params[k] + 1.96 * m.bse[k]))


P("  a. inside the window, against helicopter-sprayed blocks (%d blocks: %s)" % (len(bw), bw.S.value_counts().to_dict()))
for y in ["ev", "ev_p", "abd", "bandit"]:
    m = pois(bw, y, "C(S, Treatment('heli'))")
    P("     %-7s still infested 1976 %s   fly-free by 1976 %s   events %d" % (y, rr(m, "inf76"), rr(m, "free"), bw[y].sum()))
    m = pois(bw, y, "C(S, Treatment('heli'))", "C(lga)")
    P("     %-7s same with LGA fixed effects: still infested 1976 %s" % (y, rr(m, "inf76")))
P("  b. the whole north, Bourn's (1983) classes of fly belt against land never in a belt, with and without distance to a large reserve")
bn = b[b.zone.isin([1, 2, 3]) | True].copy()
bn["B"] = bn.bourn.map({0: "none", 1: "cleared", 2: "vanished", 3: "extant"})
bn["band"] = pd.cut(bn.d_big, [-1, 0.01, 5, 10, 25, 1e4], labels=["inside", "0-5", "5-10", "10-25", "25+"]).astype(str)
bn.loc[bn.in_big > .5, "band"] = "inside"
P("     blocks by class:", bn.B.value_counts().to_dict())
P("     share of each class inside or within 5 km of a large reserve:", (bn.assign(nr=bn.band.isin(["inside", "0-5"])).groupby("B").nr.mean() * 100).round(1).to_dict())
for y in ["ev", "abd", "bandit", "jih"]:
    m1 = pois(bn, y, "C(B, Treatment('none'))")
    m2 = pois(bn, y, "C(B, Treatment('none')) + C(band, Treatment('25+'))")
    m3 = pois(bn, y, "C(B, Treatment('none')) + C(band, Treatment('25+')) + tc2000")
    P("     %-7s extant in 1980: %s | with reserve bands %s | and tree cover %s" % (y, rr(m1, "extant"), rr(m2, "extant"), rr(m3, "extant")))
    P("     %-7s cleared: %s | %s      vanished: %s | %s" % ("", rr(m1, "cleared"), rr(m2, "cleared"), rr(m1, "vanished"), rr(m2, "vanished")))
    P("     %-7s 0-5 km from a large reserve: without fly classes %s | with %s" % ("", rr(pois(bn, y, "C(band, Treatment('25+'))"), "0-5"), rr(m2, "0-5")))
P("  c. by period, extant-in-1980 belts against land never in a belt (reserve bands held fixed)")
evy = ev.copy(); evy["br"] = evy.r // 5; evy["bc"] = evy.c // 5
for lab, lo, hi in [("2011-15", 2011, 2015), ("2016-19", 2016, 2019), ("2020-22", 2020, 2022), ("2023-25", 2023, 2025)]:
    c = evy[(evy.year >= lo) & (evy.year <= hi)].groupby(["br", "bc"]).size().rename("y").reset_index()
    x = bn.merge(c, how="left", on=["br", "bc"]); x["y"] = x.y.fillna(0)
    m = pois(x, "y", "C(B, Treatment('none')) + C(band, Treatment('25+'))")
    P("     %s  extant %s   cleared %s   events %d" % (lab, rr(m, "extant"), rr(m, "cleared"), x.y.sum()))
b.to_parquet(os.path.join(W, "fly_blocks.parquet"))
log.close()
