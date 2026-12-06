"""Tsetse: herder-related violence on either side of the edge of the area reclaimed by 1975.

Unit: LGA (774). Distance is from the LGA's interior point to the southern and western edge of the
reclaimed area (the edge that faced country still infested in 1975). Positive = inside. The northern
edge faces the Sahel, which never had tsetse, and is not used.

Outcome: ACLED events with a Fulani, pastoralist or herder actor, 2010-2024. Comparison outcome: all
other violent events. Both per 100,000 people (WorldPop 2015).

Choices fixed before looking: distance bands of 50 km out to 200 km; Poisson with log population as
offset, a quadratic in latitude and longitude, clustered by state; bandwidths 100 and 200 km.
Descriptive only. The edge was traced by eye from a sketch map and is good to perhaps 10-30 km.

Run:  python -I scripts/02_frontier_first_look.py
"""
import io
import os
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
import rasterio
from rasterio import features
from shapely.geometry import LineString

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
rec = gpd.read_file(os.path.join(HERE, "data", "derived", "reclaimed_1975.geojson"))

# southern and western edge: boundary points of the traced polygon from the Benue crossing round to the north-west corner
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("trace", os.path.join(HERE, "scripts", "01_reclaimed_area.py"))
src = open(os.path.join(HERE, "scripts", "01_reclaimed_area.py")).read()
ns = {}
exec(src[src.index("TOWNS = {"):src.index("px = np.array")], ns)
px = np.array([[v[0], v[1]] for v in ns["TOWNS"].values()], float)
ll = np.array([[v[2], v[3]] for v in ns["TOWNS"].values()], float)
coef, *_ = np.linalg.lstsq(np.c_[px, np.ones(len(px))], ll, rcond=None)
b = np.array(ns["BOUNDARY"], float)
i0 = ns["BOUNDARY"].index((424, 217))
edge_px = np.vstack([b[i0:], b[:1]])
edge = gpd.GeoSeries([LineString(np.c_[edge_px, np.ones(len(edge_px))] @ coef)], crs=4326).to_crs(32632).iloc[0]

gm = g.to_crs(32632)
pt = gm.representative_point()
inside = pt.within(rec.to_crs(32632).geometry.iloc[0]).values
g["dist_km"] = pt.distance(edge).values / 1000 * np.where(inside, 1, -1)
g["inside"] = inside.astype(int)
g["lat"], g["lon"] = g.to_crs(4326).representative_point().y.values, g.to_crs(4326).representative_point().x.values
g["area_km2"] = gm.area.values / 1e6

# population
wp = os.path.join(ROOT, "highway_kidnappings", "data", "raw", "worldpop", "nga_ppp_2015_1km_Aggregated.tif")
with rasterio.open(wp) as r:
    pop = r.read(1)
    pop = np.where(pop > 0, pop, 0)
    ids = features.rasterize(((geom, i + 1) for i, geom in enumerate(g.to_crs(r.crs).geometry)), out_shape=pop.shape, transform=r.transform, fill=0)
g["pop"] = np.bincount(ids.ravel(), weights=pop.ravel(), minlength=len(g) + 1)[1:]

# events
a = pd.read_csv(os.path.join(ROOT, "nigeria_acled.csv"), low_memory=False)
a["year"] = pd.to_datetime(a.event_date).dt.year
a = a[a.year.between(2010, 2024)]
actors = a.actor1.fillna("") + "|" + a.actor2.fillna("") + "|" + a.assoc_actor_1.fillna("") + "|" + a.assoc_actor_2.fillna("")
a["herder"] = actors.str.contains("Fulani|Pastoralist|Herder", case=False, regex=True)
a["other"] = a.event_type.isin(["Battles", "Explosions/Remote violence", "Violence against civilians", "Riots"]) & ~a.herder
ev = gpd.GeoDataFrame(a[["herder", "other", "fatalities"]], geometry=gpd.points_from_xy(a.longitude, a.latitude), crs=4326)
j = gpd.sjoin(ev, g[["GID_2", "geometry"]], predicate="within")
g = g.merge(j.groupby("GID_2").agg(herder=("herder", "sum"), other=("other", "sum")).reset_index(), how="left").fillna({"herder": 0, "other": 0})
g.drop(columns="geometry").to_csv(os.path.join(HERE, "data", "derived", "lga_frontier.csv"), index=False)

say("TSETSE: HERDER-RELATED VIOLENCE EITHER SIDE OF THE EDGE OF THE AREA RECLAIMED BY 1975 (descriptive)")
say(f"LGAs {len(g)}; inside the reclaimed area {g.inside.sum()}. Herder-related events 2010-2024: {int(g.herder.sum()):,} "
    f"({int(g[g.inside == 1].herder.sum())} inside, {g[g.inside == 1].herder.sum() / g.herder.sum():.0%}). "
    f"Population inside: {g[g.inside == 1]['pop'].sum() / g['pop'].sum():.0%}; land: {g[g.inside == 1].area_km2.sum() / g.area_km2.sum():.0%}.")

