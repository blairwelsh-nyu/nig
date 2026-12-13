#!/usr/bin/env python3
"""Score the parser against the hand check.

data/built/handcheck_truth.csv holds a 10% random sample (seed 20261213, 28 of 279 entries) whose
values were read off the page scans, not off the OCR text. 'NA' = not visible / not checkable on
the pages viewed; 'none' = the declaration has no kingmakers clause.
For each field an entry is scored correct, wrong (a value that disagrees with the scan) or
blank (parser left it empty and flagged it). Wrong values are the ones that would bias an
analysis; blanks only cost sample size.
"""
import csv
import difflib
import re
from pathlib import Path

B = Path(__file__).resolve().parents[1] / "data" / "built"
parsed = {r["stool_id"]: r for r in csv.DictReader(open(B / "declarations.csv"))}
truth = list(csv.DictReader(open(B / "handcheck_truth.csv")))


def norm(x):
    return re.sub(r"[^a-z]", "", re.sub(r"\b(the|ruling|house|village|quarter)\b", "", x.lower()))


def same_name(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio() >= 0.8


def female(p):
    return "admitted" if "admitted" in p else "male_only" if "male line" in p else "other"


def score(field, t, p):
    tv = t[field] if field != "female_line" else t["female_line"]
    if tv == "NA":
        return None
    if field == "female_line":
        pv = female(p["eligibility_rules"])
        return "correct" if pv == tv else ("blank" if not p["eligibility_rules"] else "wrong")
    pv = p[field]
    if field == "n_kingmakers" and tv == "none":
        return "correct" if pv == "" else "wrong"
    if field in ("rotation_order",):
        tl, pl = [x for x in tv.split("; ") if x], [x for x in pv.split("; ") if x]
        if not tl:
            return "correct" if not pl else "wrong"
        if not pl:
            return "blank"
        return "correct" if len(tl) == len(pl) and all(same_name(a, b) for a, b in zip(tl, pl)) else "wrong"
    if field == "present_house_at_declaration":
        if not tv:
            return "correct" if not pv else "wrong"
        return "blank" if not pv else ("correct" if same_name(tv, pv) else "wrong")
    if pv == "":
        return "blank"
    return "correct" if pv == tv else "wrong"


fields = ["n_ruling_houses", "rotation_unit", "rotation_specified", "rotation_order",
          "present_house_at_declaration", "n_kingmakers", "female_line", "declaration_date", "registration_date"]
out = [["field", "n_checked", "correct", "wrong", "blank", "wrong_rate", "wrong_or_blank_rate"]]
detail = []
for f in fields:
    res = [(t["stool_id"], score(f, t, parsed[t["stool_id"]])) for t in truth]
    res = [(i, s) for i, s in res if s]
    n = len(res)
    c = {k: sum(s == k for _, s in res) for k in ("correct", "wrong", "blank")}
    out.append([f, n, c["correct"], c["wrong"], c["blank"], f"{c['wrong'] / n:.3f}", f"{(c['wrong'] + c['blank']) / n:.3f}"])
    detail += [(f, i, s) for i, s in res if s != "correct"]
with open(B / "handcheck_error_rates.csv", "w", newline="") as fh:
    csv.writer(fh).writerows(out)
for row in out:
    print("  ".join(f"{str(x):>28s}" if j == 0 else f"{str(x):>9s}" for j, x in enumerate(row)))
print()
for d in detail:
    print("   ", *d)
