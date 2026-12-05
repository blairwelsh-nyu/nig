"""
District-level proof of concept: does mobility fall after a road kidnapping?

Outcome data: Meta Movement Range Maps, Nigeria, daily, 2020-03-01..2022-05-22, 216 LGAs
  move = change in distinct ~600 m tiles visited per user vs the February 2020 baseline (same weekday)
  stay = share of users who stayed in one tile all day
Both are about people who live in / are seen in the LGA. They are NOT counts of vehicles on a road.

Design: stacked event study, LGA x event-week.
  - one stack per event; weeks -8..+7 around the event day (week 0 = days 0..6)
  - treated: the LGA exposed to the event; controls: every covered LGA with no exposure
    from 12 weeks before the event to the end of the window
  - fixed effects: stack x LGA and stack x week; week -1 is the reference; SEs clustered by LGA
Exposure definitions
  own   : the LGA ACLED codes the event to
  ends  : the LGAs of the two end towns of the event's parent corridor (e.g. Abuja-Kaduna ->
          Abuja Municipal and Kaduna North), for events assigned to a parent corridor
Event sets
  all          : every exposure
  clean_pre    : no other exposure of the same unit in the 8 weeks before   (main)
  clean_window : no other exposure of the same unit anywhere in the window
Benchmarks
  other_abductions : abductions not classed as road-related, same design
  sit_at_home      : South-East Monday sit-at-home orders from 9 Aug 2021 (a known mobility shock),
                     to show what size of effect the data can pick up

Run from highway_kidnappings/:  python -I scripts/11_mrm_event_study.py
Inputs : data/raw/meta_movement_range/*.csv.gz, data/derived/road_kidnappings_v2_combined.csv,
         event_corridors.csv, parent_corridors.csv, acled_abductions_classified.csv, ../nigeria_acled.csv
Outputs: data/derived/mrm_lga_crosswalk.csv, mrm_event_study_events.csv, mrm_event_study_coefs.csv
         output/mrm_event_study.txt, output/mrm_event_study.png
"""
import glob
import os
import re
import warnings

import matplotlib
import numpy as np
import pandas as pd
import pyfixest as pf
from rapidfuzz import fuzz

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW = os.path.join(PROJ, "data", "raw")
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output")

PRE, POST = 8, 8                # weeks before / after (week 0 is the first after)
BUFFER_DAYS = 28                # controls must also be clean for 4 weeks before the window
MIN_DAYS = 4                    # days needed for a weekly mean
# GADM state numbers are alphabetical
STATES = ["Abia", "Adamawa", "Akwa Ibom", "Anambra", "Bauchi", "Bayelsa", "Benue", "Borno", "Cross River",
          "Delta", "Ebonyi", "Edo", "Ekiti", "Enugu", "Federal Capital Territory", "Gombe", "Imo", "Jigawa",
          "Kaduna", "Kano", "Katsina", "Kebbi", "Kogi", "Kwara", "Lagos", "Nasarawa", "Niger", "Ogun", "Ondo",
          "Osun", "Oyo", "Plateau", "Rivers", "Sokoto", "Taraba", "Yobe", "Zamfara"]
STATE_NO = {s.lower(): i + 1 for i, s in enumerate(STATES)}
STATE_NO.update({"nassarawa": 26, "fct": 15})
MANUAL = {(20, "kanomunicipal"): "kano", (15, "abujamunicipal"): "abujamun"}
SOUTH_EAST = {1, 4, 11, 14, 17}
WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
         "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
         "dozens": 24, "several": 3, "scores": 40, "many": 5, "numerous": 5}


