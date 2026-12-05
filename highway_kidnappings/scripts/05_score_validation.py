"""
Score the filled validation sheet against the key: precision by tier.

  python -I scripts/05_score_validation.py [path/to/filled_sheet.xlsx]

Definitions (per assigned tier):
  road precision   share where the coder says Q1 = Y and Q2 = Y (a road abduction)
  tier precision   share where the coder's Q3 equals the assigned tier
  corridor match   (tier A only) share where the coder's Q4 names the same two
                   towns as corridor_std (fuzzy match on each town)
  excluded group   share where the coder says it is NOT a road abduction
                   (Q1 = N or Q2 = N)  -> 'correctly excluded'
U (unclear) answers are reported separately and counted as not correct.
"""
import os
import re
import sys

import pandas as pd
from rapidfuzz import fuzz

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
VAL = os.path.join(PROJ, "output", "validation")


def towns(s):
    s = re.sub(r"\b(road|highway|expressway|express way|route|axis|bypass)\b", "", str(s), flags=re.I)
    return [t.strip().lower() for t in re.split(r"[-–—/]|\band\b|\bto\b", s) if t.strip()]


def same_corridor(a, b):
    ta, tb = towns(a), towns(b)
    if not ta or not tb:
        return False
    return all(max(fuzz.ratio(x, y) for y in tb) >= 80 for x in ta[:1] + ta[-1:])


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(VAL, "validation_sheet.xlsx")
    s = pd.read_excel(path, sheet_name="items")
    k = pd.read_csv(os.path.join(VAL, "validation_key.csv"))
    d = s.merge(k, on=["item", "event_id_cnty"])
    up = lambda c: d[c].astype(str).str.strip().str.upper().str[:1]
    d["q1"], d["q2"], d["q3"] = up("Q1_abduction_in_this_event"), up("Q2_victims_taken_while_travelling_on_a_road"), up("Q3_tier")
    if (d.q1 == "N").sum() + (d.q1 == "Y").sum() == 0:
        print("Sheet is not filled in yet.")
        return
    d["road"] = (d.q1 == "Y") & (d.q2 == "Y")
    d["not_road"] = (d.q1 == "N") | (d.q2 == "N")
    rows = []
    for t, g in d.groupby("tier"):
        letter = {"A_named_corridor": "A", "B_generic_road": "B", "C_traveller_only": "C", "excluded": "X"}[t]
        r = dict(group=t, n=len(g), n_unclear=int((g.q2 == "U").sum()))
        if t == "excluded":
            r["correct_share"] = g.not_road.mean()
        else:
            r["road_precision"] = g.road.mean()
            r["tier_precision"] = (g.q3 == letter).mean()
        if t == "A_named_corridor":
            r["corridor_match"] = g.apply(lambda x: same_corridor(x.corridor_std, x.Q4_road_named), axis=1).mean()
        rows.append(r)
    res = pd.DataFrame(rows)
    print(res.to_string(index=False, float_format="{:.2f}".format))
    res.to_csv(os.path.join(VAL, "validation_scores.csv"), index=False)
    print("\nConfusion (assigned tier x coder Q3):")
    print(pd.crosstab(d.tier, d.q3))


if __name__ == "__main__":
    main()
