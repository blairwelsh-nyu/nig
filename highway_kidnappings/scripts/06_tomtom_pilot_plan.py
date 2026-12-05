"""
Task 3 preparation (no API calls): pilot corridors, candidate incidents and
request windows for the TomTom feasibility test.

Pilot corridors (handoff): Abuja-Kaduna, Abuja-Lokoja, Funtua-Gusau,
Gusau-Sokoto, Damaturu-Maiduguri, Benin-Auchi.

Incident choice: tier A events on the corridor's parent, 2019 onwards, scored
by the number of victims stated in the notes; greedily take the top three
whose 16-week windows (8 before, 8 after) do not overlap. All candidates are
listed so Blair can swap in better-documented incidents.

Windows per incident: weeks -8..-1 and 0..7 around the event date (Monday-
based weeks), plus the same 16 calendar weeks one year earlier (placebo).

Outputs
  output/tomtom_pilot/pilot_incidents.csv        chosen incidents and windows
  output/tomtom_pilot/pilot_candidates.csv       all candidate incidents
  output/tomtom_pilot/pilot_weeks.csv            one row per incident x week x window
  output/tomtom_pilot/pilot_corridors.geojson    seed route geometry (simplified)
"""
import json
import os
import re

import numpy as np
import pandas as pd
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output", "tomtom_pilot")
PILOT = ["Abuja–Kaduna", "Abuja–Lokoja", "Funtua–Gusau", "Gusau–Sokoto",
         "Damaturu–Maiduguri", "Auchi–Benin"]
WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
         "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
         "dozens": 24, "several": 3, "scores": 40, "many": 5, "numerous": 5}


def victims(notes):
    n = str(notes).lower()
    m = re.findall(r"(\d+|" + "|".join(WORDS) + r")\s+(?:\w+\s+){0,4}?(?:passengers|travell?ers|commuters|people|persons|civilians|motorists|students|women|men)", n)
    vals = [int(x) if x.isdigit() else WORDS[x] for x in m]
    return max(vals) if vals else 1


def main():
    os.makedirs(OUT, exist_ok=True)
    P = pd.read_csv(os.path.join(DER, "parent_corridors.csv"))
    E = pd.read_csv(os.path.join(DER, "event_corridors.csv"), parse_dates=["event_date"])
    R = pd.read_csv(os.path.join(DER, "road_kidnappings_v2_combined.csv"))[["event_id_cnty", "notes", "fatalities"]]
    geo = json.load(open(os.path.join(DER, "parent_corridors.geojson")))
    gmap = {f["properties"]["parent_id"]: f for f in geo["features"]}

    cand_rows, chosen, feats, weeks = [], [], [], []
    for name in PILOT:
        p = P[P.name == name]
        if p.empty:
            print(f"!! {name}: no parent corridor of that name")
            continue
        p = p.iloc[0]
        ev = E[(E.parent_id == p.parent_id) & (E.tier == "A_named_corridor") & (E.year >= 2019)]
        ev = ev.merge(R, on="event_id_cnty")
        ev["victims"] = ev.notes.map(victims)
        ev = ev.sort_values(["victims", "event_date"], ascending=[False, False])
        ev["corridor"] = name
        ev["parent_id"] = p.parent_id
        cand_rows.append(ev[["corridor", "parent_id", "event_id_cnty", "event_date", "victims",
                             "fatalities", "location", "corridor_std", "notes"]])
        picked = []
        for _, r in ev.iterrows():
            if all(abs((r.event_date - q).days) > 16 * 7 for q in picked):
                picked.append(r.event_date)
                week0 = r.event_date - pd.Timedelta(days=r.event_date.weekday())
                chosen.append(dict(corridor=name, parent_id=p.parent_id, event_id_cnty=r.event_id_cnty,
                                   event_date=r.event_date.date(), victims=r.victims,
                                   window_start=(week0 - pd.Timedelta(weeks=8)).date(),
                                   window_end=(week0 + pd.Timedelta(weeks=8) - pd.Timedelta(days=1)).date(),
                                   notes=r.notes[:300]))
                for w in range(-8, 8):
                    for kind, shift in (("actual", 0), ("placebo_minus_1y", 52)):
                        st = week0 + pd.Timedelta(weeks=w - shift)
                        weeks.append(dict(corridor=name, event_id_cnty=r.event_id_cnty, window=kind,
                                          rel_week=w, week_start=st.date(),
                                          week_end=(st + pd.Timedelta(days=6)).date()))
            if len(picked) == 3:
                break
        f = gmap[p.parent_id]
        line = shapely.LineString(f["geometry"]["coordinates"]).simplify(0.002)
        feats.append({"type": "Feature",
                      "properties": {"corridor": name, "parent_id": p.parent_id,
                                     "route_km": round(p.seed_km, 1), "n_events": int(p.n_events),
                                     "n_vertices_simplified": len(line.coords)},
                      "geometry": shapely.geometry.mapping(line)})
    pd.concat(cand_rows).to_csv(os.path.join(OUT, "pilot_candidates.csv"), index=False)
    ch = pd.DataFrame(chosen)
    ch.to_csv(os.path.join(OUT, "pilot_incidents.csv"), index=False)
    wk = pd.DataFrame(weeks)
    wk.to_csv(os.path.join(OUT, "pilot_weeks.csv"), index=False)
    json.dump({"type": "FeatureCollection", "features": feats},
              open(os.path.join(OUT, "pilot_corridors.geojson"), "w"))
    km = {f["properties"]["corridor"]: f["properties"]["route_km"] for f in feats}
    print(ch[["corridor", "event_id_cnty", "event_date", "victims", "window_start", "window_end"]].to_string(index=False))
    n_inc = len(ch)
    print(f"\nIncidents: {n_inc}; weekly date ranges: {len(wk)} "
          f"({n_inc} incidents x 16 weeks x 2 windows)")
    print(f"Route km per pilot corridor: {km}; total {sum(km.values()):.0f} km")
    print("Request count depends on TomTom job limits (unverified - docs not reachable):")
    print(f"  one job per incident-window with 16 weekly date ranges: {n_inc * 2} jobs")
    print(f"  one job per incident-window-week:                       {len(wk)} jobs")
    print(f"  x2 if day and night must be separate jobs rather than time sets")


if __name__ == "__main__":
    main()
