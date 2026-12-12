"""Kenya: which HIV implementing partner supported each county, by year.

Source : public viral-load dashboard of the Ministry of Health (NASCOP),
         https://viralload.nascop.org  (robots.txt allows all; no login).
         For each county and year the dashboard lists every partner with the
         number of facilities sending samples and tests done.
Method : one session; set the year, then select each county in turn and read
         the partner table. One request at a time with pauses.
Output : raw pages -> <raw dir> (kept outside the repository)
         usaid_withdrawal/data/derived/kenya_partner_by_county_<year>.csv
Run    : python3 -I scripts/02_kenya_partner_by_county.py <raw dir> <year> [<year> ...]
"""
import sys, os, re, time, html, csv
import requests

BASE = "https://viralload.nascop.org"
UA = "research-data-collection/1.0 (academic; python-requests)"
raw = sys.argv[1]
years = sys.argv[2:]
here = os.path.dirname(os.path.abspath(__file__))
outdir = os.path.join(here, "..", "data", "derived")
os.makedirs(raw, exist_ok=True)

s = requests.Session()
s.headers["User-Agent"] = UA
r = s.get(BASE + "/county", timeout=90)
tok = re.search(r'name="csrf-token" content="([^"]+)"', r.text).group(1)
counties = re.findall(r'<option value="(\d+)">\s*([^<]+?)\s*</option>', r.text)
H = {"X-CSRF-TOKEN": tok, "X-Requested-With": "XMLHttpRequest"}

def cells(row):
    return [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", row)]

def num(x):
    x = re.sub(r"\(.*?\)", "", x).replace(",", "").strip()
    return int(x) if x.isdigit() else None

for yr in years:
    time.sleep(2)
    p = s.post(BASE + "/filter/date", data={"year": yr}, headers=H, timeout=90)
    print("year", yr, p.status_code, p.text[:80].replace("\n", " "))
    rows = []
    for cid, cname in counties:
        time.sleep(2)
        p = s.post(BASE + "/filter/any", data={"session_var": "county_filter", "value": cid}, headers=H, timeout=90)
        time.sleep(2)
        t = s.get(BASE + "/county/division_table/1/3", headers=H, timeout=180)
        open(os.path.join(raw, f"partners_{yr}_{cid}.html"), "w", encoding="utf-8").write(t.text)
        n = 0
        for row in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", t.text):
            c = cells(row)
            if len(c) < 14 or not c[0].isdigit():
                continue
            rows.append({"year": yr, "county": cname, "partner": c[1], "facilities_sending": num(c[2]),
                         "samples_received": num(c[3]), "tests_valid": num(c[13])})
            n += 1
        print(f"  {cname:16s} post={p.status_code} get={t.status_code} partners={n}", flush=True)
    with open(os.path.join(outdir, f"kenya_partner_by_county_{yr}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["year", "county", "partner", "facilities_sending", "samples_received", "tests_valid"])
        w.writeheader(); w.writerows(rows)
    print("wrote", len(rows), "rows for", yr)
