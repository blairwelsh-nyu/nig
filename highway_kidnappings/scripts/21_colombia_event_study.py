"""
Colombia feasibility test: does traffic through a toll station fall after violence near it?

Traffic : ANI vehicles per toll station, tariff category and MONTH, 2014-01..2026-05 (paying vehicles;
          not split by direction). cars = category I, buses = II, trucks = III-VII.
Events  : Ministry of Defence records by day and municipality (no road name):
            pirateria_rural  highway robbery of cargo/passenger vehicles, rural zone
            secuestro        kidnapping
            terrorismo_rural terrorism acts, rural zone
            voladura_vias    bombing of bridges and roads   (benchmark: a physical shock to the road)
            masacres         massacres
Exposure: an event counts for a toll if it happened in a municipality within 10 km of the toll.
          Toll coordinates come from the INVÍAS toll list (name match); tolls not in that list are
          placed at the municipality that shares their name, when there is exactly one.
Design  : stacked event study, toll x month, months -6..+5; event = first month with an event after
          6 quiet months; controls = tolls with no event of that type from month -9 to +5;
          FE stack x toll and stack x month; outcome ln(vehicles); SEs clustered by toll.

Run from highway_kidnappings/:  python -I scripts/21_colombia_event_study.py
Outputs: data/derived/colombia_toll_locations.csv, colombia_toll_month.csv, colombia_event_study_coefs.csv
         output/colombia_event_study.txt, output/colombia_event_study.png
"""
import os
import re
import warnings

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import pyfixest as pf
from rapidfuzz import fuzz, process
from unidecode import unidecode

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW = os.path.join(PROJ, "data", "raw", "colombia")
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output")
PRE, POST, BUF = 6, 6, 3
NEAR_KM = 10
TRUCKS = {"III", "IV", "V", "VI", "VII"}
norm = lambda s: re.sub(r"[^a-z0-9]", "", unidecode(str(s)).lower())


def load_traffic():
    T = pd.read_csv(os.path.join(RAW, "ani_trafico.csv"))
    T["month"] = pd.to_datetime(T.Desde, format="%m/%d/%Y %I:%M:%S %p").dt.to_period("M")
    T["grp"] = np.where(T.CategoriaTarifa == "I", "cars", np.where(T.CategoriaTarifa == "II", "buses",
                        np.where(T.CategoriaTarifa.isin(TRUCKS), "trucks", "other")))
    W = T.pivot_table(index=["IdPeaje", "Peaje", "month"], columns="grp", values="CantidadTrafico", aggfunc="sum").reset_index()
    W["total"] = W[["cars", "buses", "trucks", "other"]].sum(axis=1)
    return W


def locate_tolls(names, muni):
    I = pd.read_csv(os.path.join(RAW, "peajes_invias.csv"))
    I["k"] = I["Nombre Peaje"].map(norm)
    # the Longitud column repeats the latitude for some stations; the 'point' column is right
    xy = I.point.str.extract(r"POINT \(([-\d.]+) ([-\d.]+)\)").astype(float)
    I["Longitud"], I["Latitud"] = xy[0], xy[1]
    I = I[I.Longitud.between(-80, -66) & I.Latitud.between(-5, 13)].drop_duplicates("k")
    mk = muni.assign(k=muni.ADM2_ES.map(norm))
    uniq = mk.k.value_counts()
    rows = []
    for r in names.itertuples():
        k = norm(r.Peaje).replace("pto", "puerto")
        hit = process.extractOne(k, I.k.tolist(), scorer=fuzz.ratio)
        if hit and hit[1] >= 83:
            x = I.iloc[hit[2]]
            rows.append((r.IdPeaje, r.Peaje, x.Longitud, x.Latitud, "invias_list" if hit[1] == 100 else f"invias_fuzzy{int(hit[1])}"))
        elif uniq.get(k, 0) == 1:
            c = mk[mk.k == k].geometry.iloc[0].representative_point()
            rows.append((r.IdPeaje, r.Peaje, c.x, c.y, "municipality_same_name"))
        else:
            rows.append((r.IdPeaje, r.Peaje, np.nan, np.nan, "not_located"))
    return pd.DataFrame(rows, columns=["IdPeaje", "Peaje", "lon", "lat", "how"])


