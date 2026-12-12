"""Reading pilot: fetch a small random sample of result sheets for one election from INEC's portal.

What it does, in order, one request at a time with a pause between requests:
  1. asks the portal's data address for the election's LGAs and wards;
  2. draws a random sample of wards (fixed seed) and asks for the polling units in each;
  3. draws a random sample of those units and saves the photograph of each result sheet.
It stops at the first refusal or server error, never retries, and never exceeds the caps below.

The portal needs no sign-in for any of this (checked by Blair, 12 December 2026). The page sends an
application key written in its own public script; this program reads that key at run time from a
saved copy of the script (first argument) and does not store it.

Sheets carry presiding officers' names and signatures, so the output folder must be OUTSIDE the
repository. Only counts are ever transcribed from them.

Usage:
  python -I 02_portal_pilot_fetch.py <saved main script of the portal> <election id> <output folder>
         [--wards 25] [--sheets 200] [--seed 20261212] [--pause 2.0]
         [--state 25]            ask for one state's wards (needed for a nationwide election)
         [--same-units FILE]     fetch only the units listed in an earlier run's units.csv, so that
                                 two elections can be compared unit by unit
Writes into the output folder: lga.json, ward_<id>.json, sheets/<unit code>.<ext>, manifest.csv
(one row per request: what, status, bytes, time) and units.csv (unit code, names, upload time,
accreditation number if the portal gives one, sheet file).
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "research-data-collection/1.0 (academic; python-urllib)"
BASE = "https://dolphin-app-sleqh.ondigitalocean.app/api/v1/"
BUCKET = "https://etransmission-result-docs.s3.eu-west-2.amazonaws.com/"
SHEET_HOSTS = {"etransmission-result-docs.s3.eu-west-2.amazonaws.com", "inc-s3-cache.incportals.com",
               "irev-results.lon1.digitaloceanspaces.com"}  # where the portal keeps sheets (the last holds 2023)
# Not docs.inecelectionresults.net: the 2023 records also name it, but the domain has lapsed and
# answers every address with a parking page. The portal's own page opens document_url first.
MAX_LIST_REQUESTS = 80      # LGA and ward lists
MAX_SHEETS = 250

ap = argparse.ArgumentParser()
ap.add_argument("mainjs"); ap.add_argument("election"); ap.add_argument("out")
ap.add_argument("--wards", type=int, default=25); ap.add_argument("--sheets", type=int, default=200)
ap.add_argument("--seed", type=int, default=20261212); ap.add_argument("--pause", type=float, default=2.0)
ap.add_argument("--state", type=int); ap.add_argument("--same-units")
a = ap.parse_args()
if not re.fullmatch(r"[0-9a-f]{24}", a.election):
    sys.exit("election id must be 24 hex characters")
a.sheets = min(a.sheets, MAX_SHEETS)
os.makedirs(os.path.join(a.out, "sheets"), exist_ok=True)
KEY = re.search(r'gi_apiKey="([^"]+)"', open(a.mainjs, encoding="utf-8", errors="replace").read()).group(1)
rng = random.Random(a.seed)
manifest = open(os.path.join(a.out, "manifest.csv"), "a", newline="")
mw = csv.writer(manifest)
n_list = 0


def fetch(url, headers, what):
    """One request. Any failure ends the run."""
    time.sleep(a.pause)
    req = urllib.request.Request(url, headers={"User-Agent": UA, **headers})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            body = r.read(); status = r.status; ctype = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        mw.writerow([what, e.code, 0, time.strftime("%Y-%m-%dT%H:%M:%S")]); manifest.flush()
        sys.exit(f"stopped: {what} answered {e.code}")
    except Exception as e:
        mw.writerow([what, "error", 0, time.strftime("%Y-%m-%dT%H:%M:%S")]); manifest.flush()
        sys.exit(f"stopped: {what} failed ({repr(e)[:200]})")
    mw.writerow([what, status, len(body), time.strftime("%Y-%m-%dT%H:%M:%S")]); manifest.flush()
    return body, ctype


def api(path, what):
    global n_list
    n_list += 1
    if n_list > MAX_LIST_REQUESTS:
        sys.exit("stopped: list-request cap reached")
    body, _ = fetch(BASE + path, {"x-api-key": KEY, "x-api-rt": str(int(time.time() * 1000)), "Accept": "application/json"}, what)
    return json.loads(body)


def walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from walk(v)


def wards_in(resp):
    out = {}
    for d in walk(resp):
        for k, v in d.items():
            if k.lower() == "wards" and isinstance(v, list):
                for w in v:
                    if isinstance(w, dict) and w.get("_id"):
                        out[w["_id"]] = w.get("name", "")
    return out


# 1. LGAs and wards
p = os.path.join(a.out, "lga.json")
if os.path.exists(p):
    lga = json.load(open(p))
else:
    path = f"elections/{a.election}/lga" + (f"/state/{a.state}" if a.state else "")
    lga = api(path, "lga list"); json.dump(lga, open(p, "w"))
wards = wards_in(lga)
if not wards:  # wards not nested: ask LGA by LGA
    ids = []
    for d in walk(lga):
        l = d.get("lga")
        if isinstance(l, dict) and l.get("_id") and l["_id"] not in ids:
            ids.append(l["_id"])
    for i in ids:
        r = api(f"elections/{a.election}/lga/{i}", f"lga {i}")
        json.dump(r, open(os.path.join(a.out, f"lga_{i}.json"), "w")); wards.update(wards_in(r))
print(f"wards found: {len(wards)}")
if not wards:
    sys.exit("stopped: no wards recognised in the answer; see lga.json")

# 2. units in a random sample of wards
units = {}
for wid in rng.sample(sorted(wards), min(a.wards, len(wards))):
    p = os.path.join(a.out, f"ward_{wid}.json")
    if os.path.exists(p):
        r = json.load(open(p))
    else:
        r = api(f"elections/{a.election}/pus?ward={urllib.parse.quote(wid)}", f"units in ward {wid}"); json.dump(r, open(p, "w"))
    for d in walk(r):
        if d.get("pu_code") and isinstance(d.get("document"), dict):
            units[d["pu_code"]] = d
print(f"units with a sheet in sampled wards: {len(units)}")

# 3. sheets for a random sample of units
rows = []
if a.same_units:
    want = [r["pu_code"] for r in csv.DictReader(open(a.same_units))]
    chosen = [c for c in want if c in units]
    print(f"units asked for: {len(want)}; of those with a sheet in this election: {len(chosen)}")
else:
    chosen = rng.sample(sorted(units), min(a.sheets, len(units)))
for code in chosen[:a.sheets]:
    u = units[code]; doc = u["document"]
    url = doc.get("document_url") or doc.get("url") or ""
    if not url:
        continue
    if not url.startswith("http"):
        url = BUCKET + url.lstrip("/")
    if urllib.parse.urlparse(url).path in ("", "/"):  # a record with no file behind it (seen for February 2023)
        rows.append([code, u.get("name", ""), "", "", "", "", "skipped: listed but no file"]); continue
    if urllib.parse.urlparse(url).scheme != "https" or urllib.parse.urlparse(url).hostname not in SHEET_HOSTS:
        rows.append([code, u.get("name", ""), "", "", "", "", "skipped: sheet is on another host"]); continue
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or ".bin"
    f = os.path.join(a.out, "sheets", code.replace("/", "-") + ext)
    if not os.path.exists(f):
        body, _ = fetch(url, {}, f"sheet {code}")
        if not (body[:4] == b"%PDF" or body[:2] == b"\xff\xd8" or body[:4] == b"\x89PNG"):
            sys.exit(f"stopped: sheet {code} is not a PDF or an image ({len(body)} bytes); nothing saved")
        open(f, "wb").write(body)
    pu = u.get("polling_unit") or {}
    rows.append([code, u.get("name", ""), (pu.get("ward") or {}).get("name", ""), (pu.get("lga") or {}).get("name", ""),
                 doc.get("updated_at", u.get("updated_at", "")), u.get("accreditation_number", ""), os.path.basename(f)])
with open(os.path.join(a.out, "units.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["pu_code", "unit_name", "ward", "lga", "sheet_time", "accreditation_number", "sheet_file"]); w.writerows(rows)
print(f"sheets saved: {sum(1 for r in rows if not r[6].startswith('skipped'))}; list requests made: {n_list}")
