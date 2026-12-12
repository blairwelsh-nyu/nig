"""Task 2, step a: one row per DHS cluster (2018 and 2023-24) with coordinates, interview dates and
counts of household members aged 10-19 by sex.

Inputs : unzipped DHS household recodes (NGHR7BFL, NGHR8BFL) and GPS files (NGGE7BFL, NGGE8AFL)
Output : <work dir>/dhs_clusters.csv and <work dir>/dhs_members_10_19.csv
         Cluster-level and person-level files are restricted; they are written outside the repository.
Run    : python3 -I scripts/02a_dhs_clusters.py <dhs dir> <work dir>
"""
import sys, os, glob, re
import pandas as pd, geopandas as gpd

dhs, work = sys.argv[1], sys.argv[2]
os.makedirs(work, exist_ok=True)
ROUNDS = {2018: ("NGHR7BFL", "NGGE7BFL"), 2024: ("NGHR8BFL", "NGGE8AFL")}

def find(stem, ext):
    f = [x for x in glob.glob(os.path.join(dhs, "**", "*"), recursive=True)
         if os.path.basename(x).lower() == f"{stem}.{ext}".lower()]
    return f[0]

cl, mem = [], []
for rnd, (hr, ge) in ROUNDS.items():
    it = pd.read_stata(find(hr, "dta"), iterator=True, convert_categoricals=False)
    cols = list(it.variable_labels().keys())
    base = ["hhid", "hv001", "hv002", "hv005", "hv006", "hv007", "hv008", "hv021", "hv022", "hv023", "hv024", "hv025", "hv270"]
    per = ["hvidx", "hv102", "hv103", "hv104", "hv105", "hv106", "hv107", "hv108", "hv109", "hv115", "hv116",
           "hv121", "hv122", "hv123", "hv124", "hv125", "hv129"]
    use = [c for c in base if c in cols] + [c for c in cols if re.sub(r"_\d+$", "", c) in per and re.search(r"_\d+$", c)]
    h = pd.read_stata(find(hr, "dta"), columns=use, convert_categoricals=False)
    stubs = sorted({re.sub(r"_\d+$", "", c) for c in use if re.search(r"_\d+$", c)})
    long = pd.wide_to_long(h, stubnames=stubs, i="hhid", j="line", sep="_", suffix=r"\d+").reset_index()
    long = long[long["hvidx"].notna()]
    long["round"] = rnd
    print(rnd, "households", len(h), "members", len(long), "| stubs", stubs)
    print("   interview dates (century month codes)", int(h.hv008.min()), int(h.hv008.max()),
          "=", f"{1900 + (int(h.hv008.min()) - 1) // 12}-{(int(h.hv008.min()) - 1) % 12 + 1:02d}",
          "to", f"{1900 + (int(h.hv008.max()) - 1) // 12}-{(int(h.hv008.max()) - 1) % 12 + 1:02d}")
    t = long[(long.hv105 >= 10) & (long.hv105 <= 19) & (long.hv102 == 1)].copy()      # usual (de jure) residents
    mem.append(t)
    g = gpd.read_file(find(ge, "shp"))[["DHSCLUST", "LATNUM", "LONGNUM", "URBAN_RURA", "ADM1NAME", "SOURCE"]]
    c = h.groupby("hv001").agg(households=("hhid", "size"), cmc=("hv008", "median"), state=("hv024", "first"),
                               urban=("hv025", "first"), stratum=("hv022", "first") if "hv022" in h else ("hv023", "first"))
    c["girls_10_19"] = t[t.hv104 == 2].groupby("hv001").size()
    c["boys_10_19"] = t[t.hv104 == 1].groupby("hv001").size()
    c = c.fillna({"girls_10_19": 0, "boys_10_19": 0}).reset_index().merge(g, left_on="hv001", right_on="DHSCLUST", how="left")
    c["round"] = rnd
    c["has_gps"] = (c["LATNUM"].notna() & ~((c["LATNUM"] == 0) & (c["LONGNUM"] == 0))).astype(int)
    print("   clusters", len(c), "with GPS", int(c.has_gps.sum()), "| girls 10-19", int(c.girls_10_19.sum()),
          "boys 10-19", int(c.boys_10_19.sum()), "| girls in clusters without GPS", int(c.loc[c.has_gps == 0, "girls_10_19"].sum()))
    cl.append(c)
pd.concat(cl).to_csv(os.path.join(work, "dhs_clusters.csv"), index=False)
pd.concat(mem).to_csv(os.path.join(work, "dhs_members_10_19.csv"), index=False)
