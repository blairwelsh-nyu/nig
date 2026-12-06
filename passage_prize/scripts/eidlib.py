"""Shared pieces for the Eid first look: corridor lists (fixed before any result was seen), event time, the model."""
import os
import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
ROOT = os.path.dirname(PROJ)
DER, OUT = os.path.join(PROJ, "data", "derived"), os.path.join(PROJ, "output")
BLUE, GREY, LIGHT = "#257de0", "#6b7280", "#b6bcc6"
KS = list(range(-8, 5))                       # event weeks -8 .. +4
BUFFER_KM = 25

# ---- corridor lists, written down on 6 Dec 2026 before looking at any timing. (lat, lon) waypoints; an event is on
# ---- a corridor if it lies within 25 km of the straight lines joining them.
NIGERIA_LIVESTOCK = {
    "Kano-Kaduna-Abuja-Lokoja": [(12.00, 8.52), (11.07, 7.70), (10.52, 7.44), (10.03, 7.47), (9.57, 7.43), (9.18, 7.18),
                                 (8.94, 7.08), (8.47, 6.94), (8.10, 6.80), (7.80, 6.74)],
    "Maiduguri-Potiskum-Bauchi-Jos": [(11.85, 13.16), (11.75, 11.96), (11.71, 11.08), (11.00, 10.41), (10.31, 9.84),
                                      (10.06, 9.07), (9.90, 8.86)],
    "Sokoto-Kontagora-Ilorin-Ibadan-Lagos": [(13.06, 5.24), (12.22, 4.38), (11.42, 4.52), (10.83, 4.76), (10.40, 5.47),
                                             (9.29, 5.05), (9.12, 4.82), (8.50, 4.55), (8.13, 4.24), (7.85, 3.93),
                                             (7.38, 3.90), (6.84, 3.65), (6.52, 3.38)],
}
SOMALIA_LIVESTOCK = {
    "Hargeisa-Berbera": [(9.56, 44.07), (9.87, 44.50), (10.44, 45.02)],
    "Burao-Sheikh-Berbera": [(9.52, 45.53), (9.94, 45.19), (10.44, 45.02)],
    "Galkayo-Garowe-Bosaso": [(6.77, 47.43), (8.00, 48.10), (8.40, 48.48), (9.50, 49.09), (11.28, 49.18)],
    "Beledweyne-Galkayo": [(4.74, 45.20), (5.20, 45.53), (5.54, 46.39), (6.14, 46.63), (6.77, 47.43)],
    "Feeders: Tog Wajaale-Hargeisa-Burao-Las Anod-Garowe, Galkayo-Goldogob":
        [(9.60, 43.34), (9.70, 43.62), (9.56, 44.07), (9.41, 45.06), (9.52, 45.53), (8.47, 47.35), (8.40, 48.48)],
    "Feeder: Galkayo-Goldogob": [(6.77, 47.43), (7.00, 47.00)],
}
SOMALIA_OTHER = {
    "Mogadishu-Afgoye-Baidoa": [(2.04, 45.34), (2.14, 45.12), (2.62, 44.89), (2.80, 44.08), (3.12, 43.65)],
    "Mogadishu-Barawe-Kismayo": [(2.04, 45.34), (2.14, 45.12), (1.71, 44.70), (1.11, 44.03), (0.49, 42.77), (0.07, 42.75),
                                 (-0.36, 42.55)],
}
MOGADISHU, MOGADISHU_KM = (2.04, 45.34), 15     # events this close to the centre of Mogadishu are city, not road


