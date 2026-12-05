"""
Task 1: apply the road-abduction rules to ACLED.

Input : ../nigeria_acled.csv (repo root, raw, untouched)
        data/raw/acled_refresh_*.csv (optional; written by 00_acled_refresh.py)
        data/raw/acled_road_kidnappings_v1.csv (for comparison only)
Output: data/derived/acled_abductions_classified.csv  (every abduction, with tier or exclusion)
        data/derived/acled_road_kidnappings_v2.csv     (tiers A/B/C only)
        output/v1_v2_comparison.txt

Run from the project folder: python -I scripts/01_classify_acled.py
"""
import glob
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import road_rules as rr  # noqa: E402

RAW_ACLED = os.path.join(PROJ, "..", "nigeria_acled.csv")
V1 = os.path.join(PROJ, "data", "raw", "acled_road_kidnappings_v1.csv")
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output")
os.makedirs(DER, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

KEEP = ["event_id_cnty", "event_date", "year", "time_precision", "event_type",
        "sub_event_type", "actor1", "actor2", "admin1", "admin2", "admin3", "location",
        "latitude", "longitude", "geo_precision", "fatalities", "notes", "source",
        "timestamp"]


def load_acled():
    frames = [pd.read_csv(RAW_ACLED, low_memory=False).assign(acled_file="nigeria_acled.csv")]
    for f in sorted(glob.glob(os.path.join(PROJ, "data", "raw", "acled_refresh_*.csv"))):
        frames.append(pd.read_csv(f, low_memory=False).assign(acled_file=os.path.basename(f)))
    a = pd.concat(frames, ignore_index=True)
    # a refresh may overlap the old file or revise events: keep the latest timestamp
    a = a.sort_values("timestamp").drop_duplicates("event_id_cnty", keep="last")
    return a


def main():
    a = load_acled()
    print(f"ACLED rows: {len(a):,}  ({a.event_date.min()} to {a.event_date.max()})")
    d = rr.classify_frame(a)
    ab = d[d.is_abduction].copy()
    ab = ab[KEEP + ["acled_file", "tier", "corridor_raw", "corridor_std", "traveller",
                    "exclusion"]]
    ab["source_db"] = "ACLED"
    ab.to_csv(os.path.join(DER, "acled_abductions_classified.csv"), index=False)
    road = ab[ab.tier.notna()].copy()
    road.to_csv(os.path.join(DER, "acled_road_kidnappings_v2.csv"), index=False)

    lines = []
    p = lines.append
    p(f"ACLED rows {len(a):,}; abductions {len(ab):,}; road-related (A/B/C) {len(road):,}")
    p("\nTier counts v2:\n" + road.tier.value_counts().to_string())
    p("\nExclusions among abductions:\n" + ab.exclusion.value_counts().to_string())
    p("\nNot road-related, not excluded: " + str(int((ab.tier.isna() & ab.exclusion.isna()).sum())))

    # ---- compare with v1
    v1 = pd.read_csv(V1)
    p("\nTier counts v1:\n" + v1.tier.value_counts().to_string())
    m = v1[["event_id_cnty", "tier", "corridor_std"]].merge(
        ab[["event_id_cnty", "tier", "corridor_std", "exclusion"]], on="event_id_cnty",
        how="outer", suffixes=("_v1", "_v2"), indicator=True)
    m["tier_v1"] = m.tier_v1.fillna("not in v1")
    m["tier_v2"] = m.tier_v2.fillna(m.exclusion.map(lambda x: f"excl:{x}" if isinstance(x, str) else None)).fillna("not road / not abduction")
    p("\nCross-tab v1 (rows) by v2 (cols):\n" + pd.crosstab(m.tier_v1, m.tier_v2, margins=True).to_string())
    both = m[m.tier_v1.str.startswith("A") & m.tier_v2.str.startswith("A")]
    agree = (both.corridor_std_v1 == both.corridor_std_v2).mean()
    p(f"\nTier A in both: {len(both)}; identical corridor_std: {agree:.1%}")
    p("\nRoad-related events by year (v2):\n" + road.groupby(["year", "tier"]).size().unstack(fill_value=0).to_string())
    txt = "\n".join(lines)
    open(os.path.join(OUT, "v1_v2_comparison.txt"), "w").write(txt)
    print(txt)
    m.to_csv(os.path.join(DER, "v1_v2_event_comparison.csv"), index=False)


if __name__ == "__main__":
    main()
