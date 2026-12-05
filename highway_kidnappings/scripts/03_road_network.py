"""
Task 2: road network, gazetteer, corridor geometry, parent corridors,
alternative routes, and B/C assignment.

Inputs
  data/raw/osm/roads.parquet, populated_places.parquet
      HOT OSM exports for Nigeria (HDX, refreshed 2 Dec 2026), downloaded by
      00_download_osm.sh. Same OSM data as Geofabrik, already split by theme.
      (Geofabrik is not reachable from this environment.)
  ../nigeria_acled.csv                          (gazetteer: ACLED location values)
  data/derived/road_kidnappings_v2_combined.csv (from 01 and 02)

Outputs (data/derived/)
  gazetteer.csv               OSM places + ACLED locations, normalised names
  event_corridors.csv         one row per road event: name parts, geocodes,
                              route, parent corridor, flags, assignment method
  corridor_routes.geojson     one line per distinct routed corridor
  parent_corridors.geojson    merged parent corridors with counts and
                              alternative-route detour
  parent_corridors.csv        same, without geometry
  osm_core_roads.parquet      motorway-tertiary ways used for routing
output/corridor_counts.txt

Method notes
  Graph: every OSM vertex is a node, consecutive vertices are edges with
  haversine length; undirected (oneway ignored). Core graph = motorway, trunk,
  primary, secondary (+ links). A second graph adds tertiary; its route is used
  when it is at least 10% shorter than the core route (road_graph =
  'core+tertiary'), because several corridors have a tertiary-tagged link.
  Geocoding: each corridor name part is matched to the gazetteer (exact
  normalised name, then no-space form, then fuzzy >= 90); among candidates the
  one minimising distance-to-event x type multiplier + place-type penalty
  (DIST_MULT, PLACE_PEN) is chosen, within
  400 km of the event's coded point (800 km for cities and towns). A short alias
  table maps ACLED spellings to OSM ones (Benin -> Benin City). Hyphenated town names (Ado-Ekiti,
  Katsina-Ala) are re-joined when the joined name is in the gazetteer.
  Multi-town routes are routed through every resolved waypoint in order.
  Single-name roads ('Funtua road') are routed from the event's coded town to
  the named town if they are 5-250 km apart; otherwise left unassigned.
  Parts that are state names (Kogi, Edo, Delta...) are dropped. Routes that pass
  > 30 km from their own event AND have a weak endpoint (fuzzy match or a
  village/hamlet-level place) are flagged likely_misgeocoded and kept out of parent corridors, as are routes > 600 km
  or > 2x the straight line.
  Parent corridors: routes are sampled every 250 m; two routes merge
  (union-find) when >= 60% of the shorter lies within 300 m of the longer and
  the longer is at most 3x the shorter (so a short urban stretch does not
  merge into a long highway and two distinct sections of one highway are not
  chained through a long route).
  Alternative route: for the seed route of each parent, remove every graph node
  within 300 m of it (so both carriageways of a dual highway go), except within
  5 km of either endpoint, and
  re-route; alt_extra_km = alternative - direct shortest path between the
  same two endpoints. Routes under 3 km are left unassigned.
  Tier B/C: assigned to a parent corridor only if (a) the notes name a trip
  'from X to Y' / 'between X and Y' whose route overlaps the parent >= 60% and
  passes within 10 km of the coded point, or (b) the coded point (geo_precision
  1-2) lies within 3 km of exactly one parent corridor, more than 10 km from its
  end towns, and not within 3 km of any other parent.
"""
import os
import re
import sys
import json
import math
from collections import defaultdict

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from rapidfuzz import process, fuzz
from unidecode import unidecode

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import road_rules as rr  # noqa: E402

RAW = os.path.join(PROJ, "data", "raw")
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output")
CORE = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
        "secondary", "secondary_link"}
TERT = {"tertiary", "tertiary_link"}
LAT0 = 9.0
KX = 111.32 * math.cos(math.radians(LAT0))   # km per degree lon (local planar)
KY = 110.57                                   # km per degree lat


def xy(lon, lat):
    return np.column_stack([np.asarray(lon) * KX, np.asarray(lat) * KY])


