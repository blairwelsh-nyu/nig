"""Nigeria Watch: list of events for one 'cause of violence' code, from the public search form. One request per page, 2 s apart."""
import csv, re, sys, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
BASE = "https://www.nigeriawatch.org/index.php"
UA = {"User-Agent": "research-data-collection/1.0 (academic; python-urllib)"}
cause, out = sys.argv[1], sys.argv[2]
P = {"F_evt_form": "1", "tri": " ORDER BY  EVT_DATE_DEBUT DESC ", "chFields[7]": "CVL", "chTypes[7]": "VI", "chOps[7]": "AND", "chValues[7]": cause,
     "cherche": "1", "commande": "", "ligne": "", "nbLignes": "500"}
rows, page = [], 1
while True:
    p = dict(P, page=str(page))
    h = urlopen(Request(f"{BASE}?urlaction=evtList&id=&", data=urlencode(p).encode(), headers=UA), timeout=90).read().decode("utf-8", "replace")
    got = 0
    for m in re.finditer(r'<tr class="trBody">(.*?)</tr>', h, re.S):
        tds = [re.sub(r"<[^>]+>", "", t).strip() for t in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]
        a = re.findall(r'id_evt=(\d+)', m.group(1))
        if len(tds) >= 5 and a:
            rows.append([a[0]] + tds[:5]); got += 1
    print(page, got, len(rows), flush=True)
    if got < 500 or page > 40:
        break
    page += 1; time.sleep(2)
csv.writer(open(out, "w", newline="", encoding="utf-8")).writerows([["evt_id", "identifier", "title", "start_date", "end_date", "deaths"]] + rows)
