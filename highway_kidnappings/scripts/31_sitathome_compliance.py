"""
Compliance with the Monday 'sit-at-home' in South-East Nigeria, measured with Meta mobility data.

Inputs (all public):
  data/raw/meta_movement_range/        daily movement by LGA, 2020-03-01..2022-05-22 (script 10)
  data/raw/meta_movement_distribution/ daily distance-from-home shares by LGA, 2026 (script 09)
  data/raw/gadm/, data/raw/ucdp/       LGA boundaries and UCDP events (script 30)

Parts
  A  weekly Monday gap (Monday minus the median of Tue-Fri, same LGA and week), South-East vs elsewhere
  B  days other than Mondays on which the South-East stayed home
  C  LGA averages and distance to the South-East boundary
  D  day-of-week difference-in-differences: is the lost Monday made up on other days?
  E  does compliance change after deadly violence nearby? (UCDP events)
  F  2026: is there still a Monday gap after the order was cancelled (9 Feb 2026)?

Run from highway_kidnappings/:  python -I scripts/31_sitathome_compliance.py
Outputs: data/derived/sitathome_lga_week.csv, sitathome_lga_summary.csv, sitathome_lga_summary_2026.csv,
         output/sitathome_compliance.txt, output/sitathome_weekly.png, sitathome_border.png, sitathome_tests.png
"""
import glob
import os
import warnings

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import pyfixest as pf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW, DER, OUT = (os.path.join(PROJ, *p) for p in (("data", "raw"), ("data", "derived"), ("output",)))

ST = {1: "Abia", 3: "Akwa Ibom", 4: "Anambra", 6: "Bayelsa", 7: "Benue", 9: "Cross River", 10: "Delta",
      11: "Ebonyi", 12: "Edo", 14: "Enugu", 17: "Imo", 23: "Kogi", 33: "Rivers"}
SE = [1, 4, 11, 14, 17]
NEIGH = [3, 6, 7, 9, 10, 12, 23, 33]
# Igbo-speaking LGAs outside the five South-East states (rough coding from general knowledge, to be checked)
ANIOMA = ["AniochaNorth", "AniochaSouth", "IkaNorth-East", "IkaSouth", "NdokwaEast", "NdokwaWest",
          "OshimiliNorth", "OshimiliSouth", "Ukwuani"]
RIVERS_IGBO = ["Oyigbo", "Etche", "Omumma", "Ogba/Egbema/Ndoni"]
START = pd.Timestamp("2021-08-09")          # first weekly Monday sit-at-home
PRE0, PRE1 = pd.Timestamp("2021-01-04"), pd.Timestamp("2021-05-23")
BLUE, GREY, LIGHT = "#257de0", "#6b7280", "#b6bcc6"
L = []


def p(s=""):
    L.append(s)
    print(s, flush=True)


def grp(st):
    return np.where(st.isin(SE), "SE", np.where(st.isin(NEIGH), "neighbours", "rest"))


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#c9ced6")
    ax.grid(axis="y", color="#e6e9ee", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors="#4b5563", labelsize=9, length=0)


# ---------------------------------------------------------------- geometry
G = gpd.read_file("zip://" + os.path.join(RAW, "gadm", "gadm41_NGA_2.json.zip")).to_crs(32632)
G["st"] = G.GID_2.str.extract(r"NGA\.(\d+)\.")[0].astype(int)
se_poly = G[G.st.isin(SE)].union_all() if hasattr(G, "union_all") else G[G.st.isin(SE)].unary_union
# Distance is to the OUTER edge of the five-state zone. The dissolved GADM polygons leave slivers along internal
# state lines; measuring to se_poly.boundary treated those as boundary and put every inside LGA within 18 km.
se_outer = max(getattr(se_poly, "geoms", [se_poly]), key=lambda g: g.area).exterior
cen = G.geometry.representative_point()
G["dist_km"] = cen.distance(se_outer) / 1000
G.loc[G.st.isin(SE), "dist_km"] *= -1        # negative = inside the South-East
G["igbo_out"] = np.where((G.NAME_1 == "Delta") & G.NAME_2.isin(ANIOMA), "Anioma (Delta)",
                         np.where((G.NAME_1 == "Rivers") & G.NAME_2.isin(RIVERS_IGBO), "Igbo-speaking Rivers", ""))
