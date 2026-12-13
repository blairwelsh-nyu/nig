"""Put every DHS cluster in a present-day LGA and list each LGA's headquarters point.

Run from new_states/:  python -I lga/code/01_clusters_lga.py <folder with unzipped DHS GPS files> <folder with HDX COD-AB geojson>
Writes lga/data/derived/clusters_lga.csv (not committed: cluster coordinates) and lga/data/lga_hq.csv (committed).

Headquarters: HDX COD-AB "admincapitals" points of level 2, attached to the LGA polygon they fall in.
Where a polygon holds more than one such point, the one whose name matches the LGA is kept, else the
first. LGAs with no point get none (no centroid is substituted).
"""
import glob, os, sys, warnings; warnings.simplefilter("ignore")
import pandas as pd, geopandas as gpd
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D, H = sys.argv[1], sys.argv[2]
a = gpd.read_file(os.path.join(H, "nga_admin2.geojson"))[["adm2_pcode", "adm2_name", "adm1_name", "geometry"]]
a.columns = ["pcode", "lga", "state", "geometry"]
c = gpd.read_file(os.path.join(H, "nga_admincapitals.geojson")); c = c[c.adm_p_lvl == 2][["name", "geometry"]]
j = gpd.sjoin(c, a, predicate="within").drop(columns="index_right")
j["match"] = [n.lower().replace("-", " ") in l.lower().replace("-", " ") or l.lower().replace("-", " ") in n.lower().replace("-", " ") for n, l in zip(j.name, j.lga)]
j = j.sort_values("match", ascending=False).drop_duplicates("pcode")
hq = a.drop(columns="geometry").merge(pd.DataFrame({"pcode": j.pcode, "hq_name": j.name, "hq_lat": j.geometry.y.round(4), "hq_lon": j.geometry.x.round(4)}), how="left")
hq.sort_values("pcode").to_csv(os.path.join(HERE, "data", "lga_hq.csv"), index=False)
print("LGAs", len(hq), "with a headquarters point", int(hq.hq_lat.notna().sum()))

GE = {1990: "NGGE23FL", 2003: "NGGE4BFL", 2008: "NGGE52FL", 2013: "NGGE6AFL", 2018: "NGGE7BFL", 2023: "NGGE8AFL"}
am = a.to_crs(32632); rows = []
for yr, stem in GE.items():
    f = [x for x in glob.glob(os.path.join(D, "**", stem + ".shp"), recursive=True) if "__MACOSX" not in x]
    g = gpd.read_file(f[0]); g = g[(g.LATNUM != 0) | (g.LONGNUM != 0)]
    g = gpd.GeoDataFrame({"survey": yr, "cluster": g.DHSCLUST.astype(int), "urban": (g.URBAN_RURA == "U").astype(int),
                          "lat": g.LATNUM, "lon": g.LONGNUM}, geometry=gpd.points_from_xy(g.LONGNUM, g.LATNUM), crs=4326).to_crs(32632)
    g = gpd.sjoin_nearest(g, am, max_distance=5000, distance_col="d_in").drop(columns="index_right").drop_duplicates(["survey", "cluster"])
    g["edge_km"] = (g.geometry.distance(gpd.GeoSeries(am.set_index("pcode").boundary.reindex(g.pcode).values, index=g.index, crs=32632), align=False) / 1000).round(2)
    rows.append(pd.DataFrame(g.drop(columns=["geometry", "d_in"])))
cl = pd.concat(rows); cl.to_csv(os.path.join(HERE, "data", "derived", "clusters_lga.csv"), index=False)
print(cl.groupby("survey").size().to_dict()); print("LGAs with a cluster:", cl.pcode.nunique())
print("share of clusters within 2 km / 5 km of their LGA's edge:", round((cl.edge_km < 2).mean(), 2), round((cl.edge_km < 5).mean(), 2))
