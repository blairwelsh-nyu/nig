"""Task 2, step b: how many DHS clusters and girls aged 10-19 lie near large abductions, and what
effect on school attendance could be detected.

Specification (fixed before outcome comparisons were run):
  large abduction     15 or more people abducted in one ACLED event (read-coded), ACLED geo_precision 1 or 2;
                      events that share one note (a count spread over several places) are kept once per place
                      but flagged, and results are shown with and without them
  groups of events    F  women or girls among the abducted
                      F15 15 or more women or girls stated
                      M  all abducted stated to be male
                      U  sex not stated
  exposure window     1 Jan 2019 to the month before the cluster's 2023-24 interview. The same places are
                      identified in the 2018 round (they are the "before" observations)
  earlier exposure    2018 round: large abduction within the buffer between 1 Jan 2014 and the interview
  not yet treated     no large abduction of any kind within the buffer in the window, and a first one
                      between the 2023-24 interview and 6 Dec 2025 (end of the ACLED file)
  buffers             20, 30, 40 km around the displaced cluster coordinate
  outcome for power   hv121, attended school at any time in the current school year, usual residents 10-19
  minimum detectable effect: 80% power, 5% two-sided, = 2.8 x standard error
     (i)  difference-in-differences for girls: four cell means, variance p(1-p)/n inflated by 1+(m-1)*icc
     (ii) triple difference (girls minus boys): from the spread of cluster-level girl-boy gaps

Inputs : data/derived/events.csv; <work dir>/dhs_clusters.csv and dhs_members_10_19.csv (script 02a)
Outputs: output/power.txt (aggregates only). <work dir>/cluster_exposure.csv stays outside the repository.
Run    : python3 -I scripts/02b_power.py <work dir>
"""
import sys, os
import numpy as np, pandas as pd

work = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
BUF = (20, 30, 40)
L = []
def P(s=""):
    L.append(s); print(s)

ev = pd.read_csv(os.path.join(HERE, "..", "data", "derived", "events.csv"), low_memory=False)
ev["date"] = pd.to_datetime(ev["event_date"], errors="coerce")
ev["cmc"] = (ev.date.dt.year - 1900) * 12 + ev.date.dt.month
big = ev[(ev.abduction == "Y") & (ev.n_abducted >= 15)].copy()
P(f"Large abductions (15+): {len(big)}; dropped for geo_precision 3: {int((big.geo_precision == 3).sum())}")
big = big[big.geo_precision <= 2]
big["grp"] = big.female.map({"Y": "F", "N": "M", "U": "U"})
big["split"] = big.flag.fillna("").str.contains("split").astype(int)
P(f"   used: {len(big)}; flagged as a count spread over several places: {int(big.split.sum())}")
P("   by group and period: " + str(pd.crosstab(pd.cut(big.date.dt.year, [1998, 2013, 2018, 2023, 2026], labels=["to 2013", "2014-18", "2019-23", "2024-25"]), big.grp).to_dict()))

cl = pd.read_csv(os.path.join(work, "dhs_clusters.csv"))
cl = cl[cl.has_gps == 1].copy()
mem = pd.read_csv(os.path.join(work, "dhs_members_10_19.csv"), low_memory=False)

def hav(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))

