"""Turn the FUDECO "List of grazing reserves in Nigeria" PDF into a table and try to place each reserve.

Usage: python -I 02_grazing_list.py <work dir> <repo root>
Input: <work>/grazing/fudeco.pdf, from https://fudeco-ngo.org/wp-content/uploads/2024/07/Grazing-reserves-in-Nigeria.pdf
(downloaded 13 Dec 2026). The list gives name, LGA, state, size and gazetted / not gazetted; no coordinates, no years.
Placing: the reserve name (and its parts, split on / - and spaces of two words) is looked up among OpenStreetMap
place names in the same state; a match inside the stated LGA (GADM) is "lga_match", a unique match elsewhere in the
state is "state_unique". Nothing is placed by guesswork. Writes data/grazing_reserves_fudeco.csv.
"""
import os, sys, re, difflib
import pandas as pd, numpy as np, geopandas as gpd, shapely, pypdf
import pyarrow.parquet as pq
W, ROOT = sys.argv[1:3]
STATES = ["Adamawa", "Bauchi", "Benue", "Borno", "Gombe", "Jigawa", "Kaduna", "Kano", "Katsina", "Kebbi", "Kogi", "Kwara", "Nasarawa", "Niger",
          "Plateau", "Sokoto", "Taraba", "Yobe", "Zamfara", "FCT", "Oyo", "Ogun"]
text = "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(os.path.join(W, "grazing", "fudeco.pdf")).pages)
lines = [re.sub(r"\s+", " ", l).strip() for l in text.split("\n")]
# join wrapped rows: a row starts with a number; continuation lines follow until the next number or a heading
rows, cur, state_head = [], None, None
for l in lines:
    h = re.match(r"^([A-Z ]+?) +(STATE )?GRAZING RESERVES", l)
    if h:
        if cur: rows.append(cur); cur = None
        state_head = h.group(1).title().replace("Fct", "FCT").replace("Borno Tate", "Borno"); continue
    if re.match(r"^(S/|NO\b|NAME OF|RESERVE|LOCAL GOVT|AREA$|STATE SIZE|GAZETTED/|NOT GAZETTED$|REMARKS|LIST OF)", l) or not l:
        continue
    if re.match(r"^\d+\.? ", l):
        if cur: rows.append(cur)
        cur = [state_head, l]
    elif cur:
        cur[1] += " " + l
if cur: rows.append(cur)
out = []
for head, l in rows:
    m = re.match(r"^(\d+)\.? (.*)$", l); n, rest = int(m.group(1)), m.group(2)
    sm = None
    for s in STATES:
        for k in re.finditer(r"\b%s\b" % s, rest):
            sm = (s, k.start(), k.end())
    if sm is None or sm[0].lower() != (head or "").lower():
        k = None
        for k in re.finditer(r"\b%s\b" % re.escape(head or "@@"), rest, flags=re.I): pass
        if k: sm = (head, k.start(), k.end())
    if sm is None:
        out.append(dict(state=head, n=n, name_lga=rest, size_ha="", status="", remarks="", raw=l)); continue
    before, after = rest[:sm[1]].strip(), rest[sm[2]:].strip()
    st = re.search(r"(Not Gazetted|Gazetted)", after, flags=re.I)
    status = st.group(1).title() if st else ""
    size = re.match(r"^([\d,./]+)", after); size = size.group(1) if size else ""
    remarks = after[st.end():].strip() if st else ""
    out.append(dict(state=head, n=n, name_lga=before, size_ha=size, status=status, remarks=remarks, raw=l))
g = pd.DataFrame(out)

a2 = gpd.read_file("zip://" + os.path.join(W, "adm", "gadm41_NGA_2.json.zip"))
a2["state"] = a2["NAME_1"].replace({"FederalCapitalTerritory": "FCT"})
def norm(s): return re.sub(r"[^a-z]", "", str(s).lower())
def split_lga(row):
    toks = row["name_lga"].split(); lg = a2.loc[a2["state"] == row["state"], "NAME_2"].tolist()
    best = (0, len(toks) - 1 if len(toks) > 1 else len(toks), "")
    for k in (1, 2, 3):
        if len(toks) > k:
            cand = " ".join(toks[-k:]); c = norm(cand)
            for x in lg:
                r = difflib.SequenceMatcher(None, c, norm(x)).ratio()
                if r > best[0]: best = (r, len(toks) - k, x)
    name = " ".join(toks[:best[1]]) or row["name_lga"]; lga_txt = " ".join(toks[best[1]:])
    return pd.Series(dict(name=name, lga_as_written=lga_txt, lga_gadm=best[2] if best[0] >= 0.75 else "", lga_match_score=round(best[0], 2)))
g = pd.concat([g, g.apply(split_lga, axis=1)], axis=1)
g["size_ha_num"] = pd.to_numeric(g["size_ha"].str.replace(",", "").str.replace("/", "."), errors="coerce")

pl = pq.read_table(os.path.join(W, "osm", "populated_places.parquet"), columns=["name", "place", "geom"]).to_pandas().dropna(subset=["name"])
pg = gpd.GeoDataFrame(pl[["name", "place"]], geometry=shapely.from_wkb(pl["geom"].values), crs=4326)
pg["geometry"] = pg.geometry.representative_point()
pg = gpd.sjoin(pg, a2[["state", "NAME_2", "geometry"]], how="inner", predicate="within")
pg["key"] = pg["name"].map(norm)
def place(row):
    keys = [norm(row["name"])] + [norm(x) for x in re.split(r"[/\-()]", row["name"]) if len(norm(x)) >= 4]
    cand = pg[(pg["state"] == row["state"]) & pg["key"].isin(keys)]
    inl = cand[cand["NAME_2"] == row["lga_gadm"]] if row["lga_gadm"] else cand.iloc[:0]
    if len(inl):
        p = inl.iloc[0]; return pd.Series(dict(lat=round(p.geometry.y, 4), lon=round(p.geometry.x, 4), placed="lga_match", osm_name=p["name"], n_candidates=len(cand)))
    if len(cand) == 1:
        p = cand.iloc[0]; return pd.Series(dict(lat=round(p.geometry.y, 4), lon=round(p.geometry.x, 4), placed="state_unique", osm_name=p["name"], n_candidates=1))
    return pd.Series(dict(lat=np.nan, lon=np.nan, placed="", osm_name="", n_candidates=len(cand)))
g = pd.concat([g, g.apply(place, axis=1)], axis=1)
cols = ["state", "n", "name", "lga_as_written", "lga_gadm", "size_ha", "size_ha_num", "status", "remarks", "lat", "lon", "placed", "osm_name", "n_candidates", "raw"]
g[cols].to_csv(os.path.join(ROOT, "reserves_sanctuaries", "data", "grazing_reserves_fudeco.csv"), index=False)
print("rows", len(g), "| status", g["status"].replace("", "blank").value_counts().to_dict())
t = g.assign(gaz=g["status"].eq("Gazetted"), notgaz=g["status"].eq("Not Gazetted"), has_lga=g["lga_gadm"].ne(""), placed_=g["placed"].ne(""))
print(t.groupby("state")[["gaz", "notgaz", "has_lga", "placed_"]].sum().assign(rows=t.groupby("state").size()).to_string())
print("placed by status:", t.groupby("status")["placed_"].agg(["sum", "size"]).to_dict())
