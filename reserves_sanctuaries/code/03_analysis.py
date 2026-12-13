"""Reserves and violence: descriptive shares, law versus trees, placebos, selection, mechanism, timing.
Nothing here is a causal estimate.

Usage: python -I 03_analysis.py <work dir> <repo root>
Needs the outputs of 01_build_layers.py and 02_grazing_list.py. Writes output/numbers.txt (everything printed),
output/table_main.csv, output/band_shares.csv, output/boundary_jumps.csv and output/event_study.csv.
The figure is drawn from table_main.csv by 05_figure.py.

Fixed before any result was seen:
  sample     5 km blocks in the North West, North East and North Central zones with at least 1 person in 2010
             (the south is reported separately in the descriptive table only)
  exposure   distance from the block to the edge of the nearest large reserve complex (100 sq km or more):
             inside (half or more of the block), 0-5, 5-10, 10-25 km; base 25+ km
  outcomes   ACLED political violence 2010 to 6 Dec 2025: all events; abductions (the repo's coding);
             events with geo_precision 1 only
  models     Poisson.  M1 bands + log population 2010 + state effects
                       M2 M1 + canopy 2000 (decile dummies, plus share of pixels with 30%+ canopy), ruggedness,
                          elevation, rainfall, log population within 25 km, log distance to the international
                          border, to a state boundary and to a river
                       M3 M2 + the same bands around unreserved woodland patches
                       M4 M3 with LGA effects in place of state effects
                       M5 M2 with bands replaced by "within 10 km" of converted, middle and intact reserves
  errors     clustered by nearest large reserve complex, and Conley with a 100 km Bartlett kernel; both reported
"""
import os, sys, io, warnings
import numpy as np, pandas as pd
import statsmodels.api as sm
warnings.filterwarnings("ignore")
W, ROOT = sys.argv[1:3]
OUT = os.path.join(ROOT, "reserves_sanctuaries", "output")
buf = io.StringIO()
def P(*a):
    print(*a, flush=True); print(*a, file=buf)

df = pd.read_parquet(os.path.join(W, "blocks.parquet"))
ev = pd.read_parquet(os.path.join(W, "events.parquet"))
states = pd.read_csv(os.path.join(W, "state_codes.csv")).set_index("code")
B = 5; CELL = 0.921 * 0.912
EDGES = [5, 10, 25]; BL = ["inside", "0-5 km", "5-10 km", "10-25 km", "25+ km"]
key = df["br"].astype(np.int64) * 10000 + df["bc"]
ev["key"] = ev["br"].astype(np.int64) * 10000 + ev["bc"]
def count(mask, name):
    df[name] = key.map(ev[mask].groupby("key").size()).fillna(0).values
count(slice(None), "ev"); count(ev["abd"], "abd"); count(ev["geo_precision"] == 1, "ev_p1"); count(ev["abd"] & (ev["geo_precision"] == 1), "abd_p1")
count(ev["year"] <= 2017, "ev_pre"); count(ev["year"] >= 2018, "ev_post"); count(ev["jihadist"], "ev_jih"); count(ev["bandit"], "ev_ban")
df["fat"] = key.map(ev.groupby("key")["fatalities"].sum()).fillna(0).values
for y in range(2010, 2026):
    count(ev["year"] == y, f"ev{y}")
def bands(inside, d): return np.where(inside >= 0.5, 0, 1 + np.digitize(d, EDGES))
df["rb"] = bands(df["in_big"], df["d_big"]); df["rb_any"] = bands(df["in_any"], df["d_any"]); df["wb"] = bands(df["in_wood"], df["d_wood"])
df["state"] = df["st"].map(states["NAME_1"]); df["north"] = df["zone"] > 0
FOCUS = ["Zamfara", "Katsina", "Kaduna", "Niger", "Borno"]
P("RESERVES AND VIOLENCE: NUMBERS BEHIND THE FIRST LOOK (descriptive; see reserves_first_look.txt for the reading)")
P(f"Blocks: {len(df):,} in the country, {int(df['north'].sum()):,} in the three northern zones. ACLED political violence 2010 to 6 Dec 2025 on the grid: "
  f"{len(ev):,} events ({int((ev['geo_precision']==1).sum()):,} precisely located), {int(ev['abd'].sum()):,} abductions.")