D = hav(cl.LATNUM.values[:, None], cl.LONGNUM.values[:, None], big.latitude.values[None, :], big.longitude.values[None, :])
ecmc, egrp = big.cmc.values, big.grp.values
ef15, esplit = (big.n_female >= 15).values, big.split.values == 1
W0 = (2019 - 1900) * 12 + 1
c24 = (cl["round"] == 2024).values
int24 = np.where(c24, cl.cmc.values, (2023 - 1900) * 12 + 12)      # 2018 clusters: window ends Nov 2023
out = cl[["round", "hv001", "state", "ADM1NAME", "urban", "cmc", "girls_10_19", "boys_10_19"]].copy()
for b in BUF:
    near = D <= b
    inwin = (ecmc[None, :] >= W0) & (ecmc[None, :] < int24[:, None])
    for g, m in (("F", egrp == "F"), ("F15", ef15), ("M", egrp == "M"), ("U", egrp == "U"), ("any", np.ones(len(big), bool))):
        out[f"{g}_{b}"] = (near & inwin & m[None, :]).any(1).astype(int)
        out[f"{g}ns_{b}"] = (near & inwin & m[None, :] & ~esplit[None, :]).any(1).astype(int)
    out[f"n_any_{b}"] = (near & inwin).sum(1)
    out[f"early_{b}"] = (near & (ecmc[None, :] >= (2014 - 1900) * 12 + 1) & (ecmc[None, :] < cl.cmc.values[:, None])).any(1).astype(int) * (~c24)
    later = (near & (ecmc[None, :] > int24[:, None])).any(1)
    out[f"notyet_{b}"] = (later & (out[f"any_{b}"] == 0)).astype(int)
    # exclusive classes for the table
    out[f"class_{b}"] = np.select([out[f"F_{b}"] == 1, out[f"M_{b}"] == 1, out[f"U_{b}"] == 1, out[f"notyet_{b}"] == 1],
                                  ["F: women or girls", "M: all male (no F)", "U: sex not stated only", "not yet treated"], "none in window")
# lethal violence without abduction (10+ deaths), same window and buffers
vv = pd.read_csv(os.path.join(HERE, "..", "data", "derived", "violence_events.csv"))
vv = vv[vv.geo_precision <= 2]
vd = pd.to_datetime(vv.event_date, errors="coerce")
vc = ((vd.dt.year - 1900) * 12 + vd.dt.month).values
DV = hav(cl.LATNUM.values[:, None], cl.LONGNUM.values[:, None], vv.latitude.values[None, :], vv.longitude.values[None, :])
for b in BUF:
    out[f"V_{b}"] = ((DV <= b) & (vc[None, :] >= W0) & (vc[None, :] < int24[:, None])).any(1).astype(int)
    out[f"Vonly_{b}"] = ((out[f"V_{b}"] == 1) & (out[f"any_{b}"] == 0)).astype(int)
out.to_csv(os.path.join(work, "cluster_exposure.csv"), index=False)

NW6 = ["sokoto", "zamfara", "katsina", "kaduna", "kebbi", "niger"]
out["nw6"] = out.ADM1NAME.str.lower().isin(NW6)
P()
P("A. Clusters and usual-resident girls aged 10-19, by nearest-event class (exclusive, in this order: F, M, U, not yet treated)")
for b in BUF:
    P(f"  buffer {b} km")
    t = out.groupby(["round", f"class_{b}"]).agg(clusters=("hv001", "size"), girls=("girls_10_19", "sum"), boys=("boys_10_19", "sum")).astype(int)
    P("    " + t.to_string().replace("\n", "\n    "))
P()
P("   Lethal violence without abduction (10+ deaths) in the window, clusters within the buffer and outside any large-abduction buffer:")
for b in BUF:
    P(f"     {b} km: " + ", ".join(f"{r}: {int(out[out['round'] == r][f'Vonly_{b}'].sum())} clusters (of {int(out[out['round'] == r][f'V_{b}'].sum())} near such violence)" for r in (2018, 2024)))
P()
P("B. Other counts")
for b in BUF:
    for r in (2018, 2024):
        s = out[out["round"] == r]
        P(f"  {b} km, {r}: F15 (15+ females stated) {int(s[f'F15_{b}'].sum())} clusters, {int(s.loc[s[f'F15_{b}'] == 1, 'girls_10_19'].sum())} girls | "
          f"F without spread-count events {int(s[f'Fns_{b}'].sum())} clusters | F in the six north-west and Niger states {int((s[f'F_{b}'] == 1)[s.nw6].sum())} clusters | "
          + (f"2018 clusters already near a 2014-18 large abduction: {int(s[f'early_{b}'].sum())}, of which in F areas {int(((s[f'early_{b}'] == 1) & (s[f'F_{b}'] == 1)).sum())}" if r == 2018 else ""))