def norm(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


NOT_SUFFIX = {"east", "west", "north", "south", "southeast", "southwest", "northeast", "northwest", "central", "eggon"}


def dirs(k):
    """Direction words in a normalised LGA name; two names with different ones are different LGAs."""
    return tuple(sorted(re.findall(r"north|south|east|west|central", k)))


def victims(notes):
    n = str(notes).lower()
    m = re.findall(r"(\d+|" + "|".join(WORDS) + r")\s+(?:\w+\s+){0,4}?(?:passengers|travell?ers|commuters|people|"
                   r"persons|civilians|motorists|students|women|men)", n)
    vals = [int(x) if x.isdigit() else WORDS[x] for x in m]
    return max(vals) if vals else 1


# ---------------------------------------------------------------- data
def load_mrm():
    f = glob.glob(os.path.join(RAW, "meta_movement_range", "nga_movement_range_*.csv.gz"))[0]
    M = pd.read_csv(f, parse_dates=["ds"])
    M = M.rename(columns={"all_day_bing_tiles_visited_relative_change": "move",
                          "all_day_ratio_single_tile_users": "stay"})
    M["st"] = M.polygon_id.str.extract(r"NGA\.(\d+)\.")[0].astype(int)
    return M


def crosswalk(pairs, units):
    """ACLED (admin1, admin2) -> Movement Range polygon_id, matching names inside the state only."""
    rows = []
    for a1, a2 in pairs:
        st = STATE_NO.get(str(a1).lower())
        k = norm(a2)
        cand = units[units.st == st]
        k = MANUAL.get((st, k), k)
        hit, how = None, ""
        ex = cand[cand.k == k]
        if len(ex) == 1:
            hit, how = ex.iloc[0], "exact"
        else:
            # GADM names are often cut to 8 letters ('EtsakoWe'), so allow a prefix match, but never
            # one that only drops a direction ('Calabar South' is not 'Calabar') or a second name
            pre = cand[[(len(c) >= 5 and k.startswith(c) and k[len(c):] not in NOT_SUFFIX)
                        or (len(k) >= 5 and c.startswith(k) and c[len(k):] not in NOT_SUFFIX) for c in cand.k]]
            if len(pre) == 1:
                hit, how = pre.iloc[0], "prefix"
            elif len(cand):
                sc = cand.k.map(lambda c: fuzz.ratio(c, k) if dirs(c) == dirs(k) else 0)
                if sc.max() >= 88:
                    hit, how = cand.loc[sc.idxmax()], f"fuzzy{int(sc.max())}"
        rows.append({"admin1": a1, "admin2": a2, "polygon_id": None if hit is None else hit.polygon_id,
                     "polygon_name": None if hit is None else hit.polygon_name, "match": how})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- stacks
class Panel:
    def __init__(self, M):
        self.dates = pd.date_range(M.ds.min(), M.ds.max(), freq="D")
        self.units = sorted(M.polygon_id.unique())
        self.ui = {u: i for i, u in enumerate(self.units)}
        self.mat = {}
        for v in ("move", "stay"):
            w = M.pivot(index="ds", columns="polygon_id", values=v).reindex(index=self.dates, columns=self.units)
            self.mat[v] = w.values * 100.0          # percentage points
        self.d0 = self.dates[0]

    def weekly(self, date):
        """(16 weeks x units) weekly means around `date` for both outcomes, or None if out of range."""
        i = (date - self.d0).days
        a, b = i - PRE * 7, i + POST * 7
        if a < 0 or b > len(self.dates):
            return None
        out = {}
        for v, m in self.mat.items():
            blk = m[a:b].reshape(PRE + POST, 7, -1)
            n = np.isfinite(blk).sum(1)
            s = np.nansum(blk, 1)
            out[v] = np.where(n >= MIN_DAYS, s / np.maximum(n, 1), np.nan)
        return out


def build_stacks(panel, expo, events):
    """expo: DataFrame(polygon_id, date) of ALL exposures (used to clean controls).
    events: DataFrame(stack_id, date, treated=list of polygon_ids)."""
    by_unit = {u: np.sort(g.date.values.astype("datetime64[D]")) for u, g in expo.groupby("polygon_id")}
    rel = np.arange(-PRE, POST)
    frames = []
    for ev in events.itertuples():
        wk = panel.weekly(ev.date)
        if wk is None:
            continue
        lo = np.datetime64(ev.date.date()) - np.timedelta64(PRE * 7 + BUFFER_DAYS, "D")
        hi = np.datetime64(ev.date.date()) + np.timedelta64(POST * 7 - 1, "D")
        treated = [u for u in ev.treated if u in panel.ui]
        keep, tr = [], []
        for u in panel.units:
            if u in treated:
                keep.append(panel.ui[u]); tr.append(1)
                continue
            d = by_unit.get(u)
            if d is not None and ((d >= lo) & (d <= hi)).any():
                continue
            keep.append(panel.ui[u]); tr.append(0)
        keep, tr = np.array(keep), np.array(tr)
        # a treated unit needs most of the window observed
        ok = np.ones(len(keep), bool)
        mv = wk["move"][:, keep]
        ok &= (np.isfinite(mv[:PRE]).sum(0) >= 6) & (np.isfinite(mv[PRE:]).sum(0) >= 6)
        if not (ok & (tr == 1)).any():
            continue
        keep, tr = keep[ok], tr[ok]
        n = len(keep)
        frames.append(pd.DataFrame({
            "stk": ev.stack_id, "unit": np.tile(keep, len(rel)), "treat": np.tile(tr, len(rel)),
            "rel": np.repeat(rel, n), "move": wk["move"][:, keep].ravel(), "stay": wk["stay"][:, keep].ravel()}))
    if not frames:
        return pd.DataFrame()
    S = pd.concat(frames, ignore_index=True)
    S["su"] = S.stk.astype(str) + "_" + S.unit.astype(str)
    S["sr"] = S.stk.astype(str) + "_" + S.rel.astype(str)
    return S


def estimate(S, label):
    rows = []
    ks = [k for k in range(-PRE, POST) if k != -1]
    for k in ks:
        S[f"d{k + PRE}"] = ((S.rel == k) & (S.treat == 1)).astype(float)
    S["post"] = ((S.rel >= 0) & (S.treat == 1)).astype(float)
    S["post01"] = ((S.rel >= 0) & (S.rel <= 1) & (S.treat == 1)).astype(float)
    S["post27"] = ((S.rel >= 2) & (S.treat == 1)).astype(float)
    S["far_pre"] = ((S.rel <= -5) & (S.treat == 1)).astype(float)
    n_st = S.stk.nunique()
    n_tr = S.loc[S.treat == 1, "unit"].nunique()
    for y in ("move", "stay"):
        D = S.dropna(subset=[y])
        m = pf.feols(f"{y} ~ " + " + ".join(f"d{k + PRE}" for k in ks) + " | su + sr", D, vcov={"CRV1": "unit"})
        t = m.tidy()
        for k in ks:
            r = t.loc[f"d{k + PRE}"]
            rows.append({"spec": label, "outcome": y, "term": f"week{k:+d}", "rel": k, "coef": r["Estimate"],
                         "se": r["Std. Error"], "p": r["Pr(>|t|)"], "stacks": n_st, "treated_lgas": n_tr, "obs": len(D)})
        rows.append({"spec": label, "outcome": y, "term": "week-1", "rel": -1, "coef": 0.0, "se": 0.0, "p": np.nan,
                     "stacks": n_st, "treated_lgas": n_tr, "obs": len(D)})
        for rhs, names in (("post", ["post"]), ("post01 + post27", ["post01", "post27"]),
                           ("far_pre + post", ["far_pre"])):
            m = pf.feols(f"{y} ~ {rhs} | su + sr", D, vcov={"CRV1": "unit"})
            t = m.tidy()
            for nm in names:
                r = t.loc[nm]
                rows.append({"spec": label, "outcome": y, "term": nm, "rel": np.nan, "coef": r["Estimate"],
                             "se": r["Std. Error"], "p": r["Pr(>|t|)"], "stacks": n_st, "treated_lgas": n_tr,
                             "obs": len(D)})
    return rows


def flag_clean(ev):
    """ev: DataFrame(key, date). Adds clean_pre / clean_window by key."""
    ev = ev.sort_values(["key", "date"]).reset_index(drop=True)
    prev = (ev.date - ev.groupby("key").date.shift(1)).dt.days
    nxt = (ev.groupby("key").date.shift(-1) - ev.date).dt.days
    ev["clean_pre"] = ~(prev <= PRE * 7)
    ev["clean_window"] = ev.clean_pre & ~(nxt <= POST * 7 - 1)
    return ev


# ---------------------------------------------------------------- main
def main():
    M = load_mrm()
    panel = Panel(M)
    units = M.drop_duplicates("polygon_id")[["polygon_id", "polygon_name", "st"]].copy()
    units["k"] = units.polygon_name.map(norm)

    road = pd.read_csv(os.path.join(DER, "road_kidnappings_v2_combined.csv"), parse_dates=["event_date"], low_memory=False)
    ec = pd.read_csv(os.path.join(DER, "event_corridors.csv"), usecols=["event_id_cnty", "parent_id"])
    road = road.merge(ec.drop_duplicates("event_id_cnty"), on="event_id_cnty", how="left")
    road["victims"] = road.notes.map(victims)
    ab = pd.read_csv(os.path.join(DER, "acled_abductions_classified.csv"), parse_dates=["event_date"], low_memory=False)
    other = ab[ab.tier.isna() & ab.exclusion.isna()].copy()

    pairs = pd.concat([road[["admin1", "admin2"]], other[["admin1", "admin2"]]]).dropna().drop_duplicates()
    X = crosswalk(list(pairs.itertuples(index=False, name=None)), units)
    X.to_csv(os.path.join(DER, "mrm_lga_crosswalk.csv"), index=False)
    road = road.merge(X[["admin1", "admin2", "polygon_id"]], on=["admin1", "admin2"], how="left")
    other = other.merge(X[["admin1", "admin2", "polygon_id"]], on=["admin1", "admin2"], how="left")

    t0, t1 = panel.dates[0], panel.dates[-1]
    inwin = lambda d: (d >= t0 + pd.Timedelta(days=PRE * 7)) & (d <= t1 - pd.Timedelta(days=POST * 7 - 1))
    L = []
    p = L.append
    p("MOVEMENT RANGE MAPS EVENT STUDY (district-level proof of concept)")
    p(f"Outcome data: {M.polygon_id.nunique()} LGAs, {t0.date()} to {t1.date()}; "
      f"LGAs reporting per day: median {int(M.groupby('ds').polygon_id.nunique().median())}")
    p(f"LGA name matches that are not exact (check): "
      + "; ".join(f"{r.admin2}->{r.polygon_name} [{r.match}]" for r in X[X.match.ne('exact') & X.polygon_id.notna()].itertuples()))
    rw = road[inwin(road.event_date)]
    p(f"\nRoad kidnappings with a full 16-week window in the data ({(t0 + pd.Timedelta(days=56)).date()} to "
      f"{(t1 - pd.Timedelta(days=55)).date()}): {len(rw)}; in a covered LGA: {int(rw.polygon_id.notna().sum())} "
      f"({rw.polygon_id.notna().mean():.0%})")
    p("  by tier (all / covered): " + "; ".join(
        f"{t[0]} {len(g)}/{int(g.polygon_id.notna().sum())}" for t, g in rw.groupby("tier")))

    # ---- exposure: own LGA
    own = road.dropna(subset=["polygon_id"]).copy()
    own_e = (own.groupby(["polygon_id", "event_date"])
             .agg(n=("event_id_cnty", "size"), ids=("event_id_cnty", lambda s: ";".join(s)),
                  tierA=("tier", lambda s: (s == "A_named_corridor").any()), victims=("victims", "max"),
                  on_parent=("parent_id", lambda s: s.notna().any())).reset_index()
             .rename(columns={"event_date": "date"}))
    own_e["key"] = own_e.polygon_id
    own_e = flag_clean(own_e)
    own_e["stack_id"] = ["own%04d" % i for i in range(len(own_e))]
    own_e["treated"] = own_e.polygon_id.map(lambda u: [u])
    expo_own = own_e[["polygon_id", "date"]]

    # ---- exposure: end towns of the parent corridor
    P = pd.read_csv(os.path.join(DER, "parent_corridors.csv"))
    acled = pd.read_csv(os.path.join(PROJ, "..", "nigeria_acled.csv"), usecols=["admin1", "admin2", "location"], low_memory=False)
    loc = acled.groupby("location")[["admin1", "admin2"]].agg(lambda s: s.mode().iat[0] if len(s.mode()) else None)
    Xall = crosswalk(list(loc.dropna().drop_duplicates().itertuples(index=False, name=None)), units)
    loc = loc.reset_index().merge(Xall[["admin1", "admin2", "polygon_id"]], on=["admin1", "admin2"], how="left")
    town_poly = dict(zip(loc.location.map(norm), loc.polygon_id))
    town_poly.update({"abuja": units.loc[units.k == "abujamun", "polygon_id"].iat[0]})
    ends = {}
    for r in P.itertuples():
        e = [town_poly.get(norm(x)) for x in re.split(r"[–-]", r.name)]
        e = [u for u in dict.fromkeys(e) if isinstance(u, str)]
        ends[r.parent_id] = e
    pname = dict(zip(units.polygon_id, units.polygon_name))
    ends_txt = "; ".join(f"{r.name} -> {', '.join(pname[u] for u in ends[r.parent_id]) or 'none covered'}"
                         for r in P.sort_values("n_events", ascending=False).head(15).itertuples())
    p("\nEnd-town LGAs used for the 15 largest parent corridors: " + ends_txt)
    cor = road.dropna(subset=["parent_id"]).copy()
    cor_e = (cor.groupby(["parent_id", "event_date"]).agg(n=("event_id_cnty", "size"), victims=("victims", "max"))
             .reset_index().rename(columns={"event_date": "date"}))
    cor_e["treated"] = cor_e.parent_id.map(ends)
    cor_e = cor_e[cor_e.treated.map(len) > 0].copy()
    cor_e["key"] = cor_e.parent_id
    cor_e = flag_clean(cor_e)
    cor_e["stack_id"] = ["end%04d" % i for i in range(len(cor_e))]
    expo_ends = pd.concat([expo_own, cor_e.explode("treated").rename(columns={"treated": "polygon_id"})[["polygon_id", "date"]]])

    # ---- benchmark: other abductions
    oth = other.dropna(subset=["polygon_id"])
    oth_e = oth.groupby(["polygon_id", "event_date"]).size().reset_index(name="n").rename(columns={"event_date": "date"})
    oth_e["key"] = oth_e.polygon_id
    oth_e = flag_clean(oth_e)
    # an 'other abduction' event is only clean if there was no road kidnapping there either
    rk = {u: g.date.values for u, g in expo_own.groupby("polygon_id")}
    def no_road(r):
        d = rk.get(r.polygon_id)
        return d is None or not ((d >= np.datetime64(r.date - pd.Timedelta(days=56))) & (d <= np.datetime64(r.date + pd.Timedelta(days=55)))).any()
    oth_e["clean_pre"] &= oth_e.apply(no_road, axis=1)
    oth_e["stack_id"] = ["oth%04d" % i for i in range(len(oth_e))]
    oth_e["treated"] = oth_e.polygon_id.map(lambda u: [u])
    expo_oth = pd.concat([expo_own, oth_e[["polygon_id", "date"]]])

    specs = [
        ("own_clean_pre", own_e[own_e.clean_pre], expo_own),
        ("own_all", own_e, expo_own),
        ("own_clean_window", own_e[own_e.clean_window], expo_own),
        ("own_clean_pre_tierA", own_e[own_e.clean_pre & own_e.tierA], expo_own),
        ("own_clean_pre_5plus_victims", own_e[own_e.clean_pre & (own_e.victims >= 5)], expo_own),
        ("own_clean_pre_from_2020-09", own_e[own_e.clean_pre & (own_e.date >= "2020-09-01")], expo_own),
        ("ends_clean_pre", cor_e[cor_e.clean_pre], expo_ends),
        ("ends_all", cor_e, expo_ends),
        ("ends_clean_window", cor_e[cor_e.clean_window], expo_ends),
        ("ends_clean_pre_from_2020-09", cor_e[cor_e.clean_pre & (cor_e.date >= "2020-09-01")], expo_ends),
        ("ends_clean_pre_5plus_victims", cor_e[cor_e.clean_pre & (cor_e.victims >= 5)], expo_ends),
        ("other_abductions_clean_pre", oth_e[oth_e.clean_pre], expo_oth),
    ]
    coefs, used = [], []
    for label, ev, expo in specs:
        ev = ev[inwin(ev.date)]
        S = build_stacks(panel, expo, ev)
        if S.empty:
            continue
        got = set(S.stk)
        used.append(ev[ev.stack_id.isin(got)].assign(spec=label, treated=lambda d: d.treated.map(";".join)))
        coefs += estimate(S, label)
        print(label, "stacks", len(got), "rows", len(S), flush=True)
    C = pd.DataFrame(coefs)
    C.to_csv(os.path.join(DER, "mrm_event_study_coefs.csv"), index=False)
    pd.concat(used)[["spec", "stack_id", "date", "treated", "n", "victims", "clean_pre", "clean_window"]].to_csv(
        os.path.join(DER, "mrm_event_study_events.csv"), index=False)

    # ---- benchmark: Monday sit-at-home in the South-East from 9 Aug 2021
    D = M[(M.ds >= "2021-05-01") & (M.ds <= "2021-12-31")].copy()
    D["se"] = D.st.isin(SOUTH_EAST).astype(float)
    D["post"] = (D.ds >= "2021-08-09").astype(float)
    D["mon"] = (D.ds.dt.dayofweek == 0).astype(float)
    D["se_post"] = D.se * D.post
    D["se_mon_post"] = D.se * D.mon * D.post
    D["ud"] = D.polygon_id + "_" + D.ds.dt.dayofweek.astype(str)
    D["date"] = D.ds.dt.strftime("%Y-%m-%d")
    sah = {}
    for y in ("move", "stay"):
        D[y + "100"] = D[y] * 100
        m = pf.feols(f"{y}100 ~ se_mon_post + se_post | ud + date", D, vcov={"CRV1": "polygon_id"})
        sah[y] = m.tidy().loc["se_mon_post"]

    # ---- text report
    name = {"move": "movement (pp vs Feb-2020 baseline)", "stay": "share staying put (pp)"}
    sd = {y: float(np.nanstd(panel.mat[y])) for y in ("move", "stay")}
    p(f"\nOutcome scale: LGA-day sd of movement {sd['move']:.1f} pp, of staying put {sd['stay']:.1f} pp "
      f"(mean stay-put share {np.nanmean(panel.mat['stay']):.1f}%).")
    p("Negative movement / positive stay-put = people moving less.\n")
    p(f"{'spec':34s} {'stacks':>6s} {'LGAs':>5s}  {'outcome':5s} {'post wk0-7':>18s} {'wk0-1':>18s} {'wk2-7':>18s} {'pre wk-8..-5':>18s}  MDE(post)")
    fm = lambda r: f"{r.coef:+6.2f} ({r.se:4.2f}){'*' if r.p < .05 else ' '}"
    for label in dict.fromkeys(C.spec):
        for y in ("move", "stay"):
            c = C[(C.spec == label) & (C.outcome == y)].set_index("term")
            p(f"{label:34s} {int(c.stacks.iat[0]):6d} {int(c.treated_lgas.iat[0]):5d}  {y:5s} "
              f"{fm(c.loc['post']):>18s} {fm(c.loc['post01']):>18s} {fm(c.loc['post27']):>18s} {fm(c.loc['far_pre']):>18s}  "
              f"{2.8 * c.loc['post'].se:5.2f}")
    p("\nCoefficients in percentage points, SE in brackets, * p<0.05. MDE = 2.8 x SE (80% power, 5% test).")
    p("'pre wk-8..-5' is treated-minus-control in weeks -8..-5 relative to weeks -4..-1: it should be near zero.")
    p("\nBenchmark, South-East Monday sit-at-home (from 9 Aug 2021), extra change on Mondays in the 5 SE states:")
    for y in ("move", "stay"):
        r = sah[y]
        p(f"  {name[y]:36s} {r['Estimate']:+6.2f} ({r['Std. Error']:.2f}), p={r['Pr(>|t|)']:.4f}")
    p("\nMain spec, week by week (own_clean_pre):")
    for y in ("move", "stay"):
        c = C[(C.spec == "own_clean_pre") & (C.outcome == y) & C.rel.notna()].sort_values("rel")
        p(f"  {y}: " + "  ".join(f"{int(r.rel):+d}:{r.coef:+.2f}" for r in c.itertuples()))
    txt = "\n".join(L)
    with open(os.path.join(OUT, "mrm_event_study.txt"), "w") as f:
        f.write(txt + "\n")
    print("\n" + txt)
    figure(C, sah)


def figure(C, sah):
    INK, MUTED, GRID, BLUE = "#191919", "#666666", "#e6e6e6", "#257de0"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
    rows = [("own_clean_pre", "LGA where the kidnapping happened"),
            ("ends_clean_pre", "LGAs of the corridor's two end towns")]
    cols = [("move", "Movement"), ("stay", "Share staying put")]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.6), sharex=True, sharey="col")
    lim = {}
    for y, _ in cols:
        c = C[C.spec.isin([r[0] for r in rows]) & (C.outcome == y) & C.rel.notna()]
        lim[y] = 1.15 * (c.coef.abs() + 1.96 * c.se).max()
    for i, (spec, rlab) in enumerate(rows):
        for j, (y, clab) in enumerate(cols):
            ax = axes[i, j]
            c = C[(C.spec == spec) & (C.outcome == y) & C.rel.notna()].sort_values("rel")
            lo, hi = c.coef - 1.96 * c.se, c.coef + 1.96 * c.se
            ax.axhline(0, color=MUTED, lw=1)
            ax.axvline(-0.5, color=MUTED, lw=1, ls=(0, (3, 3)))
            ax.fill_between(c.rel, lo, hi, color=BLUE, alpha=0.15, lw=0)
            ax.plot(c.rel, c.coef, color=BLUE, lw=2, marker="o", ms=6, mec="white", mew=1.5)
            ax.set_ylim(-lim[y], lim[y])
            ax.set_title(f"{rlab} ({int(c.stacks.iat[0])} events)", loc="left", color=INK, fontsize=10.5,
                         fontweight="bold")
            if i == 0:
                ax.text(-0.3, lim[y] * 0.95, "kidnapping", color=MUTED, fontsize=8.5, va="top")
                ax.text(POST - 0.6, -lim[y] * 0.95,
                        "For scale: South-East sit-at-home Mondays " + f"{sah[y]['Estimate']:+.1f} pp".replace("-", "−"),
                        color=MUTED, fontsize=8.5, ha="right", va="bottom")
            if i == 1:
                ax.set_xlabel("Weeks from the kidnapping")
            ax.set_ylabel(f"{clab}, pp vs week −1")
            ax.set_xticks(range(-PRE, POST, 2))
            ax.grid(axis="y", color=GRID, lw=0.8)
            ax.set_axisbelow(True)
            for sp in ("top", "right", "left"):
                ax.spines[sp].set_visible(False)
            ax.tick_params(length=0)
    fig.suptitle("District mobility around road kidnappings, Nigeria 2020–22", x=0.01, ha="left", color=INK,
                 fontsize=13)
    fig.text(0.01, 0.006, "Meta Movement Range Maps, LGA × week, 95% interval. Exposed LGAs vs LGAs with no road "
             "kidnapping; first event after 8 quiet weeks.", color=MUTED, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.025, 1, 0.95))
    fig.savefig(os.path.join(OUT, "mrm_event_study.png"), dpi=200, facecolor="white")


if __name__ == "__main__":
    main()
