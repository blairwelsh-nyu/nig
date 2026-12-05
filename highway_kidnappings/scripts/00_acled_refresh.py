"""
Task 1: refresh ACLED for Nigeria from 2025-05-20 to today.

STATUS: NOT YET RUN, AND NOT YET CHECKED AGAINST ACLED'S CURRENT DOCS.
acleddata.com is blocked by this environment's network policy, so the API
documentation could not be read. The endpoints below follow ACLED's 2025
OAuth API as I understand it; verify them against
https://acleddata.com/api-documentation/getting-started before running and
edit TOKEN_URL / DATA_URL / params if they differ.

Credentials come only from environment variables (never written to disk):
    ACLED_USERNAME   the e-mail address of Blair's ACLED account
    ACLED_PASSWORD   its password
Run:
    python -I scripts/00_acled_refresh.py [start_date] [end_date]
Output:
    data/raw/acled_refresh_<start>_<end>.csv   (raw, kept untouched afterwards)
Then rerun 01_classify_acled.py: it appends every acled_refresh_*.csv and keeps
the latest version of any event_id_cnty.
"""
import csv
import datetime as dt
import io
import os
import sys
import time

import requests

TOKEN_URL = "https://acleddata.com/oauth/token"          # verify
DATA_URL = "https://acleddata.com/api/acled/read"        # verify
PAGE = 5000
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CA = "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True


def token():
    user, pw = os.environ.get("ACLED_USERNAME"), os.environ.get("ACLED_PASSWORD")
    if not user or not pw:
        sys.exit("Set ACLED_USERNAME and ACLED_PASSWORD in the environment.")
    r = requests.post(TOKEN_URL, data={"username": user, "password": pw, "grant_type": "password",
                                       "client_id": "acled"}, timeout=60, verify=CA)
    r.raise_for_status()
    return r.json()["access_token"]


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else "2025-05-20"
    end = sys.argv[2] if len(sys.argv) > 2 else dt.date.today().isoformat()
    head = {"Authorization": f"Bearer {token()}"}
    rows, page = [], 1
    while True:
        params = {"country": "Nigeria", "event_date": f"{start}|{end}", "event_date_where": "BETWEEN",
                  "limit": PAGE, "page": page, "_format": "csv"}
        r = requests.get(DATA_URL, params=params, headers=head, timeout=300, verify=CA)
        r.raise_for_status()
        chunk = list(csv.DictReader(io.StringIO(r.text)))
        print(f"page {page}: {len(chunk)} rows")
        rows += chunk
        if len(chunk) < PAGE:
            break
        page += 1
        time.sleep(1)
    if not rows:
        sys.exit("No rows returned - check account access level and parameters.")
    out = os.path.join(PROJ, "data", "raw", f"acled_refresh_{start}_{end}.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    dates = sorted(r["event_date"] for r in rows)
    print(f"wrote {len(rows)} events ({dates[0]} to {dates[-1]}) -> {out}")


if __name__ == "__main__":
    main()