# power
m = mem.merge(out[["round", "hv001"] + [f"class_{b}" for b in BUF]], on=["round", "hv001"])
m["att"] = np.where(m.hv121.isin([1, 2]), 1.0, np.where(m.hv121 == 0, 0.0, np.nan))
m = m.dropna(subset=["att"])
g = m[m.hv104 == 2]
def icc(d):
    k = d.groupby(["round", "hv001"]).att.agg(["mean", "size"])
    n, K = k["size"].sum(), len(k)
    grand = d.att.mean()
    msb = (k["size"] * (k["mean"] - grand) ** 2).sum() / (K - 1)
    msw = ((d.att - d.groupby(["round", "hv001"]).att.transform("mean")) ** 2).sum() / (n - K)
    n0 = (n - (k["size"] ** 2).sum() / n) / (K - 1)
    return (msb - msw) / (msb + (n0 - 1) * msw), n0
rho, n0 = icc(g)
p = g.att.mean()
P()
P(f"C. Power. Girls 10-19 with attendance recorded: {len(g)}; share attending {100 * p:.1f}%; cluster intraclass correlation {rho:.3f}; "
  f"mean girls per cluster {n0:.1f}; design effect {1 + (n0 - 1) * rho:.2f}")
P("   (unweighted; survey weights do not enter the power calculation)")
m = m.merge(out[["round", "hv001", "ADM1NAME"]], on=["round", "hv001"], how="left")
g = m[m.hv104 == 2].copy()
g["att_raw"] = g.att
g["att"] = g.att - g.groupby(["round", "ADM1NAME"]).att.transform("mean")
rho_s, _ = icc(g)
vres = g.att.var()
g["att"] = g.att_raw
P(f"   Within state and round (as with state-by-round fixed effects): intraclass correlation {rho_s:.3f}, design effect {1 + (n0 - 1) * rho_s:.2f}, "
  f"residual variance {vres:.3f} against {p * (1 - p):.3f}; the detectable changes for girls' attendance below shrink by a factor of "
  f"{((vres * (1 + (n0 - 1) * rho_s)) / (p * (1 - p) * (1 + (n0 - 1) * rho))) ** .5:.2f}")
gap = m.groupby(["round", "hv001", "hv104"]).att.mean().unstack()
gap["d"] = gap[2] - gap[1]
gap = gap.dropna(subset=["d"]).reset_index().merge(out, on=["round", "hv001"])
for b in BUF:
    P(f"  buffer {b} km")
    for treat, lab in (("F: women or girls", "F areas"), ("M: all male (no F)", "M areas"), ("U: sex not stated only", "U areas")):
        for ctrl, clab in ((["none in window", "not yet treated"], "all other clusters without a large abduction"), (["not yet treated"], "not-yet-treated only"),
                           (["U: sex not stated only", "M: all male (no F)"], "areas of other large abductions")):
            if treat in ctrl: continue
            var, ok, ns = 0.0, True, []
            for r in (2018, 2024):
                for grp in ([treat], ctrl):
                    n = int((g[g["round"] == r][f"class_{b}"].isin(grp)).sum())
                    ns.append(n)
                    if n == 0: ok = False
                    else: var += p * (1 - p) * (1 + (n0 - 1) * rho) / n
            v3, ok3 = 0.0, True
            for r in (2018, 2024):
                for grp in ([treat], ctrl):
                    s = gap[(gap["round"] == r) & gap[f"class_{b}"].isin(grp)].d
                    if len(s) < 2: ok3 = False
                    else: v3 += s.var() / len(s)
            P(f"    {lab} against {clab:44s} girls n (2018 treated, control; 2024 treated, control) = {ns}; "
              f"smallest detectable change: girls' attendance {('%.1f' % (280 * var ** .5)) if ok else 'n/a'} points; girl-boy gap {('%.1f' % (280 * v3 ** .5)) if ok3 else 'n/a'} points")
open(os.path.join(HERE, "..", "output", "power.txt"), "w").write("\n".join(L) + "\n")
