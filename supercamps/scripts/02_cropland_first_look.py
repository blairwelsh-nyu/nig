"""Super camps: did farming continue around towns the army left in 2019? A first look from Sentinel-2.

For each of the 19 towns in script 01 (same PROVISIONAL lists) and each year 2017-2026, builds
cloud-free composites of Sentinel-2 (bands B04 red, B08 near infrared, B11 short-wave infrared) at
40 m in a 30 km box, for five windows of the farming year:
  dry (Mar-Apr), early rains (Jun-Jul), September, October, after harvest (Nov-Dec).
Up to three clearest scenes per window; composite = median of clear pixels (scene classes 4,5,6,7,11).

Farming measure. ESA WorldCover maps cropland for 2020 and 2021 only. A classifier (gradient
boosting) is trained on the 2020 and 2021 composites to reproduce WorldCover's cropland label, and
is then applied to every year. "Cropland share" below is the mean predicted probability.
Checks reported: towns held out; trained on one year and tested on the other.

What this can and cannot show: the label is "looks like cropland in WorldCover", learned from two
years. A field left fallow for one season may still look like cropland. Rainfall differs by year
and is not controlled; the comparison of left and kept towns in the same year removes only what is
common to both groups.

Outputs:
  data/derived/town_ring_cropland.csv     town x year x ring
  data/derived/town_km_cropland.csv       town x year x 1 km distance band
  output/cropland_first_look.txt

Run:  python -I scripts/02_cropland_first_look.py          (composites are cached in data/derived/_s2/)
"""
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import requests
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import from_bounds

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, "data", "derived", "_s2")
os.makedirs(CACHE, exist_ok=True)
os.environ.setdefault("CURL_CA_BUNDLE", "/root/.ccr/ca-bundle.crt")
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "5")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "2")
BKT = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
WC = "https://esa-worldcover.s3.eu-central-1.amazonaws.com"
CA = "/root/.ccr/ca-bundle.crt"

LEFT = ["Gubio", "Magumeri", "Gajiram", "Kirenawa", "Kareto Town", "Arege", "Gashigar", "Kukawa", "Gudumbali"]
KEPT = ["Malam Fatori", "Ngamdu", "Gamboru", "Cross Kauwa", "Damboa", "Damasak", "Monguno", "Baga", "Rann", "Ngwom"]
# Split of the LEFT list made after seeing the building results of script 01 (so not pre-specified)
RETURNED = ["Gubio", "Magumeri", "Gajiram"]
YEARS = list(range(2017, 2027))
WINDOWS = [("dry", [3, 4]), ("early", [6, 7]), ("sep", [9]), ("oct", [10]), ("post", [11, 12])]
BANDS = ["B04", "B08", "B11"]
RES, HALF, ZONE = 40, 15000, 32633
N = 2 * HALF // RES
RINGS = [("town_0_2km", 0, 2000), ("near_2_5km", 2000, 5000), ("mid_5_10km", 5000, 10000), ("far_10_15km", 10000, 15000)]
SQUARES = ["TN", "TP", "TQ", "TR", "UN", "UP", "UQ", "UR", "VN", "VP", "VQ", "VR"]
TL = threading.local()
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line, flush=True)


def sess():
    if not hasattr(TL, "s"):
        TL.s = requests.Session()
    return TL.s


def listing(prefix):
    t = sess().get(BKT + "/", params={"list-type": "2", "prefix": prefix, "delimiter": "/", "max-keys": "1000"}, timeout=90, verify=CA).text
    return re.findall(r"<CommonPrefixes><Prefix>([^<]+)</Prefix>", t)


def meta(prefix):
    name = prefix.rstrip("/").split("/")[-1]
    for _ in range(3):
        try:
            p = sess().get(f"{BKT}/{prefix}{name}.json", timeout=90, verify=CA).json()["properties"]
            base = float(p.get("s2:processing_baseline") or 0)
            # from baseline 04.00 the numbers carry +1000 unless the archive has already removed it
            return dict(p=prefix, cloud=p.get("eo:cloud_cover"), sub=bool(base >= 4 and not p.get("earthsearch:boa_offset_applied")))
        except Exception:
            continue
    return dict(p=prefix, cloud=None, sub=False)


