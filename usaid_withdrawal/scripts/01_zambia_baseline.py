"""Zambia: did the USAID-run and CDC-run provinces already vote differently
before the January 2025 aid freeze?

Input  : folder holding the 'tabular' files of the Zambia Electoral Geospatial
         Dataset (Zenodo, doi 10.5281/zenodo.21709654, CC BY 4.0). Not stored
         in this repository.
Output : usaid_withdrawal/output/zambia_baseline.txt
Run    : python3 -I scripts/01_zambia_baseline.py <tabular dir>

The split of provinces between the two US agencies is taken from a 2022
scoping report (Evidence Action) found by web search. It has not been checked
against a PEPFAR planning document.
"""
import sys, os
import pandas as pd

tab = sys.argv[1]
out = os.path.join(os.path.dirname(__file__), "..", "output", "zambia_baseline.txt")

CDC = {"LUSAKA", "EASTERN", "SOUTHERN", "WESTERN"}
USAID = {"CENTRAL", "COPPERBELT", "LUAPULA", "MUCHINGA", "NORTH-WESTERN", "NORTHERN"}

def norm(p):
    p = p.upper().strip().replace("NORTH WESTERN", "NORTH-WESTERN").replace("NORTHWESTERN", "NORTH-WESTERN")
    return p

reg21 = pd.read_csv(os.path.join(tab, "voter_register_2021.csv"), sep="|", dtype=str)
reg26 = pd.read_csv(os.path.join(tab, "voter_register_2026.csv"), sep="|", dtype=str)
for r in (reg21, reg26):
    r["province"] = r["province_name"].map(norm)
    r["total_voters"] = pd.to_numeric(r["total_voters"], errors="coerce")
c2p = (reg21.assign(c=reg21["constituency_name"].str.upper().str.strip())
       .drop_duplicates("c").set_index("c")["province"])

lines = []
def P(s=""):
    lines.append(s); print(s)

P("Zambia: baseline voting in USAID-run and CDC-run provinces")
P("CDC provinces  : " + ", ".join(sorted(CDC)))
P("USAID provinces: " + ", ".join(sorted(USAID)))
P()
res = {}
for yr in (2016, 2021):
    d = pd.read_csv(os.path.join(tab, f"presidential_results_{yr}.csv"), sep="|", dtype=str)
    d["votes"] = pd.to_numeric(d["votes"], errors="coerce")
    d["c"] = d["constituency_name"].str.upper().str.strip()
    d["province"] = d["c"].map(c2p)
    miss = d.loc[d["province"].isna(), "c"].nunique()
    P(f"{yr}: {d['c'].nunique()} constituencies, {miss} not matched to a province by name")
    d = d.dropna(subset=["province"])
    tot = d.groupby("province")["votes"].sum()
    up = d[d["party_name"] == "UPND"].groupby("province")["votes"].sum()
    res[yr] = pd.DataFrame({"valid": tot, "upnd": up})
    res[yr]["share"] = 100 * res[yr]["upnd"] / res[yr]["valid"]

t = pd.DataFrame({"upnd_2016": res[2016]["share"], "upnd_2021": res[2021]["share"]})
t["change"] = t["upnd_2021"] - t["upnd_2016"]
t["agency"] = ["CDC" if p in CDC else "USAID" if p in USAID else "?" for p in t.index]
t["stations_2026"] = reg26.groupby("province").size()
t["registered_2026"] = reg26.groupby("province")["total_voters"].sum()
P()
P("UPND (Hichilema) share of valid presidential votes, per cent, by province")
P(t.sort_values(["agency", "upnd_2021"]).round(1).to_string())
P()
for ag, grp in (("CDC", CDC), ("USAID", USAID)):
    r = {}
    for yr in (2016, 2021):
        x = res[yr].loc[[p for p in res[yr].index if p in grp]]
        r[yr] = 100 * x["upnd"].sum() / x["valid"].sum()
    st = t.loc[t["agency"] == ag]
    P(f"{ag:5s}: UPND {r[2016]:.1f}% in 2016, {r[2021]:.1f}% in 2021 (change {r[2021]-r[2016]:+.1f}); "
      f"{int(st['stations_2026'].sum()):,} polling stations and {int(st['registered_2026'].sum()):,} registered voters in 2026")
open(out, "w").write("\n".join(lines) + "\n")
