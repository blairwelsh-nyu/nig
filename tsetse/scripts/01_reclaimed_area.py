"""Trace the area reclaimed from tsetse by 1975 (Davies 1977, as reproduced in Majekodunmi 2012,
Figure 1.2) and tie it to real coordinates.

The map image is 598 x 368 pixels, about 2.3 km a pixel, and is a hand-drawn sketch. Town dots and
boundary points below were read off the image by eye against a pixel grid. Expect errors of
10-30 km. The north-east corner is uncertain: between Geidam and Potiskum the map shows narrow
loops along the river valleys that I could not read as inside or outside, so the boundary there is
drawn straight from Geidam to Potiskum. East of the international border the polygon is extended
and then cut to Nigeria.

Writes data/derived/reclaimed_1975.geojson and prints the fit of the control points.
Run:  python -I scripts/01_reclaimed_area.py
"""
import io
import os
import zipfile

import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)

# town: (pixel x, pixel y, lon, lat)
TOWNS = {
    "Sokoto": (131, 35, 5.24, 13.06), "Katsina": (229, 39, 7.60, 12.99), "Kano": (266, 79, 8.52, 12.00),
    "Zaria": (228, 114, 7.71, 11.08), "Kaduna": (213, 131, 7.44, 10.52), "Kontagora": (137, 140, 5.47, 10.40),
    "Minna": (182, 165, 6.56, 9.61), "Jos": (279, 160, 8.89, 9.92), "Bauchi": (321, 140, 9.84, 10.31),
    "Ilorin": (97, 211, 4.55, 8.50), "Ibadan": (68, 247, 3.90, 7.38), "Lagos": (48, 282, 3.39, 6.45),
    "Lokoja": (187, 237, 6.74, 7.80), "Makurdi": (265, 240, 8.53, 7.73), "Benin": (140, 284, 5.62, 6.34),
    "Enugu": (218, 287, 7.50, 6.44), "Onitsha": (187, 297, 6.78, 6.15), "Ogoja": (270, 283, 8.80, 6.66),
    "Calabar": (258, 340, 8.32, 4.96), "Port Harcourt": (197, 345, 7.01, 4.78), "Geidam": (419, 32, 11.93, 12.89),
    "Potiskum": (372, 88, 11.08, 11.71), "Azare": (337, 90, 10.19, 11.68), "Maiduguri": (453, 81, 13.15, 11.85),
    "Yola": (429, 180, 12.46, 9.21),
}
# boundary of the reclaimed area, pixel coordinates, clockwise from the north-west corner
BOUNDARY = [
    (204, 48), (215, 48), (228, 50), (234, 60), (240, 70), (250, 78), (262, 82), (269, 80), (285, 70), (299, 63),
    (332, 50), (359, 43), (392, 35), (419, 32),                                   # Kano to Geidam
    (400, 45), (392, 55), (380, 70), (372, 85),                                   # Geidam to Potiskum (uncertain)
    (385, 88), (395, 86), (410, 90), (430, 90), (455, 82), (480, 70), (497, 62),  # Potiskum, Maiduguri, border
    (540, 62), (540, 217), (424, 217),                                            # beyond the border, cut later
    (409, 217), (406, 210), (405, 202), (396, 200), (382, 197), (374, 193), (366, 190), (366, 185), (369, 180),
    (372, 173), (370, 160), (368, 147), (373, 133), (372, 127), (362, 126), (346, 128), (329, 132), (321, 138),
    (312, 147), (299, 154), (286, 150), (283, 147), (267, 142), (253, 137), (245, 125), (238, 117), (230, 113),
    (213, 113), (200, 112), (199, 100), (199, 90), (194, 77), (195, 67), (200, 53),
]

px = np.array([[v[0], v[1]] for v in TOWNS.values()], float)
ll = np.array([[v[2], v[3]] for v in TOWNS.values()], float)
A = np.c_[px, np.ones(len(px))]
coef, *_ = np.linalg.lstsq(A, ll, rcond=None)          # affine: pixel -> lon, lat
res = A @ coef - ll
km = np.hypot(res[:, 0] * 109, res[:, 1] * 111)
print("control points:", len(px), "| mean error %.0f km, largest %.0f km (%s)" % (km.mean(), km.max(), list(TOWNS)[km.argmax()]))
for n, e in sorted(zip(TOWNS, km), key=lambda t: -t[1])[:6]:
    print("   %-14s %.0f km" % (n, e))
print("pixel size: %.1f km east-west, %.1f km north-south" % (abs(coef[0, 0]) * 109, abs(coef[1, 1]) * 111))

b = np.array(BOUNDARY, float)
poly = Polygon(np.c_[b, np.ones(len(b))] @ coef)
z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))
nga = g.dissolve().geometry.iloc[0]
rec = gpd.GeoDataFrame({"name": ["reclaimed by 1975 (Davies 1977), traced by eye"]}, geometry=[poly.buffer(0).intersection(nga)], crs=4326)
rec.to_file(os.path.join(HERE, "data", "derived", "reclaimed_1975.geojson"), driver="GeoJSON")
a = rec.to_crs(32632).area.iloc[0] / 1e6
print("reclaimed area inside Nigeria: %.0f km2 (%.1f%% of the country)" % (a, 100 * a / (g.to_crs(32632).area.sum() / 1e6)))
inside = g[g.representative_point().within(rec.geometry.iloc[0])]
print("LGAs with their centre inside:", len(inside), "| by state:", inside.NAME_1.value_counts().to_dict())
