"""Kenya: pull county-level figures out of the Controller of Budget's annual
County Governments Budget Implementation Review Reports.

Input  : text of one annual report, made with `pdftotext -layout` (the PDFs are
         from https://cob.go.ke and are not stored in this repository).
Output : usaid_withdrawal/data/derived/kenya_county_budget_<fy>.csv with, per county:
           comp_employees, o_and_m, development, total_exp   (Kshs million; Table 2.4)
           osr_ordinary, fif, osr_total                      (Kshs million; Table 2.1, actuals)
           health_rec_exp, health_dev_exp, health_rec_bud, health_dev_bud
                                                             (Kshs million; department table)
           comp_text, comp_prev_text, health_comp_text       (Kshs million; from the sentence in each
                                                             county section: wage bill this year, the
                                                             year before, and the health-sector part)
Run    : python3 -I scripts/03_kenya_county_budget_tables.py <report.txt> <fy label, e.g. 2025_26>
"""
import sys, os, re, csv

txt = open(sys.argv[1], encoding="utf-8", errors="ignore").read().split("\n")
fy = sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "..", "data", "derived", f"kenya_county_budget_{fy}.csv")

COUNTIES = ["Baringo","Bomet","Bungoma","Busia","Elgeyo Marakwet","Embu","Garissa","Homa Bay","Isiolo","Kajiado",
 "Kakamega","Kericho","Kiambu","Kilifi","Kirinyaga","Kisii","Kisumu","Kitui","Kwale","Laikipia","Lamu","Machakos",
 "Makueni","Mandera","Marsabit","Meru","Migori","Mombasa","Murang'a","Nairobi","Nakuru","Nandi","Narok","Nyamira",
 "Nyandarua","Nyeri","Samburu","Siaya","Taita Taveta","Tana River","Tharaka Nithi","Trans Nzoia","Turkana",
 "Uasin Gishu","Vihiga","Wajir","West Pokot"]
def key(s):
    s = s.lower().replace("’", "'").replace("-", " ").replace("/", " ")
    s = re.sub(r"\bcity\b|\bcounty\b", "", s)
    return re.sub(r"[^a-z]", "", s)
KEY = {key(c): c for c in COUNTIES}
NUM = r"-?\(?[\d,]+(?:\.\d+)?\)?"
def nums(line):
    out = []
    for m in re.findall(NUM, line):
        m2 = m.replace(",", "").strip("()")
        try: out.append(float(m2))
        except ValueError: pass
    return out

def cross_table(title_pat, ncol):
    """rows 'County  n1 n2 ...' after the last heading matching title_pat"""
    starts = [i for i, l in enumerate(txt) if re.match(title_pat, l.strip())]
    res = {}
    for st in starts:
        for l in txt[st: st + 140]:
            m = re.match(r"\s*([A-Za-z’'\- /]+?)\s{2,}(.*)$", l)
            if not m: continue
            k = key(m.group(1))
            if k in KEY and KEY[k] not in res:
                v = nums(m.group(2))
                if len(v) >= ncol: res[KEY[k]] = v
    return res

t24 = cross_table(r"Table 2\.\d+: Expenditure by Major Economic Classification", 5)
t21 = cross_table(r"Table 2\.\d+: Own Source Revenue Collection", 6)

# --- health department rows, county by county
dept_starts = []
for i, l in enumerate(txt):
    m = re.match(r"\s*Table 3\.\d+: (.+?) County,? Budget Allocation and Absorption Rate by Department", l)
    if m and i > 1400:      # skip the list of tables at the front
        k = key(m.group(1))
        if k in KEY: dept_starts.append((i, KEY[k]))
health = {}
for st, c in dept_starts:
    block = []
    for l in txt[st + 1: st + 160]:
        if l.strip().startswith("Source"): break
        block.append(l)
    numeric = [j for j, l in enumerate(block) if len(nums(l)) >= 8 and not re.match(r"\s*(Total|TOTAL|Grand)", l)]
    hits = set()
    for j, l in enumerate(block):
        name_part = re.split(r"\s{2,}-?\(?\d", l, maxsplit=1)[0]
        if re.search(r"Health|Medical", name_part, re.I) and not re.search(r"COUNTY GOVERNMENTS BUDGET", l):
            if not numeric: continue
            best = min(numeric, key=lambda n: (abs(n - j), -n))   # nearest numeric line; tie -> the one below
            if abs(best - j) <= 3: hits.add(best)
    rb = db = re_ = de = 0.0
    for h in hits:
        v = nums(re.sub(r"^.*?(?=\s{2,}-?\(?\d)", "", block[h], count=1))
        if len(v) >= 6:
            rb += v[0]; db += v[1]; re_ += v[4]; de += v[5]
    health[c] = (rb, db, re_, de, len(hits))