# ------------------------------------------------------------------ 1. descriptive shares
rows = []
def shares(title, m, bcol="rb", tag=""):
    g = df[m]; P("\n" + title)
    P(f"{'band':9s} {'land %':>7s} {'pop %':>7s} {'events %':>9s} {'precise %':>10s} {'abduct %':>9s} {'deaths %':>9s} {'events/100k':>12s} {'precise/100k':>13s}")
    tot = {k: g[k].sum() for k in ("land", "pop2010", "ev", "ev_p1", "abd", "fat")}
    for k in range(5):
        s = g[g[bcol] == k]
        v = [100 * s[c].sum() / max(tot[c], 1) for c in ("land", "pop2010", "ev", "ev_p1", "abd", "fat")]
        P(f"{BL[k]:9s} {v[0]:7.1f} {v[1]:7.1f} {v[2]:9.1f} {v[3]:10.1f} {v[4]:9.1f} {v[5]:9.1f} {1e5*s['ev'].sum()/max(s['pop2010'].sum(),1):12.1f} {1e5*s['ev_p1'].sum()/max(s['pop2010'].sum(),1):13.1f}")
        rows.append(dict(table=tag, band=BL[k], land_share=v[0], pop_share=v[1], event_share=v[2], precise_event_share=v[3], abduction_share=v[4], death_share=v[5],
                         events=int(s["ev"].sum()), abductions=int(s["abd"].sum()), pop2010=float(s["pop2010"].sum())))
    for lim, kk in ((5, 1), (10, 2), (25, 3)):
        s = g[g[bcol] <= kk]
        P(f"  inside or within {lim:2d} km: land {100*s['land'].sum()/tot['land']:.1f}%, population {100*s['pop2010'].sum()/tot['pop2010']:.1f}%, events {100*s['ev'].sum()/tot['ev']:.1f}%, "
          f"precise events {100*s['ev_p1'].sum()/tot['ev_p1']:.1f}%, abductions {100*s['abd'].sum()/tot['abd']:.1f}%")
    P(f"  totals: events {int(tot['ev']):,}, precise {int(tot['ev_p1']):,}, abductions {int(tot['abd']):,}")
P("\n1. SHARES BY DISTANCE FROM THE EDGE OF A LARGE RESERVE (100 sq km or more)")
shares("1a. Three northern zones", df["north"], tag="north_large")
shares("1b. Zamfara, Katsina, Kaduna, Niger, Borno", df["state"].isin(FOCUS), tag="five_states_large")
shares("1c. North West only", df["zone"] == 1, tag="NW_large")
shares("1d. North East only", df["zone"] == 2, tag="NE_large")
shares("1e. Three northern zones, distance to a reserve of any size", df["north"], bcol="rb_any", tag="north_any")
shares("1f. The south (separate sample)", ~df["north"], tag="south_large")
pd.DataFrame(rows).to_csv(os.path.join(OUT, "band_shares.csv"), index=False)

# ------------------------------------------------------------------ 2-3. models
n = df[df["north"] & (df["pop2010"] >= 1)].copy().reset_index(drop=True)
n["lpop"] = np.log(n["pop2010"]); n["lpop25"] = np.log(n["pop25"] + 1)
for c in ("d_border", "d_stateb", "d_river"): n["l" + c] = np.log(n[c] + 1)
n["tcdec"] = pd.qcut(n["tc2000"].rank(method="first"), 10, labels=False)
x_km = (n["lon"].values - 8.5) * 111.32 * np.cos(np.deg2rad(n["lat"].values)); y_km = n["lat"].values * 110.57
XY = np.c_[x_km, y_km].astype("float32")
def dum(col, pre, base):
    d = pd.get_dummies(n[col], prefix=pre, dtype=float); return d.drop(columns=[f"{pre}_{base}"])