geo = G.set_index("GID_2")[["NAME_1", "NAME_2", "st", "dist_km", "igbo_out"]]

# ---------------------------------------------------------------- 2020-22 movement data
m = pd.read_csv(os.path.join(RAW, "meta_movement_range", "nga_movement_range_2020-03-01_2022-05-22.csv.gz"),
                parse_dates=["ds"]).rename(columns={"polygon_id": "lga"})
m["mv"] = m.all_day_bing_tiles_visited_relative_change * 100
m["stay"] = m.all_day_ratio_single_tile_users * 100
m["st"] = m.lga.str.extract(r"NGA\.(\d+)\.")[0].astype(int)
m["g"] = grp(m.st)
m["dow"] = m.ds.dt.dayofweek
m["week"] = m.ds - pd.to_timedelta(m.dow, unit="D")
p("SIT-AT-HOME COMPLIANCE, Meta mobility data")
p(f"2020-22 data: {m.lga.nunique()} LGAs; South-East {m[m.g == 'SE'].lga.nunique()}, "
  f"neighbouring states {m[m.g == 'neighbours'].lga.nunique()}, rest {m[m.g == 'rest'].lga.nunique()}")

# ---- A: weekly Monday gap
wd = m[m.dow < 5]
mon = wd[wd.dow == 0].set_index(["lga", "week"])[["mv", "stay"]]
oth = wd[wd.dow > 0].groupby(["lga", "week"]).agg(mv_o=("mv", "median"), stay_o=("stay", "median"), n=("mv", "size"))
lw = mon.join(oth, how="inner")
lw = lw[lw.n >= 2].reset_index()
lw["gap_mv"], lw["gap_stay"] = lw.mv - lw.mv_o, lw.stay - lw.stay_o
lw["st"] = lw.lga.str.extract(r"NGA\.(\d+)\.")[0].astype(int)
lw["g"] = grp(lw.st)
lw.to_csv(os.path.join(DER, "sitathome_lga_week.csv"), index=False)
wk = lw.groupby(["week", "g"]).gap_mv.mean().unstack()
p("\nA. Monday minus median of Tue-Fri, movement (percentage points), averages over LGAs")
for a, b, lab in [("2021-01-04", "2021-05-17", "Jan - mid-May 2021"), ("2021-05-31", "2021-05-31", "Mon 31 May 2021"),
                  ("2021-06-07", "2021-08-02", "June - 2 Aug 2021"), ("2021-08-09", "2021-11-29", "9 Aug - Nov 2021"),
                  ("2021-12-06", "2022-02-28", "Dec 2021 - Feb 2022"), ("2022-03-07", "2022-05-16", "Mar - May 2022")]:
    r = wk.loc[a:b].mean()
    p(f"  {lab:22s} South-East {r['SE']:6.1f}   neighbours {r['neighbours']:5.1f}   rest {r['rest']:5.1f}")
post = lw[(lw.week >= START)]
se_post = post[post.g == "SE"]
tr = pf.feols("gap_mv ~ t | lga", data=se_post.assign(t=(se_post.week - START).dt.days / 7), vcov={"CRV1": "lga"})
p(f"  trend inside the South-East after 9 Aug 2021: {tr.coef()['t']:+.2f} pp per week (SE {tr.se()['t']:.2f}), "
  f"{se_post.week.nunique()} Mondays")
wmin = wk.loc[START:, "SE"]
p(f"  weakest Mondays: " + ", ".join(f"{d.date()} ({v:.0f})" for d, v in wmin.sort_values().tail(4).items()))

# ---- B: other stay-home days
dly = m.groupby(["ds", "g"]).mv.mean().unstack()
diff = dly.SE - dly.rest
base = diff.loc[PRE0:PRE1].groupby(diff.loc[PRE0:PRE1].index.dayofweek).mean()
adj = diff - diff.index.dayofweek.map(base)
flag = adj[(adj < -12) & (adj.index >= "2021-05-01")]
nm = flag[flag.index.dayofweek != 0]
p("\nB. Days other than Mondays when South-East movement fell 12+ pp relative to the rest of Nigeria")
p("   " + ("; ".join(f"{d.strftime('%a %d %b %Y')} ({v:.0f})" for d, v in nm.items()) or "none"))
mondays_post = adj[(adj.index >= START) & (adj.index.dayofweek == 0)]
p(f"   Mondays from 9 Aug 2021: {len(mondays_post)}, of which below -12 pp: {(mondays_post < -12).sum()}")

