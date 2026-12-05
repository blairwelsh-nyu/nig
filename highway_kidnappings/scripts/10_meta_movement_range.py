"""
Save the Nigeria rows of Meta's Movement Range Maps (HDX, CC BY; discontinued May 2022).

Two global files: 2020-03-01..2020-12-31 and 2021-01-01..2022-05-22. Free public
download, no key, no quota. Rows are kept exactly as published.

Columns: ds, country, polygon_source, polygon_id (GADM level 2 = LGA), polygon_name,
  all_day_bing_tiles_visited_relative_change  (movement vs the February 2020 baseline, same weekday)
  all_day_ratio_single_tile_users             (share of users who stayed in one ~600 m tile all day)
Meta drops LGA-days with too few location-sharing users, so coverage is urban.

Run from highway_kidnappings/:
  python -I scripts/10_meta_movement_range.py [--zipdir DIR_WITH_ALREADY_DOWNLOADED_ZIPS]

Output: data/raw/meta_movement_range/nga_movement_range_2020-03-01_2022-05-22.csv.gz, SOURCE.txt
"""
import argparse
import gzip
import io
import os
import tempfile
import zipfile

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
RAW = os.path.join(PROJ, "data", "raw", "meta_movement_range")
API = "https://data.humdata.org/api/3/action/package_show?id=movement-range-maps"
CA = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE") or (
    "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True)


def nga_lines(zpath):
    z = zipfile.ZipFile(zpath)
    name = [n for n in z.namelist() if n.endswith(".txt") and "README" not in n and "__MACOSX" not in n][0]
    with z.open(name) as f:
        t = io.TextIOWrapper(f, encoding="utf-8")
        hdr = t.readline()
        ci = hdr.rstrip("\n").split("\t").index("country")
        rows = [ln for ln in t if ln.split("\t")[ci] == "NGA"]
    return hdr, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zipdir", help="folder holding zips already downloaded (any file names)")
    a = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)
    res = [r for r in requests.get(API, timeout=120, verify=CA).json()["result"]["resources"]
           if r["url"].endswith(".zip")]
    tmp = tempfile.mkdtemp()
    paths = []
    if a.zipdir:
        paths = sorted(os.path.join(a.zipdir, f) for f in os.listdir(a.zipdir) if f.endswith(".zip"))
    else:
        for r in res:
            p = os.path.join(tmp, os.path.basename(r["url"]))
            print("downloading", r["name"], flush=True)
            with requests.get(r["url"], stream=True, timeout=600, verify=CA) as q, open(p, "wb") as f:
                q.raise_for_status()
                for chunk in q.iter_content(1 << 20):
                    f.write(chunk)
            paths.append(p)
    hdr, seen, out = None, set(), []
    for p in paths:
        h, rows = nga_lines(p)
        hdr = hdr or h
        for ln in rows:
            k = tuple(ln.split("\t")[i] for i in (0, 3))
            if k not in seen:
                seen.add(k)
                out.append(ln)
    out.sort()
    fn = os.path.join(RAW, "nga_movement_range_2020-03-01_2022-05-22.csv.gz")
    with gzip.open(fn, "wt", encoding="utf-8") as f:
        f.write(hdr.replace("\t", ","))
        for ln in out:
            f.write(ln.replace("\t", ","))
    with open(os.path.join(RAW, "SOURCE.txt"), "w") as f:
        f.write("Meta (Facebook) Movement Range Maps, Nigeria rows only, values unchanged (tab -> comma).\n"
                "Source: https://data.humdata.org/dataset/movement-range-maps  Licence: CC BY\n"
                "Files: " + "; ".join(r["name"] for r in res) + "\n"
                f"Rows: {len(out)}  LGAs: {len({k[1] for k in seen})}  "
                f"Days: {min(k[0] for k in seen)} to {max(k[0] for k in seen)}\n")
    print(open(os.path.join(RAW, "SOURCE.txt")).read())


if __name__ == "__main__":
    main()