def load_events():
    def rd(name, zone=None, qty="CANTIDAD"):
        d = pd.read_csv(os.path.join(RAW, name + ".csv"), dtype={"COD_MUNI": str})
        s = d["FECHA HECHO"].astype(str)
        dt = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
        dt = dt.fillna(pd.to_datetime(s, format="%m/%d/%Y %I:%M:%S %p", errors="coerce"))
        d["month"] = dt.dt.to_period("M")
        if zone:
            d = d[d.ZONA.astype(str).str.upper().str.startswith(zone)]
        d["muni"] = d.COD_MUNI.str.zfill(5)
        return d.dropna(subset=["month"]).groupby(["muni", "month"])[qty].sum().rename("n").reset_index()
    return {"pirateria_rural": rd("pirateria_terrestre", "RURAL"), "secuestro": rd("secuestro"),
            "terrorismo_rural": rd("terrorismo", "RURAL"), "voladura_vias": rd("voladura_vias"),
            "masacres": rd("masacres", qty="CASOS")}


def stacks(panel, ev, y):
    """panel: wide month x toll matrix of ln(y). ev: boolean month x toll matrix of event months."""
    months = panel.index
    Y, E = panel.values, ev.reindex(index=months, columns=panel.columns, fill_value=False).values
    frames, sid = [], 0
    for j in range(Y.shape[1]):
        for i in np.flatnonzero(E[:, j]):
            if i - PRE < 0 or i + POST > len(months) or E[max(0, i - PRE):i, j].any():
                continue
            yy = Y[i - PRE:i + POST]
            ctrl = ~E[max(0, i - PRE - BUF):i + POST].any(axis=0)
            ctrl[j] = True
            ok = ctrl & (np.isfinite(yy).sum(0) == PRE + POST)
            if not ok[j] or ok.sum() < 5:
                continue
            idx = np.flatnonzero(ok)
            frames.append(pd.DataFrame({"stk": sid, "unit": np.tile(idx, PRE + POST),
                                        "treat": np.tile((idx == j).astype(int), PRE + POST),
                                        "rel": np.repeat(np.arange(-PRE, POST), len(idx)), "y": yy[:, idx].ravel()}))
            sid += 1
    if not frames:
        return None
    S = pd.concat(frames, ignore_index=True)
    S["su"] = S.stk.astype(str) + "_" + S.unit.astype(str)
    S["sr"] = S.stk.astype(str) + "_" + S.rel.astype(str)
    return S


def estimate(S):
    ks = [k for k in range(-PRE, POST) if k != -1]
    for k in ks:
        S[f"d{k + PRE}"] = ((S.rel == k) & (S.treat == 1)).astype(float)
    S["post"] = ((S.rel >= 0) & (S.treat == 1)).astype(float)
    S["m0"] = ((S.rel == 0) & (S.treat == 1)).astype(float)
    S["m1_5"] = ((S.rel >= 1) & (S.treat == 1)).astype(float)
    out = {}
    t = pf.feols("y ~ " + " + ".join(f"d{k + PRE}" for k in ks) + " | su + sr", S, vcov={"CRV1": "unit"}).tidy()
    out["weeks"] = [(k, t.loc[f"d{k + PRE}", "Estimate"], t.loc[f"d{k + PRE}", "Std. Error"]) for k in ks] + [(-1, 0.0, 0.0)]
    t = pf.feols("y ~ post | su + sr", S, vcov={"CRV1": "unit"}).tidy()
    out["post"] = (t.loc["post", "Estimate"], t.loc["post", "Std. Error"], t.loc["post", "Pr(>|t|)"])
    t = pf.feols("y ~ m0 + m1_5 | su + sr", S, vcov={"CRV1": "unit"}).tidy()
    out["m0"] = (t.loc["m0", "Estimate"], t.loc["m0", "Std. Error"], t.loc["m0", "Pr(>|t|)"])
    out["m1_5"] = (t.loc["m1_5", "Estimate"], t.loc["m1_5", "Std. Error"], t.loc["m1_5", "Pr(>|t|)"])
    return out