RB = dum("rb", "res", 4); WB = dum("wb", "wood", 4); SF = pd.get_dummies(n["st"], prefix="s", drop_first=True, dtype=float)
LF = pd.get_dummies(n["lga"], prefix="l", drop_first=True, dtype=float); TC = pd.get_dummies(n["tcdec"], prefix="tc", drop_first=True, dtype=float)
CTRL = pd.concat([TC, n[["tc30", "rugged", "elev", "rain", "lpop25", "ld_border", "ld_stateb", "ld_river"]]], axis=1)
CTRL[["rugged", "elev", "rain"]] = (CTRL[["rugged", "elev", "rain"]] - CTRL[["rugged", "elev", "rain"]].mean()) / CTRL[["rugged", "elev", "rain"]].std()
n["near_lost"] = ((n["d_lost"] <= 10) | (n["in_lost"] >= 0.5)).astype(float); n["near_intact"] = ((n["d_intact"] <= 10) | (n["in_intact"] >= 0.5)).astype(float)
n["near_mid"] = (((n["d_mid"] <= 10)) & (n["near_lost"] == 0) & (n["near_intact"] == 0)).astype(float)
n["near10"] = (n["rb"] <= 2).astype(float)

def conley(X, resid, bread, cols, cutoff=100.0, chunk=1500):
    """Variance of the chosen coefficients with a Bartlett kernel in distance (Conley 1999)."""
    A = bread[[X.columns.get_loc(c) for c in cols], :]
    S = (X.values * resid[:, None]) @ A.T                      # N x r influence of each block on the chosen coefficients
    S = S.astype("float64"); V = np.zeros((len(cols), len(cols)))
    for i in range(0, len(S), chunk):
        d = np.sqrt(((XY[i:i + chunk, None, :] - XY[None, :, :]) ** 2).sum(-1)); K = np.clip(1 - d / cutoff, 0, None)
        V += S[i:i + chunk].T @ (K @ S)
    return np.sqrt(np.clip(np.diag(V), 0, None))

def fit(y, parts, show, cl="near_big"):
    X = sm.add_constant(pd.concat(parts, axis=1)); X = X.loc[:, X.std() > 0].assign(const=1.0)
    f = sm.GLM(n[y], X, family=sm.families.Poisson()).fit(maxiter=300)
    mu = f.mu; bread = np.linalg.pinv((X.values * mu[:, None]).T @ X.values); resid = (n[y].values - mu)
    g = pd.DataFrame(X.values * resid[:, None]).groupby(n[cl].values).sum().values
    G = g.shape[0]; Vc = bread @ (g.T @ g) @ bread * G / (G - 1)
    se_c = pd.Series(np.sqrt(np.diag(Vc)), index=X.columns)
    show = [c for c in show if c in X.columns]
    se_s = pd.Series(conley(X, resid, bread, show), index=show)
    return f.params, se_c, se_s, show

res_rows = []
def line(name, par, sc, ss, cols, labels=None):
    out = f"{name:5s}"
    for c in cols:
        b = par[c]; out += f"  {np.exp(b):5.2f} [{np.exp(b-1.96*sc[c]):4.2f}-{np.exp(b+1.96*sc[c]):5.2f}] ({np.exp(b-1.96*ss[c]):4.2f}-{np.exp(b+1.96*ss[c]):5.2f})"
    return out
