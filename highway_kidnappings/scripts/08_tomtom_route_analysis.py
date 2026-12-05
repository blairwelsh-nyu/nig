"""
Task 3: TomTom Traffic Stats Route Analysis client for the feasibility pilot.

API facts (read from docs.tomtom.com on 2026-12-05, Route Analysis v1, last
edited 2026-09-24):
  POST https://api.tomtom.com/traffic/trafficstats/routeanalysis/1?key=...
  GET  https://api.tomtom.com/traffic/trafficstats/status/1/{jobId}?key=...
  POST .../status/1/{jobId}/accept | /reject          (acceptMode MANUAL)
  GET  https://api.tomtom.com/traffic/trafficstats/job/search/1?key=...
  POST https://api.tomtom.com/traffic/trafficstats/maps/2?key=...
  Limits per job: 20 routes, 200 km per route, 50 via points, 24 date ranges,
  24 time sets, 732 unique days, 366 days per range; 5 jobs running at once.
  Nigeria: data from 2018. The first time set is the base set.
  Output per segment x date range x time set includes normalizedSampleSize
  (0-1, relative to the best covered segment and period in the result) - the
  docs list no absolute probe count.

The key is read from the environment variable TOMTOM_API_KEY and is never
written to disk or printed.

Commands (run from the project folder):
  python -I scripts/08_tomtom_route_analysis.py plan      build the job body, write it to
                                                          output/tomtom_pilot/job_body.json, no API call
  ... list                 list existing jobs (no report used)
  ... maps                 ask which map versions cover the job's dates (no report used)
  ... submit --yes         create the job (USES ONE REPORT; needs Blair's go-ahead)
  ... status JOBID         job state; prints the coverage summary when NEED_CONFIRMATION
  ... accept JOBID | reject JOBID
  ... download JOBID       save result files to data/raw/tomtom/job_<id>/

Job design (one report)
  Routes: the pilot corridors in both directions, trimmed 10 km at each end to
  stay out of the cities and under 200 km. Via points about every 30 km, placed
  on the carriageway that runs in the direction of travel (OSM oneway ways).
  Gusau-Sokoto is left out: its OSM geometry is wrong (hole in the export).
  Date ranges: 24 consecutive 7-day weeks, weeks -12..+11 around the Katari
  attack on the Abuja-Kaduna expressway (4-7 January 2024); week 0 starts
  Thursday 4 January 2024.
  Time sets: all day (base), day 06:00-19:00, night 19:00-06:00.
  probeSource ALL, fullTraversal false, zoneId Africa/Lagos, acceptMode MANUAL
  (TomTom then reports covered network length before the job is accepted).
"""
import datetime as dt
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import shapely
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output", "tomtom_pilot")
RAWTT = os.path.join(PROJ, "data", "raw", "tomtom")
BASE = "https://api.tomtom.com/traffic/trafficstats"
CA = "/root/.ccr/ca-bundle.crt" if os.path.exists("/root/.ccr/ca-bundle.crt") else True

CORRIDORS = ["Abuja–Kaduna", "Abuja–Lokoja", "Funtua–Gusau", "Damaturu–Maiduguri", "Auchi–Benin"]
WEEK0 = dt.date(2024, 1, 4)          # Thursday; Katari attack 4-7 Jan 2024
WEEKS = range(-12, 12)
TRIM_KM, VIA_EVERY_KM = 10.0, 30.0
KX, KY = 111.32 * np.cos(np.radians(9.0)), 110.57


def km(ll):
    ll = np.asarray(ll)
    return np.column_stack([ll[:, 0] * KX, ll[:, 1] * KY])


def bearing(p, q):
    d = (np.asarray(q) - np.asarray(p))
    return np.degrees(np.arctan2(d[0], d[1])) % 360


