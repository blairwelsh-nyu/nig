"""
Summary numbers for the stop report after tasks 1-2.

Adds to each parent corridor the dominant OSM road class along its seed route
(share of route length on motorway/trunk, primary, secondary, tertiary), so the
decision point ('usable only on major highways') can be costed in events.

Inputs : data/derived/parent_corridors.geojson, event_corridors.csv,
         osm_core_roads.parquet
Outputs: data/derived/parent_corridors_roadclass.csv
         output/summary_tasks1_2.txt
"""
import json
import os

import numpy as np
import pandas as pd
import shapely
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output")
KX, KY = 111.32 * np.cos(np.radians(9.0)), 110.57
GROUP = {"motorway": "trunk", "motorway_link": "trunk", "trunk": "trunk", "trunk_link": "trunk",
         "primary": "primary", "primary_link": "primary", "secondary": "secondary",
         "secondary_link": "secondary", "tertiary": "tertiary", "tertiary_link": "tertiary"}


def main():
    roads = pd.read_parquet(os.path.join(DER, "osm_core_roads.parquet"))
    g = shapely.from_wkb(roads.geom.values)
    # densify so that nearest-vertex lookups find the right way
    g = shapely.segmentize(g, 0.002)
    c, idx = shapely.get_coordinates(g, return_index=True)
    cls = roads.highway.map(GROUP).values[idx]
    tree = cKDTree(np.c_[c[:, 0] * KX, c[:, 1] * KY])
    rank = {"trunk": 0, "primary": 1, "secondary": 2, "tertiary": 3}

    geo = json.load(open(os.path.join(DER, "parent_corridors.geojson")))
    rows = []
    for f in geo["features"]:
        line = shapely.LineString(f["geometry"]["coordinates"])
        pts = shapely.get_coordinates(shapely.segmentize(line, 0.005))
        hits = tree.query_ball_point(np.c_[pts[:, 0] * KX, pts[:, 1] * KY], r=0.05)
        best = [min((cls[j] for j in h), key=rank.get) if h else "none" for h in hits]
        s = pd.Series(best).value_counts(normalize=True)
        r = {"parent_id": f["properties"]["parent_id"]}
        for k in ["trunk", "primary", "secondary", "tertiary", "none"]:
            r[f"share_{k}"] = float(s.get(k, 0))
        r["major_share"] = r["share_trunk"] + r["share_primary"]
        rows.append(r)
    rc = pd.DataFrame(rows)
    P = pd.read_csv(os.path.join(DER, "parent_corridors.csv")).merge(rc, on="parent_id")
    P["class"] = np.where(P.major_share >= 0.7, "trunk/primary", np.where(P.share_trunk + P.share_primary + P.share_secondary >= 0.7, "mostly secondary", "minor"))
    P.to_csv(os.path.join(DER, "parent_corridors_roadclass.csv"), index=False)

    E = pd.read_csv(os.path.join(DER, "event_corridors.csv"))
    E = E.merge(P[["parent_id", "n_events", "class"]], on="parent_id", how="left")
    E["since2019"] = E.year >= 2019
    L = []
    p = L.append
    tot = len(E)
    p(f"All road events (ACLED + Nigeria Watch, tiers A/B/C): {tot}")
    p(f"  since 2019: {int(E.since2019.sum())}")
    p("\nRoad events per year since 2018:\n" + E[E.year >= 2018].groupby(["year", "tier"]).size().unstack(fill_value=0).to_string())
    p(f"\nAssigned to any parent corridor: {E.parent_id.notna().sum()} ({E.parent_id.notna().mean():.0%})")
    for th in (3, 5, 10):
        on = E.n_events >= th
        p(f"  on parents with >= {th:2d} events: {int(on.sum()):4d} ({on.mean():.0%} of all road events; "
          f"{(on & E.tier.eq('A_named_corridor')).sum() / E.tier.eq('A_named_corridor').sum():.0%} of tier A)")
    p("\nParents with >= 3 events, by road class of the route:")
    sub = P[P.n_events >= 3]
    p(sub.groupby("class").agg(parents=("parent_id", "size"), events=("n_events", "sum")).to_string())
    on3 = E.n_events >= 3
    p(f"\nIf traffic data are usable only on trunk/primary corridors: "
      f"{int((on3 & E['class'].eq('trunk/primary')).sum())} events on {int((sub['class'] == 'trunk/primary').sum())} parents "
      f"= {(on3 & E['class'].eq('trunk/primary')).sum() / tot:.0%} of all road events, "
      f"{(on3 & E['class'].eq('trunk/primary')).sum() / on3.sum():.0%} of events on parents with >= 3 events")
    p("\nParents with >= 3 events by state (state of most events):")
    st = E[on3].groupby("parent_id").admin1.agg(lambda s: s.mode().iat[0] if len(s.mode()) else None)
    p(st.value_counts().to_string())
    txt = "\n".join(L)
    open(os.path.join(OUT, "summary_tasks1_2.txt"), "w").write(txt)
    print(txt)
    print(sub[["parent_id", "name", "n_events", "n_2019on", "seed_km", "alt_extra_km", "class", "major_share"]].head(31).to_string(index=False))


if __name__ == "__main__":
    main()
