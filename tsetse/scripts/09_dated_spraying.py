"""Tsetse: dated spraying areas, traced from three journal articles, and what the dates allow.

Maps traced by eye (the articles were supplied by Blair and are NOT stored in the repo; the journals'
terms do not allow redistribution):
  (a) Davies, H. (1971), J. Appl. Ecol. 8: 563-578, Fig. 1 "Areas sprayed and reclaimed from tsetse by
      the Tsetse Unit in north-eastern Nigeria, 1955-70": areas A to N, each with its dry season
      printed on the map, and the two river systems sprayed in 1955-64 (dated from Davies 1964,
      J. Appl. Ecol. 1: 387-403: Komadugu Gana 1955-61, Kiyawa-Jama'are-Katagum 1961-64).
      Pixel coordinates: page 3 of the PDF rendered at 200 dpi, turned so north is up, then x0.8.
  (b) Spielberger, Na'isa and Abdurrahim (1977), Bull. ent. Res. 67: 589-598, Fig. 1 "Tsetse-infested
      areas in northern Nigeria sprayed in 1971-76": helicopter blocks with their seasons, the area
      cleared by ground teams 1959-76, and the country still infested in 1976 between Zaria, Kaduna,
      Jos and Bauchi. A sketch (its scale bar and its towns disagree by 15%), placed from six towns.
      Pixel coordinates: page 2 at 170 dpi, cropped at (106, 543).
A 'year' below is the calendar year in which the dry season ended (1964-65 -> 1965).
Not covered by any dated map found so far: ground spraying in blocks B and C in 1970-76 and
everything in 1976-78.

What is done with the dates
  1. traced areas against the totals the papers give;
  2. LGAs by when they were sprayed, and how they look today;
  3. the Zaria-Bauchi window: helicopter blocks, ground-sprayed country and country still infested
     in 1976, compared today;
  4. child survival around the spraying date (DHS 1990 and 2003 birth histories, clusters near a
     dated area).

Run:  python -I scripts/09_dated_spraying.py <dir with unzipped DHS files> [<Nigeria Watch LGA table from script 08>]
"""
import io
import os
import sys
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
from shapely.geometry import Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
DHS = sys.argv[1]
NW = sys.argv[2] if len(sys.argv) > 2 else None
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


def fit(ctrl):
    a = np.array([[c[0], c[1], 1.0] for c in ctrl])
    ll = np.array([[c[2], c[3]] for c in ctrl])
    co, *_ = np.linalg.lstsq(a, ll, rcond=None)
    r = a @ co - ll
    return (lambda pts: Polygon(np.c_[np.array(pts, float), np.ones(len(pts))] @ co).buffer(0)), np.hypot(r[:, 0] * 109, r[:, 1] * 111)


# ================================================================ (a) Davies 1971, Fig. 1
D_TOWNS = {"Gumel": (176, 240, 9.39, 12.63), "Hadejia": (365, 285, 10.04, 12.45), "Katagum": (447, 318, 10.35, 12.28), "Gashua": (634, 175, 11.05, 12.87),
           "Geidam": (872, 163, 11.93, 12.89), "Damasak": (1022, 110, 12.51, 13.10), "Dapchi": (750, 268, 11.49, 12.49), "Azare": (403, 481, 10.19, 11.68),
           "Potiskum": (638, 475, 11.08, 11.71), "Damaturu": (875, 465, 11.96, 11.75), "Maiduguri": (1197, 436, 13.15, 11.85), "Bama": (1340, 518, 13.69, 11.52),
           "Gwoza": (1358, 630, 13.69, 11.09), "Biu": (943, 758, 12.19, 10.61), "Gombe": (672, 845, 11.17, 10.29), "Mubi": (1238, 840, 13.27, 10.27),
           "Michika": (1265, 748, 13.39, 10.62), "Damboa": (1093, 613, 12.76, 11.16), "Misau": (475, 567, 10.47, 11.31), "Fika": (700, 585, 11.31, 11.29),
           "Nafada": (703, 635, 11.33, 11.10), "Kiyawa": (245, 455, 9.61, 11.78), "Birnin Kudu": (180, 537, 9.48, 11.45), "Askira": (1120, 733, 12.91, 10.65),
           "Garkida": (1050, 812, 12.57, 10.41), "Gombi": (1103, 858, 12.74, 10.16), "Hong": (1160, 845, 12.93, 10.23), "Nguru": (474, 172, 10.45, 12.88)}
