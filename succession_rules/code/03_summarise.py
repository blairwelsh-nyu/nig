#!/usr/bin/env python3
"""Stage A deliverable: counts of declarations by division and by rule type."""
import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rows = list(csv.DictReader(open(ROOT / "data" / "built" / "declarations.csv")))
divs = ["Akoko", "Egba", "Ibadan", "Ijebu", "Owo"]


def n_class(r):
    n = r["n_ruling_houses"]
    return "unread" if n == "" else "0 (open / not by house)" if n == "0" else "1" if n == "1" else "2" if n == "2" else "3" if n == "3" else "4" if n == "4" else "5+"


def km_class(r):
    k = r["n_kingmakers"]
    if k == "":
        return "none stated / unread"
    k = int(k)
    return "1" if k == 1 else "2-5" if k <= 5 else "6-10" if k <= 10 else "11+"


tables = [
    ("Rotating unit", lambda r: r["rotation_unit"] or "unread"),
    ("Number of ruling houses (or wards/quarters/townships)", n_class),
    ("Rotation order specified", lambda r: {"1": "yes", "0": "no"}[r["rotation_specified"]] if r["n_ruling_houses"] not in ("", "0", "1") else "n/a (one or no unit, or unread)"),
    ("Present/last house named", lambda r: ("yes" if r["present_house_at_declaration"] else "no") if r["rotation_specified"] == "1" else "n/a (no rotation)"),
    ("Next house named explicitly", lambda r: ("yes" if r["next_house_named"] == "1" else "no") if r["rotation_specified"] == "1" else "n/a (no rotation)"),
    ("Number of kingmakers", km_class),
    ("Female line", lambda r: "admitted" if "admitted" in r["eligibility_rules"] else "male line only" if "male line" in r["eligibility_rules"] else "other / unread"),
    ("Kingmakers' method", lambda r: r["method"] or "unread"),
    ("Amended declaration (s. 9A) printed in volume", lambda r: {"1": "yes", "0": "no"}[r["amended_declaration"]]),
    ("Registration year", lambda r: r["registration_date"][:4] or "unread"),
]
lines = [f"Declarations parsed: {len(rows)}  (" + ", ".join(f"{d} {sum(r['division_1957'] == d for r in rows)}" for d in divs) + ")", ""]
for name, fn in tables:
    c = defaultdict(Counter)
    for r in rows:
        c[fn(r)][r["division_1957"]] += 1
    lines.append(name)
    lines.append(f"  {'':38s}" + "".join(f"{d:>8s}" for d in divs) + f"{'All':>8s}")
    for k in sorted(c):
        lines.append(f"  {k:38s}" + "".join(f"{c[k][d]:8d}" for d in divs) + f"{sum(c[k].values()):8d}")
    lines.append("")
(ROOT / "output" / "stageA_rule_variation.txt").write_text("\n".join(lines))
print("\n".join(lines))