def carriageway_snapper():
    """Snap a point to the OSM way that carries traffic in a given heading."""
    t = pq.read_table(os.path.join(PROJ, "data", "raw", "osm", "roads.parquet"),
                      columns=["highway", "oneway", "geom"],
                      filters=[("highway", "in", ["motorway", "trunk", "primary", "secondary"])]).to_pandas()
    g = shapely.segmentize(shapely.from_wkb(t.geom.values), 0.0005)
    keep = shapely.get_type_id(g) == 1
    g, one = g[keep], t.oneway.values[keep]
    c, idx = shapely.get_coordinates(g, return_index=True)
    same = np.r_[idx[1:] == idx[:-1], False]
    nxt = np.where(same, np.arange(len(c)) + 1, np.arange(len(c)) - 1)
    brg = np.array([bearing(km(c[[i]])[0], km(c[[j]])[0]) if j > i else bearing(km(c[[j]])[0], km(c[[i]])[0])
                    for i, j in zip(range(len(c)), nxt)])
    tree = cKDTree(km(c))
    oneway = np.array([str(o).lower() in ("yes", "true", "1") for o in one])[idx]

    def snap(lon, lat, heading):
        cand = tree.query_ball_point(km([[lon, lat]])[0], r=0.12)
        best, bd = None, 1e9
        for j in cand:
            diff = abs((brg[j] - heading + 180) % 360 - 180)
            if oneway[j] and diff > 60:
                continue                               # opposite carriageway
            d = np.linalg.norm(km(c[[j]])[0] - km([[lon, lat]])[0])
            if d < bd:
                best, bd = j, d
        return (float(c[best, 0]), float(c[best, 1])) if best is not None else None
    return snap


def town_xy(name):
    gz = pd.read_csv(os.path.join(DER, "gazetteer.csv"))
    k = {"benin": "benin city"}.get(name.lower(), name.lower())
    g = gz[(gz.key == k) & gz.kind.isin(["city", "town", "acled_major"])].sort_values("pen")
    return km([[g.lon.iloc[0], g.lat.iloc[0]]])[0]


def build_routes():
    geo = json.load(open(os.path.join(DER, "parent_corridors.geojson")))
    snap = carriageway_snapper()
    routes, rows = [], []
    for f in geo["features"]:
        name = f["properties"]["name"]
        if name not in CORRIDORS:
            continue
        ll = np.array(f["geometry"]["coordinates"])
        a, b = name.split("–")
        # the stored route may run b -> a: orient it so that it starts at town a
        ta = town_xy(a)
        if np.linalg.norm(km(ll[[0]])[0] - ta) > np.linalg.norm(km(ll[[-1]])[0] - ta):
            ll = ll[::-1]
        for direction, coords in ((f"{a} to {b}", ll), (f"{b} to {a}", ll[::-1])):
            k = km(coords)
            cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(k, axis=0), axis=1))]
            total = cum[-1]
            lo, hi = TRIM_KM, total - TRIM_KM
            n_via = max(1, int(round((hi - lo) / VIA_EVERY_KM)) - 1)
            stations = np.r_[lo, np.linspace(lo, hi, n_via + 2)[1:-1], hi]
            pts = []
            for s in stations:
                x, y = np.interp(s, cum, coords[:, 0]), np.interp(s, cum, coords[:, 1])
                x2, y2 = np.interp(min(s + 0.5, total), cum, coords[:, 0]), np.interp(min(s + 0.5, total), cum, coords[:, 1])
                p = snap(x, y, bearing(km([[x, y]])[0], km([[x2, y2]])[0]))
                if p:
                    pts.append(p)
            pt = lambda p: {"latitude": round(p[1], 6), "longitude": round(p[0], 6)}
            routes.append({"name": direction, "start": pt(pts[0]), "via": [pt(p) for p in pts[1:-1]],
                           "end": pt(pts[-1]), "fullTraversal": False, "zoneId": "Africa/Lagos",
                           "probeSource": "ALL"})
            rows.append(dict(route=direction, osm_km=round(hi - lo, 1), via_points=len(pts) - 2))
    return routes, pd.DataFrame(rows)


def build_job():
    routes, summary = build_routes()
    date_ranges = []
    for w in WEEKS:
        st = WEEK0 + dt.timedelta(weeks=w)
        date_ranges.append({"name": f"week {w:+03d} ({st.isoformat()})", "from": st.isoformat(),
                            "to": (st + dt.timedelta(days=6)).isoformat()})
    alldays = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    time_sets = [
        {"name": "all day", "timeGroups": [{"days": alldays, "times": ["00:00-24:00"]}]},
        {"name": "day 06-19", "timeGroups": [{"days": alldays, "times": ["06:00-19:00"]}]},
        {"name": "night 19-06", "timeGroups": [{"days": alldays, "times": ["00:00-06:00", "19:00-24:00"]}]},
    ]
    body = {"jobName": "NG kidnapping pilot: 5 corridors x 24 weeks around 2024-01-04",
            "distanceUnit": "KILOMETERS", "acceptMode": "MANUAL",
            "routes": routes, "dateRanges": date_ranges, "timeSets": time_sets}
    return body, summary