d_geo, d_err = fit(list(D_TOWNS.values()))
# name: (year the dry season ended, first year for a range, outline)
D_AREAS = {
    "Komadugu Gana 1955-61": (1961, 1956, [(500, 480), (520, 440), (560, 400), (600, 360), (650, 310), (700, 275), (750, 258), (790, 268), (770, 285), (720, 300),
                                           (680, 330), (640, 370), (600, 410), (560, 450), (530, 490)]),
    "Kiyawa-Jama'are-Katagum 1961-64": (1964, 1962, [(175, 520), (200, 495), (250, 470), (300, 430), (350, 410), (400, 380), (440, 330), (460, 290), (480, 270),
                                                     (495, 275), (480, 310), (465, 345), (430, 400), (410, 440), (390, 470), (350, 470), (340, 440), (300, 455),
                                                     (270, 480), (260, 560), (245, 565), (245, 500), (215, 520), (190, 540)]),
    "A Katagum (Gorgoram) 1964-65": (1965, 1965, [(483, 258), (500, 240), (530, 215), (560, 190), (585, 180), (600, 185), (600, 205), (580, 215), (565, 225),
                                                  (555, 250), (550, 280), (530, 290), (510, 285), (495, 270)]),
    "B Komadugu Yobe (Geidam) 1965-66": (1966, 1966, [(850, 150), (865, 135), (900, 115), (935, 98), (945, 103), (930, 120), (895, 140), (875, 160), (855, 160)]),
    "C Komadugu Gana (Misau) 1965-66": (1966, 1966, [(400, 560), (430, 545), (430, 500), (445, 490), (470, 495), (490, 500), (500, 520), (520, 540), (510, 570),
                                                     (490, 595), (470, 610), (445, 605), (420, 590), (400, 580)]),
    "D Ngeji (Fika) 1963-64": (1964, 1964, [(560, 600), (575, 580), (595, 555), (610, 550), (625, 560), (625, 585), (650, 590), (665, 575), (690, 580), (715, 585),
                                            (720, 610), (715, 635), (690, 640), (650, 635), (620, 630), (600, 625), (585, 640), (570, 630)]),
    "E Michika 1963-64": (1964, 1964, [(1150, 683), (1180, 680), (1230, 675), (1270, 680), (1290, 705), (1285, 750), (1270, 775), (1235, 775), (1210, 790),
                                       (1195, 800), (1200, 760), (1180, 745), (1150, 740), (1150, 700)]),
    "F Yedseram (Mutube) 1964-65": (1965, 1965, [(1125, 640), (1150, 620), (1175, 595), (1210, 580), (1250, 580), (1255, 610), (1270, 650), (1270, 680),
                                                 (1230, 675), (1180, 680), (1150, 683), (1130, 665)]),
    "G Mubi-Uba 1966-67": (1967, 1967, [(1210, 790), (1235, 775), (1270, 775), (1285, 800), (1285, 850), (1270, 875), (1240, 880), (1215, 860), (1210, 825)]),
    "H Hawal 1966-67": (1967, 1967, [(900, 665), (910, 640), (940, 632), (980, 635), (1020, 645), (1060, 660), (1100, 675), (1150, 683), (1150, 700),
                                     (1110, 705), (1060, 720), (1030, 740), (990, 740), (960, 745), (935, 750), (925, 735), (905, 700)]),
    "I Biu-Askira 1967-68": (1968, 1968, [(925, 735), (935, 750), (960, 745), (990, 740), (1030, 740), (1060, 720), (1110, 705), (1150, 700), (1150, 740),
                                          (1125, 760), (1105, 790), (1100, 830), (1095, 875), (1060, 840), (1040, 815), (1000, 795), (960, 785), (940, 765)]),
    "J Hong-Gombi 1968-69": (1969, 1969, [(1105, 790), (1125, 760), (1150, 740), (1180, 745), (1200, 760), (1195, 800), (1185, 830), (1150, 850), (1125, 870),
                                          (1095, 875), (1100, 830)]),
    "K Gungeru (Damaturu) 1967-68": (1968, 1968, [(735, 520), (760, 495), (800, 480), (840, 475), (870, 490), (880, 520), (875, 560), (885, 600), (890, 640),
                                                  (870, 640), (860, 600), (840, 580), (800, 575), (775, 590), (760, 620), (740, 630), (730, 590), (735, 555)]),
    "L Mutwe 1968-69": (1969, 1969, [(775, 590), (800, 575), (840, 580), (860, 600), (870, 640), (840, 650), (800, 645), (770, 635), (760, 620)]),
    "M Gongola (S. Gari) 1969-70": (1970, 1970, [(480, 682), (505, 662), (540, 645), (560, 625), (585, 642), (620, 632), (650, 637), (700, 640), (705, 660),
                                                 (680, 680), (640, 685), (600, 680), (560, 685), (525, 705), (495, 700)]),
    "N Gongola (Nafada) 1969-70": (1970, 1970, [(640, 640), (700, 640), (740, 630), (770, 635), (800, 645), (840, 650), (890, 640), (900, 665), (905, 700),
                                                (880, 715), (840, 720), (800, 715), (760, 700), (720, 690), (680, 680), (640, 685)]),
}