# ---------------------------------------------------------------- towns, boxes, tiles
a = pd.read_csv(os.path.join(ROOT, "nigeria_acled.csv"), low_memory=False)
a = a[a.admin1.isin(["Borno", "Yobe"]) & (a.geo_precision == 1)]
xy = a.groupby("location")[["latitude", "longitude"]].agg(lambda s: s.mode().iloc[0])
TF = Transformer.from_crs(4326, ZONE, always_xy=True)
TOWNS = {}
for name in LEFT + KEPT:
    lat, lon = xy.loc[name]
    x, y = TF.transform(lon, lat)
    x, y = RES * round(x / RES), RES * round(y / RES)
    TOWNS[name] = dict(group="left" if name in LEFT else "kept", lat=lat, lon=lon, bounds=(x - HALF, y - HALF, x + HALF, y + HALF))


def square_bounds(sq):
    f = os.path.join(CACHE, "squares.json")
    d = json.load(open(f)) if os.path.exists(f) else {}
    if sq not in d:
        for yr in (2020, 2021):
            ps = listing(f"sentinel-s2-l2a-cogs/33/P/{sq}/{yr}/3/")
            if ps:
                with rasterio.open(f"/vsicurl/{BKT}/{ps[0]}B04.tif") as src:
                    d[sq] = list(src.bounds)
                break
        json.dump(d, open(f, "w"))
    return d.get(sq)


def tile_mask(bounds, sb):
    """Cells of the town grid that fall inside a tile."""
    xs = bounds[0] + (np.arange(N) + 0.5) * RES
    ys = bounds[3] - (np.arange(N) + 0.5) * RES
    return ((ys > sb[1]) & (ys < sb[3]))[:, None] & ((xs > sb[0]) & (xs < sb[2]))[None, :]


# each town: the tile covering most of its box, plus neighbours (same UTM zone) that add 5% or more
for name, t in TOWNS.items():
    have, t["sqs"] = np.zeros((N, N), bool), []
    for _ in range(3):
        gain = {sq: (tile_mask(t["bounds"], square_bounds(sq)) & ~have).mean() for sq in SQUARES if square_bounds(sq)}
        sq = max(gain, key=gain.get)
        if gain[sq] < 0.05:
            break
        t["sqs"].append((sq, float(tile_mask(t["bounds"], square_bounds(sq)).mean())))
        have |= tile_mask(t["bounds"], square_bounds(sq))
    t["covered"] = have


def scenes(sq, year, month):
    f = os.path.join(CACHE, f"scenes_{sq}_{year}_{month}.json")
    if os.path.exists(f):
        return json.load(open(f))
    ps = listing(f"sentinel-s2-l2a-cogs/33/P/{sq}/{year}/{month}/")
    out = [meta(p) for p in ps]
    json.dump(out, open(f, "w"))
    return out


def rd(prefix, band, bounds, n, rs):
    """Read one band for the box on an n x n grid; cells outside the tile are 0."""
    out = np.zeros((n, n), dtype="float32")
    res = (bounds[2] - bounds[0]) / n
    for attempt in range(3):
        try:
            with rasterio.open(f"/vsicurl/{BKT}/{prefix}{band}.tif") as src:
                sb = src.bounds
                L, B, R, T = max(bounds[0], sb.left), max(bounds[1], sb.bottom), min(bounds[2], sb.right), min(bounds[3], sb.top)
                c0, c1 = int(round((L - bounds[0]) / res)), int(round((R - bounds[0]) / res))
                r0, r1 = int(round((bounds[3] - T) / res)), int(round((bounds[3] - B) / res))
                if c1 <= c0 or r1 <= r0:
                    return out
                w = from_bounds(bounds[0] + c0 * res, bounds[3] - r1 * res, bounds[0] + c1 * res, bounds[3] - r0 * res, src.transform)
                out[r0:r1, c0:c1] = src.read(1, window=w, out_shape=(r1 - r0, c1 - c0), resampling=rs)
            return out
        except Exception:
            if attempt == 2:
                return out
    return out


CLEAR = [4, 5, 6, 7, 11]
READS = ThreadPoolExecutor(24)