# --- sentences in each county section: wage bill this year, last year, health-sector part
sec = []
for i, l in enumerate(txt):
    m = re.match(r"\s*3\.\d+\.?\s+County Government of (.+?)\s*$", l)
    if m and i > 1400 and key(m.group(1)) in KEY: sec.append((i, KEY[key(m.group(1))]))
def amt(x, unit): return float(x.replace(",", "")) * (1000 if unit == "billion" else 1)
sent = {}
for n, (st, c) in enumerate(sec):
    en = sec[n + 1][0] if n + 1 < len(sec) else len(txt)
    blk = "\n".join(txt[st:en])
    blk = re.sub(r"COUNTY GOVERNMENTS BUDGET IMPLEMENTATION REVIEW REPORT\s*FOR FY[^\n]*\n?\s*\d*", " ", blk)
    blk = re.sub(r"-\n\s*", "", blk); blk = re.sub(r"\s*\n\s*", " ", blk)
    a = re.search(r"expenditure on employee compensation totalled Kshs\.\s*([\d.,]+) (billion|million)", blk)
    b = re.search(r"compared to the Kshs\.\s*([\d.,]+)\s+(billion|million)\s+(?:reported|incurred|spent)", blk)
    h = re.search(r"Kshs\.\s*([\d.,]+) (billion|million) (?:was )?relate[ds] to (?:the )?Health Sector", blk, re.I)
    sent[c] = (amt(*a.groups()) if a else None, amt(*b.groups()) if b else None, amt(*h.groups()) if h else None)

rows = []
for c in COUNTIES:
    a = t24.get(c, [None] * 5); b = t21.get(c, [None] * 6); h = health.get(c, (None,) * 5)
    rows.append({"fy": fy, "county": c, "comp_employees": a[0], "o_and_m": a[1], "development": a[3], "total_exp": a[4],
                 "osr_ordinary": b[3], "fif": b[4], "osr_total": b[5],
                 "health_rec_bud": h[0], "health_dev_bud": h[1], "health_rec_exp": h[2], "health_dev_exp": h[3],
                 "health_rows_found": h[4], "comp_text": sent.get(c, (None,)*3)[0],
                 "comp_prev_text": sent.get(c, (None,)*3)[1], "health_comp_text": sent.get(c, (None,)*3)[2]})
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
ok24 = sum(r["comp_employees"] is not None for r in rows); ok21 = sum(r["fif"] is not None for r in rows)
okh = sum(bool(r["health_rows_found"]) for r in rows)
print(f"  county sections found: {len(sec)}; sentences: wage bill {sum(r['comp_text'] is not None for r in rows)}/47, "
      f"previous year {sum(r['comp_prev_text'] is not None for r in rows)}/47, health-sector part {sum(r['health_comp_text'] is not None for r in rows)}/47")
print(f"{fy}: Table 2.4 found for {ok24}/47 counties, Table 2.1 for {ok21}/47, health department rows for {okh}/47")
tot = lambda k: sum(r[k] or 0 for r in rows)
print(f"  totals (Kshs bn): compensation {tot('comp_employees')/1000:.1f}, total spending {tot('total_exp')/1000:.1f}, "
      f"FIF {tot('fif')/1000:.1f}, health recurrent spending {tot('health_rec_exp')/1000:.1f}, health recurrent budget {tot('health_rec_bud')/1000:.1f}")
for r in rows:
    if not r["health_rows_found"] or (r["health_rec_exp"] or 0) < 300 or r["comp_employees"] is None:
        print("  check:", r["county"], r["health_rows_found"], r["health_rec_bud"], r["health_rec_exp"], r["comp_employees"])
