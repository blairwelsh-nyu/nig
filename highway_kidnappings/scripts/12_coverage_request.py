"""
Corridor shapes to send to a traffic / location-data provider for a coverage check.

Takes the 68 parent corridors with 3+ road kidnappings and writes their centre lines and a
250 m buffer either side, so a provider can report how much data it has on each corridor
before anything is bought. No API calls.

Run from highway_kidnappings/:  python -I scripts/12_coverage_request.py
Inputs : data/derived/parent_corridors.{csv,geojson}, event_corridors.csv
Outputs: output/coverage_request/corridors_lines.geojson, corridors_250m_buffer.geojson, corridors.csv
"""
import json
import os

import pandas as pd
import pyproj
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output", "coverage_request")
BUFFER_M = 250
BAD_GEOMETRY = {"P003"}          # Gusau-Sokoto: OSM extract has a hole near Talata Mafara


def main():
    os.makedirs(OUT, exist_ok=True)
    geo = json.load(open(os.path.join(DER, "parent_corridors.geojson")))
    P = pd.read_csv(os.path.join(DER, "parent_corridors.csv")).set_index("parent_id")
    E = pd.read_csv(os.path.join(DER, "event_corridors.csv"), parse_dates=["event_date"])
    e19 = E[(E.event_date >= "2019-01-01") & (E.event_date <= "2024-12-31")].groupby("parent_id").size()
    to_m = pyproj.Transformer.from_crs(4326, 32632, always_xy=True).transform
    to_ll = pyproj.Transformer.from_crs(32632, 4326, always_xy=True).transform
    conv = lambda g, f: shapely.transform(g, lambda c: __import__("numpy").column_stack(f(c[:, 0], c[:, 1])))
    lines, polys, rows = [], [], []
    for f in geo["features"]:
        pid = f["properties"]["parent_id"]
        if pid not in P.index or P.loc[pid, "n_events"] < 3:
            continue
        r = P.loc[pid]
        line = shapely.LineString(f["geometry"]["coordinates"])
        buf = conv(conv(line, to_m).simplify(30).buffer(BUFFER_M, cap_style="flat"), to_ll).simplify(0.0003)
        props = {"corridor_id": pid, "name": r["name"], "route_km": round(float(r.seed_km), 1),
                 "events_total": int(r.n_events), "events_2019_2024": int(e19.get(pid, 0)),
                 "geometry_ok": pid not in BAD_GEOMETRY}
        lines.append({"type": "Feature", "properties": props, "geometry": shapely.geometry.mapping(line.simplify(0.0003))})
        polys.append({"type": "Feature", "properties": props, "geometry": shapely.geometry.mapping(buf)})
        rows.append(props)
    json.dump({"type": "FeatureCollection", "features": lines}, open(os.path.join(OUT, "corridors_lines.geojson"), "w"))
    json.dump({"type": "FeatureCollection", "features": polys}, open(os.path.join(OUT, "corridors_250m_buffer.geojson"), "w"))
    T = pd.DataFrame(rows).sort_values("events_total", ascending=False)
    T.to_csv(os.path.join(OUT, "corridors.csv"), index=False)
    print(len(T), "corridors,", round(T.route_km.sum()), "km,", T.events_total.sum(), "events,",
          T.events_2019_2024.sum(), "in 2019-24")


if __name__ == "__main__":
    main()