def run(y, title):
    P(f"\n{title}: rate ratios against blocks 25+ km from a large reserve. [95% interval clustered by reserve] (95% interval, Conley 100 km)")
    P(f"{'':5s}" + "".join(f"{b:>36s}" for b in BL[:4]))
    rc = [f"res_{k}" for k in range(4)]; wcx = [f"wood_{k}" for k in range(4)]
    specs = {"M1": [RB, n[["lpop"]], SF], "M2": [RB, n[["lpop"]], CTRL, SF], "M3": [RB, WB, n[["lpop"]], CTRL, SF], "M4": [RB, WB, n[["lpop"]], CTRL, LF]}
    keep = {}
    for m, parts in specs.items():
        par, sc, ss, cols = fit(y, parts, rc + (wcx if m in ("M3", "M4") else []))
        keep[m] = (par, sc, ss); P(line(m, par, sc, ss, rc))
        for c in cols:
            res_rows.append(dict(outcome=y, model=m, term=c, coef=par[c], se_cluster=sc[c], se_conley=ss[c], rate_ratio=np.exp(par[c])))
    for m in ("M3", "M4"):
        par, sc, ss = keep[m]; P(line(m + "w", par, sc, ss, wcx) + "   <- bands around unreserved woodland, same model")
    par, sc, ss, cols = fit(y, [n[["near_lost", "near_mid", "near_intact", "lpop"]], CTRL, SF], ["near_lost", "near_mid", "near_intact"])
    P("M5   within 10 km of a reserve that is:  " + "; ".join(f"{l} {np.exp(par[c]):.2f} [{np.exp(par[c]-1.96*sc[c]):.2f}-{np.exp(par[c]+1.96*sc[c]):.2f}] ({np.exp(par[c]-1.96*ss[c]):.2f}-{np.exp(par[c]+1.96*ss[c]):.2f})"
                                                           for l, c in (("converted to farms", "near_lost"), ("middle", "near_mid"), ("intact", "near_intact"))))
    for c in cols:
        res_rows.append(dict(outcome=y, model="M5", term=c, coef=par[c], se_cluster=sc[c], se_conley=ss[c], rate_ratio=np.exp(par[c])))
    return keep
P("\n2. LAW VERSUS TREES AND 3. PLACEBOS (5 km blocks, three northern zones)")
P(f"Blocks {len(n):,}; by band {n['rb'].value_counts().sort_index().to_dict()} (0 inside .. 4 beyond 25 km); around woodland patches {n['wb'].value_counts().sort_index().to_dict()}")
P(f"Blocks within 10 km of converted / middle / intact reserves: {int(n['near_lost'].sum())} / {int(n['near_mid'].sum())} / {int(n['near_intact'].sum())}")
K = {}
K["ev"] = run("ev", "All events 2010-25"); K["abd"] = run("abd", "Abductions 2010-25"); K["ev_p1"] = run("ev_p1", "Precisely located events only")
K["ev_post"] = run("ev_post", "Events 2018-25"); K["ev_pre"] = run("ev_pre", "Events 2010-17")
pd.DataFrame(res_rows).to_csv(os.path.join(OUT, "table_main.csv"), index=False)

