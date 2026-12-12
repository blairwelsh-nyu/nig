"""Zambia: read the Electoral Commission's 2026 presidential results notice
(results by constituency) into a table.

Input  : text of '2026-Presidential-Election-Results-By-Constituency-FINAL.pdf'
         (Electoral Commission of Zambia, General Election Results page),
         made with `pdftotext -layout`. The PDF is not stored in this repository.
Output : usaid_withdrawal/data/derived/zambia_presidential_2026_by_constituency.csv
Run    : python3 -I scripts/05_zambia_2026_results.py <pres2026.txt>
"""
import sys, os, re, csv

src = sys.argv[1]
out = os.path.join(os.path.dirname(__file__), "..", "data", "derived",
                   "zambia_presidential_2026_by_constituency.csv")
num = lambda s: int(s.replace(",", ""))
head = re.compile(r"^\s*(\d{8})\s+(.+?)\s*\|\s*Province:\s*(.+?)\s*\|\s*District:\s*(.+?)\s*$")
cand = re.compile(r"^\s*(.+?),\s*([A-Z]+)\s+([\d,]+)\s+[\d.]+%\s+[\d.]+%\s*$")
tail = re.compile(r"^\s*([\d,]+)\s+[\d.]+%\s+([\d,]+)\s+([\d,]+)\s+[\d.]+%\s*$")

# a candidate's name sometimes wraps over three lines: "NAME," / figures / "PARTY"
wrapname = re.compile(r"^\s*[A-Z’' ]+,\s*$")
wrapnums = re.compile(r"^\s*([\d,]+)\s+[\d.]+%\s+[\d.]+%\s*$")
wrapparty = re.compile(r"^\s*([A-Z]+)\s*$")
raw = open(src, encoding="utf-8", errors="ignore").read().split("\n")
text = []
i = 0
while i < len(raw):
    if (i + 2 < len(raw) and wrapname.match(raw[i]) and wrapnums.match(raw[i + 1])
            and wrapparty.match(raw[i + 2])):
        text.append(raw[i].strip() + " " + raw[i + 2].strip() + "   " + raw[i + 1].strip()); i += 3
    else:
        text.append(raw[i]); i += 1

rows, cur = [], None
for line in text:
    m = head.match(line)
    if m:
        cur = dict(code=m.group(1), constituency=m.group(2).strip(), province=m.group(3).strip(),
                   district=m.group(4).strip(), votes={}, rejected=None, cast=None, registered=None)
        rows.append(cur); continue
    if cur is None: continue
    m = cand.match(line)
    if m and cur["cast"] is None:
        cur["votes"][m.group(2)] = cur["votes"].get(m.group(2), 0) + num(m.group(3)); continue
    m = tail.match(line)
    if m and cur["cast"] is None:
        cur["rejected"], cur["cast"], cur["registered"] = num(m.group(1)), num(m.group(2)), num(m.group(3))

parties = sorted({p for r in rows for p in r["votes"]})
bad = 0
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["constituency_code", "constituency", "province", "district", "upnd", "nrpup",
                "other", "valid", "rejected", "cast", "registered", "sums_ok"])
    for r in rows:
        valid = sum(r["votes"].values())
        ok = r["cast"] is not None and valid + r["rejected"] == r["cast"]
        bad += not ok
        up, nr = r["votes"].get("UPND", 0), r["votes"].get("NRPUP", 0)
        w.writerow([r["code"], r["constituency"], r["province"], r["district"], up, nr,
                    valid - up - nr, valid, r["rejected"], r["cast"], r["registered"], int(ok)])
print(len(rows), "constituencies;", bad, "where candidate votes plus rejected do not equal votes cast")
print("UPND", sum(r["votes"].get("UPND", 0) for r in rows), "NRPUP", sum(r["votes"].get("NRPUP", 0) for r in rows),
      "cast", sum(r["cast"] or 0 for r in rows), "registered", sum(r["registered"] or 0 for r in rows))
print("parties:", parties)
