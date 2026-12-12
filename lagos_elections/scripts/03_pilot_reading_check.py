"""Reading pilot: how well can result sheets be read by machine? Scores two independent readings.

Input: a folder (outside the repository) holding coded/A_batch_*.csv and coded/B_batch_*.csv, the two
readings of the same sheets made under reading_instructions.md, and batches/batch_*.txt with the sheet
names. Only totals and rates are written here; the readings themselves stay outside the repository.

Checks fixed before the readings were seen:
  format      30 columns, one row per sheet, names as listed
  code        unit code read from the sheet equals the code the portal filed it under
  internal    party rows sum to the table total; table total equals box #7 (total valid votes);
              issued minus unused equals used (#8); used equals spoiled + rejected + valid;
              accredited at least valid + rejected; registered at least accredited
  agreement   reader A and reader B give the same number, field by field
  settled     both readers agree on every party row and the total, and the rows sum to the total
Usage: python -I 03_pilot_reading_check.py <pilot folder> [party rows on the form, default 15]
       [output file name, default pilot_reading_check.txt] [title line]
The last three were added on 12 Dec 2026 so that the 2023 Lagos forms (16 and 18 party rows) can be
scored by the same checks. Writes output/<output file name>.
"""
import csv, glob, io, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
D = sys.argv[1]
NROWS = int(sys.argv[2]) if len(sys.argv) > 2 else 15
OUTNAME = sys.argv[3] if len(sys.argv) > 3 else "pilot_reading_check.txt"
TITLE = sys.argv[4] if len(sys.argv) > 4 else "READING PILOT: OSUN GOVERNORSHIP ELECTION, 15 AUGUST 2026"
COLS = ["name", "code", "registered", "accredited", "issued", "unused", "spoiled", "rejected", "valid_box", "used"] + \
       [f"v{i}" for i in range(1, NROWS + 1)] + ["total_table", "words", "altered", "legible", "note"]
BOX = ["registered", "accredited", "issued", "unused", "spoiled", "rejected", "valid_box", "used"]
V = [f"v{i}" for i in range(1, NROWS + 1)]
out = io.StringIO()
def P(*a): print(*a); print(*a, file=out)

names = []
for f in sorted(glob.glob(os.path.join(D, "batches", "batch_*.txt"))):
    names += open(f).read().split()

def load(reader):
    rows, bad = {}, []
    for f in sorted(glob.glob(os.path.join(D, "coded", f"{reader}_batch_*.csv"))):
        rd = list(csv.reader(open(f, newline="", encoding="utf-8", errors="replace")))
        for r in rd[1:]:
            if len(r) != len(COLS):
                bad.append((os.path.basename(f), r[0] if r else "", len(r))); continue
            rows[r[0].strip()] = dict(zip(COLS, [x.strip() for x in r]))
    return rows, bad

def num(x):
    x = (x or "").replace(",", "").strip()
    return int(x) if x.isdigit() else None

def pct(a, b): return f"{a} of {b} ({100*a/b:.0f}%)" if b else "none"

R = {}
P(TITLE)
P(f"Sheets in the sample: {len(names)} (random units in 15 random wards; photographs from INEC's portal)\n")
for rd in ("A", "B"):
    rows, bad = load(rd); R[rd] = rows
    got = [n for n in names if n in rows]
    P(f"Reader {rd}: rows returned for {pct(len(got), len(names))}; rows with the wrong number of columns: {len(bad)}")
    if bad: P("   ", bad[:5])
    x = [rows[n] for n in got]
    nf = sum(1 for r in x if r['code'].upper() == 'NOTEC8A')
    if nf: P(f"  photographs the reader said are not a result sheet: {nf}")
    P(f"  unit code on the sheet matches the portal's filing: {pct(sum(1 for r in x if r['code'] == r['name']), len(x))}")
    P(f"  a count marked unreadable (?): {pct(sum(1 for r in x if any(r[c] == '?' for c in BOX + V + ['total_table'])), len(x))}")
    P(f"  legibility 1 / 2 / 3: {sum(r['legible']=='1' for r in x)} / {sum(r['legible']=='2' for r in x)} / {sum(r['legible']=='3' for r in x)}"
      f"; sheets with a visible alteration: {pct(sum(r['altered']=='Y' for r in x), len(x))}; words disagree with figures: {sum(r['words']=='N' for r in x)}")
    def chk(test):
        k = [t for t in (test(r) for r in x) if t is not None]
        return pct(sum(k), len(k))
    def t_sum(r):
        v = [num(r[c]) if r[c] != "" else 0 for c in V]; t = num(r["total_table"])
        return None if t is None or any(a is None for a in v) else sum(v) == t
    def t_box(r):
        a, b = num(r["total_table"]), num(r["valid_box"]); return None if a is None or b is None else a == b
    def t_used(r):
        i, u, d = num(r["issued"]), num(r["unused"]), num(r["used"]); return None if None in (i, u, d) else i - u == d
    def t_used2(r):
        s, j, v, d = num(r["spoiled"]), num(r["rejected"]), num(r["valid_box"]), num(r["used"]); return None if None in (s, j, v, d) else s + j + v == d
    def t_acc(r):
        a, v, j = num(r["accredited"]), num(r["valid_box"]), num(r["rejected"]); return None if None in (a, v, j) else a >= v + j
    def t_reg(r):
        g, a = num(r["registered"]), num(r["accredited"]); return None if None in (g, a) else g >= a
    P(f"  party rows sum to the table total: {chk(t_sum)}")
    P(f"  table total equals box #7: {chk(t_box)}")
    P(f"  issued minus unused equals used: {chk(t_used)}")
    P(f"  spoiled + rejected + valid equals used: {chk(t_used2)}")
    P(f"  accredited at least valid + rejected: {chk(t_acc)};  registered at least accredited: {chk(t_reg)}\n")