# grazing reserves: the list places reserves in LGAs only, so this placebo is at LGA level
gz = pd.read_csv(os.path.join(ROOT, "reserves_sanctuaries", "data", "grazing_reserves_fudeco.csv"))
import geopandas as gpd
a2 = gpd.read_file("zip://" + os.path.join(W, "adm", "gadm41_NGA_2.json.zip")).reset_index(drop=True); a2["code"] = a2.index + 1
a2["state"] = a2["NAME_1"].replace({"FederalCapitalTerritory": "FCT"})
gz = gz[gz["lga_gadm"].notna() & (gz["lga_gadm"] != "")]
t = gz.groupby(["state", "lga_gadm"]).agg(gaz=("status", lambda s: (s == "Gazetted").sum()), notgaz=("status", lambda s: (s == "Not Gazetted").sum())).reset_index()
a2 = a2.merge(t, left_on=["state", "NAME_2"], right_on=["state", "lga_gadm"], how="left").fillna({"gaz": 0, "notgaz": 0})
a2["gclass"] = np.where(a2["gaz"] > 0, "has a gazetted grazing reserve", np.where(a2["notgaz"] > 0, "only never-gazetted ones", "none listed"))
n["gclass"] = n["lga"].map(a2.set_index("code")["gclass"])
liststates = set(a2.loc[a2["gaz"] + a2["notgaz"] > 0, "NAME_1"])
ng = n[n["state"].isin(liststates)]
P("\n3b. GRAZING RESERVES (LGA level; states that appear in the list). The list has no coordinates, so no distance bands.")
P(f"{'LGA class':34s} {'LGAs':>5s} {'events/100k':>12s} {'abductions/100k':>16s} {'share of blocks within 10 km of a large reserve':>48s}")
for gcl, s in ng.groupby("gclass"):
    P(f"{gcl:34s} {s['lga'].nunique():5d} {1e5*s['ev'].sum()/s['pop2010'].sum():12.1f} {1e5*s['abd'].sum()/s['pop2010'].sum():16.1f} {100*s['near10'].mean():48.1f}")
G1 = pd.get_dummies(n["gclass"], dtype=float)[["has a gazetted grazing reserve", "only never-gazetted ones"]].rename(columns={"has a gazetted grazing reserve": "gz_gaz", "only never-gazetted ones": "gz_not"})
for y in ("ev", "abd"):
    par, sc, ss, cols = fit(y, [G1, n[["lpop"]], CTRL, SF], ["gz_gaz", "gz_not"], cl="lga")
    P(f"  {y}: rate ratio against LGAs with none listed (M2 controls, clustered by LGA): gazetted {np.exp(par['gz_gaz']):.2f} [{np.exp(par['gz_gaz']-1.96*sc['gz_gaz']):.2f}-{np.exp(par['gz_gaz']+1.96*sc['gz_gaz']):.2f}], "
      f"never gazetted {np.exp(par['gz_not']):.2f} [{np.exp(par['gz_not']-1.96*sc['gz_not']):.2f}-{np.exp(par['gz_not']+1.96*sc['gz_not']):.2f}]")

# ------------------------------------------------------------------ 4. selection
P("\n4. SELECTION: WHERE WERE RESERVES PUT?")
PRE = [("elev", "elevation, m"), ("rugged", "ruggedness (sd of elevation, m)"), ("rain", "rainfall, mm a year"), ("d_river", "km to a river"), ("hyde1900", "people per sq km 1900 (HYDE)"),
       ("hyde1950", "people per sq km 1950 (HYDE)"), ("tsetse", "share in a tsetse belt (Davies 1977)"), ("d_rail", "km to a railway"), ("d_cap", "km to a 1950s provincial capital"),
       ("d_border", "km to the international border"), ("tc2000", "canopy 2000, %")]
dm = n.copy()
for c, _ in PRE: dm[c + "_w"] = dm[c] - dm.groupby("st")[c].transform("mean")
ins = dm["rb"] == 0; ring = dm["rb"].isin([1, 2]); far = dm["rb"] >= 3; wood = (dm["wb"] == 0) & (dm["rb"] >= 2)
P("4a. Block means, with differences in standard deviations after taking out state means")
P(f"{'':40s} {'inside':>9s} {'0-10 km':>9s} {'10+ km':>9s} {'woodland':>9s} | {'in v ring':>9s} {'in v far':>9s} {'in v wood':>9s}")
for c, lab in PRE:
    sd = dm[c + "_w"].std()
    d = lambda a, b: (dm.loc[a, c + "_w"].mean() - dm.loc[b, c + "_w"].mean()) / sd
    P(f"{lab:40s} {dm.loc[ins,c].mean():9.1f} {dm.loc[ring,c].mean():9.1f} {dm.loc[far,c].mean():9.1f} {dm.loc[wood,c].mean():9.1f} | {d(ins,ring):9.2f} {d(ins,far):9.2f} {d(ins,wood):9.2f}")