# ---- C: LGA averages and the boundary
s = post.groupby("lga").agg(gap_mv=("gap_mv", "mean"), gap_stay=("gap_stay", "mean"), mondays=("week", "nunique"))
s = s[s.mondays >= 10].join(geo)
s.to_csv(os.path.join(DER, "sitathome_lga_summary.csv"))
p("\nC. Average Monday gap, 9 Aug 2021 - 16 May 2022, LGAs with 10+ Mondays")
for name, d in [("South-East", s[s.st.isin(SE)]), ("outside, within 50 km of the boundary", s[(~s.st.isin(SE)) & (s.dist_km <= 50)]),
                ("outside, 50-150 km", s[(~s.st.isin(SE)) & s.dist_km.between(50, 150)]),
                ("outside, beyond 150 km", s[(~s.st.isin(SE)) & (s.dist_km > 150)])]:
    p(f"  {name:38s} n={len(d):3d}  movement {d.gap_mv.mean():6.1f}  staying put {d.gap_stay.mean():+5.1f}")
p("  by South-East state: " + "; ".join(f"{ST[k]} {v.gap_mv.mean():.0f} (n={len(v)})" for k, v in s[s.st.isin(SE)].groupby("st")))
near = s[(~s.st.isin(SE)) & (s.dist_km <= 50)].sort_values("dist_km")
p("  nearest outside LGAs: " + "; ".join(f"{r.NAME_2} ({r.NAME_1}, {r.dist_km:.0f} km) {r.gap_mv:.0f}" for r in near.itertuples()))
io = s[s.igbo_out != ""]
p("  Igbo-speaking LGAs outside the five states: " + ("; ".join(f"{r.NAME_2} {r.gap_mv:.0f}" for r in io.itertuples()) or "none covered"))

# ---- D: day-of-week difference-in-differences
dd = m[((m.ds >= PRE0) & (m.ds <= PRE1)) | (m.ds >= START)].copy()
dd["post"] = (dd.ds >= START).astype(int)
dd["se"] = (dd.g == "SE").astype(int)
dd["lga_dow"] = dd.lga + "_" + dd.dow.astype(str)
names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
for k, nmk in enumerate(names):
    dd[nmk] = dd.se * dd.post * (dd.dow == k)
D = {}
p("\nD. South-East x after 9 Aug 2021, by day of week (LGA-by-weekday and date fixed effects, clustered by LGA)")
for y in ("mv", "stay"):
    f = pf.feols(f"{y} ~ {' + '.join(names)} | lga_dow + ds", data=dd, vcov={"CRV1": "lga"})
    D[y] = (f.coef()[names], f.se()[names])
    p(f"  {'movement' if y == 'mv' else 'staying put':12s} " + "  ".join(f"{n} {f.coef()[n]:+.1f} ({f.se()[n]:.1f})" for n in names))
c = D["mv"][0]
p(f"  movement: weekly sum {c.sum():+.1f} pp-days; Monday alone {c['Mon']:+.1f}; other six days {c.drop('Mon').sum():+.1f}")

# ---- E: violence and compliance
u = pd.read_csv(os.path.join(RAW, "ucdp", "ged261_nigeria.csv.gz"), low_memory=False, parse_dates=["date_start"])
u = u[(u.date_start >= "2021-06-01") & (u.date_start <= "2022-05-22") & (u.where_prec <= 3) & (u.date_prec <= 2)]
ug = gpd.GeoDataFrame(u, geometry=gpd.points_from_xy(u.longitude, u.latitude), crs=4326).to_crs(32632)
ug = gpd.sjoin(ug, G[["GID_2", "st", "geometry"]], how="left", predicate="within")
ug = ug[ug.st.isin(SE)]
ug["week"] = ug.date_start - pd.to_timedelta(ug.date_start.dt.dayofweek, unit="D")
ug["kind"] = np.where(ug.dyad_name == "IPOB - Civilians", "ipob_civ",
                      np.where(ug.dyad_name == "Government of Nigeria - IPOB", "gov_ipob", "other"))