def km_to_route(lat, lon, routes):
    """Distance in km from each point to the nearest segment of any route (flat-earth, fine at this scale)."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    best = np.full(len(lat), np.inf)
    for pts in routes.values():
        for (la1, lo1), (la2, lo2) in zip(pts[:-1], pts[1:]):
            k = 111.32 * np.cos(np.radians((la1 + la2) / 2))
            x, y = (lon - lo1) * k, (lat - la1) * 110.57
            dx, dy = (lo2 - lo1) * k, (la2 - la1) * 110.57
            t = np.clip((x * dx + y * dy) / (dx * dx + dy * dy), 0, 1)
            best = np.minimum(best, np.hypot(x - t * dx, y - t * dy))
    return best


def holidays(name):
    h = pd.read_csv(os.path.join(DER, "holiday_dates.csv"), parse_dates=["date"])
    return h[h.holiday == name].date.sort_values().values


def daily_panel(dates, start, end, anchors):
    """Daily counts with event week relative to the nearest anchor date (week 0 = the day and the six after it)."""
    idx = pd.date_range(start, end, freq="D")
    p = pd.Series(pd.to_datetime(dates)).value_counts().reindex(idx, fill_value=0).rename("n").rename_axis("date").reset_index()
    a = np.sort(np.asarray(anchors, dtype="datetime64[D]"))
    dd = p.date.values.astype("datetime64[D]")
    diff = (dd[:, None] - a[None, :]).astype(int)
    near = diff[np.arange(len(dd)), np.abs(diff).argmin(1)]
    p["k"] = np.floor(near / 7).astype(int)
    p["yr"] = p.date.dt.year
    p["woy"] = p.date.dt.isocalendar().week.astype(int)
    p["yw"] = p.yr.astype(str) + "_" + p.woy.astype(str)
    for k in KS:
        p[f"k{k + 8}"] = (p.k == k).astype(int)
    p["pre"] = p.k.between(-8, -1).astype(int)
    p["wk0"] = (p.k == 0).astype(int)
    p["post"] = p.k.between(1, 4).astype(int)
    return p


def pooled(p, drop_year=None):
    """Poisson, year and week-of-year fixed effects, clustered by year-week. Returns (coef, se, n events in window)."""
    if drop_year:
        p = p[p.yr != drop_year]
    try:
        f = pf.fepois("n ~ pre + wk0 + post | yr + woy", data=p, vcov={"CRV1": "yw"})
        return f.coef()["pre"], f.se()["pre"], int(p[p.pre == 1].n.sum()), f
    except Exception:
        return np.nan, np.nan, int(p[p.pre == 1].n.sum()), None


def by_week(p):
    f = pf.fepois("n ~ " + " + ".join(f"k{k + 8}" for k in KS) + " | yr + woy", data=p, vcov={"CRV1": "yw"})
    return pd.DataFrame({"k": KS, "b": [f.coef()[f"k{k + 8}"] for k in KS], "se": [f.se()[f"k{k + 8}"] for k in KS],
                         "n": [int(p[p.k == k].n.sum()) for k in KS]})


def pct(b):
    return 100 * (np.exp(b) - 1)


def line(label, b, se, n, total):
    if np.isnan(b):
        return f"   {label:58s} too few events ({n} in the window, {total} in all)"
    return (f"   {label:58s}{pct(b):+6.0f}%   {b:+.2f} ({se:.2f})   t={b / se:+.1f}   {n:5d} of {total:5d}   "
            f"detectable at 80% power: {pct(-2.8 * se):.0f}% / +{pct(2.8 * se):.0f}%")


def diff_pre(pa, pb):
    """Difference in the pre-Eid coefficient between two series (a minus b), each with its own fixed effects."""
    s = pd.concat([pa.assign(g=1), pb.assign(g=0)])
    s["yrg"], s["woyg"] = s.yr.astype(str) + "_" + s.g.astype(str), s.woy.astype(str) + "_" + s.g.astype(str)
    for v in ["pre", "wk0", "post"]:
        s[v + "g"] = s[v] * s.g
    f = pf.fepois("n ~ pre + wk0 + post + preg + wk0g + postg | yrg + woyg", data=s, vcov={"CRV1": "yw"})
    return f.coef()["preg"], f.se()["preg"]


def event_figure(series, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#c9ced6")
    ax.grid(axis="y", color="#e6e9ee", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors="#4b5563", labelsize=9, length=0)
    ax.axhline(0, color="#9aa1ab", lw=0.8)
    ax.axvline(-0.5, color="#9aa1ab", lw=0.8, ls=(0, (3, 3)))
    for i, (lab, w, col) in enumerate(series):
        x = w.k + (i - (len(series) - 1) / 2) * 0.16
        ax.errorbar(x, pct(w.b), yerr=[pct(w.b) - pct(w.b - 1.96 * w.se), pct(w.b + 1.96 * w.se) - pct(w.b)], color=col, lw=1.8,
                    marker="o", ms=4, elinewidth=1, capsize=0, label=lab)
    ax.set_xticks(KS)
    ax.set_xlabel("Weeks from Eid al-Adha (0 = the week starting on Eid)", fontsize=9, color="#4b5563")
    ax.set_ylabel("Change in events per day (%), with 95% interval", fontsize=9, color="#4b5563")
    ax.set_title(title, fontsize=10.5, loc="left", color="#111827")
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    lo, hi = ax.get_ylim()
    ax.set_ylim(max(lo, -100), min(hi, 400))
    fig.tight_layout()
    fig.savefig(path, dpi=200)