# ================================================================ (b) Spielberger et al. 1977, Fig. 1
S_TOWNS = {"Kano": (485, 253, 8.52, 12.00), "Zaria": (315, 462, 7.71, 11.08), "Kaduna": (257, 578, 7.44, 10.52), "Bauchi": (778, 622, 9.84, 10.31),
           "Jos": (577, 712, 8.89, 9.92), "Kafanchan": (450, 779, 8.29, 9.58)}
s_geo, s_err = fit(list(S_TOWNS.values()))
S_HELI = {
    "helicopter 1971 (Anchau)": (1971, [(405, 455), (425, 445), (432, 470), (440, 505), (420, 510), (410, 480)]),
    "helicopter 1971-72": (1972, [(440, 505), (470, 510), (505, 525), (520, 520), (525, 545), (510, 570), (490, 575), (465, 560), (440, 540), (442, 510)]),
    "helicopter 1972-73": (1973, [(425, 445), (480, 412), (500, 440), (515, 480), (520, 520), (505, 525), (470, 510), (440, 505), (432, 470)]),
    "helicopter 1973-74 (west)": (1974, [(480, 412), (520, 405), (550, 415), (565, 440), (560, 480), (545, 520), (525, 545), (520, 520), (515, 480), (500, 440)]),
    "helicopter 1973-74 (north of Bauchi)": (1974, [(608, 450), (630, 437), (665, 440), (690, 460), (695, 470), (605, 472)]),
    "helicopter 1974-75 (north of Bauchi)": (1975, [(605, 472), (695, 470), (705, 490), (690, 510), (650, 512), (615, 505), (600, 485)]),
    "helicopter 1974-75 (west of Bauchi)": (1975, [(592, 585), (640, 575), (690, 560), (710, 530), (722, 535), (715, 580), (710, 620), (700, 650), (670, 668),
                                                   (630, 672), (600, 650), (592, 610)]),
    "helicopter 1975-76 (south of Kaduna)": (1976, [(192, 681), (215, 661), (250, 641), (290, 634), (330, 641), (350, 661), (355, 696), (330, 711), (305, 716),
                                                    (300, 746), (270, 764), (230, 766), (200, 756), (190, 726)]),
}
S_WINDOW = [(50, 215), (805, 215), (805, 780), (50, 780)]
S_INFESTED = [(50, 325), (160, 300), (170, 345), (190, 385), (195, 430), (215, 475), (208, 520), (195, 565), (200, 600), (230, 612), (262, 605), (275, 575),
              (295, 545), (320, 515), (345, 480), (350, 455), (380, 460), (405, 455), (410, 480), (420, 510), (442, 510), (440, 540), (465, 560), (490, 575),
              (510, 570), (535, 590), (592, 600), (592, 610), (600, 650), (585, 680), (565, 700), (560, 740), (575, 745), (620, 740), (660, 722), (700, 695),
              (740, 668), (770, 645), (805, 625), (805, 780), (50, 780)]

z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
nga = unary_union(g.geometry.buffer(0))
gm = g.to_crs(32632)
gm["geometry"] = gm.buffer(0)