def composite_sq(name, year, sq, cover):
    """Array (15, N, N), float32 with NaN: windows x bands, from one tile. Cached as int16."""
    f = os.path.join(CACHE, f"{name.replace(' ', '_')}_{sq}_{year}.npy")
    if os.path.exists(f):
        v = np.load(f).astype("float32")
        v[v < 0] = np.nan
        return v
    t = TOWNS[name]
    out = np.full((len(WINDOWS) * 3, N, N), np.nan, dtype="float32")
    log = []
    for wi, (wname, months) in enumerate(WINDOWS):
        sc = [s for mo in months for s in scenes(sq, year, mo) if s["cloud"] is not None and s["cloud"] < 80]
        sc = sorted(sc, key=lambda s: s["cloud"])[:12]
        if not sc:
            log.append((wname, 0))
            continue
        share = list(READS.map(lambda s: np.isin(rd(s["p"], "SCL", t["bounds"], N // 8, Resampling.nearest), CLEAR).mean() / cover, sc))
        pick = [s for s, v in sorted(zip(sc, share), key=lambda q: -q[1]) if v >= 0.2][:3]
        log.append((wname, len(pick)))
        if not pick:
            continue
        jobs = [(s, b) for s in pick for b in BANDS + ["SCL"]]
        arrs = dict(zip([(s["p"], b) for s, b in jobs],
                        READS.map(lambda j: rd(j[0]["p"], j[1], t["bounds"], N, Resampling.nearest if j[1] == "SCL" else Resampling.average), jobs)))
        st = np.full((len(pick), 3, N, N), np.nan, dtype="float32")
        for i, s in enumerate(pick):
            ok = np.isin(arrs[(s["p"], "SCL")], CLEAR)
            for k, b in enumerate(BANDS):
                v = arrs[(s["p"], b)]
                st[i, k] = np.where(ok & (v > 0), v - (1000 if s["sub"] else 0), np.nan)
        with np.errstate(all="ignore"):
            out[wi * 3:wi * 3 + 3] = np.nanmedian(st, axis=0)
    sv = np.where(np.isfinite(out), np.clip(out, 0, 32000), -1).astype("int16")
    np.save(f, sv)
    print(f"  {name} {sq} {year}: scenes used " + ", ".join(f"{w} {k}" for w, k in log), flush=True)
    return out


def composite(name, year):
    """Composite for the town box: the main tile, with cells it lacks filled from neighbouring tiles."""
    out = None
    for sq, cover in TOWNS[name]["sqs"]:
        v = composite_sq(name, year, sq, cover)
        out = v if out is None else np.where(np.isfinite(out), out, v)
    return out


def worldcover(name, year):
    """Cropland fraction (WorldCover class 40) on the town grid; NaN where the map has no data."""
    f = os.path.join(CACHE, f"wc_{name.replace(' ', '_')}_{year}.npy")
    if os.path.exists(f):
        return np.load(f)
    ver = {2020: "v100", 2021: "v200"}[year]
    b = TOWNS[name]["bounds"]
    lb = transform_bounds(ZONE, 4326, *b)
    dst_tr = from_origin(b[0], b[3], RES, RES)
    crop, valid = np.zeros((N, N), "float32"), np.zeros((N, N), "float32")
    for la in sorted({int(np.floor(lb[1] / 3) * 3), int(np.floor(lb[3] / 3) * 3)}):
        for lo in sorted({int(np.floor(lb[0] / 3) * 3), int(np.floor(lb[2] / 3) * 3)}):
            url = f"/vsicurl/{WC}/{ver}/{year}/map/ESA_WorldCover_10m_{year}_{ver}_N{la:02d}E{lo:03d}_Map.tif"
            with rasterio.open(url) as src:
                sb = src.bounds
                L, B, R, T = max(lb[0] - 0.01, sb.left), max(lb[1] - 0.01, sb.bottom), min(lb[2] + 0.01, sb.right), min(lb[3] + 0.01, sb.top)
                if R <= L or T <= B:
                    continue
                w = from_bounds(L, B, R, T, src.transform).round_offsets().round_lengths()
                arr = src.read(1, window=w)
                wtr = src.window_transform(w)
            for srcarr, dst in [((arr == 40).astype("float32"), crop), ((arr > 0).astype("float32"), valid)]:
                tmp = np.zeros((N, N), "float32")
                reproject(srcarr, tmp, src_transform=wtr, src_crs=4326, dst_transform=dst_tr, dst_crs=ZONE, resampling=Resampling.average)
                dst += tmp
    out = np.where(valid > 0.5, crop / np.maximum(valid, 1e-6), np.nan).astype("float32")
    np.save(f, out)
    return out


def feats(v):
    """Features per cell from the 15 composite layers."""
    cols, nd = [], {}
    with np.errstate(all="ignore"):
        for wi, (wname, _) in enumerate(WINDOWS):
            r, n, s = v[wi * 3], v[wi * 3 + 1], v[wi * 3 + 2]
            nd[wname] = (n - r) / (n + r)
            cols += [r, n, s, nd[wname], (n - s) / (n + s)]
        peak = np.fmax(nd["sep"], nd["oct"])
        cols += [peak, peak - nd["post"], peak - nd["dry"], nd["early"] - nd["dry"], nd["sep"] - nd["oct"]]
    return np.stack(cols, axis=-1).reshape(-1, len(cols)), nd


# ================================================================ 1. build composites
if __name__ == "__main__":
    say("SUPER CAMPS: CROPLAND AROUND TOWNS THE ARMY LEFT AND KEPT, 2017-2026 (first look, descriptive)")
    say("Town lists are provisional (see script 01). Sentinel-2 at 40 m; cropland = classifier trained on ESA WorldCover 2020 and 2021.")
    say("\nSentinel-2 tiles used per town (share of the 30 km box each covers) and share covered in all")
    for name, t in TOWNS.items():
        say(f"  {t['group']}  {name:<13} " + ", ".join(f"33P{sq} {c:.0%}" for sq, c in t["sqs"]) + f"   covered {t['covered'].mean():.0%}")
    say("  (Ngamdu sits on the edge of UTM zone 33; its western half lies in zone 32 tiles and is not read)")

    # scene lists first (many small requests), then composites
    need = sorted({(sq, y, mo) for t in TOWNS.values() for sq, _ in t["sqs"] for y in YEARS for _, ms in WINDOWS for mo in ms})
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda k: scenes(*k), need))
    jobs = [(n, y) for n in TOWNS for y in YEARS]
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda j: composite(*j) is None, jobs))
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda j: worldcover(*j) is None, [(n, y) for n in TOWNS for y in (2020, 2021)]))
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        sys.exit(0)

    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score

    yy, xx = np.mgrid[0:N, 0:N]
    DIST = np.hypot((xx + 0.5) * RES - HALF, (yy + 0.5) * RES - HALF).ravel()
    INSIDE = DIST < HALF

    # ------------------------------------------------------------ coverage and a check on the numbers
    say("\nShare of cells within 15 km with a clear composite, mean over towns, by year and window")
    cov, swir = {}, {}
    for y in YEARS:
        for n in TOWNS:
            v = composite(n, y).reshape(15, -1)[:, INSIDE & TOWNS[n]["covered"].ravel()]
            for wi, (w, _) in enumerate(WINDOWS):
                cov[(y, w, n)] = np.isfinite(v[wi * 3]).mean()
            swir[(y, n)] = np.nanmedian(v[2]) if np.isfinite(v[2]).any() else np.nan
    cv = pd.Series(cov).rename_axis(["year", "window", "town"]).reset_index(name="share")
    for line in cv.groupby(["year", "window"]).share.mean().unstack()[[w for w, _ in WINDOWS]].round(2).to_string().splitlines():
        say("  " + line)
    sw = pd.Series(swir).unstack()
    say("Check on the +1000 change of January 2022: median dry-season short-wave reflectance (x10000), mean over towns, by year")
    say("  " + ", ".join(f"{y} {v:.0f}" for y, v in sw.mean(axis=1).items()))

    # ------------------------------------------------------------ training data
    rng = np.random.default_rng(2019)
    X, Y, G, YR = [], [], [], []
    for n in TOWNS:
        for y in (2020, 2021):
            f, _ = feats(composite(n, y))
            lab = worldcover(n, y).ravel()
            ok = INSIDE & np.isfinite(lab) & (np.isfinite(f[:, 13]) | np.isfinite(f[:, 18])) & np.isfinite(f[:, 23])
            idx = rng.choice(np.where(ok)[0], min(15000, ok.sum()), replace=False)
            X.append(f[idx]); Y.append(lab[idx] >= 0.5); G += [n] * len(idx); YR += [y] * len(idx)
    X, Y, G, YR = np.concatenate(X), np.concatenate(Y), np.array(G), np.array(YR)
    say(f"\nTraining cells: {len(Y):,} from {len(TOWNS)} towns and two years; WorldCover cropland share among them {Y.mean():.1%}")

    def fit(m):
        return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, random_state=0).fit(X[m], Y[m])

    say("\nCHECKS on the classifier (area under the curve; 0.5 = no skill, 1 = perfect)")
    names = list(TOWNS)
    aucs = []
    for k in range(4):
        hold = np.isin(G, names[k::4])
        p = fit(~hold).predict_proba(X[hold])[:, 1]
        aucs.append(roc_auc_score(Y[hold], p))
    say("  towns held out (four folds): " + ", ".join(f"{v:.3f}" for v in aucs))
    for ya, yb in [(2020, 2021), (2021, 2020)]:
        m = fit(YR == ya)
        p = m.predict_proba(X[YR == yb])[:, 1]
        say(f"  trained on {ya}, tested on {yb}: {roc_auc_score(Y[YR == yb], p):.3f}; predicted share {p.mean():.3f} against WorldCover {Y[YR == yb].mean():.3f}")
    model = fit(np.ones(len(Y), bool))

    # ------------------------------------------------------------ predict every town-year
    rows, krows = [], []
    for n, t in TOWNS.items():
        for y in YEARS:
            f, nd = feats(composite(n, y))
            ok = INSIDE & (np.isfinite(f[:, 13]) | np.isfinite(f[:, 18])) & np.isfinite(f[:, 23])
            p = np.full(N * N, np.nan, "float32")
            if ok.any():
                p[ok] = model.predict_proba(f[ok])[:, 1]
            peak = np.fmax(nd["sep"], nd["oct"]).ravel()
            r = dict(town=n, group=t["group"], year=y)
            cvd = t["covered"].ravel()
            for lab, lo, hi in RINGS:
                ring = (DIST >= lo) & (DIST < hi) & cvd
                m = ring & np.isfinite(p)
                r[lab] = float(p[m].mean()) if m.any() else np.nan
                r[lab + "_valid"] = float(m.sum() / ring.sum())
                r[lab + "_peakndvi"] = float(np.nanmean(peak[ring])) if np.isfinite(peak[ring]).any() else np.nan
            for wy in (2020, 2021):
                if y == wy:
                    w = worldcover(n, wy).ravel()
                    for lab, lo, hi in RINGS:
                        ring = (DIST >= lo) & (DIST < hi) & np.isfinite(w)
                        r[lab + "_worldcover"] = float(w[ring].mean()) if ring.any() else np.nan
            rows.append(r)
            for km in range(15):
                ring = (DIST >= km * 1000) & (DIST < (km + 1) * 1000) & cvd
                m = ring & np.isfinite(p)
                krows.append(dict(town=n, group=t["group"], year=y, km=km, crop=float(p[m].mean()) if m.any() else np.nan,
                                  valid=float(m.sum() / ring.sum())))
    d = pd.DataFrame(rows)
    d.to_csv(os.path.join(HERE, "data", "derived", "town_ring_cropland.csv"), index=False)
    kd = pd.DataFrame(krows)
    kd.to_csv(os.path.join(HERE, "data", "derived", "town_km_cropland.csv"), index=False)

    wcc = d[d.year.isin([2020, 2021])]
    say(f"  town-ring-years 2020-21: correlation of predicted cropland share with WorldCover's share "
        f"{np.corrcoef(wcc[[r[0] for r in RINGS]].values.ravel(), wcc[[r[0] + '_worldcover' for r in RINGS]].values.ravel())[0, 1]:.2f}")

    # ------------------------------------------------------------ tables
    RN = [r[0] for r in RINGS]
    # a town-ring-year is used if 80% of its cells have a prediction
    for lab in RN:
        d.loc[d[lab + "_valid"] < 0.8, lab] = np.nan
    say("\nTown-ring-years dropped for less than 80% clear cells: " +
        ", ".join(f"{lab} {int(d[lab].isna().sum())} of {len(d)}" for lab in RN))
    say("  by year (any ring): " + ", ".join(f"{y} {int(g[RN].isna().any(axis=1).sum())}" for y, g in d.groupby("year")))

    say("\nPREDICTED CROPLAND SHARE, mean over towns, by group, ring and year")
    for lab in RN:
        say(f"  {lab}")
        tab = d.groupby(["group", "year"])[lab].mean().unstack()
        for line in tab.round(3).to_string().splitlines():
            say("    " + line)
        base = tab[[2018, 2019]].mean(axis=1)
        idx = tab.div(base, axis=0) * 100
        for line in idx.round(0).to_string().splitlines()[1:]:
            say("    index (2018-19 = 100) " + line)

    say("\nTOWN BY TOWN: log change in cropland share from 2018-19 to 2020-22 and to 2023-26")
    say("(a town needs both base years and at least two years in the later period)")

    def chg(lab, lo, hi):
        w = d.pivot(index="town", columns="year", values=lab)
        base = w[[2018, 2019]].mean(axis=1, skipna=False)
        later = w[list(range(lo, hi + 1))]
        post = later.mean(axis=1).where(later.notna().sum(axis=1) >= 2)
        return np.log(post / base)

    def gap(c, sub=None):
        g = pd.Series({n: TOWNS[n]["group"] for n in c.index})
        c = c.dropna()
        l, k = c[g[c.index] == "left"], c[g[c.index] == "kept"]
        if sub is not None:
            l = l[l.index.isin(sub)]
        if len(l) < 2 or len(k) < 2:
            return "too few towns"
        se = np.sqrt(l.var(ddof=1) / len(l) + k.var(ddof=1) / len(k))
        return f"left {l.mean():+.2f} (n={len(l)}), kept {k.mean():+.2f} (n={len(k)}), gap {l.mean() - k.mean():+.2f} (se {se:.2f})"

    for lab in RN:
        say(f"  {lab}")
        w = d.pivot(index="town", columns="year", values=lab)
        pre = np.log(w[[2018, 2019]].mean(axis=1, skipna=False) / w[2017])
        say("    2017 to 2018-19 (before):  " + gap(pre))
        for lo, hi in [(2020, 2022), (2023, 2026)]:
            c = chg(lab, lo, hi)
            say(f"    2018-19 to {lo}-{str(hi)[2:]}:        " + gap(c))
            say(f"      left towns that stayed lost only: " + gap(c, [n for n in LEFT if n not in RETURNED]))

    say("\nEACH TOWN: cropland share 2018-19, 2020-22, 2023-26, by ring")
    for n, t in sorted(TOWNS.items(), key=lambda q: (q[1]["group"], q[0])):
        g = d[d.town == n].set_index("year")
        parts = []
        for lab in RN:
            parts.append(f"{lab.split('_')[0]} " + " ".join(
                f"{g.loc[lo:hi, lab].mean():.2f}" if g.loc[lo:hi, lab].notna().any() else " nan" for lo, hi in [(2018, 2019), (2020, 2022), (2023, 2026)]))
        say(f"  {t['group']}  {n:<13} " + "   ".join(parts))

    say("\nDISTANCE PROFILE: cropland share by distance from the town centre, mean over towns")
    kd.loc[kd.valid < 0.8, "crop"] = np.nan
    kd["per"] = pd.cut(kd.year, [2017, 2019, 2022, 2026], labels=["2018-19", "2020-22", "2023-26"])
    kd["band"] = pd.cut(kd.km, [-1, 1, 2, 4, 6, 9, 14], labels=["0-2", "2-3", "3-5", "5-7", "7-10", "10-15"])
    tk = kd.dropna(subset=["per"]).groupby(["town", "group", "per", "band"], observed=True).crop.mean().reset_index()
    tab = tk.groupby(["group", "per", "band"], observed=True).crop.mean().unstack()
    for line in tab.round(3).to_string().splitlines():
        say("  " + line)

    say("\nGREENNESS AT THE PEAK OF THE SEASON (higher of September and October), 5-15 km, mean over towns: a rough check on rainfall")
    d["pk"] = d[["mid_5_10km_peakndvi", "far_10_15km_peakndvi"]].mean(axis=1)
    for line in d.groupby(["group", "year"]).pk.mean().unstack().round(3).to_string().splitlines():
        say("  " + line)

    open(os.path.join(HERE, "output", "cropland_first_look.txt"), "w").write("\n".join(OUT) + "\n")