both = [n for n in names if n in R["A"] and n in R["B"]]
P(f"Agreement between the two readers ({len(both)} sheets read by both)")
for c in ["code"] + BOX + ["total_table"]:
    P(f"  {c:12s} {pct(sum(R['A'][n][c] == R['B'][n][c] for n in both), len(both))}")
cells = [(n, c) for n in both for c in V]
same = sum((num(R['A'][n][c]) or 0) == (num(R['B'][n][c]) or 0) for n, c in cells)
P(f"  party rows   {pct(same, len(cells))} of single rows; all party rows of a sheet: "
  f"{pct(sum(all((num(R['A'][n][c]) or 0) == (num(R['B'][n][c]) or 0) for c in V) for n in both), len(both))}")

def settled(n):
    a, b = R["A"][n], R["B"][n]
    va = [num(a[c]) or 0 for c in V]; vb = [num(b[c]) or 0 for c in V]
    return va == vb and num(a["total_table"]) is not None and a["total_table"] == b["total_table"] and sum(va) == num(a["total_table"])
st = [n for n in both if settled(n)]
P(f"\nSettled without a person (readers agree on every party row and the total, and rows sum to it): {pct(len(st), len(both))}")
tn = [n for n in both if all(R['A'][n][c] == R['B'][n][c] and num(R['A'][n][c]) is not None for c in ("registered", "accredited", "valid_box", "rejected"))]
P(f"Turnout inputs agreed (registered, accredited, valid, rejected): {pct(len(tn), len(both))}")
if tn:
    t = sorted(100 * (num(R['A'][n]['valid_box']) + num(R['A'][n]['rejected'])) / num(R['A'][n]['registered']) for n in tn if num(R['A'][n]['registered']))
    P(f"  on those sheets, votes cast as a share of registered voters: median {t[len(t)//2]:.0f}%, range {t[0]:.0f}% to {t[-1]:.0f}%")
    acc = sum(num(R['A'][n]['accredited']) == num(R['A'][n]['valid_box']) + num(R['A'][n]['rejected']) for n in tn)
    P(f"  accredited voters equal votes cast exactly on {pct(acc, len(tn))}")
dis = [n for n in both if not settled(n)]
P(f"\nSheets a person would need to look at: {len(dis)}")

# ---- Added after seeing the first results (12 Dec 2026); the figures above are unchanged ----
P("\nAdded after seeing the first results")
def why(n):
    a, b = R["A"][n], R["B"][n]
    va = [num(a[c]) or 0 for c in V]; vb = [num(b[c]) or 0 for c in V]
    if va != vb: return "readers differ on a party row"
    if a["total_table"] != b["total_table"]: return "readers differ on the table total"
    if num(a["total_table"]) is None: return "table total left blank or unreadable (both readers)"
    return "rows do not sum to the written total (both readers agree on what is written)"
wc = {}
for n in dis: wc[why(n)] = wc.get(why(n), 0) + 1
P("Why the unsettled sheets were unsettled:")
for k, v in sorted(wc.items(), key=lambda x: -x[1]): P(f"  {v:3d}  {k}")
def settled2(n):
    a, b = R["A"][n], R["B"][n]
    va = [num(a[c]) or 0 for c in V]; vb = [num(b[c]) or 0 for c in V]
    if va != vb: return False
    tot = a["total_table"] == b["total_table"] and num(a["total_table"]) == sum(va)
    box = a["valid_box"] == b["valid_box"] and num(a["valid_box"]) == sum(va)
    return tot or box
st2 = [n for n in both if settled2(n)]
P(f"Looser rule (readers agree on every party row, and the rows sum to the table total or to box #7, "
  f"whichever both readers agree on): {pct(len(st2), len(both))}")
P(f"  sheets a person would need to look at under the looser rule: {len(both) - len(st2)}")
if tn:
    import statistics as S
    tv = {n: 100 * (num(R['A'][n]['valid_box']) + num(R['A'][n]['rejected'])) / num(R['A'][n]['registered']) for n in tn if num(R['A'][n]['registered'])}
    wards = {}
    for n, v in tv.items(): wards.setdefault("-".join(R['A'][n]['code'].split("-")[:3]), []).append(v)
    dev = [v - S.mean(vs) for vs in wards.values() if len(vs) > 1 for v in vs]
    P(f"Spread of votes cast as a share of registered ({len(tv)} sheets, {len(wards)} wards): "
      f"standard deviation {S.pstdev(tv.values()):.1f} points overall, {S.pstdev(dev):.1f} points within wards")
    reg = sorted(num(R['A'][n]['registered']) for n in tv)
    P(f"Registered voters per unit: median {reg[len(reg)//2]}, range {reg[0]} to {reg[-1]}")
os.makedirs(os.path.join(PROJ, "output"), exist_ok=True)
open(os.path.join(PROJ, "output", OUTNAME), "w").write(out.getvalue())
open(os.path.join(D, "unsettled.txt"), "w").write("\n".join(dis) + "\n")