rows = [{"name": k, "year": v[0], "first_year": v[1], "method": "ground", "source": "Davies 1971", "geometry": d_geo(v[2]).intersection(nga)}
        for k, v in D_AREAS.items()]
rows += [{"name": k, "year": v[0], "first_year": v[0], "method": "helicopter", "source": "Spielberger et al. 1977", "geometry": s_geo(v[1]).intersection(nga)}
         for k, v in S_HELI.items()]
sp = gpd.GeoDataFrame(rows, crs=4326)
heli_u = unary_union(list(sp[sp.method == "helicopter"].geometry))
window = s_geo(S_WINDOW).intersection(nga)
infested = s_geo(S_INFESTED).intersection(nga).difference(heli_u)
sp.to_file(os.path.join(HERE, "data", "derived", "spraying_dated.geojson"), driver="GeoJSON")
gpd.GeoDataFrame({"name": ["map window", "still infested in 1976"]}, geometry=[window, infested], crs=4326).to_file(
    os.path.join(HERE, "data", "derived", "spielberger1977_window.geojson"), driver="GeoJSON")
spm = sp.to_crs(32632)
spm["geometry"] = spm.buffer(0)
spm["km2"] = spm.area / 1e6
win_m, inf_m = [gpd.GeoSeries([x], crs=4326).to_crs(32632).buffer(0).iloc[0] for x in (window, infested)]

say("TSETSE: DATED SPRAYING AREAS AND WHAT THE DATES ALLOW (descriptive)")
say(f"Davies (1971) map placed with {len(D_TOWNS)} towns: mean error {d_err.mean():.0f} km, largest {d_err.max():.0f} km ({list(D_TOWNS)[d_err.argmax()]})")
say(f"Spielberger et al. (1977) map placed with {len(S_TOWNS)} towns: mean error {s_err.mean():.0f} km, largest {s_err.max():.0f} km ({list(S_TOWNS)[s_err.argmax()]})")
say("\n1. TRACED AREAS")
for _, r in spm.iterrows():
    say(f"    {r['name']:<40} {r.km2:>7,.0f} km2")
an = spm[spm.name.str.match(r"^[A-N] ")].km2.sum()
say(f"  Areas A-N traced: {an:,.0f} km2. Davies gives 24,430 km2 of infested country reclaimed in A-N and 48,540 km2 made safe.")
say(f"  1955-64 river systems traced: {spm[spm.year <= 1964][~spm.name.str.match(r'^[A-N] ')].km2.sum():,.0f} km2 (Davies 1964: 3,140 km2 infested, 20,200 km2 made safe)")
say(f"  Helicopter blocks traced: {spm[spm.method == 'helicopter'].km2.sum():,.0f} km2 (Bourn's table: 11,906 km2 by helicopter 1970-78; the paper reports about 10,000 km2 to 1976)")
say(f"  Country still infested in 1976 inside the map window: {inf_m.area / 1e6:,.0f} km2 of {win_m.area / 1e6:,.0f} km2")

# ================================================================ LGA dates
d = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_other_outcomes.csv"))
ov = np.column_stack([gm.intersection(geom).area.values for geom in spm.geometry]) / gm.area.values[:, None]
pt = gm.representative_point()
dist = np.column_stack([pt.distance(geom).values for geom in spm.geometry]) / 1000
best = np.where(ov.max(axis=1) >= 0.20, ov.argmax(axis=1), np.where(dist.min(axis=1) <= 30, dist.argmin(axis=1), -1))
g["spray_year"] = np.where(best >= 0, spm.year.values[np.clip(best, 0, None)], np.nan)
g["spray_method"] = np.where(best >= 0, spm.method.values[np.clip(best, 0, None)], "")
g["spray_overlap"] = ov.sum(axis=1)
g["in_window"] = (gm.intersection(win_m).area.values / gm.area.values) >= 0.5
g["infested76"] = (gm.intersection(inf_m).area.values / gm.area.values) >= 0.5
g["heli"] = (gm.intersection(gpd.GeoSeries([heli_u], crs=4326).to_crs(32632).buffer(0).iloc[0]).area.values / gm.area.values) >= 0.2
d = d.merge(g[["GID_2", "spray_year", "spray_method", "spray_overlap", "in_window", "infested76", "heli"]], on="GID_2")
if NW:
    d = d.merge(pd.read_csv(NW)[["GID_2", "nw_events", "nw_deaths"]], on="GID_2", how="left").fillna({"nw_events": 0, "nw_deaths": 0})