P(f"  blocks: inside {int(ins.sum())}, 0-10 km {int(ring.sum())}, 10+ km {int(far.sum())}, unreserved woodland patches at least 5 km from a large reserve {int(wood.sum())}")

bc = pd.read_parquet(os.path.join(W, "boundary_cells.parquet")); bc = bc[bc["zone"] > 0].copy()
bc["popden"] = bc["pop2020"] / CELL; bc["straight"] = bc["seg_long"] & ~bc["seg_river"] & ~bc["seg_road"]
P(f"\n4b and 5. AT THE BOUNDARY OF LARGE RESERVES (1 km cells within 10 km of the line, north): {len(bc):,} cells; nearest boundary segment is a long straight "
  f"edge away from rivers and main roads for {100*bc['straight'].mean():.0f}%, follows a river or stream for {100*bc['seg_river'].mean():.0f}%, a main road for {100*bc['seg_road'].mean():.0f}%")
def jump(v, sample, h=5.0, donut=1.0):
    s = bc[sample & (bc["sd_big"].abs() <= h) & (bc["sd_big"].abs() >= donut)]
    ins_ = (s["sd_big"] < 0).astype(float)
    X = sm.add_constant(pd.DataFrame({"inside": ins_, "d": s["sd_big"], "d_in": s["sd_big"] * ins_}))
    X = pd.concat([X, pd.get_dummies(s["cid"], prefix="r", drop_first=True, dtype=float)], axis=1)
    f = sm.OLS(s[v].astype(float), X).fit(cov_type="cluster", cov_kwds={"groups": s["cid"].values})
    out_mean = s.loc[(s["sd_big"] > 0) & (s["sd_big"] <= 2), v].mean()
    return f.params["inside"], f.bse["inside"], out_mean, len(s)
VARS = [("covariates fixed before or slow-moving", [("elev", "elevation, m"), ("rugged", "ruggedness"), ("rain", "rainfall, mm"), ("d_river", "km to a river"), ("hyde1950", "people per sq km 1950 (HYDE, coarse)"),
                                                     ("tsetse", "in a tsetse belt"), ("d_rail", "km to a railway"), ("d_cap", "km to a provincial capital")]),
        ("land cover", [("tc2000", "canopy 2000, %"), ("wc_wood", "tree or shrub share 2020"), ("wc_crop", "cropland share 2020")]),
        ("state presence and settlement", [("popden", "people per sq km 2020"), ("sett_n", "settlements per sq km (GRID3)"), ("sett_bld", "buildings per sq km (GRID3)"), ("road_any", "share of cells with any road"),
                                           ("road_major", "share with a main road"), ("d_road", "km to a main road"), ("school", "schools per sq km"), ("clinics", "health facilities per sq km"),
                                           ("ntl20", "night lights 2020")])]
jr = []
P("Jump at the line (inside minus outside), local linear within 5 km, cells within 1 km of the line left out, reserve effects, clustered by reserve")
P(f"{'':42s} {'mean 1-2 km outside':>20s} | {'all boundaries: jump (se)':>28s} | {'straight segments only: jump (se)':>34s}")
for grp, vs in VARS:
    P("  " + grp)
    for v, lab in vs:
        a = jump(v, pd.Series(True, index=bc.index)); s_ = jump(v, bc["straight"])
        P(f"    {lab:38s} {a[2]:20.3f} | {a[0]:14.3f} ({a[1]:.3f}){'*' if abs(a[0])>1.96*a[1] else ' ':1s}        | {s_[0]:14.3f} ({s_[1]:.3f}){'*' if abs(s_[0])>1.96*s_[1] else ' '}")
        jr.append(dict(group=grp, variable=v, label=lab, mean_outside=a[2], jump_all=a[0], se_all=a[1], n_all=a[3], jump_straight=s_[0], se_straight=s_[1], n_straight=s_[3]))
