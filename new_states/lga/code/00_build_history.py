"""Date each present-day LGA's creation from three printed lists, and attach a parent.  See lga/data/sources/.
Run from new_states/:  python -I lga/code/00_build_history.py <folder with HDX COD-AB geojson>   -> lga/data/lga_history.csv
"""
import os, re, sys, difflib, warnings; warnings.simplefilter("ignore")
import pandas as pd, geopandas as gpd
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SRC = os.path.join(HERE, "data", "sources")
def norm(s): return re.sub(r"[^a-z]", "", s.lower().replace("north", "n").replace("south", "s").replace("east", "e").replace("west", "w"))
def read(fn):
    out = {}
    for l in open(os.path.join(SRC, fn)):
        if l.startswith("#") or not l.strip(): continue
        k, v = l.split(":", 1); out[k.strip()] = [x.strip() for x in v.split(";") if x.strip()]
    return out
# ---- 1991 census list, expanded
C = {}
for st, items in read("census1991_lgas.txt").items():
    C[st] = []
    for e in items:
        m = re.match(r"([^{]+?)\s*(?:\{(.*)\})?$", e); nm, x = m.group(1), m.group(2)
        if not x or x.startswith("part"): C[st].append(nm)
        elif x.startswith("="): C[st] += x[1:].split("+")
        elif x.startswith(">"): C[st].append(x[1:])
        else: C[st] += [nm, x]
    C[st] = list(dict.fromkeys(C[st]))
print("census LGAs:", sum(len(v) for v in C.values()))
W = read("lga_waves.txt")                          # hand-coded: which census LGAs were new in 1991 / 1989, parents, aliases
ALIAS = dict(x.split("=") for x in W.get("alias", []))        # present-day name = census name
new91 = {}; new89 = {}
for k, v in W.items():
    if k.startswith("new1991 "): new91[k[8:]] = dict((x.split("<") + [""])[:2] for x in v)
    if k.startswith("new1989 "): new89[k[8:]] = dict((x.split("<") + [""])[:2] for x in v)
UNK = set(W.get("pre1989_unknown", []))
ST91 = {"Bayelsa": ["Rivers"], "Ebonyi": ["Abia", "Enugu"], "Ekiti": ["Ondo"], "Gombe": ["Bauchi"], "Nasarawa": ["Plateau"], "Zamfara": ["Sokoto"]}
a = gpd.read_file(os.path.join(sys.argv[1], "nga_admin2.geojson"))[["adm2_pcode", "adm2_name", "adm1_name", "geometry"]]
a.columns = ["pcode", "lga", "state", "geometry"]; a["state"] = a.state.replace({"Nassarawa": "Nasarawa"})
a = a[a.state != "Federal Capital Territory"].copy()
rows = []; used = set()
for r in a.itertuples():
    best = None
    for s in ST91.get(r.state, [r.state]):
        cand = {norm(c): c for c in C[s]}; key = norm(ALIAS.get(r.lga, r.lga))
        if key in cand: best = (s, cand[key]); break
    if ALIAS.get(r.lga) == "-": best = None
    rows.append((r.pcode, r.lga, r.state, best[0] if best else ST91.get(r.state, [r.state])[0], best[1] if best else ""))
    if best: used.add(best)
h = pd.DataFrame(rows, columns=["pcode", "lga", "state", "state91", "census_name"])
miss = [(s, c) for s in C for c in C[s] if (s, c) not in used]
if "-v" in sys.argv:
    for s in sorted(C):
        u = [c for (t, c) in miss if t == s]; n = h[(h.state91 == s) & (h.census_name == "")].lga.tolist()
        print(f"{s}: census not matched {u}\n     present not matched ({len(n)}) {n}")
print("census names not matched to a present LGA:", len(miss), "| present LGAs not in the census list (= created 1996):", int((h.census_name == "").sum()))
def wave(r):
    if r.census_name == "": return 1996
    if r.census_name in new91.get(r.state91, {}): return 1991
    if r.census_name in new89.get(r.state91, {}): return 1989
    return float("nan") if r.state91 in UNK else 0
h["created"] = h.apply(wave, axis=1)
def stated(r):
    p = new91.get(r.state91, {}).get(r.census_name) or new89.get(r.state91, {}).get(r.census_name) or W.get("parent1996", {})
    return p if isinstance(p, str) else ""
h["parent_stated"] = h.apply(stated, axis=1)
# ---- parent: stated in a source, else the earlier-existing LGA with the longest shared boundary (same 1991 state)
g = a.merge(h, on=["pcode", "lga", "state"]).to_crs(32632).set_index("pcode"); g["geometry"] = g.geometry.buffer(200)
name2p = {(r.state91, norm(r.census_name)): p for p, r in g.iterrows() if r.census_name}
def by_border(p):
    r = g.loc[p]; c = g[(g.state91 == r.state91) & ((g.created < r.created) | g.created.isna()) & (g.index != p)]
    if r.state == "Ebonyi" or r.state91 in ("Abia", "Enugu"): c = g[g.state91.isin(["Abia", "Enugu"]) & ((g.created < r.created) | g.created.isna()) & (g.index != p)]
    L = c.geometry.intersection(r.geometry).area
    return L.idxmax() if len(L) and L.max() > 0 else ""
par = {}; src = {}; chk = [0, 0]
for p, r in g.iterrows():
    if not (r.created > 0): continue
    b = by_border(p)
    if r.parent_stated:
        s = name2p.get((r.state91, norm(r.parent_stated)), "")
        if s:
            par[p], src[p] = s, "stated"; chk[0] += 1; chk[1] += (b == s); continue
    fw = lambda x: re.split(r"[ \-/]", x)[0].lower()
    sib = g[(g.state91 == r.state91) & ((g.created < r.created) | g.created.isna()) & (g.index != p) & (g.lga.map(fw) == fw(r.lga))]
    if len(sib) == 1: par[p], src[p] = sib.index[0], "shared name"
    else: par[p], src[p] = b, "longest shared boundary"
print(f"parents stated in a source: {chk[0]}; the boundary rule picks the same parent for {chk[1]} of them ({100*chk[1]/max(chk[0],1):.0f}%)")
h["parent"] = h.pcode.map(par); h["parent_basis"] = h.pcode.map(src)
h["parent_name"] = h.parent.map(g.lga.to_dict())
print(h.parent_basis.value_counts().to_dict()); print(h.created.value_counts(dropna=False).sort_index().to_dict())
h.drop(columns=["parent_stated"]).to_csv(os.path.join(HERE, "data", "lga_history.csv"), index=False)