def main():
    W = load_traffic()
    muni = gpd.read_file("zip://" + os.path.join(RAW, "municipios", "col_admin.zip") + "!col_admbnda_adm2_mgn_20200416.shp")
    muni["muni"] = muni.ADM2_PCODE.str.replace("CO", "", regex=False)
    names = W.drop_duplicates("IdPeaje")[["IdPeaje", "Peaje"]]
    loc = locate_tolls(names, muni)
    g = gpd.GeoDataFrame(loc.dropna(subset=["lon"]), geometry=gpd.points_from_xy(loc.dropna(subset=["lon"]).lon, loc.dropna(subset=["lon"]).lat), crs=4326)
    own = gpd.sjoin(g, muni[["muni", "ADM2_ES", "ADM1_ES", "geometry"]], how="left", predicate="within")
    loc = loc.merge(own[["IdPeaje", "muni", "ADM2_ES", "ADM1_ES"]], on="IdPeaje", how="left")
    gm, mm = g.to_crs(3116), muni.to_crs(3116)
    near = gpd.sjoin(gpd.GeoDataFrame(gm[["IdPeaje"]], geometry=gm.buffer(NEAR_KM * 1000)), mm[["muni", "geometry"]],
                     predicate="intersects")[["IdPeaje", "muni"]].drop_duplicates()
    loc.to_csv(os.path.join(DER, "colombia_toll_locations.csv"), index=False)

    W = W[W.IdPeaje.isin(near.IdPeaje)].copy()
    W.to_csv(os.path.join(DER, "colombia_toll_month.csv"), index=False)
    months = pd.period_range(W.month.min(), W.month.max(), freq="M")
    EV = load_events()

    L = []
    p = L.append
    p("COLOMBIA TOLL-TRAFFIC FEASIBILITY TEST")
    p(f"Traffic: {names.IdPeaje.nunique()} ANI toll stations, {months[0]} to {months[-1]}, monthly, by tariff category.")
    p("Located: " + ", ".join(f"{k} {v}" for k, v in loc.how.str.replace(r"\d+", "", regex=True).value_counts().items()))
    p(f"In the panel: {W.IdPeaje.nunique()} tolls, {len(W)} toll-months; median toll-month: "
      f"{int(W.cars.median()):,} cars, {int(W.buses.median()):,} buses, {int(W.trucks.median()):,} trucks.")
    tot = W.groupby("month").total.sum()
    p("Sanity check, national strike and blockades of May 2021: total vehicles "
      + ", ".join(f"{m} {tot[pd.Period(m)] / 1e6:.1f}m" for m in ("2021-03", "2021-04", "2021-05", "2021-06", "2021-07")))
    p(f"\nEvents within {NEAR_KM} km municipalities of a toll, {months[0]} onward:")
    rows, curves = [], {}
    for name, e in EV.items():
        e = e[e.month >= months[0]].merge(near, on="muni")
        em = e.groupby(["month", "IdPeaje"]).n.sum().unstack().reindex(months).notna()
        p(f"  {name:17s} toll-months with an event {int(em.values.sum()):5d} "
          f"({em.values.sum() / (len(months) * W.IdPeaje.nunique()):.1%}); tolls ever exposed {int(em.any().sum())}")
        for y in ("cars", "buses", "trucks"):
            panel = W.pivot(index="month", columns="IdPeaje", values=y).reindex(months)
            panel = np.log(panel.where(panel > 0))
            S = stacks(panel, em, y)
            if S is None or S.stk.nunique() < 10:
                continue
            r = estimate(S)
            curves[(name, y)] = r["weeks"]
            rows.append({"event": name, "outcome": y, "stacks": S.stk.nunique(),
                         "tolls": S.loc[S.treat == 1, "unit"].nunique(),
                         **{f"{k}_{s}": v for k in ("post", "m0", "m1_5") for s, v in zip(("coef", "se", "p"), r[k])}})
            for k, c, se in r["weeks"]:
                rows.append({"event": name, "outcome": y, "rel": k, "coef": c, "se": se})
    C = pd.DataFrame(rows)
    C.to_csv(os.path.join(DER, "colombia_event_study_coefs.csv"), index=False)
    p("\nEffect on ln(vehicles), in % (SE), * p<0.05. 'm0' = event month, 'm1-5' = the five months after.")
    p(f"{'event':17s} {'vehicles':7s} {'events':>6s} {'tolls':>5s} {'months 0-5':>16s} {'m0':>16s} {'m1-5':>16s}  MDE")
    fm = lambda c, s, pv: f"{100 * c:+6.1f} ({100 * s:4.1f}){'*' if pv < .05 else ' '}"
    for r in C[C.stacks.notna()].itertuples():
        p(f"{r.event:17s} {r.outcome:7s} {int(r.stacks):6d} {int(r.tolls):5d} {fm(r.post_coef, r.post_se, r.post_p):>16s} "
          f"{fm(r.m0_coef, r.m0_se, r.m0_p):>16s} {fm(r.m1_5_coef, r.m1_5_se, r.m1_5_p):>16s}  {280 * r.post_se:4.1f}")
    p("MDE = 2.8 x SE of the months 0-5 effect, in %.")
    txt = "\n".join(L)
    with open(os.path.join(OUT, "colombia_event_study.txt"), "w") as f:
        f.write(txt + "\n")
    print(txt)
    figure(curves, C)