p("\nE. Deadly violence in the South-East (UCDP, located to LGA or better, 1 Jun 2021 - 22 May 2022)")
p("   " + "; ".join(f"{k}: {v}" for k, v in ug.dyad_name.value_counts().items()))
panel = lw[(lw.g == "SE") & (lw.week >= START) & lw.lga.isin(s.index)].copy()
cent = cen[G.GID_2.isin(panel.lga.unique()).values]
cent.index = G.GID_2[G.GID_2.isin(panel.lga.unique())].values
E = {}
for kind, lab in [("ipob_civ", "IPOB attacks on civilians"), ("gov_ipob", "state-IPOB clashes"), ("any", "either")]:
    ev = ug if kind == "any" else ug[ug.kind == kind]
    ev = ev[ev.kind != "other"]
    rows = []
    for lga, pt in cent.items():
        near_ev = ev[ev.geometry.distance(pt) <= 25000]
        rows += [(lga, w) for w in near_ev.week]
    ex = pd.DataFrame(rows, columns=["lga", "ev_week"]).drop_duplicates()
    d = panel.copy()
    cols = []
    for k in range(-3, 5):
        nmk = f"l{k}".replace("-", "m")
        hit = ex.assign(week=ex.ev_week + pd.Timedelta(weeks=k))[["lga", "week"]].drop_duplicates().assign(**{nmk: 1})
        d = d.merge(hit, on=["lga", "week"], how="left")
        d[nmk] = d[nmk].fillna(0)
        cols.append(nmk)
    d["pre"] = d[["lm3", "lm2", "lm1"]].max(axis=1)
    d["same"] = d["l0"]
    d["after"] = d[["l1", "l2", "l3", "l4"]].max(axis=1)
    n_ev = ex[ex.ev_week.between(panel.week.min(), panel.week.max())]
    f1 = pf.feols("gap_mv ~ pre + same + after | lga + week", data=d, vcov={"CRV1": "lga"})
    f2 = pf.feols(f"gap_mv ~ {' + '.join(cols)} | lga + week", data=d, vcov={"CRV1": "lga"})
    E[kind] = (f2.coef()[cols], f2.se()[cols])
    p(f"  {lab}: {len(n_ev)} LGA-weeks with an event within 25 km, in {n_ev.lga.nunique()} of {panel.lga.nunique()} LGAs")
    p("     Monday gap in movement (pp): " + "; ".join(
        f"{lab2} {f1.coef()[v]:+.1f} (SE {f1.se()[v]:.1f})" for v, lab2 in
        [("pre", "1-3 weeks before"), ("same", "same week"), ("after", "1-4 weeks after")]))
p("   (negative = stronger compliance; LGA and week fixed effects; clustered by LGA, only "
  f"{panel.lga.nunique()} clusters, so treat the standard errors as rough)")

# ---------------------------------------------------------------- F: 2026
X = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(RAW, "meta_movement_distribution", "nga_*.csv.gz")))]
              ).drop_duplicates(["gadm_id", "ds", "home_to_ping_distance_category"])
W = X.pivot_table(index=["gadm_id", "ds"], columns="home_to_ping_distance_category",
                  values="distance_category_ping_fraction").reset_index().rename(columns={"gadm_id": "lga"})
W["ds"] = pd.to_datetime(W.ds)
W["home"] = W["0"] * 100
W["far"] = (W["[10, 100)"] + W["100+"]) * 100
W["st"] = W.lga.str.extract(r"NGA\.(\d+)\.")[0].astype(int)
W["g"] = grp(W.st)
W["dow"] = W.ds.dt.dayofweek
W = W[W.dow < 5].join(geo[["igbo_out", "dist_km", "NAME_1", "NAME_2"]], on="lga")
W["mon"] = (W.dow == 0).astype(int)
W["mon_se"], W["mon_ne"] = W.mon * (W.g == "SE"), W.mon * (W.g == "neighbours")
W["date"] = W.ds.dt.strftime("%Y-%m-%d")
p("\nNOTE on measures. Parts A-E (2021-22, Movement Range Maps) use the change in tiles visited against a February 2020")
p("baseline ('movement') and the share of users who stayed in one map tile all day ('staying put'). Part F (2026,")
p("Movement Distribution) uses the share of users seen 0 km from home. No measure exists in both periods. 'Staying put'")
p("and 'at home' are the nearest pair (both are shares of users who barely moved) but are defined differently, so the")
p("2021-22 and 2026 Monday gaps should not be compared in size.")
p(f"\nF. 2026 ({W.ds.min().date()} to {W.ds.max().date()}; order cancelled 9 Feb 2026): {W.lga.nunique()} LGAs, "
  f"South-East {W[W.g == 'SE'].lga.nunique()}; weekdays only; LGA and date fixed effects, clustered by LGA")
