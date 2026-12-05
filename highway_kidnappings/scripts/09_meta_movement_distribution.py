"""
Archive the Nigeria rows of Meta's Movement Distribution Maps (HDX, CC BY).

HDX keeps only the latest ~90 days of this dataset, so each run saves whatever
is currently published before it rolls off. Free public download; no key, no quota.

For every LGA (GADM level 2) and day the file gives the share of Facebook
location-sharing users seen 0 km, (0,10) km, [10,100) km and 100+ km from home.
Values carry differential-privacy noise and can be slightly negative.

Run from highway_kidnappings/:  python -I scripts/09_meta_movement_distribution.py

Outputs: data/raw/meta_movement_distribution/nga_<first>_<last>.csv.gz  (one per HDX file, untouched rows)
         data/raw/meta_movement_distribution/MANIFEST.csv
         output/meta_movement_distribution_summary.txt
"""
import csv
import gzip
import os
import sys
from datetime import datetime, timezone

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW = os.path.join(PROJ, "data", "raw", "meta_movement_distribution")
OUT = os.path.join(PROJ, "output")
API = "https://data.humdata.org/api/3/action/package_show?id=movement-distribution"
CA = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE") or (
    "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True)


def fetch_nga(url):
    """Stream one global CSV and keep the header plus rows whose country is NGA."""
    r = requests.get(url, stream=True, timeout=600, verify=CA)
    r.raise_for_status()
    r.encoding = "utf-8"
    reader = csv.reader(r.iter_lines(chunk_size=1 << 20, decode_unicode=True))
    hdr = next(reader)
    ci = hdr.index("country")
    rows = [row for row in reader if len(row) > ci and row[ci] == "NGA"]
    return hdr, rows


def main():
    os.makedirs(RAW, exist_ok=True)
    meta = requests.get(API, timeout=120, verify=CA).json()["result"]
    man_path = os.path.join(RAW, "MANIFEST.csv")
    man = pd.read_csv(man_path) if os.path.exists(man_path) else pd.DataFrame(
        columns=["resource_id", "hdx_name", "hdx_last_modified", "file", "first_day", "last_day",
                 "rows", "lgas", "downloaded_utc"])
    for res in meta["resources"]:
        if (res.get("format") or "").upper() != "CSV":
            continue
        if res["id"] in set(man.resource_id):
            print("have", res["name"])
            continue
        print("fetching", res["name"], flush=True)
        hdr, rows = fetch_nga(res["url"])
        if not rows:
            print("  no NGA rows, skipped")
            continue
        di = hdr.index("ds")
        d0, d1 = min(r[di] for r in rows), max(r[di] for r in rows)
        fn = f"nga_{d0}_{d1}.csv.gz"
        with gzip.open(os.path.join(RAW, fn), "wt", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(hdr)
            w.writerows(rows)
        man.loc[len(man)] = [res["id"], res["name"], res.get("last_modified", ""), fn, d0, d1, len(rows),
                             len({r[hdr.index("gadm_id")] for r in rows}),
                             datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")]
        man.sort_values("first_day").to_csv(man_path, index=False)
        print(f"  {fn}: {len(rows)} rows, {d0} to {d1}")

    # ---- summary of what is archived
    files = sorted(f for f in os.listdir(RAW) if f.startswith("nga_") and f.endswith(".csv.gz"))
    D = pd.concat([pd.read_csv(os.path.join(RAW, f)) for f in files]).drop_duplicates(
        ["gadm_id", "ds", "home_to_ping_distance_category"])
    D["ds"] = pd.to_datetime(D.ds)
    W = D.pivot_table(index=["gadm_id", "gadm_name", "ds"], columns="home_to_ping_distance_category",
                      values="distance_category_ping_fraction").reset_index()
    far = "100+"
    mid = "[10, 100)"
    L = []
    p = L.append
    p("Meta Movement Distribution Maps, Nigeria rows archived from HDX")
    p(f"days: {D.ds.min().date()} to {D.ds.max().date()} ({D.ds.nunique()} days); LGAs: {D.gadm_id.nunique()} of 774")
    cov = W.groupby("gadm_id").ds.nunique()
    p(f"days per LGA: median {cov.median():.0f}, min {cov.min()}, share of LGAs with every day {(cov == D.ds.nunique()).mean():.0%}")
    p(f"\nShare of users 100+ km from home, LGA-day: mean {W[far].mean():.4f}, median {W[far].median():.4f}, "
      f"negative values {(W[far] < 0).mean():.1%}")
    p(f"Share of users 10-100 km from home, LGA-day: mean {W[mid].mean():.4f}, median {W[mid].median():.4f}, "
      f"negative values {(W[mid] < 0).mean():.1%}")
    # noise check: day-to-day variation within LGA after removing day-of-week means
    W["dow"] = W.ds.dt.dayofweek
    for col in (far, mid):
        res = W[col] - W.groupby(["gadm_id", "dow"])[col].transform("mean")
        sd = res.groupby(W.gadm_id).std()
        mu = W.groupby("gadm_id")[col].mean()
        cvv = (sd / mu.where(mu > 0)).dropna()
        p(f"  {col}: within-LGA daily sd (day-of-week removed) / LGA mean: median {cvv.median():.2f}, "
          f"p25 {cvv.quantile(.25):.2f}, p75 {cvv.quantile(.75):.2f}")
        wk = W.assign(week=W.ds.dt.to_period("W")).groupby(["gadm_id", "week"])[col].mean()
        wk = wk[wk.groupby("gadm_id").transform("size") >= 6]
        cvw = (wk.groupby("gadm_id").std() / wk.groupby("gadm_id").mean().where(lambda s: s > 0)).dropna()
        p(f"  {col}: weekly-mean sd / LGA mean: median {cvw.median():.2f}, p25 {cvw.quantile(.25):.2f}, p75 {cvw.quantile(.75):.2f}")
    txt = "\n".join(L)
    with open(os.path.join(OUT, "meta_movement_distribution_summary.txt"), "w") as f:
        f.write(txt + "\n")
    print("\n" + txt)


if __name__ == "__main__":
    sys.exit(main())