def figure(curves, C):
    INK, MUTED, GRID, BLUE = "#191919", "#666666", "#e6e6e6", "#257de0"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
    panels = [("pirateria_rural", "Highway robbery, rural"), ("secuestro", "Kidnapping"),
              ("voladura_vias", "Road or bridge bombing")]
    panels = [x for x in panels if (x[0], "cars") in curves]
    fig, axes = plt.subplots(1, len(panels), figsize=(4.0 * len(panels), 4.2), sharey=True)
    lim = 0
    for name, _ in panels:
        w = pd.DataFrame(curves[(name, "cars")], columns=["k", "c", "se"])
        lim = max(lim, (w.c.abs() + 1.96 * w.se).max() * 100)
    for ax, (name, lab) in zip(np.atleast_1d(axes), panels):
        w = pd.DataFrame(curves[(name, "cars")], columns=["k", "c", "se"]).sort_values("k")
        n = int(C[(C.event == name) & (C.outcome == "cars") & C.stacks.notna()].stacks.iat[0])
        ax.axhline(0, color=MUTED, lw=1)
        ax.axvline(-0.5, color=MUTED, lw=1, ls=(0, (3, 3)))
        ax.fill_between(w.k, 100 * (w.c - 1.96 * w.se), 100 * (w.c + 1.96 * w.se), color=BLUE, alpha=0.15, lw=0)
        ax.plot(w.k, 100 * w.c, color=BLUE, lw=2, marker="o", ms=6, mec="white", mew=1.5)
        ax.set_ylim(-1.1 * lim, 1.1 * lim)
        ax.set_title(f"{lab} ({n} events)", loc="left", color=INK, fontsize=10.5, fontweight="bold")
        ax.set_xlabel("Months from the event")
        ax.set_xticks(range(-PRE, POST, 2))
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.tick_params(length=0)
    np.atleast_1d(axes)[0].set_ylabel("Cars through the toll, % vs month −1")
    fig.suptitle("Colombia: car traffic at toll stations around nearby violence, 2014–2026", x=0.01, ha="left",
                 color=INK, fontsize=13)
    fig.text(0.01, 0.006, "ANI monthly toll counts; Ministry of Defence events in municipalities within 10 km of the toll; "
             "95% interval.", color=MUTED, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.03, 1, 0.93))
    fig.savefig(os.path.join(OUT, "colombia_event_study.png"), dpi=200, facecolor="white")


if __name__ == "__main__":
    main()