for y, lab in (("home", "share of users at home (0 km)"), ("far", "share 10+ km from home")):
    f = pf.feols(f"{y} ~ mon_se + mon_ne | lga + date", data=W, vcov={"CRV1": "lga"})
    p(f"  {lab}: Monday x South-East {f.coef()['mon_se']:+.2f} pp (SE {f.se()['mon_se']:.2f}); "
      f"Monday x neighbours {f.coef()['mon_ne']:+.2f} ({f.se()['mon_ne']:.2f}); weekday mean {W[y].mean():.1f}")
for k in SE:
    W[f"ms{k}"] = W.mon * (W.st == k)
f = pf.feols("home ~ " + " + ".join(f"ms{k}" for k in SE) + " + mon_ne | lga + date", data=W, vcov={"CRV1": "lga"})
p("  at home, by state: " + "; ".join(f"{ST[k]} {f.coef()[f'ms{k}']:+.2f} ({f.se()[f'ms{k}']:.2f})" for k in SE))
W["m_an"], W["m_ri"] = W.mon * (W.igbo_out == "Anioma (Delta)"), W.mon * (W.igbo_out == "Igbo-speaking Rivers")
W["m_oth"] = W.mon_ne * (W.igbo_out == "")
f = pf.feols("home ~ mon_se + m_an + m_ri + m_oth | lga + date", data=W, vcov={"CRV1": "lga"})
p(f"  at home, Igbo-speaking LGAs outside the five states: Anioma (Delta, {W[W.igbo_out == 'Anioma (Delta)'].lga.nunique()} LGAs) "
  f"{f.coef()['m_an']:+.2f} ({f.se()['m_an']:.2f}); Rivers ({W[W.igbo_out == 'Igbo-speaking Rivers'].lga.nunique()} LGAs) "
  f"{f.coef()['m_ri']:+.2f} ({f.se()['m_ri']:.2f}); other neighbouring LGAs {f.coef()['m_oth']:+.2f} ({f.se()['m_oth']:.2f})")
W["month"] = W.ds.dt.strftime("%b")
for mth in W.month.unique():
    W[f"mm_{mth}"] = W.mon_se * (W.month == mth)
mcols = [f"mm_{x}" for x in W.month.unique()]
f = pf.feols("home ~ " + " + ".join(mcols) + " + mon_ne | lga + date", data=W, vcov={"CRV1": "lga"})
p("  at home, Monday x South-East by month: " + "; ".join(f"{c[3:]} {f.coef()[c]:+.2f} ({f.se()[c]:.2f})" for c in mcols))
g26 = W.groupby(["lga", "mon"]).home.mean().unstack()
s26 = (g26[1] - g26[0]).rename("gap_home").to_frame().join(geo)
s26.to_csv(os.path.join(DER, "sitathome_lga_summary_2026.csv"))
for name, d in [("South-East", s26[s26.st.isin(SE)]), ("outside, within 50 km", s26[(~s26.st.isin(SE)) & (s26.dist_km <= 50)]),
                ("outside, 50-150 km", s26[(~s26.st.isin(SE)) & s26.dist_km.between(50, 150)]),
                ("outside, beyond 150 km", s26[(~s26.st.isin(SE)) & (s26.dist_km > 150)])]:
    p(f"  raw Monday minus Tue-Fri at-home share: {name:24s} n={len(d):3d}  {d.gap_home.mean():+.2f}")

with open(os.path.join(OUT, "sitathome_compliance.txt"), "w") as fh:
    fh.write("\n".join(L) + "\n")

