"""
Sit-at-home satellite validation, step 3: how many Monday Sentinel-2 scenes are there for Onitsha and Aba?

Source: the public Sentinel-2 Level 2A bucket on AWS (sentinel-cogs). Only the bucket listing and each Monday
scene's small metadata file are read (tile-level cloud cover); no imagery is downloaded. No key, no quota.
Tiles: Onitsha 32NKM, Aba 32NLL.

Run from highway_kidnappings/:  python -I scripts/42_sitathome_s2_monday_count.py
Writes data/derived/sitathome_s2_monday_scenes.csv
"""
import os
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
DER = os.path.join(os.path.dirname(HERE), "data", "derived")
B = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
CA = "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True
S = requests.Session()


def prefixes(p):
    out, tok = [], None
    while True:
        q = {"list-type": "2", "prefix": p, "delimiter": "/", "max-keys": "1000"}
        if tok:
            q["continuation-token"] = tok
        t = S.get(B + "/", params=q, timeout=60, verify=CA).text
        out += re.findall(r"<CommonPrefixes><Prefix>([^<]+)</Prefix>", t)
        m = re.search(r"<NextContinuationToken>([^<]+)<", t)
        if not m:
            return out
        tok = m.group(1)


def cloud(prefix):
    name = prefix.rstrip("/").split("/")[-1]
    try:
        j = S.get(f"{B}/{prefix}{name}.json", timeout=60, verify=CA).json()
        return j["properties"].get("eo:cloud_cover")
    except Exception:
        return None


rows = []
for city, tile in [("Onitsha", "32/N/KM"), ("Aba", "32/N/LL")]:
    for y in range(2021, 2027):
        for mo in range(1, 13):
            for pfx in prefixes(f"sentinel-s2-l2a-cogs/{tile}/{y}/{mo}/"):
                m = re.search(r"_(\d{8})_", pfx)
                if m:
                    rows.append((city, pfx, pd.Timestamp(m.group(1))))
d = pd.DataFrame(rows, columns=["city", "prefix", "date"])
d = d[d.date.dt.dayofweek == 0].copy()
with ThreadPoolExecutor(12) as ex:
    d["cloud_pct"] = list(ex.map(cloud, d.prefix))
# several processing versions of the same pass can be listed: keep the clearest per city and date
d = d.sort_values("cloud_pct").drop_duplicates(["city", "date"]).sort_values(["city", "date"])
d["scene"] = d.prefix.str.rstrip("/").str.split("/").str[-1]
d[["city", "date", "scene", "cloud_pct"]].to_csv(os.path.join(DER, "sitathome_s2_monday_scenes.csv"), index=False)
d["yr"] = d.date.dt.year
print(d.groupby(["city", "yr"]).agg(mondays=("date", "size"), under_20=("cloud_pct", lambda x: (x < 20).sum()),
                                    under_50=("cloud_pct", lambda x: (x < 50).sum())).to_string())