else:
    d["nw_events"] = np.nan


def row(s):
    p = max(s["pop"].sum(), 1)
    w = s.area_km2
    return (f"n={len(s):>3}  people/km2 {p / max(w.sum(), 1):>4.0f}  cropland {np.average(s['crop'], weights=w):>4.0%}  trees {np.average(s['tree'], weights=w):>4.0%}  "
            f"clashes (NW) {1e5 * s.nw_events.sum() / p:>5.2f}  kidnap {1e5 * s.kidnap.sum() / p:>5.2f}  raids {1e5 * s.raid.sum() / p:>5.2f}  communal {1e5 * s.communal.sum() / p:>6.2f}  rain {s.rain_mm.mean():>5.0f}")


say("\n2. LGAs BY WHEN THEY WERE SPRAYED (20% or more of the LGA in a dated area, or its centre within 30 km of one), and today")
say("   people per km2; cropland and tree share 2021; per 100,000 people: Nigeria Watch cattle-grazing events 2006-26, ACLED kidnappings, raids, communal 2010-24")
d["period"] = pd.cut(d.spray_year, [1950, 1964, 1967, 1970, 1976], labels=["ground 1956-64", "ground 1965-67", "ground 1968-70", "helicopter 1971-76"])
for k, s in d.groupby("period", observed=True):
    say(f"  {k:<20} {row(s)}")
say(f"  {'blocks A-C, undated':<20} {row(d[d.block.isin(['A', 'B', 'C']) & d.spray_year.isna()])}")
say(f"  {'blocks D-E, undated':<20} {row(d[d.block.isin(['D', 'E']) & d.spray_year.isna()])}")
s = d[d.spray_year.notna() & (d.spray_method == "ground")].copy()
s["yr"] = s.spray_year - 1960
for dep in ["ldens", "crop", "tree"]:
    m = pf.feols(f"{dep} ~ yr + rain_mm", data=s, vcov="hetero")
    say(f"  ground-sprayed LGAs only (n={m._N}): {dep} on year sprayed, controlling for rainfall: {m.coef()['yr']:+.3f} per year ({m.se()['yr']:.3f})")

say("\n3. THE ZARIA-BAUCHI WINDOW (Spielberger's map): LGAs with half or more of their land in the window")
w = d[d.in_window].copy()
w["grp"] = np.where(w.heli, "helicopter-sprayed 1971-76", np.where(w.infested76, "still infested in 1976", "ground-sprayed or fly-free by 1976"))
for k in ["ground-sprayed or fly-free by 1976", "helicopter-sprayed 1971-76", "still infested in 1976"]:
    s = w[w.grp == k]
    say(f"  {k:<36} {row(s)}")
    say(f"      {', '.join(f'{a} {b}' for a, b in s.NAME_1.value_counts().items())}")
say("  Still infested in 1976 against helicopter-sprayed, state fixed effects and rainfall (log points for counts; shares for land cover)")
q = w[w.grp != "ground-sprayed or fly-free by 1976"].copy()
q["inf"] = (q.grp == "still infested in 1976").astype(int)
q["rain"] = q.rain_mm / 1000
q["nw_r"] = q.nw_events.round()
for dep, kind in [("ldens", "ols"), ("crop", "ols"), ("tree", "ols"), ("nw_r", "pois"), ("kidnap", "pois"), ("raid", "pois"), ("communal", "pois"), ("bandit", "pois")]:
    try:
        m = (pf.feols(f"{dep} ~ inf + rain | NAME_1", data=q, vcov="hetero") if kind == "ols"
             else pf.fepois(f"{dep} ~ inf + rain | NAME_1", data=q, offset="lpop", vcov="hetero"))
        say(f"    {dep:<9} still infested {m.coef()['inf']:+.2f} ({m.se()['inf']:.2f})   n={m._N}")
    except Exception as ex:  # too few events
        say(f"    {dep:<9} not estimable ({type(ex).__name__})")

