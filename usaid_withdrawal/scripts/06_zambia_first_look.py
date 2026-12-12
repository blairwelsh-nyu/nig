"""Zambia: did the president's vote move differently between 2021 and 2026 in
provinces where the US HIV programme was run by USAID (closed in 2025) and
provinces where it was run by CDC (kept going)?

Inputs : (1) 'tabular' folder of the Zambia Electoral Geospatial Dataset
             (Zenodo, doi 10.5281/zenodo.21709654, CC BY 4.0): presidential
             results by constituency 2016 and 2021, voter register 2021
         (2) constituency boundary file from the same dataset
             (constituencies_2016_2021.geojson)
         (3) data/derived/zambia_presidential_2026_by_constituency.csv (script 05)
Outputs: data/derived/zambia_district_panel.csv, output/zambia_first_look.txt
Run    : python3 -I scripts/06_zambia_first_look.py <tabular dir> <geojson>

The province split is confirmed by USAID's own project fact sheets: SAFE
(Central, Copperbelt, North-Western) and Action HIV (Luapula, Muchinga,
Northern). The other four provinces were CDC's. A press summary of the NBER
paper on deaths describes it the other way round; the fact sheets are followed.
Unit of comparison is the district (116), because 70 new constituencies were
created for 2026 and results are published by constituency only.
"""
import sys, os, re
import pandas as pd, numpy as np, geopandas as gpd

tab, gj = sys.argv[1], sys.argv[2]
here = os.path.dirname(__file__)
out_txt = os.path.join(here, "..", "output", "zambia_first_look.txt")
out_csv = os.path.join(here, "..", "data", "derived", "zambia_district_panel.csv")

CDC = {"LUSAKA", "EASTERN", "SOUTHERN", "WESTERN"}
USAID = {"CENTRAL", "COPPERBELT", "LUAPULA", "MUCHINGA", "NORTH-WESTERN", "NORTHERN"}
def key(s):
    s = re.sub(r"[^A-Z]", "", str(s).upper())
    return {"SHIWANGANDU": "SHIWANGANDU", "SHIWANGANDU": "SHIWANGANDU"}.get(s, s)
def prov(p):
    return str(p).upper().strip().replace("NORTH WESTERN", "NORTH-WESTERN").replace("NORTHWESTERN", "NORTH-WESTERN")

lines = []
def P(s=""):
    lines.append(s); print(s)

reg = pd.read_csv(os.path.join(tab, "voter_register_2021.csv"), sep="|", dtype=str)
reg["ck"], reg["dk"], reg["province"] = reg["constituency_name"].map(key), reg["district_name"].map(key), reg["province_name"].map(prov)
c2d = reg.drop_duplicates("ck").set_index("ck")[["dk", "district_name", "province"]]