# ---------------------------------------------------------------- figures
fig, ax = plt.subplots(figsize=(9, 4.2))
w = wk.loc["2021-01-04":]
ax.axhline(0, color="#9aa1ab", lw=0.8)
ax.plot(w.index, w.rest, color=LIGHT, lw=1.5)
ax.plot(w.index, w.neighbours, color=GREY, lw=1.5)
ax.plot(w.index, w.SE, color=BLUE, lw=2)
x1 = w.index[-1] + pd.Timedelta(days=6)
ax.text(x1, w.SE.iloc[-1], "South-East", color=BLUE, fontsize=9, va="center", fontweight="bold")
ax.text(x1, 4.5, "Neighbouring states", color=GREY, fontsize=9, va="center")
ax.text(x1, -4.5, "Rest of Nigeria", color="#8b929c", fontsize=9, va="center")
for d, t, ha, off in [("2021-05-31", "One-day sit-at-home\n31 May 2021", "right", -5),
                      ("2021-08-09", "Weekly order starts\n9 Aug 2021", "left", 5)]:
    ax.axvline(pd.Timestamp(d), color="#9aa1ab", lw=0.8, ls=(0, (3, 3)))
    ax.text(pd.Timestamp(d) + pd.Timedelta(days=off), -61, t, fontsize=8, color="#4b5563", ha=ha, va="bottom")
ax.set_ylim(-63, 16)
ax.set_xlim(w.index[0], w.index[-1] + pd.Timedelta(days=95))
ax.set_xticks(pd.to_datetime(["2021-01-01", "2021-04-01", "2021-07-01", "2021-10-01", "2022-01-01", "2022-04-01"]))
ax.set_xticklabels(["Jan 2021", "Apr", "Jul", "Oct", "Jan 2022", "Apr"])
ax.set_ylabel("Monday minus Tue–Fri movement (pp)", fontsize=9, color="#4b5563")
ax.set_title("Monday movement in the South-East fell by about a third from August 2021", fontsize=11, loc="left", fontweight="bold")
style(ax)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "sitathome_weekly.png"), dpi=200)
plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(10, 4.2))
for ax, d, y, ttl, yl in [(axs[0], s, "gap_mv", "Aug 2021 – May 2022", "Monday minus Tue–Fri movement (pp)"),
                          (axs[1], s26, "gap_home", "Aug – Nov 2026, after cancellation", "Monday minus Tue–Fri share at home (pp)")]:
    d = d[d.dist_km <= 300]
    ins = d.st.isin(SE)
    ax.axhline(0, color="#9aa1ab", lw=0.8)
    ax.axvline(0, color="#9aa1ab", lw=0.8, ls=(0, (3, 3)))
    ax.scatter(d.dist_km[~ins], d[y][~ins], s=16, color=GREY, alpha=0.55, lw=0)
    ax.scatter(d.dist_km[ins], d[y][ins], s=18, color=BLUE, alpha=0.8, lw=0)
    ax.set_title(ttl, fontsize=10, loc="left", fontweight="bold")
    ax.set_xlabel("Distance to the South-East boundary (km; negative = inside)", fontsize=9, color="#4b5563")
    ax.set_ylabel(yl, fontsize=9, color="#4b5563")
    style(ax)
axs[0].set_xlim(-50, 310)
axs[0].text(-25, -8, "Inside", color=BLUE, fontsize=9, fontweight="bold", ha="center")
axs[0].text(150, 6, "Outside", color=GREY, fontsize=9, ha="center")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "sitathome_border.png"), dpi=200)
plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(10, 4))
c, se_ = D["mv"]
ax = axs[0]
ax.axhline(0, color="#9aa1ab", lw=0.8)
ax.bar(range(7), c.values, color=[BLUE] + [LIGHT] * 6, width=0.62)
ax.errorbar(range(7), c.values, yerr=1.96 * se_.values, fmt="none", ecolor="#4b5563", lw=1)
ax.set_xticks(range(7))
ax.set_xticklabels(names)
ax.set_ylabel("Change in movement (pp)", fontsize=9, color="#4b5563")
ax.set_title("Change by day of week after 9 Aug 2021", fontsize=10, loc="left", fontweight="bold")
style(ax)
ax = axs[1]
c, se_ = E["any"]
k = np.arange(-3, 5)
ax.axhline(0, color="#9aa1ab", lw=0.8)
ax.fill_between(k, c.values - 1.96 * se_.values, c.values + 1.96 * se_.values, color=BLUE, alpha=0.15, lw=0)
ax.plot(k, c.values, color=BLUE, lw=2, marker="o", ms=6, mec="white", mew=1.2)
ax.set_xlabel("Weeks from deadly violence within 25 km", fontsize=9, color="#4b5563")
ax.set_ylabel("Monday gap in movement (pp)", fontsize=9, color="#4b5563")
ax.set_title("Compliance around nearby violence", fontsize=10, loc="left", fontweight="bold")
style(ax)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "sitathome_tests.png"), dpi=200)
plt.close(fig)