bins = [-1e4, -200, -150, -100, -50, 0, 50, 100, 150, 200, 1e4]
labs = ["outside >200", "outside 150-200", "outside 100-150", "outside 50-100", "outside 0-50",
        "inside 0-50", "inside 50-100", "inside 100-150", "inside 150-200", "inside >200"]
g["band"] = pd.cut(g.dist_km, bins, labels=labs)
t = g.groupby("band", observed=True).agg(lgas=("GID_2", "size"), pop=("pop", "sum"), herder=("herder", "sum"), other=("other", "sum"), lat=("lat", "mean"))
t["herder_per_100k"] = 1e5 * t.herder / t["pop"]
t["other_per_100k"] = 1e5 * t.other / t["pop"]
t["herder_share_of_all"] = t.herder / (t.herder + t.other)
say("\nBy distance to the southern and western edge (km): LGAs, mean latitude, events per 100,000 people, herder share of all violent events")
for k, r in t.iterrows():
    say(f"  {k:<16} {int(r.lgas):>4}  {r.lat:>5.1f}N   herder {r.herder_per_100k:>5.2f}   other {r.other_per_100k:>6.2f}   share {r.herder_share_of_all:.0%}")

g["lpop"] = np.log(g["pop"].clip(lower=1))
for v in ["lat", "lon"]:
    g[v + "c"] = g[v] - g[v].mean()
say("\nPoisson, coefficient on 'inside' (log points), population offset, clustered by state")
for bw in [100, 200]:
    s = g[g.dist_km.abs() <= bw].copy()
    for dep in ["herder", "other"]:
        for lab, rhs in [("no controls", "inside"), ("distance each side", "inside + dist_km + inside:dist_km"),
                         ("quadratic in latitude and longitude", "inside + latc + lonc + I(latc**2) + I(lonc**2) + latc:lonc")]:
            m = pf.fepois(f"{dep} ~ {rhs}", data=s, offset="lpop", vcov={"CRV1": "NAME_1"})
            say(f"  within {bw} km (n={len(s)}, inside {int(s.inside.sum())})  {dep:<6} {lab:<36} {m.coef()['inside']:+.2f} ({m.se()['inside']:.2f})")

# ---- which part of the edge, and leaving out the best-known hot spots
iz = ns["BOUNDARY"].index((230, 113))
def ls(pts):
    pts = np.array(pts, float)
    return gpd.GeoSeries([LineString(np.c_[pts, np.ones(len(pts))] @ coef)], crs=4326).to_crs(32632).iloc[0]
south, west = ls(ns["BOUNDARY"][i0:iz + 1]), ls(ns["BOUNDARY"][iz:] + ns["BOUNDARY"][:1])
g["seg"] = np.where(pt.distance(south).values <= pt.distance(west).values, "south", "west")
say("\nWithin 100 km of the edge, events per 100,000 people, by part of the edge and with states left out")
def rate(s_, col):
    return 1e5 * s_[col].sum() / s_["pop"].sum()
near = g[g.dist_km.abs() <= 100]
for lab, s_ in [("southern edge (Zaria - Bauchi - Benue - Yola)", near[near.seg == "south"]), ("western edge (Katsina - Zaria)", near[near.seg == "west"]),
                ("all, without Plateau", near[near.NAME_1 != "Plateau"]), ("all, without Plateau, Zamfara, Katsina", near[~near.NAME_1.isin(["Plateau", "Zamfara", "Katsina"])]),
                ("Kaduna only (LGAs on both sides)", near[near.NAME_1 == "Kaduna"]), ("Bauchi only", near[near.NAME_1 == "Bauchi"]),
                ("Taraba and Adamawa only", near[near.NAME_1.isin(["Taraba", "Adamawa"])])]:
    o, i_ = s_[s_.inside == 0], s_[s_.inside == 1]
    say(f"  {lab:<46} outside (n={len(o):>2}): herder {rate(o, 'herder'):>5.2f}, other {rate(o, 'other'):>6.2f}   "
        f"inside (n={len(i_):>2}): herder {rate(i_, 'herder'):>5.2f}, other {rate(i_, 'other'):>6.2f}")

say("\nStates of LGAs within 100 km of the edge: inside " + str(g[(g.dist_km.abs() <= 100) & (g.inside == 1)].NAME_1.value_counts().to_dict()))
say("                                           outside " + str(g[(g.dist_km.abs() <= 100) & (g.inside == 0)].NAME_1.value_counts().to_dict()))
open(os.path.join(HERE, "output", "frontier_first_look.txt"), "w").write("\n".join(OUT) + "\n")