panel = {}
for yr in (2016, 2021):
    d = pd.read_csv(os.path.join(tab, f"presidential_results_{yr}.csv"), sep="|", dtype=str)
    for c in ("votes", "total_votes_cast", "total_registered_voters"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # five Lusaka constituencies in the 2021 file have votes cast and registered voters run
    # together (e.g. cast 75985108, registered 729 for 75,985 and 108,729); pull them apart
    glued = d["total_votes_cast"] > 5_000_000
    fixed = d.loc[glued, "constituency_name"].nunique()
    cs = d.loc[glued, "total_votes_cast"].astype("int64").astype(str)
    rs = d.loc[glued, "total_registered_voters"].astype("int64").astype(str).str.zfill(3)
    d.loc[glued, "total_registered_voters"] = (cs.str[-3:] + rs).astype(float)
    d.loc[glued, "total_votes_cast"] = cs.str[:-3].astype(float)
    d["ck"] = d["constituency_name"].map(key)
    d = d.join(c2d, on="ck")
    if fixed: P(f"{yr}: repaired run-together turnout figures in {fixed} constituencies")
    P(f"{yr}: {d['ck'].nunique()} constituencies, {d.loc[d['dk'].isna(), 'ck'].nunique()} not matched to a district")
    g = d.groupby("dk")
    one = d.drop_duplicates(["dk", "ck"]).groupby("dk")
    panel[yr] = pd.DataFrame({"valid": g["votes"].sum(),
                              "upnd": d[d["party_name"] == "UPND"].groupby("dk")["votes"].sum(),
                              "cast": one["total_votes_cast"].sum(), "registered": one["total_registered_voters"].sum()})
r26 = pd.read_csv(os.path.join(here, "..", "data", "derived", "zambia_presidential_2026_by_constituency.csv"), dtype=str)
for c in ("upnd", "nrpup", "valid", "cast", "registered"):
    r26[c] = pd.to_numeric(r26[c])
r26["dk"], r26["province"] = r26["district"].map(key), r26["province"].map(prov)
panel[2026] = r26.groupby("dk")[["valid", "upnd", "cast", "registered"]].sum()
P(f"2026: {len(r26)} constituencies in {r26['dk'].nunique()} districts")

d21 = reg.drop_duplicates("dk").set_index("dk")[["district_name", "province"]]
d26 = r26.drop_duplicates("dk").set_index("dk")[["district", "province"]]
only21, only26 = sorted(set(panel[2021].index) - set(d26.index)), sorted(set(d26.index) - set(panel[2021].index))
P(f"districts in 2021 file not in 2026 file: {only21}")
P(f"districts in 2026 file not in 2021 file: {only26}")

df = d26.rename(columns={"district": "district_name"}).copy()
for yr in (2016, 2021, 2026):
    p = panel[yr]
    df[f"upnd_{yr}"] = 100 * p["upnd"] / p["valid"]
    df[f"turnout_{yr}"] = 100 * p["cast"] / p["registered"]
    df[f"valid_{yr}"] = p["valid"]; df[f"upndv_{yr}"] = p["upnd"]
    df[f"cast_{yr}"] = p["cast"]; df[f"reg_{yr}"] = p["registered"]
df["agency"] = ["CDC" if p in CDC else "USAID" if p in USAID else "?" for p in df["province"]]
df["d_post"] = df["upnd_2026"] - df["upnd_2021"]
df["d_pre"] = df["upnd_2021"] - df["upnd_2016"]
df["dt_post"] = df["turnout_2026"] - df["turnout_2021"]
df["dt_pre"] = df["turnout_2021"] - df["turnout_2016"]

# districts that touch a district of the other agency group
g = gpd.read_file(gj)
g["dk"] = g["ConstName1"].map(key).map(c2d["dk"])
g.loc[g["dk"].isna(), "dk"] = g.loc[g["dk"].isna(), "DistName1"].map(key)
g["geometry"] = g.geometry.buffer(0)
dd = g.dissolve("dk").to_crs(32735)
dd["agency"] = df["agency"].reindex(dd.index)
P(f"boundary file: {len(g)} constituencies, {len(dd)} districts; not matched to the results: "
  f"{sorted(dd.index[dd['agency'].isna()])}; districts with no shape: {sorted(set(df.index) - set(dd.index))}")
chk = reg.drop_duplicates("dk").set_index("dk")["province"]
moved = [(df.at[k, "district_name"], chk[k], df.at[k, "province"]) for k in df.index if chk.get(k) != df.at[k, "province"]]
P(f"districts whose province differs between the 2021 register and the 2026 notice: {moved}")
buf = dd.geometry.buffer(1000)
border = {}
for a in dd.index:
    if pd.isna(dd.at[a, "agency"]): continue
    nb = dd.index[buf.intersects(buf[a]) & (dd["agency"] != dd.at[a, "agency"]) & dd["agency"].notna()]
    border[a] = ";".join(sorted(df["province"].reindex(nb).dropna().unique()))
df["border_with"] = pd.Series(border).reindex(df.index).fillna("")
df["on_border"] = (df["border_with"] != "").astype(int)

keep = ["district_name", "province", "agency", "on_border", "border_with"] + \
       [f"{v}_{y}" for y in (2016, 2021, 2026) for v in ("upnd", "turnout")] + ["d_pre", "d_post", "dt_pre", "dt_post"]
df[keep].round(2).sort_values(["province", "district_name"]).to_csv(out_csv, index=False)

P()
P("A. Provinces: Hichilema (UPND) share of valid votes, per cent")
pt = df.groupby(["agency", "province"]).apply(lambda x: pd.Series({
    "districts": len(x),
    **{str(y): 100 * x[f"upndv_{y}"].sum() / x[f"valid_{y}"].sum() for y in (2016, 2021, 2026)},
    **{f"turnout {y}": 100 * x[f"cast_{y}"].sum() / x[f"reg_{y}"].sum() for y in (2016, 2021, 2026)}}))
pt["21 to 26"] = pt["2026"] - pt["2021"]
P(pt.round(1).to_string())
P()
def grp(x, lab):
    s = {y: 100 * x[f"upndv_{y}"].sum() / x[f"valid_{y}"].sum() for y in (2016, 2021, 2026)}
    t = {y: 100 * x[f"cast_{y}"].sum() / x[f"reg_{y}"].sum() for y in (2016, 2021, 2026)}
    P(f"  {lab:28s} n={len(x):3d}  share {s[2016]:5.1f} {s[2021]:5.1f} {s[2026]:5.1f}  "
      f"change {s[2021]-s[2016]:+5.1f} then {s[2026]-s[2021]:+5.1f} | turnout {t[2016]:4.1f} {t[2021]:4.1f} {t[2026]:4.1f} | "
      f"district mean change {x['d_pre'].mean():+5.1f} then {x['d_post'].mean():+5.1f} (median {x['d_post'].median():+5.1f})")
    return s, t
P("B. Agency groups (pooled votes; 2016, 2021, 2026)")
for ag in ("CDC", "USAID"):
    grp(df[df["agency"] == ag], f"{ag} provinces, all districts")
P()
P("C. Districts that touch a district of the other group")
for ag in ("CDC", "USAID"):
    grp(df[(df["agency"] == ag) & (df["on_border"] == 1)], f"{ag} side of a border")
P()
P("D. By stretch of border (district means of the change in share, 2016-21 then 2021-26)")
segs = [("Central | Lusaka", {"CENTRAL"}, {"LUSAKA"}), ("Central | Southern", {"CENTRAL"}, {"SOUTHERN"}),
        ("Central + North-Western | Western", {"CENTRAL", "NORTH-WESTERN"}, {"WESTERN"}),
        ("Central + Muchinga | Eastern", {"CENTRAL", "MUCHINGA"}, {"EASTERN"})]
for lab, us, cd in segs:
    a = df[df["province"].isin(us) & df["border_with"].apply(lambda s: bool(set(s.split(";")) & cd))]
    b = df[df["province"].isin(cd) & df["border_with"].apply(lambda s: bool(set(s.split(";")) & us))]
    P(f"  {lab:34s} USAID side n={len(a):2d}: {a['d_pre'].mean():+5.1f} then {a['d_post'].mean():+5.1f} (level 2021 {a['upnd_2021'].mean():4.1f}) | "
      f"CDC side n={len(b):2d}: {b['d_pre'].mean():+5.1f} then {b['d_post'].mean():+5.1f} (level 2021 {b['upnd_2021'].mean():4.1f})")
P()
P("E. Regressions on districts (ordinary least squares; coefficient on USAID province, points of vote share)")
def ols(y, X):
    X = np.column_stack([np.ones(len(y))] + X); b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b; XtX = np.linalg.inv(X.T @ X)
    V = XtX @ (X.T * e**2) @ X @ XtX * len(y) / (len(y) - X.shape[1])   # robust, not clustered
    return b[1], np.sqrt(V[1, 1])
movedk = {k for k in df.index if chk.get(k) != df.at[k, "province"]}
for lab, s in (("all districts", df[df["agency"] != "?"]), ("border districts", df[(df["on_border"] == 1)]),
               ("all, less 3 moved", df[~df.index.isin(movedk)]),
               ("border, less moved", df[(df["on_border"] == 1) & ~df.index.isin(movedk)])):
    s = s.dropna(subset=["d_post", "d_pre"]); u = (s["agency"] == "USAID").astype(float).values
    for name, y, X in (("change 2021-26", s["d_post"].values, [u]),
                       ("change 2016-21 (placebo)", s["d_pre"].values, [u]),
                       ("change 2021-26, holding 2021 level", s["d_post"].values, [u, s["upnd_2021"].values]),
                       ("turnout change 2021-26", s["dt_post"].values, [u]),
                       ("turnout change 2016-21 (placebo)", s["dt_pre"].values, [u])):
        b, se = ols(y, X)
        P(f"  {lab:18s} n={len(s):3d}  {name:36s} {b:+6.2f} (s.e. {se:4.2f})")
P("  Standard errors treat districts as independent. The agency split is by province (10 provinces),")
P("  so the true uncertainty is much larger than these figures suggest.")
open(out_txt, "w").write("\n".join(lines) + "\n")
