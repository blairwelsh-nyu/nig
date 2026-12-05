"""
Sit-at-home compliance: download the two extra public inputs.

  data/raw/gadm/gadm41_NGA_2.json.zip   GADM 4.1 level-2 (LGA) boundaries. Free for academic use, not for
                                        redistribution, so the file is git-ignored and fetched here.
  data/raw/ucdp/ged261_nigeria.csv.gz   UCDP Georeferenced Event Dataset 26.1, Nigeria rows only, columns unchanged.

Free public downloads, no key, no quota.
Run from highway_kidnappings/:  python -I scripts/30_sitathome_download.py [--ged PATH_TO_GEDEvent_v26_1.csv]
"""
import argparse
import io
import os
import zipfile

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(os.path.dirname(HERE), "data", "raw")
CA = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE") or (
    "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True)
GADM = "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_NGA_2.json.zip"
GED = "https://ucdp.uu.se/downloads/ged/ged261-csv.zip"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ged", help="already-unzipped GEDEvent_v26_1.csv, to skip the 39 MB download")
    a = ap.parse_args()
    os.makedirs(os.path.join(RAW, "gadm"), exist_ok=True)
    os.makedirs(os.path.join(RAW, "ucdp"), exist_ok=True)
    gp = os.path.join(RAW, "gadm", "gadm41_NGA_2.json.zip")
    if not os.path.exists(gp):
        r = requests.get(GADM, timeout=300, verify=CA)
        r.raise_for_status()
        with open(gp, "wb") as f:
            f.write(r.content)
    print("gadm:", os.path.getsize(gp), "bytes")
    if a.ged:
        g = pd.read_csv(a.ged, low_memory=False)
    else:
        r = requests.get(GED, timeout=900, verify=CA)
        r.raise_for_status()
        z = zipfile.ZipFile(io.BytesIO(r.content))
        g = pd.read_csv(z.open(z.namelist()[0]), low_memory=False)
    n = g[g.country == "Nigeria"]
    n.to_csv(os.path.join(RAW, "ucdp", "ged261_nigeria.csv.gz"), index=False)
    with open(os.path.join(RAW, "ucdp", "SOURCE.txt"), "w") as f:
        f.write("UCDP Georeferenced Event Dataset (GED) Global version 26.1, Nigeria rows only, columns unchanged.\n"
                f"Source: {GED}\nRows: {len(n)}  Dates: {n.date_start.min()[:10]} to {n.date_start.max()[:10]}\n"
                "Cite: Davies, Pettersson, Sollenberg & Oberg (2026) and Sundberg & Melander (2013).\n")
    print(open(os.path.join(RAW, "ucdp", "SOURCE.txt")).read())


if __name__ == "__main__":
    main()