# ================================================================ 4. child survival around the spraying date
births = []
for yr, br, ge in [(1990, "NGBR21DT/NGBR21FL.dta", "NGGE23FL/NGGE23FL.shp"), (2003, "NGBR4BDT/NGBR4BFL.dta", "NGGE4BFL/NGGE4BFL.shp")]:
    b = pd.read_stata(os.path.join(DHS, br), columns=["v001", "v008", "b3", "b5", "b7"], convert_categoricals=False)
    xy = gpd.read_file(os.path.join(DHS, ge))[["DHSCLUST", "LATNUM", "LONGNUM", "geometry"]]
    xy = xy[(xy.LATNUM != 0) & (xy.LONGNUM != 0)].to_crs(32632)
    dd = np.column_stack([xy.distance(geom).values for geom in spm.geometry]) / 1000
    xy["spray_year"] = np.where(dd.min(axis=1) <= 20, spm.year.values[dd.argmin(axis=1)], np.nan)
    xy["first_year"] = np.where(dd.min(axis=1) <= 20, spm.first_year.values[dd.argmin(axis=1)], np.nan)
    xy["near"] = xy.LATNUM >= 9.5
    xy["infested76"] = xy.within(inf_m)
    b = b.merge(xy[["DHSCLUST", "spray_year", "first_year", "near", "infested76"]], left_on="v001", right_on="DHSCLUST")
    b["cid"] = yr * 10000 + b.v001.astype(int)
    births.append(b)
b = pd.concat(births, ignore_index=True)
b["byear"] = 1900 + (b.b3 - 1) // 12
b["inf"] = np.where(b.v008 - b.b3 >= 12, ((b.b5 == 0) & (b.b7 < 12)).astype(float), np.nan) * 1000
b["u5"] = np.where(b.v008 - b.b3 >= 60, ((b.b5 == 0) & (b.b7 < 60)).astype(float), np.nan) * 1000
b = b[b.byear.between(1955, 2002) & b.near].copy()
t = b[b.spray_year.notna()].copy()
t["rel"] = t.byear - t.spray_year
say("\n4. CHILD SURVIVAL AROUND THE SPRAYING DATE (DHS 1990 and 2003; clusters within 20 km of a dated area)")
say(f"  Clusters near a dated area: {t.cid.nunique()}; births there: {len(t):,}; born before the area was sprayed: {int((t.byear < t.first_year).sum())}; "
    f"comparison clusters (north of 9.5N, no dated area nearby): {b[b.spray_year.isna()].cid.nunique()}")
t["relbin"] = pd.cut(t.rel, [-30, -6, -1, 4, 9, 14, 19, 50], labels=["6+ before", "1-5 before", "0-4 after", "5-9 after", "10-14 after", "15-19 after", "20+ after"])
tab = t.groupby("relbin", observed=True).agg(infant=("inf", "mean"), n_inf=("inf", "count"), under5=("u5", "mean"), n_u5=("u5", "count"))
say("  years from spraying   deaths before 1 per 1,000 (births)   deaths before 5 per 1,000 (births)")
for k, r in tab.iterrows():
    say(f"    {k:<14}        {r.infant:>5.0f} ({int(r.n_inf):>4})                        {r.under5:>5.0f} ({int(r.n_u5):>4})")
b["post"] = ((b.byear > b.spray_year) & b.spray_year.notna()).astype(int)
b["during"] = (b.spray_year.notna() & (b.byear >= b.first_year) & (b.byear <= b.spray_year)).astype(int)
for dep, lab in [("inf", "before age 1"), ("u5", "before age 5")]:
    q = b.dropna(subset=[dep])
    m = pf.feols(f"{dep} ~ post + during | cid + byear", data=q, vcov={"CRV1": "cid"})
    say(f"  deaths {lab} per 1,000, born after spraying against born before, cluster and birth-year fixed effects: {m.coef()['post']:+.0f} ({m.se()['post']:.0f})   n={m._N}")

d.drop(columns=[c for c in ["nw_events", "nw_deaths"] if c in d]).round(4)[["GID_2", "NAME_1", "NAME_2", "spray_year", "spray_method", "spray_overlap", "in_window", "infested76", "heli"]].to_csv(
    os.path.join(HERE, "data", "derived", "lga_spray_dates.csv"), index=False)
open(os.path.join(HERE, "output", "dated_spraying.txt"), "w").write("\n".join(OUT) + "\n")