def key():
    k = os.environ.get("TOMTOM_API_KEY")
    if not k:
        sys.exit("Set TOMTOM_API_KEY in the environment.")
    return k


def call(method, path, **kw):
    import requests
    r = requests.request(method, BASE + path, params={"key": key(), **kw.pop("params", {})},
                         timeout=120, verify=CA, **kw)
    txt = r.text.replace(key(), "<KEY>")
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, txt[:2000]


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    os.makedirs(OUT, exist_ok=True)
    if cmd in ("plan", "submit", "maps"):
        body, summary = build_job()
        json.dump(body, open(os.path.join(OUT, "job_body.json"), "w"), indent=1)
        print(summary.to_string(index=False))
        print(f"routes {len(body['routes'])}; date ranges {len(body['dateRanges'])} "
              f"({body['dateRanges'][0]['from']} to {body['dateRanges'][-1]['to']}); time sets {len(body['timeSets'])}")
        print(f"total route km {summary.osm_km.sum():.0f}; one job = one report")
    if cmd == "plan":
        print("dry run only: nothing sent. Body written to output/tomtom_pilot/job_body.json")
    elif cmd == "list":
        print(json.dumps(call("GET", "/job/search/1", params={"perPage": 50}), indent=1)[:4000])
    elif cmd == "maps":
        allpts = [(r["start"]["longitude"], r["start"]["latitude"]) for r in body["routes"]] + \
                 [(v["longitude"], v["latitude"]) for r in body["routes"] for v in r["via"]]
        x, y = zip(*allpts)
        box = [[min(x), min(y)], [max(x), min(y)], [max(x), max(y)], [min(x), max(y)], [min(x), min(y)]]
        for mt in ("GENESIS", "ORBIS"):
            q = {"geometry": {"type": "Polygon", "coordinates": [box]},
                 "dateRange": {"from": body["dateRanges"][0]["from"], "to": body["dateRanges"][-1]["to"]},
                 "mapType": mt}
            print(mt, json.dumps(call("POST", "/maps/2", json=q))[:1500])
    elif cmd == "submit":
        if "--yes" not in sys.argv:
            sys.exit("Not submitted. This uses one report from the account; add --yes after Blair approves.")
        code, res = call("POST", "/routeanalysis/1", json=body)
        print(code, json.dumps(res, indent=1))
        os.makedirs(RAWTT, exist_ok=True)
        json.dump({"submitted": dt.datetime.utcnow().isoformat(), "response": res},
                  open(os.path.join(RAWTT, "last_submit.json"), "w"), indent=1)
    elif cmd in ("status", "accept", "reject", "download"):
        job = sys.argv[2]
        if cmd in ("accept", "reject"):
            print(call("POST", f"/status/1/{job}/{cmd}"))
            return
        code, res = call("GET", f"/status/1/{job}")
        shown = json.loads(json.dumps(res).replace(key(), "<KEY>")) if isinstance(res, dict) else res
        print(code, json.dumps(shown, indent=1)[:3000])
        if isinstance(res, dict) and res.get("sampleDetailsUrl"):
            import requests
            s = requests.get(res["sampleDetailsUrl"], timeout=120, verify=CA).json()
            d = pd.DataFrame(s["summaries"])
            d["covered_share"] = d.coveredNetworkLength / d.networkLength
            os.makedirs(os.path.join(RAWTT, f"job_{job}"), exist_ok=True)
            d.to_csv(os.path.join(RAWTT, f"job_{job}", "sample_details.csv"), index=False)
            print(d.groupby(["locationName", "timeSetName"]).agg(
                network_km=("networkLength", "first"), covered_share_median=("covered_share", "median"),
                covered_share_min=("covered_share", "min")).to_string())
        if cmd == "download" and isinstance(res, dict) and res.get("urls"):
            import requests
            d = os.path.join(RAWTT, f"job_{job}")
            os.makedirs(d, exist_ok=True)
            for u in res["urls"]:
                name = u.split("?")[0].rstrip("/").split("/")[-1]
                r = requests.get(u, timeout=600, verify=CA)
                open(os.path.join(d, name), "wb").write(r.content)
                print("saved", name, len(r.content))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