pd.DataFrame(jr).to_csv(os.path.join(OUT, "boundary_jumps.csv"), index=False)
P("  * = differs from zero at the 5%% level. Cells used: all boundaries %d, straight segments %d" % (jr[0]["n_all"], jr[0]["n_straight"]))
P("\nProfile by km from the line (negative = inside), all boundaries")
P(f"{'km':>10s} {'cells':>7s} {'pop/km2':>8s} {'settl/km2':>10s} {'any road':>9s} {'schools/100k':>13s} {'clinics/100k':>13s} {'lights':>7s} {'crop %':>7s} {'wood %':>7s} {'canopy00':>9s}")
for lo in range(-10, 10, 2):
    s = bc[(bc["sd_big"] >= lo) & (bc["sd_big"] < lo + 2)]
    P(f"{lo:>4d} to {lo+2:>3d} {len(s):7d} {s['popden'].mean():8.1f} {s['sett_n'].mean()/CELL:10.2f} {s['road_any'].mean():9.2f} {1e5*s['school'].sum()/s['pop2020'].sum():13.1f} "
      f"{1e5*s['clinics'].sum()/s['pop2020'].sum():13.1f} {s['ntl20'].mean():7.3f} {100*s['wc_crop'].mean():7.1f} {100*s['wc_wood'].mean():7.1f} {s['tc2000'].mean():9.1f}")

P("\n5b. STATE PRESENCE BY BAND (5 km blocks, north)")
P(f"{'band':9s} {'blocks':>7s} {'pop/km2':>8s} {'settl/100km2':>13s} {'any road':>9s} {'km to main road':>16s} {'schools/100k':>13s} {'clinics/100k':>13s} {'lights':>7s}")
for k in range(5):
    s = n[n["rb"] == k]; area = len(s) * 25 * CELL
    P(f"{BL[k]:9s} {len(s):7d} {s['pop2020'].sum()/area:8.1f} {100*s['sett_n'].sum()/area:13.1f} {s['road_any'].mean():9.2f} {s['d_road'].mean():16.1f} {1e5*s['school'].sum()/s['pop2020'].sum():13.1f} "
      f"{1e5*s['clinics'].sum()/s['pop2020'].sum():13.1f} {s['ntl20'].mean():7.3f}")

# ------------------------------------------------------------------ 6. timing
P("\n6. TIMING: rate ratio for blocks inside or within 10 km of a large reserve against the rest, M2 controls, year by year [clustered by reserve]")
er = []
for zname, zm in (("north", n["zone"] > 0), ("North West", n["zone"] == 1), ("North East", n["zone"] == 2), ("North Central", n["zone"] == 3)):
    P(f"  {zname}")
    full = n; n = full[zm].reset_index(drop=True); XYs = XY; XY = XYs[zm.values]
    Cz = CTRL[zm.values].reset_index(drop=True); Sz = SF[zm.values].reset_index(drop=True)
    for y in range(2010, 2026):
        tot = int(n[f"ev{y}"].sum())
        if tot < 30:
            P(f"    {y}: {tot:5d} events, too few"); continue
        try:
            par, sc, ss, _ = fit(f"ev{y}", [n[["near10", "lpop"]], Cz, Sz], ["near10"])
            b, s_ = par["near10"], sc["near10"]
            P(f"    {y}: {tot:5d} events, rate ratio {np.exp(b):5.2f} [{np.exp(b-1.96*s_):4.2f}-{np.exp(b+1.96*s_):5.2f}]")
            er.append(dict(zone=zname, year=y, events=tot, coef=b, se_cluster=s_, se_conley=ss["near10"]))
        except Exception as e:
            P(f"    {y}: {tot:5d} events, model failed ({str(e)[:40]})")
    n = full; XY = XYs
pd.DataFrame(er).to_csv(os.path.join(OUT, "event_study.csv"), index=False)

open(os.path.join(OUT, "numbers.txt"), "w").write(buf.getvalue())