def hav(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(np.radians, (lon1, lat1, lon2, lat2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def norm(s):
    s = unidecode(str(s or "")).lower()
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


# ======================================================================= graph
class Graph:
    def __init__(self, roads, classes, tag):
        r = roads[roads.highway.isin(classes)]
        geoms = shapely.from_wkb(r.geom.values)
        keep = shapely.get_type_id(geoms) == 1          # LineString only
        geoms = geoms[keep]
        self.way_class = r.highway.values[keep]
        coords, idx = shapely.get_coordinates(geoms, return_index=True)
        key = np.round(coords[:, 0] * 1e6).astype(np.int64) * 10**9 + np.round(coords[:, 1] * 1e6).astype(np.int64)
        uniq, inv = np.unique(key, return_inverse=True)
        n = len(uniq)
        node_xy = np.zeros((n, 2))
        node_xy[inv] = coords
        same = idx[1:] == idx[:-1]
        u, v = inv[:-1][same], inv[1:][same]
        w = hav(coords[:-1, 0][same], coords[:-1, 1][same], coords[1:, 0][same], coords[1:, 1][same])
        w = np.maximum(w, 1e-6)
        m = coo_matrix((np.r_[w, w], (np.r_[u, v], np.r_[v, u])), shape=(n, n)).tocsr()
        m.sum_duplicates()  # duplicates are rare; summing would inflate, so rebuild with min
        self.edge_u, self.edge_v, self.edge_w = u, v, w
        self.edge_class = self.way_class[idx[:-1][same]]
        self.mat = self._build(u, v, w, n)
        ncomp, lab = connected_components(self.mat, directed=False)
        big = np.bincount(lab).argmax()
        self.in_big = lab == big
        self.node_ll = node_xy                         # lon, lat
        self.node_km = xy(node_xy[:, 0], node_xy[:, 1])
        self.tree = cKDTree(self.node_km[self.in_big])
        self.big_ids = np.where(self.in_big)[0]
        self.n = n
        self.tag = tag
        self.cache = {}
        print(f"  graph {tag}: {len(geoms):,} ways, {n:,} nodes, {len(u):,} edges, "
              f"largest component {self.in_big.mean():.1%} of nodes")

    @staticmethod
    def _build(u, v, w, n):
        df = pd.DataFrame({"a": np.r_[u, v], "b": np.r_[v, u], "w": np.r_[w, w]})
        df = df.groupby(["a", "b"], as_index=False).w.min()
        return coo_matrix((df.w.values, (df.a.values, df.b.values)), shape=(n, n)).tocsr()

    def snap(self, lon, lat):
        d, i = self.tree.query(xy([lon], [lat])[0])
        return int(self.big_ids[i]), float(d)

    def sssp(self, src, mat=None, key=None):
        k = (src, key)
        if k not in self.cache:
            dist, pred = dijkstra(mat if mat is not None else self.mat, directed=False,
                                  indices=src, return_predecessors=True, limit=1500)
            self.cache[k] = (dist, pred)
        return self.cache[k]

    def path(self, s, t, mat=None, key=None):
        if s == t:
            return [s], 0.0
        dist, pred = self.sssp(s, mat, key)
        if not np.isfinite(dist[t]):
            return None, np.inf
        p = [t]
        while p[-1] != s:
            p.append(pred[p[-1]])
        return p[::-1], float(dist[t])


def sample_line(ll, step_km=0.25):
    """Points every step_km along a lon/lat polyline (km planar)."""
    k = xy(ll[:, 0], ll[:, 1])
    seg = np.linalg.norm(np.diff(k, axis=0), axis=1)
    cum = np.r_[0, np.cumsum(seg)]
    if cum[-1] == 0:
        return k[:1]
    t = np.arange(0, cum[-1] + step_km, step_km)
    return np.column_stack([np.interp(t, cum, k[:, 0]), np.interp(t, cum, k[:, 1])])


# ================================================================== gazetteer
# cost = distance_to_event_km * DIST_MULT + PLACE_PEN: a named road almost always
# refers to the larger town, so distance counts less for cities and towns
DIST_MULT = {"city": 0.15, "town": 0.3, "acled_major": 0.3}
PLACE_PEN = {"city": 0, "town": 10, "acled_major": 10, "village": 30, "acled": 30,
             "suburb": 40, "neighbourhood": 40, "quarter": 40, "locality": 45,
             "hamlet": 50, "isolated_dwelling": 70}


def build_gazetteer():
    t = pq.read_table(os.path.join(RAW, "osm", "populated_places.parquet"),
                      columns=["id", "name", "name_en", "name_latin", "place", "population",
                               "adm1_name", "adm2_name", "geom"]).to_pandas()
    t = t[t.place.notna() & t.name.notna()]
    g = shapely.from_wkb(t.geom.values)
    c = shapely.centroid(g)
    t["lon"], t["lat"] = shapely.get_x(c), shapely.get_y(c)
    rows = []
    for col in ["name", "name_en", "name_latin"]:
        s = t[t[col].notna()]
        rows.append(pd.DataFrame({"name": s[col], "kind": s.place, "admin1": s.adm1_name,
                                  "admin2": s.adm2_name, "lon": s.lon, "lat": s.lat,
                                  "src": "osm:" + s.id.astype(str), "n_acled": 0}))
    osm = pd.concat(rows)
    a = pd.read_csv(os.path.join(PROJ, "..", "nigeria_acled.csv"),
                    usecols=["location", "admin1", "admin2", "latitude", "longitude", "geo_precision"])
    a = a[a.geo_precision <= 2]
    al = a.groupby(["location", "admin1", "admin2"]).agg(
        lat=("latitude", "median"), lon=("longitude", "median"), n_acled=("location", "size")).reset_index()
    acl = pd.DataFrame({"name": al.location, "kind": np.where(al.n_acled >= 20, "acled_major", "acled"),
                        "admin1": al.admin1, "admin2": al.admin2, "lon": al.lon, "lat": al.lat,
                        "src": "acled", "n_acled": al.n_acled})
    gz = pd.concat([osm, acl], ignore_index=True)
    gz["key"] = gz.name.map(norm)
    gz = gz[gz.key.str.len() >= 2]
    gz["key_ns"] = gz.key.str.replace(" ", "")
    gz["pen"] = gz.kind.map(PLACE_PEN).fillna(60)
    gz["mult"] = gz.kind.map(DIST_MULT).fillna(1.0)
    gz = gz.drop_duplicates(["key", "kind", "lon", "lat"])
    return gz.reset_index(drop=True)


# names ACLED uses that OSM spells differently (checked by hand)
ALIAS = {"benin": "benin city", "absu": "uturu", "fct": "abuja", "pH": "port harcourt"}


class Geocoder:
    def __init__(self, gz):
        self.gz = gz
        self.by_key = gz.groupby("key").indices
        self.by_ns = gz.groupby("key_ns").indices
        self.keys = list(self.by_key.keys())
        self.fuzzy_cache = {}

    def has(self, name, strong=True):
        k = norm(name)
        idx = self.by_key.get(k)
        if idx is None:
            return False
        if not strong:
            return True
        return (self.gz.pen.values[idx] <= 30).any()

    def candidates(self, name):
        k = norm(name)
        k = ALIAS.get(k, k)
        if k in self.by_key:
            return self.by_key[k], "exact"
        ns = k.replace(" ", "")
        if ns in self.by_ns:
            return self.by_ns[ns], "nospace"
        if len(k) >= 5:
            if k not in self.fuzzy_cache:
                m = process.extractOne(k, self.keys, scorer=fuzz.ratio, score_cutoff=90)
                self.fuzzy_cache[k] = m[0] if m else None
            if self.fuzzy_cache[k]:
                return self.by_key[self.fuzzy_cache[k]], "fuzzy"
        return None, None

    def locate(self, name, lon, lat, max_km=400, max_km_major=800):
        idx, how = self.candidates(name)
        if idx is None:
            return None
        c = self.gz.iloc[idx]
        if pd.notna(lon):
            d = hav(lon, lat, c.lon.values, c.lat.values)
        else:
            d = np.zeros(len(c))
        cost = d * c.mult.values + c.pen.values
        major = c.kind.isin(["city", "town", "acled_major"]).values
        ok = (d <= max_km) | (major & (d <= max_km_major))
        if not ok.any():
            return None
        j = np.argmin(np.where(ok, cost, np.inf))
        r = c.iloc[j]
        return dict(name=name, lon=r.lon, lat=r.lat, kind=r.kind, how=how, dist_event_km=float(d[j]),
                    n_cand=len(c))


# ============================================================= name parsing
SPLIT = re.compile(r"\s*[-–—/]\s*")


def corridor_parts(raw):
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", str(raw))
    s = re.sub(rf"\s*\b{rr.ROAD_WORD}\b\s*$", "", s.strip())
    m = re.match(rf"^{rr.ROAD_WORD}\s+(?:that\s+|which\s+)?(?:between|linking|connecting|links|connects|from)\s+(.*)$", s)
    if m:
        parts = re.split(r"\s+(?:and|with|to)\s+", m.group(1))
    else:
        parts = SPLIT.split(s)
    parts = [rr._clean_name(p) for p in parts]
    return [p for p in parts if p]


# state names that are not also the name of a town: 'Enugu-Kogi road' names a
# direction, not an endpoint, so these parts are dropped
STATE_ONLY = {"abia", "adamawa", "akwa ibom", "anambra", "bayelsa", "benue", "borno",
              "cross river", "delta", "ebonyi", "edo", "ekiti", "imo", "jigawa", "kogi",
              "kwara", "nasarawa", "nassarawa", "niger", "ogun", "osun", "plateau",
              "rivers", "taraba", "yobe", "zamfara"}


def rejoin(parts, geo):
    """Join adjacent fragments of hyphenated town names (Ado-Ekiti)."""
    out, i = [], 0
    while i < len(parts):
        if i + 1 < len(parts) and geo.candidates(parts[i] + " " + parts[i + 1])[0] is not None:
            out.append(parts[i] + "-" + parts[i + 1])
            i += 2
        else:
            out.append(parts[i])
            i += 1
    return [p for p in out if norm(p) not in STATE_ONLY]


# ===================================================================== main
def main():
    os.makedirs(DER, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    print("Loading OSM roads ...")
    roads = pq.read_table(os.path.join(RAW, "osm", "roads.parquet"),
                          columns=["id", "name", "highway", "adm1_name", "geom"],
                          filters=[("highway", "in", sorted(CORE | TERT))]).to_pandas()
    roads.to_parquet(os.path.join(DER, "osm_core_roads.parquet"), index=False)
    print(roads.highway.value_counts().to_string())
    G = Graph(roads, CORE, "core")
    GT = Graph(roads, CORE | TERT, "core+tertiary")

    print("Gazetteer ...")
    gz = build_gazetteer()
    gz.drop(columns=["key_ns"]).to_csv(os.path.join(DER, "gazetteer.csv"), index=False)
    geo = Geocoder(gz)
    print(f"  {len(gz):,} names ({(gz.src == 'acled').sum():,} from ACLED locations)")

    ev = pd.read_csv(os.path.join(DER, "road_kidnappings_v2_combined.csv"))
    ev["lon"] = pd.to_numeric(ev.longitude, errors="coerce")
    ev["lat"] = pd.to_numeric(ev.latitude, errors="coerce")
    # Nigeria Watch has no coordinates: use the LGA's ACLED/OSM position
    for i in ev.index[ev.lon.isna()]:
        loc = geo.locate(str(ev.at[i, "admin2"]), np.nan, np.nan) if pd.notna(ev.at[i, "admin2"]) else None
        if loc:
            ev.at[i, "lon"], ev.at[i, "lat"] = loc["lon"], loc["lat"]

    # ------------------------------------------------ tier A: geocode + route
    print("Routing tier A corridors ...")
    routes = {}            # route_key -> dict(nodes, km, graph)
    recs = []
    for i, r in ev.iterrows():
        rec = dict(event_id_cnty=r.event_id_cnty, tier=r.tier, corridor_std=r.corridor_std,
                   parts=None, n_parts=0, n_found=0, route_key=None, route_km=np.nan,
                   straight_km=np.nan, detour=np.nan, road_graph=None, method=None, flag=None,
                   event_to_route_km=np.nan, geocode_how=None, geocode_kind=None)
        if r.tier != "A_named_corridor":
            recs.append(rec)
            continue
        parts = rejoin(corridor_parts(r.corridor_raw), geo)
        rec["parts"] = " | ".join(parts)
        rec["n_parts"] = len(parts)
        locs = [geo.locate(p, r.lon, r.lat) for p in parts]
        found = [l for l in locs if l]
        rec["n_found"] = len(found)
        rec["geocode_how"] = ",".join(l["how"] for l in found)
        rec["geocode_kind"] = ",".join(l["kind"] for l in found)
        if len(parts) >= 2 and len(found) >= 2:
            pts = [(l["lon"], l["lat"]) for l in found]
            rec["method"] = "named_endpoints"
            if len(found) < len(parts):
                rec["flag"] = "some_waypoints_not_found"
        elif len(parts) >= 2:
            rec["method"] = "unassigned"
            rec["flag"] = "endpoint_not_found"
            recs.append(rec)
            continue
        else:   # single-name road
            if not found or pd.isna(r.lon):
                rec["method"] = "unassigned"
                rec["flag"] = "single_name_not_found" if not found else "no_event_location"
                recs.append(rec)
                continue
            d = hav(r.lon, r.lat, found[0]["lon"], found[0]["lat"])
            if 5 <= d <= 250:
                pts = [(r.lon, r.lat), (found[0]["lon"], found[0]["lat"])]
                rec["method"] = "single_name_from_coded_town"
            else:
                rec["method"] = "unassigned"
                rec["flag"] = "single_name_local_street" if d < 5 else "single_name_too_far"
                recs.append(rec)
                continue
        # dedupe consecutive identical points
        pts = [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]]
        if len(pts) < 2:
            rec["method"], rec["flag"] = "unassigned", "endpoints_identical"
            recs.append(rec)
            continue
        straight = float(sum(hav(*pts[k], *pts[k + 1]) for k in range(len(pts) - 1)))

        def route(graph):
            nodes, km = [], 0.0
            snaps = [graph.snap(*p) for p in pts]
            if max(s[1] for s in snaps) > 15:
                return None, np.inf, snaps
            for k in range(len(snaps) - 1):
                p, d = graph.path(snaps[k][0], snaps[k + 1][0])
                if p is None:
                    return None, np.inf, snaps
                nodes += p if not nodes else p[1:]
                km += d
            return nodes, km, snaps

        nodes, km, snaps = route(G)
        gname, gref = "core", G
        n2, km2, s2 = route(GT)
        if n2 is not None and (nodes is None or km2 < 0.9 * km):
            nodes, km, gname, gref = n2, km2, "core+tertiary", GT
        if nodes is None:
            rec["method"], rec["flag"] = "unassigned", "no_route_or_endpoint_off_network"
            recs.append(rec)
            continue
        if km < 3:
            rec["method"], rec["flag"] = "unassigned", "route_under_3km"
            recs.append(rec)
            continue
        rk = (gname, tuple(nodes[:1] + nodes[-1:]) if len(pts) == 2 else tuple(nodes[::max(1, len(nodes) // 50)]))
        if rk not in routes:
            ll = gref.node_ll[nodes]
            routes[rk] = dict(ll=ll, km=km, graph=gname, samp=sample_line(ll), name=r.corridor_std,
                              nodes=nodes)
        rec.update(route_km=km, straight_km=straight, detour=km / max(straight, 1e-3), road_graph=gname)
        rec["route_key"] = list(routes).index(rk)
        if pd.notna(r.lon):
            dd, _ = cKDTree(routes[rk]["samp"]).query(xy([r.lon], [r.lat])[0])
            rec["event_to_route_km"] = dd
        flags = [rec["flag"]] if rec["flag"] else []
        if km > 600:
            flags.append("route_over_600km")
        if rec["detour"] > 2.0 and straight > 5:
            flags.append("detour_over_2x")
        if rec["event_to_route_km"] > 30 and r.geo_precision in (1, 2):
            flags.append("event_over_30km_from_route")
        rec["flag"] = ";".join(flags) if flags else None
        recs.append(rec)
    ec = pd.DataFrame(recs)
    rlist = list(routes.values())
    print(f"  distinct routes: {len(rlist)}")

    # ------------------------------------------------ merge into parents
    # ACLED's own points are often wrong (e.g. 'near Jakana on the Damaturu-Maiduguri
    # road' coded to a different Jakana 99 km away), so a distant event only marks
    # the route as misgeocoded when an endpoint is itself weak: fuzzy / no-space
    # match, or a village/hamlet-level place
    weak = (ec.geocode_how.fillna("").str.contains("fuzzy|nospace") |
            ec.geocode_kind.fillna("").str.contains("village|hamlet|isolated|acled(?!_major)|suburb|neighbourhood|locality"))
    far = (ec.event_to_route_km > 30) & weak
    ec.loc[far, "flag"] = ec.loc[far, "flag"].fillna("").str.cat(["likely_misgeocoded"] * int(far.sum()), sep=";").str.strip(";")
    bad = ec.flag.fillna("").str.contains("route_over_600km|detour_over_2x|likely_misgeocoded")
    ok = ec[ec.route_key.notna() & ~bad]
    good_routes = sorted(ok.route_key.astype(int).unique())
    trees = {k: cKDTree(rlist[k]["samp"]) for k in good_routes}
    bbox = {k: np.r_[rlist[k]["samp"].min(0), rlist[k]["samp"].max(0)] for k in good_routes}
    parent = {k: k for k in good_routes}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def frac_within(a, b, tol=0.3):
        d, _ = trees[b].query(rlist[a]["samp"])
        return (d <= tol).mean()

    for ii, a in enumerate(good_routes):
        for b in good_routes[ii + 1:]:
            A, B = bbox[a], bbox[b]
            if A[0] > B[2] + 1 or B[0] > A[2] + 1 or A[1] > B[3] + 1 or B[1] > A[3] + 1:
                continue
            la, lb = rlist[a]["km"], rlist[b]["km"]
            short, long_ = (a, b) if la <= lb else (b, a)
            if max(la, lb) > 3 * max(min(la, lb), 1):
                continue
            if frac_within(short, long_) >= 0.6:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[rb] = ra
    ec["parent_root"] = [find(int(k)) if (pd.notna(k) and not b and int(k) in parent) else np.nan
                         for k, b in zip(ec.route_key, bad)]

    # parent naming / ids: by event count
    pa = ec[ec.parent_root.notna()].groupby("parent_root")
    proots = pa.size().sort_values(ascending=False)
    pid = {root: f"P{n + 1:03d}" for n, root in enumerate(proots.index)}
    ec["parent_id"] = ec.parent_root.map(pid)
    pinfo = []
    for root, n in proots.items():
        mem = ec[ec.parent_root == root]
        rks = mem.route_key.astype(int).value_counts()
        names = mem.corridor_std.value_counts()
        # seed geometry: most common route of the most common corridor name
        seed = mem[mem.corridor_std == names.index[0]].route_key.astype(int).value_counts().index[0]
        pinfo.append(dict(parent_id=pid[root], name=names.index[0],
                          member_names="; ".join(f"{k} ({v})" for k, v in names.items()),
                          n_routes=len(rks), seed_route=seed, seed_km=rlist[seed]["km"],
                          road_graph=rlist[seed]["graph"]))
    P = pd.DataFrame(pinfo)

    # ------------------------------------------------ alternative routes
    print("Alternative routes ...")
    alt_km, main_km = [], []
    for _, p in P.iterrows():
        R = rlist[p.seed_route]
        gref = G if R["graph"] == "core" else GT
        nodes = np.array(R["nodes"])
        s, t = nodes[0], nodes[-1]
        # block every graph node within 300 m of the route (so the other carriageway
        # of a dual highway is blocked too), except within 5 km of either end
        near = cKDTree(gref.node_km).query_ball_point(R["samp"], r=0.3)
        cand = np.unique(np.concatenate([np.asarray(x, dtype=int) for x in near] + [nodes]))
        dS = np.linalg.norm(gref.node_km[cand] - gref.node_km[s], axis=1)
        dT = np.linalg.norm(gref.node_km[cand] - gref.node_km[t], axis=1)
        block = set(cand[(dS > 5) & (dT > 5)].tolist())
        direct = dijkstra(gref.mat, directed=False, indices=s, limit=3000)[t]
        main_km.append(float(direct))
        if not block:
            alt_km.append(np.nan)
            continue
        mask_u = np.isin(gref.edge_u, list(block)) | np.isin(gref.edge_v, list(block))
        u, v, w = gref.edge_u[~mask_u], gref.edge_v[~mask_u], gref.edge_w[~mask_u]
        m = Graph._build(u, v, w, gref.n)
        dist = dijkstra(m, directed=False, indices=s, limit=3000)
        alt_km.append(float(dist[t]))
    P["alt_km"] = alt_km
    P["direct_km"] = main_km      # shortest seed-endpoint to seed-endpoint
    P["alt_extra_km"] = P.alt_km - P.direct_km
    P["alt_ratio"] = P.alt_km / P.direct_km

    # ------------------------------------------------ tier B / C assignment
    print("Assigning tier B/C ...")
    psamp = {r.parent_id: np.vstack([rlist[int(k)]["samp"] for k in ec[ec.parent_id == r.parent_id].route_key.astype(int).unique()])
             for _, r in P.iterrows()}
    ptree = {k: cKDTree(v) for k, v in psamp.items()}
    pends = {}
    for _, p in P.iterrows():
        ll = rlist[p.seed_route]["ll"]
        pends[p.parent_id] = xy([ll[0, 0], ll[-1, 0]], [ll[0, 1], ll[-1, 1]])
    TRIP = re.compile(rf"\b(?:from|between)\s+({rr.NAME})\s+(?:\([^)]{{0,60}}\)\s+)?(?:to|and)\s+({rr.NAME})")
    evi = ev.set_index("event_id_cnty")
    for i in ec.index[ec.tier.isin(["B_generic_road", "C_traveller_only"])]:
        r = evi.loc[ec.at[i, "event_id_cnty"]]
        if pd.isna(r.lon):
            ec.at[i, "method"] = "unassigned"
            continue
        e = xy([r.lon], [r.lat])[0]
        done = False
        m = TRIP.search(str(r.notes))
        if m:
            a_, b_ = rr._clean_name(m.group(1)), rr._clean_name(m.group(2))
            la = geo.locate(a_, r.lon, r.lat) if a_ else None
            lb = geo.locate(b_, r.lon, r.lat) if b_ else None
            if la and lb:
                sa, sb = G.snap(la["lon"], la["lat"]), G.snap(lb["lon"], lb["lat"])
                p, km = G.path(sa[0], sb[0])
                if p is not None and km > 2:
                    samp = sample_line(G.node_ll[p])
                    best = None
                    for pid_, tr in ptree.items():
                        d, _ = tr.query(samp)
                        f = (d <= 0.3).mean()
                        if f >= 0.6 and (best is None or f > best[1]):
                            best = (pid_, f)
                    near = cKDTree(samp).query(e)[0]
                    if best and near <= 10:
                        ec.loc[i, ["parent_id", "method", "parts"]] = [best[0], "notes_trip", f"{a_} | {b_}"]
                        done = True
        if not done and r.geo_precision in (1, 2):
            near = [k for k, tr in ptree.items() if tr.query(e)[0] <= 3]
            if len(near) == 1 and np.linalg.norm(pends[near[0]] - e, axis=1).min() > 10:
                ec.loc[i, ["parent_id", "method"]] = [near[0], "coded_town_on_single_corridor"]
                done = True
            elif len(near) > 1:
                ec.at[i, "flag"] = "coded_town_on_several_corridors"
        if not done:
            ec.at[i, "method"] = "unassigned"

    # ------------------------------------------------ counts per parent
    ec = ec.merge(ev[["event_id_cnty", "event_date", "year", "admin1", "admin2", "location",
                      "source_db", "geo_precision"]], on="event_id_cnty", how="left")
    ec.to_csv(os.path.join(DER, "event_corridors.csv"), index=False)
    cnt = ec[ec.parent_id.notna()].assign(
        A=lambda d: d.tier.eq("A_named_corridor"), BC=lambda d: ~d.tier.eq("A_named_corridor"),
        since2019=lambda d: d.year >= 2019)
    agg = cnt.groupby("parent_id").agg(n_events=("event_id_cnty", "size"), n_A=("A", "sum"),
                                       n_BC=("BC", "sum"), n_2019on=("since2019", "sum"),
                                       first=("event_date", "min"), last=("event_date", "max"),
                                       states=("admin1", lambda s: ", ".join(sorted(s.dropna().unique()))))
    # geometry check: how far are the parent's tier A events (town-coded) from its route?
    chk = cnt[cnt.A & cnt.geo_precision.isin([1, 2])].groupby("parent_id").event_to_route_km.median()
    agg["med_event_to_route_km"] = chk
    P = P.merge(agg, on="parent_id", how="left").sort_values("n_events", ascending=False)
    P.to_csv(os.path.join(DER, "parent_corridors.csv"), index=False)

    # geometry outputs
    feats = []
    for k, R in enumerate(rlist):
        feats.append({"type": "Feature", "properties": {"route_key": k, "name": R["name"], "km": round(R["km"], 1),
                                                        "graph": R["graph"]},
                      "geometry": {"type": "LineString", "coordinates": np.round(R["ll"], 5).tolist()}})
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(DER, "corridor_routes.geojson"), "w"))
    feats = []
    for _, p in P.iterrows():
        ll = rlist[p.seed_route]["ll"]
        props = {k: (None if (isinstance(v, float) and not np.isfinite(v)) else (v.item() if hasattr(v, "item") else v))
                 for k, v in p.items()}
        feats.append({"type": "Feature", "properties": props,
                      "geometry": {"type": "LineString", "coordinates": np.round(ll, 5).tolist()}})
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(DER, "parent_corridors.geojson"), "w"), default=str)

    # ------------------------------------------------ report
    L = []
    p_ = L.append
    A = ec[ec.tier == "A_named_corridor"]
    p_(f"Road events: {len(ec)} (A {len(A)}, B {(ec.tier == 'B_generic_road').sum()}, C {(ec.tier == 'C_traveller_only').sum()})")
    p_("\nTier A outcome (method):\n" + A.method.value_counts().to_string())
    p_("\nTier A flags:\n" + A.flag.fillna("none").str.split(";").explode().value_counts().to_string())
    p_("\nTier A road graph used:\n" + A.road_graph.value_counts().to_string())
    p_(f"\nTier A events in a parent corridor: {A.parent_id.notna().sum()} of {len(A)}")
    BC = ec[ec.tier != "A_named_corridor"]
    p_("\nTier B/C assignment:\n" + pd.crosstab(BC.tier, BC.method.fillna("unassigned")).to_string())
    p_(f"\nDistinct routed corridor names (tier A): {A.corridor_std.nunique()} -> parent corridors: {len(P)}")
    for th in (1, 3, 5, 10):
        sub = P[P.n_events >= th]
        p_(f"  parents with >= {th:2d} events: {len(sub):4d}, holding {int(sub.n_events.sum())} events")
    for th in (3, 5):
        sub = P[P.n_2019on >= th]
        p_(f"  parents with >= {th} events since 2019: {len(sub)}")
    p_("\nTop 40 parent corridors:")
    cols = ["parent_id", "name", "n_events", "n_A", "n_BC", "n_2019on", "seed_km", "alt_extra_km",
            "med_event_to_route_km", "road_graph", "states", "member_names"]
    p_(P[cols].head(40).to_string(index=False, max_colwidth=70,
                                  formatters={"seed_km": "{:.0f}".format, "alt_extra_km": "{:.0f}".format,
                                              "med_event_to_route_km": "{:.1f}".format}))
    txt = "\n".join(L)
    open(os.path.join(OUT, "corridor_counts.txt"), "w").write(txt)
    print(txt)


if __name__ == "__main__":
    main()
