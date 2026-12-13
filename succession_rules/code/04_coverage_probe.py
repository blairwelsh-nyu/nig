#!/usr/bin/env python3
"""Stage B feasibility probe (not the Stage B build).

For every declaration whose title names a town, ask English Wikipedia's search API how many
articles contain the exact phrase "<Title> of <Town>". This measures only whether the stool is
mentioned at all, which is an upper bound on what ruler lists Wikipedia can supply.
"""
import csv
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rows = [r for r in csv.DictReader(open(ROOT / "data" / "built" / "declarations.csv")) if r["town"] and r["stool_title"]]
out = []
for r in rows:
    phrase = f'"{r["stool_title"]} of {r["town"]}"'
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "list": "search", "srsearch": phrase, "srlimit": 3, "format": "json"})
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "research-script/1.0"})
        d = json.load(urllib.request.urlopen(req, timeout=30))
        hits = d["query"]["searchinfo"]["totalhits"]
        top = "; ".join(x["title"] for x in d["query"]["search"])
    except Exception as e:  # unreachable / rate-limited: record, do not guess
        hits, top = "", f"ERROR {type(e).__name__}"
    out.append({"stool_id": r["stool_id"], "phrase": phrase, "division_1957": r["division_1957"],
                "enwiki_hits": hits, "top_titles": top})
    time.sleep(0.6)
with open(ROOT / "data" / "built" / "coverage_probe_enwiki.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
ok = [o for o in out if o["enwiki_hits"] != ""]
print(len(out), "stools probed;", len(ok), "answered;", sum(o["enwiki_hits"] > 0 for o in ok), "with >=1 article;",
      sum(o["enwiki_hits"] >= 3 for o in ok), "with >=3")
for o in sorted(ok, key=lambda o: -o["enwiki_hits"])[:45]:
    print(f'  {o["enwiki_hits"]:4d} {o["phrase"]:42s} {o["top_titles"][:70]}')
