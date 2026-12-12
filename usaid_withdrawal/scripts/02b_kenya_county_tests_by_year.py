"""Kenya: viral-load samples and tests by county and year (all partners together).

Source : public viral-load dashboard of the Ministry of Health (NASCOP),
         https://viralload.nascop.org  (robots.txt allows all; no login).
Method : one session; set the year, clear the county filter, read the county
         table. Pages already saved in <raw dir> are read from there and not
         requested again.
Output : raw pages -> <raw dir>/county_totals_<year>.html (outside the repository)
         usaid_withdrawal/data/derived/kenya_county_tests_by_year.csv
Run    : python3 -I scripts/02b_kenya_county_tests_by_year.py <raw dir> 2022 2023 2024 2025 2026
"""
import sys, os, re, time, html, csv

BASE = "https://viralload.nascop.org"
UA = "research-data-collection/1.0 (academic; python-requests)"
raw, years = sys.argv[1], sys.argv[2:]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "derived", "kenya_county_tests_by_year.csv")

def cells(row):
    return [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", row)]
def num(x):
    x = re.sub(r"\(.*?\)", "", x).replace(",", "").strip()
    return int(x) if x.isdigit() else None

s = H = None
rows = []
for yr in years:
    path = os.path.join(raw, f"county_totals_{yr}.html")
    if not os.path.exists(path):
        import requests
        if s is None:
            s = requests.Session(); s.headers["User-Agent"] = UA
            r = s.get(BASE + "/county", timeout=90)
            tok = re.search(r'name="csrf-token" content="([^"]+)"', r.text).group(1)
            H = {"X-CSRF-TOKEN": tok, "X-Requested-With": "XMLHttpRequest"}
        time.sleep(2); s.post(BASE + "/filter/date", data={"year": yr}, headers=H, timeout=90)
        time.sleep(2); t = s.get(BASE + "/county/division_table/1", headers=H, timeout=180)
        open(path, "w", encoding="utf-8").write(t.text)
    n = 0
    for row in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", open(path, encoding="utf-8", errors="ignore").read()):
        c = cells(row)
        if len(c) < 14 or not c[0].isdigit():
            continue
        rows.append([yr, c[1], num(c[2]), num(c[3]), num(c[13])]); n += 1
    print(yr, n, "counties,", sum(r[3] or 0 for r in rows if r[0] == yr), "samples")
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["year", "county", "facilities_sending", "samples_received", "tests_valid"]); w.writerows(rows)
