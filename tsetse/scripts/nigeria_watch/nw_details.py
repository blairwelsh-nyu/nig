"""Nigeria Watch: detail page for each event in a list file (LGA, place, protagonists, causes). One request every 1.2 s, resumable."""
import csv, os, re, sys, time
from urllib.request import Request, urlopen
BASE = "https://www.nigeriawatch.org/index.php"
UA = {"User-Agent": "research-data-collection/1.0 (academic; python-urllib)"}
src, out = sys.argv[1], sys.argv[2]
ids = [r["evt_id"] for r in csv.DictReader(open(src, encoding="utf-8"))]
done = set()
if os.path.exists(out):
    done = {r["evt_id"] for r in csv.DictReader(open(out, encoding="utf-8"))}
F = ["evt_id", "Title", "Description", "Start date", "End date", "Place", "LGA", "Number of death(s)", "Protagonists", "Causes of violence", "_error"]
f = open(out, "a", newline="", encoding="utf-8")
w = csv.DictWriter(f, fieldnames=F, extrasaction="ignore")
if not done:
    w.writeheader()
for n, i in enumerate(ids):
    if i in done:
        continue
    row = {"evt_id": i}
    for attempt in range(3):
        try:
            h = urlopen(Request(f"{BASE}?urlaction=evtView&id_evt={i}", headers=UA), timeout=60).read().decode("utf-8", "replace")
            for m in re.finditer(r'<td class="label_champs_form"[^>]*>\s*(.*?)\s*</td>\s*<td class="val_champs_form">(.*?)</td>', h, re.S):
                row[re.sub(r"<[^>]+>", "", m.group(1)).strip()] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
            row.pop("_error", None)
            break
        except Exception as e:
            row["_error"] = str(e)[:100]
            time.sleep(5 * (attempt + 1))
    w.writerow(row); f.flush()
    if n % 100 == 0:
        print(n, len(ids), flush=True)
    time.sleep(1.2)
print("done", flush=True)
