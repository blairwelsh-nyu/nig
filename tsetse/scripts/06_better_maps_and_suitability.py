"""Tsetse: better maps of the campaign, and a climate index of where the fly can live.

Three maps are traced by eye here and placed on the ground.
  (a) Na'isa (1979) "Tsetse eradication blocks in Nigeria", as reproduced in an ILCA review hosted by
      FAO (image 1641 px wide, with towns and latitude ticks). Blocks A-E and the G. morsitans belts
      inside them. The source gives each block's area, which is used to check the tracing.
  (b) Bourn (1983, Oxford D.Phil.) Figure 4.1 "Changes in G. morsitans belts". Three classes:
      belts inside the eradication zone (cleared by the programme), belts outside it whose former
      limits are drawn dashed (gone or shrunk without spraying), and belts still there in 1980.
      The figure has no towns, so it is placed from points on the national border and the rivers.
  (c) Bourn's Figure 2.6 "Tsetse eradication zone (after T.T.D., 1978)": the area treated by 1978.
      A sketch; placed from border and river points.
None of the three images is stored in the repo except small copies with a source note.

Then, for LGAs:
  1. traced areas against the published ones;
  2. violence by block (script 03 used a much rougher block map and drew block A too large);
  3. violence and population density by Bourn's three belt classes;
  4. Alsan's (2015) suitability index (script 05) by block and class;
  5. the edge comparison of script 03 again, adding the index, and using the 1978 zone in place of
     the 1975 area;
  6. Alsan's logic inside Nigeria: does suitability go with fewer people and more herder violence
     outside the cleared area, and does that link vanish inside it?

Run:  python -I scripts/06_better_maps_and_suitability.py <dir with unzipped DHS files>
"""
import io
import os
import sys
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import pyfixest as pf
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(HERE)
DHS = sys.argv[1]
OUT = []


def say(*x):
    line = " ".join(str(v) for v in x)
    OUT.append(line)
    print(line)


def fit(ctrl):
    """Least-squares affine from pixel to lon/lat; control points may give only one coordinate."""
    a = np.array([[c[0], c[1], 1.0] for c in ctrl])
    kx = [i for i, c in enumerate(ctrl) if c[2] is not None]
    ky = [i for i, c in enumerate(ctrl) if c[3] is not None]
    cx, *_ = np.linalg.lstsq(a[kx], np.array([ctrl[i][2] for i in kx]), rcond=None)
    cy, *_ = np.linalg.lstsq(a[ky], np.array([ctrl[i][3] for i in ky]), rcond=None)
    both = [i for i in kx if i in ky]
    err = np.array([np.hypot((a[i] @ cx - ctrl[i][2]) * 109, (a[i] @ cy - ctrl[i][3]) * 111) for i in both])

    def geo(pts):
        p = np.c_[np.array(pts, float), np.ones(len(pts))]
        return Polygon(np.c_[p @ cx, p @ cy]).buffer(0)

    def point(q):
        return (float(np.array([q[0], q[1], 1.0]) @ cx), float(np.array([q[0], q[1], 1.0]) @ cy))
    return geo, err, point


def blob(x, y, r):
    return [(x + r * np.cos(t), y + r * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 9)[:-1]]


# ================================================================ (a) Na'isa 1979
NA_CTRL = [(438, 153, 7.60, 12.99), (957, 178, 10.45, 12.88), (1217, 178, 11.93, 12.89), (598, 333, 8.52, 12.00), (905, 394, 10.19, 11.68),
           (1228, 383, 11.96, 11.75), (1438, 361, 13.15, 11.85), (462, 498, 7.71, 11.08), (404, 608, 7.44, 10.52), (668, 720, 8.89, 9.92),
           (838, 647, 9.84, 10.31), (1073, 653, 11.17, 10.29), (1268, 594, 12.19, 10.61), (617, 903, 8.94, 8.94),
           (10, 148, None, 13.0), (10, 332, None, 12.0), (10, 516, None, 11.0), (10, 700, None, 10.0), (10, 884, None, 9.0), (10, 1066, None, 8.0)]
na_geo, na_err, na_pt = fit(NA_CTRL)

KANO_NGURU = [(598, 333), (620, 345), (650, 352), (680, 345), (720, 320), (760, 290), (820, 255), (880, 225), (940, 195), (957, 180)]
AC = [(620, 345), (650, 360), (665, 390), (690, 415), (730, 422), (760, 430), (800, 445), (820, 462), (850, 450), (893, 450), (929, 456),
      (957, 470), (971, 470)]                                                                   # Kano to the junction south-east of Azare
A_EAST = [(1271, 131), (1257, 138), (1207, 199), (1164, 241), (1100, 288), (1050, 334), (1000, 399), (989, 427), (986, 463), (971, 470)]
CD = [(300, 345), (345, 385), (385, 440), (400, 470), (430, 495), (460, 498), (490, 515), (520, 525), (535, 555), (560, 585), (590, 610),
      (625, 635), (650, 665), (665, 680), (691, 699)]                                           # north-west corner to Jos
CE = [(691, 699), (722, 689), (747, 680), (779, 674), (810, 655), (841, 642), (872, 605), (893, 599), (921, 563), (946, 531)]  # Jos to the apex of E
BE = [(946, 531), (950, 531), (971, 549), (1004, 552), (1021, 556), (1050, 591), (1064, 620), (1073, 652), (1082, 670), (1086, 706),
      (1088, 763), (1086, 831)]                                                                 # apex of E, through Gombe, to the Benue
APEX_TO_JUNCTION = [(946, 531), (946, 506), (957, 484), (971, 470)]
NA_BLOCKS = {
    "A": KANO_NGURU + [(1000, 177), (1086, 174), (1164, 166), (1236, 141)] + A_EAST + AC[::-1][1:],
    "B": [(971, 470), (986, 463), (1050, 445), (1100, 420), (1150, 395), (1227, 384), (1279, 374), (1350, 366), (1414, 363), (1439, 363),
          (1493, 399), (1536, 427), (1571, 456), (1586, 470), (1564, 506), (1536, 549), (1529, 591), (1507, 620), (1504, 663), (1464, 699),
          (1468, 741), (1450, 791), (1414, 806), (1400, 824), (1404, 863), (1389, 899), (1386, 934), (1343, 949), (1314, 956), (1307, 988),
          (1282, 1002), (1271, 999), (1243, 984), (1207, 952), (1164, 913), (1129, 877), (1100, 841)] + BE[::-1] + APEX_TO_JUNCTION[1:-1],
    "C": [(300, 345), (330, 300), (335, 260), (345, 215), (360, 205), (400, 225), (440, 240), (478, 235), (500, 270), (525, 300), (560, 318),
          (598, 333)] + AC + APEX_TO_JUNCTION[::-1][1:] + CE[::-1][1:] + CD[::-1][:-1],
    "D": CD + [(680, 700), (655, 690), (640, 697), (632, 718), (630, 745), (628, 785), (580, 785), (540, 780), (500, 765), (450, 755),
               (400, 750), (375, 735), (350, 700), (335, 655), (310, 625), (280, 612), (240, 618), (200, 615), (160, 600), (120, 575),
               (100, 545), (95, 510), (105, 470), (150, 430), (200, 400), (250, 375)],
    "E": CE + BE[1:] + [(1050, 834), (993, 870), (921, 920), (850, 970), (800, 1000), (760, 1000), (745, 985), (740, 900), (735, 860),
                        (760, 845), (800, 820), (791, 799), (772, 768), (748, 750), (710, 746), (698, 730)],
}
NA_KM2 = {"A": 12540, "B": 36000, "C": 21180, "D": 15430, "E": 14560}  # square miles in the source
NA_BELTS = [
    # block D and the corner of C: the big belt west of Zaria and Kaduna, and the small belts between Kaduna and Jos
    [(300, 348), (250, 375), (200, 400), (150, 430), (105, 470), (95, 510), (100, 545), (120, 575), (160, 600), (200, 608), (230, 605),
     (260, 590), (300, 595), (330, 600), (335, 640), (350, 680), (370, 730), (400, 750), (450, 750), (465, 720), (450, 680), (420, 660),
     (405, 620), (430, 600), (450, 580), (455, 545), (440, 530), (420, 500), (400, 485), (385, 490), (375, 470), (360, 440), (350, 400),
     (345, 385), (320, 360)],
    blob(479, 583, 20), blob(516, 555, 18), blob(544, 517, 15), blob(593, 568, 15),
    [(485, 649), (497, 611), (529, 596), (544, 605), (547, 642), (560, 680), (554, 705), (522, 711), (497, 699), (488, 674)],
    # block C: the belt from south of Kano to Bauchi
    [(579, 505), (597, 461), (622, 464), (654, 467), (685, 461), (716, 455), (747, 430), (785, 436), (779, 467), (801, 477), (804, 517),
     (829, 536), (847, 561), (841, 605), (822, 649), (826, 686), (804, 711), (779, 699), (766, 674), (747, 674), (735, 630), (732, 599),
     (710, 586), (685, 596), (654, 592), (635, 567), (610, 555), (591, 530)],
    # block A: strips along the Hadejia, Katagum and Komadugu Gana
    [(690, 345), (720, 335), (727, 350), (712, 380), (715, 420), (690, 415), (688, 375)],
    blob(771, 402, 15),
    [(735, 325), (750, 300), (800, 275), (850, 255), (900, 225), (950, 200), (1000, 195), (1000, 215), (980, 250), (940, 270), (900, 265),
     (860, 290), (820, 300), (780, 315), (750, 330)],
    [(800, 360), (830, 340), (860, 320), (880, 300), (930, 290), (945, 295), (935, 330), (905, 370), (880, 395), (855, 390), (830, 380),
     (800, 378)],
    [(955, 420), (965, 395), (1000, 350), (1050, 300), (1100, 255), (1140, 232), (1165, 232), (1160, 245), (1120, 290), (1070, 340),
     (1030, 385), (1000, 415), (990, 435), (960, 435)],
    # block B: Damaturu-Biu, Biu, south of Gombe, and the south-east
    [(1150, 399), (1193, 395), (1214, 420), (1221, 477), (1225, 520), (1207, 549), (1232, 577), (1236, 613), (1200, 649), (1164, 641),
     (1143, 620), (1114, 613), (1111, 577), (1121, 556), (1150, 541), (1121, 520), (1100, 499), (1057, 477), (1054, 459), (1086, 452),
     (1107, 441), (1129, 420)],
    blob(1020, 497, 18),
    [(1264, 527), (1307, 516), (1350, 527), (1361, 577), (1343, 620), (1314, 613), (1307, 577), (1279, 563), (1268, 541)],
    [(1107, 656), (1150, 663), (1200, 666), (1204, 699), (1164, 706), (1136, 724), (1111, 720)],
    [(1325, 649), (1350, 627), (1379, 631), (1407, 656), (1443, 691), (1464, 727), (1457, 777), (1436, 799), (1393, 799), (1357, 777),
     (1350, 741), (1314, 713), (1307, 691)],
    # block E: Yankari and the belts on the Benue
    [(886, 727), (907, 670), (950, 645), (1000, 649), (1011, 691), (1018, 749), (1000, 799), (964, 813), (929, 799), (893, 756)],
    [(957, 949), (993, 906), (1036, 881), (1079, 902), (1071, 941), (1050, 977), (1021, 1027), (993, 1041), (964, 1006)],
    [(800, 940), (825, 890), (850, 895), (845, 940), (825, 1000), (800, 1000)],
]

# ================================================================ (b) Bourn 1983, Figure 4.1 (rotated so that north is up; 1675 x 1098 px)
# no towns on the figure: placed from the border and the rivers
B41_CTRL = [(88, 700, 2.72, None), (1295, 290, 14.68, None), (390, 65, None, 13.89), (430, 1035, None, 4.27), (500, 690, 6.74, 7.80),
            (1165, 85, 13.35, 13.71), (1150, 490, 13.10, 9.40), (88, 815, 2.70, 6.37), (190, 300, 3.60, 11.70)]
b41_geo, b41_err, _ = fit(B41_CTRL)
B41 = {
    "cleared": {  # hatched: former limits within the eradication zone
        "8": [(835, 205), (860, 180), (900, 175), (905, 190), (890, 215), (860, 225), (840, 220)],
        "7": [(757, 245), (775, 228), (820, 218), (840, 225), (835, 238), (800, 245), (775, 262), (758, 258)],
        "9": [(790, 280), (820, 265), (850, 240), (870, 232), (872, 248), (855, 265), (840, 290), (820, 295), (795, 290)],
        "5": blob(745, 290, 8), "6": blob(775, 322, 10), "30": blob(908, 352, 10),
        "27 east (Kano-Bauchi)": [(685, 345), (720, 345), (750, 355), (775, 345), (800, 345), (808, 380), (820, 400), (800, 430), (790, 470),
                                  (775, 475), (755, 440), (745, 405), (710, 400), (690, 375)],
        "27 west, cleared part": [(555, 335), (575, 340), (595, 365), (590, 390), (580, 415), (600, 440), (615, 465), (605, 485), (585, 485),
                                  (560, 460), (555, 430), (545, 400)],
        "12": [(935, 325), (955, 318), (975, 305), (1000, 303), (1010, 330), (1015, 370), (1025, 410), (1030, 425), (1000, 435), (975, 440),
               (945, 430), (938, 412), (962, 400), (965, 370), (945, 350)],
        "13": [(1050, 345), (1070, 333), (1090, 345), (1100, 378), (1085, 392), (1045, 392), (1045, 375)],
        "33": [(950, 455), (975, 447), (1005, 455), (1008, 485), (975, 490), (955, 480)],
        "34": [(1065, 455), (1080, 445), (1110, 450), (1130, 470), (1150, 500), (1120, 512), (1090, 512), (1070, 490), (1058, 475)],
    },
    "extant": {  # stippled: 1980 conjectural limits of extant belts
        "1 Borgu": [(207, 430), (225, 420), (255, 432), (275, 440), (270, 470), (240, 483), (207, 478)],
        "24 Kainji": [(312, 450), (330, 470), (360, 475), (385, 462), (400, 470), (402, 520), (385, 540), (350, 545), (320, 535), (308, 500)],
        "27 west of Zaria": [(420, 375), (440, 350), (465, 320), (495, 285), (520, 280), (555, 300), (560, 330), (545, 400), (555, 430),
                             (530, 425), (515, 400), (495, 420), (470, 420), (450, 400), (425, 400)],
        "between Kaduna and Jos": [(612, 400), (640, 405), (655, 430), (662, 460), (640, 468), (622, 450), (620, 420)],
        "29 Yankari": [(835, 470), (855, 450), (890, 445), (905, 460), (900, 510), (880, 538), (850, 530), (832, 500)],
        "41 Kwara-Kogi": [(365, 580), (400, 585), (440, 590), (480, 590), (470, 620), (490, 655), (500, 680), (497, 728), (480, 720),
                          (465, 690), (440, 660), (400, 650), (385, 620)],
        "46 Benue north bank": [(557, 630), (575, 600), (590, 605), (600, 630), (625, 640), (660, 620), (668, 628), (640, 650), (610, 655),
                                (580, 648)],
        "43-44 Taraba": [(868, 600), (900, 565), (930, 565), (937, 600), (930, 625), (950, 640), (940, 675), (905, 690), (870, 700),
                         (848, 690), (862, 650)],
        "47 Gashaka": [(990, 650), (1020, 640), (1060, 632), (1050, 665), (1030, 685), (990, 688)],
        "45": blob(848, 745, 8),
    },
    "vanished": {  # dashed: former limits outside the eradication zone (what is left over after taking out the extant part)
        "4": [(537, 180), (552, 180), (555, 215), (550, 248), (538, 240), (535, 200)],
        "3": blob(446, 282, 20), "2": blob(455, 372, 28), "25": blob(492, 527, 9), "40": blob(335, 652, 13),
        "1 Borgu, former": [(188, 302), (240, 303), (295, 345), (305, 395), (285, 440), (290, 500), (300, 545), (275, 560), (225, 555),
                            (180, 570), (158, 540), (150, 520), (190, 500), (200, 470), (205, 420), (215, 375), (205, 335)],
        "24 Kainji, former": [(308, 445), (340, 420), (390, 420), (430, 440), (450, 475), (492, 485), (488, 498), (445, 508), (432, 540),
                              (415, 562), (350, 570), (320, 560), (310, 535)],
        "46 and 42, former": [(600, 620), (640, 600), (690, 595), (740, 600), (780, 590), (800, 572), (808, 600), (800, 630), (830, 630),
                              (820, 660), (790, 675), (740, 690), (700, 685), (660, 660), (640, 650), (660, 620), (625, 640)],
        "Wukari": [(700, 690), (760, 685), (830, 680), (825, 700), (740, 705), (700, 702)],
        "44, former western part": [(825, 650), (850, 640), (862, 650), (848, 690), (830, 695), (822, 670)],
    },
}

# ================================================================ (c) Bourn 1983, Figure 2.6 (crop of PDF page 35 at 200 dpi; 1226 x 1055 px)
B26_CTRL = [(465, 625, 6.74, 7.80), (1060, 80, 13.35, 13.71), (160, 285, 3.60, 11.70), (430, 993, None, 4.27), (1175, 240, 14.68, None),
            (85, 650, 2.72, None), (1040, 490, 13.00, 9.35), (85, 800, 2.70, 6.37), (340, 68, None, 13.89)]
b26_geo, b26_err, b26_pt = fit(B26_CTRL)
ZONE78 = [(480, 185), (540, 200), (600, 270), (640, 250), (700, 215), (760, 185), (820, 165), (900, 155), (965, 138), (930, 175), (900, 190),
          (870, 230), (830, 280), (860, 310), (900, 280), (1000, 285), (1040, 270), (1100, 235), (1150, 210), (1175, 225), (1170, 270),
          (1150, 300), (1100, 320), (1095, 400), (1050, 480), (1030, 500), (1020, 560), (990, 600), (955, 600), (940, 570), (900, 565),
          (860, 550), (890, 500), (868, 495), (868, 400), (860, 370), (830, 345), (800, 400), (740, 450), (700, 450), (660, 445), (600, 400),
          (570, 400), (555, 440), (520, 465), (497, 460), (497, 420), (520, 400), (475, 405), (480, 330), (497, 300), (465, 250)]

# ================================================================ put on the ground
z = zipfile.ZipFile(os.path.join(ROOT, "highway_kidnappings", "data", "raw", "gadm", "gadm41_NGA_2.json.zip"))
g = gpd.read_file(io.BytesIO(z.read(z.namelist()[0])))[["NAME_1", "NAME_2", "GID_2", "geometry"]]
nga = unary_union(g.geometry.buffer(0))
gm = g.to_crs(32632)
rec = gpd.read_file(os.path.join(HERE, "data", "derived", "reclaimed_1975.geojson")).to_crs(32632).geometry.iloc[0]

blocks = gpd.GeoDataFrame({"kind": "block", "name": list(NA_BLOCKS)}, geometry=[na_geo(v).intersection(nga) for v in NA_BLOCKS.values()], crs=4326)
na_belt = unary_union([na_geo(v) for v in NA_BELTS]).intersection(nga)
pd.concat([blocks, gpd.GeoDataFrame({"kind": ["belts"], "name": ["G. morsitans belts in eradication area"]}, geometry=[na_belt], crs=4326)]
          ).to_file(os.path.join(HERE, "data", "derived", "naisa1979_blocks_belts.geojson"), driver="GeoJSON")
ext = unary_union([b41_geo(v) for v in B41["extant"].values()]).intersection(nga)
cla = {"cleared": unary_union([b41_geo(v) for v in B41["cleared"].values()]).intersection(nga), "extant": ext,
       "vanished": unary_union([b41_geo(v) for v in B41["vanished"].values()]).intersection(nga).difference(ext)}
classes = gpd.GeoDataFrame({"class": list(cla)}, geometry=list(cla.values()), crs=4326)
classes.to_file(os.path.join(HERE, "data", "derived", "bourn1983_belt_classes.geojson"), driver="GeoJSON")
zone = gpd.GeoDataFrame({"name": ["eradication zone 1978"]}, geometry=[b26_geo(ZONE78).intersection(nga)], crs=4326)
zone.to_file(os.path.join(HERE, "data", "derived", "bourn1983_zone1978.geojson"), driver="GeoJSON")
bl_m, cl_m = blocks.to_crs(32632), classes.to_crs(32632)
bl_m["geometry"], cl_m["geometry"] = bl_m.buffer(0), cl_m.buffer(0)
zone_m, nab_m = zone.to_crs(32632).buffer(0).iloc[0], gpd.GeoSeries([na_belt], crs=4326).to_crs(32632).buffer(0).iloc[0]
gm["geometry"] = gm.buffer(0)

say("TSETSE: BETTER MAPS OF THE CAMPAIGN, AND A CLIMATE INDEX OF WHERE THE FLY CAN LIVE (descriptive)")
say(f"Na'isa (1979) block map placed with 14 towns and 6 latitude ticks: mean town error {na_err.mean():.0f} km, largest {na_err.max():.0f} km")
say(f"Bourn Figure 4.1 placed with border and river points only: mean error at the {len(b41_err)} points with both coordinates {b41_err.mean():.0f} km, largest {b41_err.max():.0f} km")
say(f"Bourn Figure 2.6 placed the same way: mean error {b26_err.mean():.0f} km, largest {b26_err.max():.0f} km")

say("\n1. TRACED AREAS AGAINST THE PUBLISHED ONES")
say("  block   traced km2   published km2   traced/published   share of block inside the area reclaimed by 1975 (script 01)   inside the 1978 zone")
for n, geom in zip(bl_m.name, bl_m.geometry):
    pub = NA_KM2[n] * 2.58999
    say(f"    {n}     {geom.area / 1e6:>8,.0f}      {pub:>8,.0f}          {geom.area / 1e6 / pub:>4.2f}              {geom.intersection(rec).area / geom.area:>4.0%}"
        f"                                               {geom.intersection(zone_m).area / geom.area:>4.0%}")
say(f"  all five blocks: traced {bl_m.area.sum() / 1e6:,.0f} km2, published {sum(NA_KM2.values()) * 2.58999:,.0f} km2 (99,710 square miles)")
say(f"  1978 zone as traced: {zone_m.area / 1e6:,.0f} km2 (the sources give about 200,000 km2 reclaimed by 1978); area reclaimed by 1975 as traced in script 01: {rec.area / 1e6:,.0f} km2")
say(f"  share of the 1975 area inside the 1978 zone: {rec.intersection(zone_m).area / rec.area:.0%}; share of the 1978 zone inside the 1975 area: {rec.intersection(zone_m).area / zone_m.area:.0%}")
say(f"  G. morsitans belts inside the blocks (Na'isa): {nab_m.area / 1e6:,.0f} km2, of which inside the 1975 area {nab_m.intersection(rec).area / nab_m.area:.0%}")
say("  Bourn's belt classes, km2: " + ", ".join(f"{c} {a / 1e6:,.0f}" for c, a in zip(cl_m["class"], cl_m.area))
    + "; share inside the 1978 zone: " + ", ".join(f"{c} {geom.intersection(zone_m).area / geom.area:.0%}" for c, geom in zip(cl_m["class"], cl_m.geometry)))

# ================================================================ LGA table
f = pd.read_csv(os.path.join(HERE, "data", "derived", "lga_frontier.csv"))
bo = np.column_stack([gm.intersection(geom).area.values for geom in bl_m.geometry]) / gm.area.values[:, None]
g["block"] = np.where(bo.max(axis=1) >= 0.5, np.array(list(NA_BLOCKS))[bo.argmax(axis=1)], "none")
g["na_belt_share"] = gm.intersection(nab_m).area.values / gm.area.values
co = np.column_stack([gm.intersection(geom).area.values for geom in cl_m.geometry]) / gm.area.values[:, None]
g["bourn_class"] = np.where(co.sum(axis=1) >= 0.30, np.array(list(cla))[co.argmax(axis=1)], "none")
g["zone78_share"] = gm.intersection(zone_m).area.values / gm.area.values
pt = gm.representative_point()
# the edge that faced country still infested: southern and western sides only, never the national border or the side facing the Sahel
i0 = ZONE78.index((990, 600))
edge78 = gpd.GeoSeries([LineString([b26_pt(p) for p in ZONE78[i0:] + ZONE78[:1]])], crs=4326).to_crs(32632).iloc[0]
g["dist78_km"] = np.where(pt.within(zone_m), 1, -1) * pt.distance(edge78).values / 1000
abc_m = unary_union(list(bl_m[bl_m.name.isin(["A", "B", "C"])].geometry)).buffer(2000)
edge_abc = gpd.GeoSeries([LineString([na_pt(p) for p in CD + CE[1:] + BE[1:] + [(1100, 841), (1129, 877), (1164, 913), (1207, 952), (1243, 984), (1271, 999)]])],
                         crs=4326).to_crs(32632).iloc[0]
g["dist_abc_km"] = np.where(pt.within(abc_m), 1, -1) * pt.distance(edge_abc).values / 1000
d = f.merge(g[["GID_2", "block", "na_belt_share", "bourn_class", "zone78_share", "dist78_km", "dist_abc_km"]], on="GID_2")
d["na_belt"] = (d.na_belt_share >= 0.30).astype(int)
d["zone78"] = (d.zone78_share >= 0.5).astype(int)
d["lpop"] = np.log(d["pop"].clip(lower=1))
d["dens"] = d["pop"] / d.area_km2
d["ldens"] = np.log(d.dens.clip(lower=1))
d = d.merge(pd.read_csv(os.path.join(HERE, "data", "derived", "lga_climate_tsi.csv")), on="GID_2")
d = d.merge(pd.read_csv(os.path.join(HERE, "data", "derived", "lga_rainfall.csv")), on="GID_2")
d["rain"] = d.rain_mm / 1000

# religion, as in script 03 (Muslim share from DHS 1990 and 2003 clusters, distance-weighted within 100 km)
cl = []
for ir, ge in [("NGIR21DT/NGIR21FL.DTA", "NGGE23FL/NGGE23FL.shp"), ("NGIR4BDT/NGIR4BFL.DTA", "NGGE4BFL/NGGE4BFL.shp")]:
    w = pd.read_stata(os.path.join(DHS, ir), columns=["v001", "v130"]).dropna()
    w["muslim"] = (w.v130.astype(str).str.lower() == "islam").astype(float)
    c = w.groupby("v001").agg(muslim=("muslim", "mean"), n=("muslim", "size")).reset_index()
    c = c.merge(gpd.read_file(os.path.join(DHS, ge))[["DHSCLUST", "LATNUM", "LONGNUM"]], left_on="v001", right_on="DHSCLUST")
    cl.append(c[(c.LATNUM != 0) & (c.LONGNUM != 0)])
cl = pd.concat(cl, ignore_index=True)
cg = gpd.GeoSeries(gpd.points_from_xy(cl.LONGNUM, cl.LATNUM), crs=4326).to_crs(32632)
cxy = np.c_[cg.x, cg.y]
tree = cKDTree(cxy)
ms = []
for p in np.c_[pt.x, pt.y]:
    idx = tree.query_ball_point(p, 100000)
    if not idx:
        ms.append(np.nan)
        continue
    w = cl.n.values[idx] / (np.hypot(*(cxy[idx] - p).T) / 1000 + 10) ** 2
    ms.append(float(np.sum(w * cl.muslim.values[idx]) / w.sum()))
d = d.merge(pd.DataFrame({"GID_2": g.GID_2, "muslim": ms}), on="GID_2")


def rate(s):
    p = max(s["pop"].sum(), 1)
    return (f"n={len(s):>3}  herder {1e5 * s.herder.sum() / p:>5.2f}  other {1e5 * s.other.sum() / p:>6.2f}  people per km2 {p / max(s.area_km2.sum(), 1):>4.0f}"
            f"  index {s.tsi.mean():>+5.2f}  good days {s.rr_optimum_days.mean():>4.0%}  rain {s.rain_mm.mean():>5.0f}")


north = d.lat >= 7.3
say("\n2. BY BLOCK (LGAs with half or more of their land in the block): events per 100,000 people 2010-2024, people per km2 today,")
say("   suitability index (higher = better for the fly), share of days in the fly's best temperature and dryness range, rainfall (mm)")
for b in list(NA_BLOCKS):
    s = d[d.block == b]
    say(f"  block {b}   all LGAs         {rate(s)}")
    for bv, lab in [(1, "former fly belt "), (0, "never fly belt  ")]:
        if (s.na_belt == bv).sum():
            say(f"            {lab} {rate(s[s.na_belt == bv])}")
say(f"  north of 7.3N, in no block  {rate(d[north & (d.block == 'none')])}")

say("\n3. BY BOURN'S BELT CLASS (LGAs north of 7.3N with 30% or more of their land in a belt)")
for c, lab in [("cleared", "belt cleared by the programme                 "), ("vanished", "belt outside the zone, gone or shrunk by 1980 "),
               ("extant", "belt still there in 1980                      "), ("none", "never in a belt                               ")]:
    say(f"  {lab} {rate(d[north & (d.bourn_class == c)])}")
say("  never in a belt, split by the 1978 zone:")
say(f"    inside the zone                               {rate(d[north & (d.bourn_class == 'none') & (d.zone78 == 1)])}")
say(f"    outside the zone                              {rate(d[north & (d.bourn_class == 'none') & (d.zone78 == 0)])}")
say("  belts still there in 1980, one at a time (largest overlap):")
eo = np.column_stack([gm.intersection(b41_geo_m).area.values for b41_geo_m in gpd.GeoSeries([b41_geo(v) for v in B41["extant"].values()], crs=4326).to_crs(32632).buffer(0)])
g["extant_name"] = np.array(list(B41["extant"]))[eo.argmax(axis=1)]
dd = d.merge(g[["GID_2", "extant_name"]], on="GID_2")
for k, s in dd[north & (dd.bourn_class == "extant")].groupby("extant_name"):
    say(f"    {k:<24} {rate(s)}   " + ", ".join(f"{a} {b}" for a, b in s.NAME_1.value_counts().head(3).items()))

say("\n4. IS THE INDEX HIGHER WHERE THE FLY WAS? LGAs between 9N and 13N (the latitudes of the blocks), means")
band = (d.lat >= 9) & (d.lat <= 13)
for lab, s in [("in a Bourn belt of any class", d[band & (d.bourn_class != "none")]), ("in no belt", d[band & (d.bourn_class == "none")])]:
    say(f"  {lab:<30} n={len(s):>3}  index {s.tsi.mean():+.2f}  good days {s.rr_optimum_days.mean():.0%}  temperature {s.temp_c.mean():.1f} C  humidity {s.rel_humidity.mean():.0%}  rain {s.rain_mm.mean():.0f} mm  people per km2 {s['pop'].sum() / s.area_km2.sum():.0f}")
s = d[band].copy()
s["anybelt"] = (s.bourn_class != "none").astype(int)
m = pf.feols("anybelt ~ tsi + rr_optimum_days + ldens | NAME_1", data=s, vcov={"CRV1": "NAME_1"})
say("  belt (0/1) on index, good days and log density, state fixed effects: " + ", ".join(f"{k} {v:+.3f} ({m.se()[k]:.3f})" for k, v in m.coef().items()) + f"   n={m._N}")

say("\n5. THE EDGE AGAIN: LGAs within 100 km of the edge, Poisson, population offset, clustered by state (log points)")
d["zone78in"] = (d.dist78_km > 0).astype(int)
d["abc_in"] = (d.dist_abc_km > 0).astype(int)
for lab, dist, ins in [("edge of the area reclaimed by 1975, Davies' sketch (as in script 03)", "dist_km", "inside"),
                       ("edge of blocks A, B and C against D and E, Na'isa's map (the best-placed of the three)", "dist_abc_km", "abc_in"),
                       ("southern and western edge of the 1978 zone, Bourn's sketch", "dist78_km", "zone78in")]:
    s = d[(d[dist].abs() <= 100) & d.muslim.notna()].copy()
    say(f"  {lab}: {int((s[ins] == 1).sum())} LGAs inside, {int((s[ins] == 0).sum())} outside")
    say(f"    outside {rate(s[s[ins] == 0])}")
    say(f"    inside  {rate(s[s[ins] == 1])}")
    for dep in ["herder", "other"]:
        for lab2, rhs in [("no controls", ins), ("rainfall, Muslim share, state fixed effects", f"{ins} + rain + muslim | NAME_1"),
                          ("+ suitability index", f"{ins} + rain + muslim + tsi | NAME_1"),
                          ("+ index and good days", f"{ins} + rain + muslim + tsi + rr_optimum_days | NAME_1"),
                          ("+ index, good days, log density", f"{ins} + rain + muslim + tsi + rr_optimum_days + ldens | NAME_1")]:
            m = pf.fepois(f"{dep} ~ {rhs}", data=s, offset="lpop", vcov={"CRV1": "NAME_1"})
            say(f"      {dep:<6} {lab2:<44} inside {m.coef()[ins]:+.2f} ({m.se()[ins]:.2f})   n={m._N}")

say("\n6. ALSAN'S LOGIC INSIDE NIGERIA: LGAs north of 7.3N. Where the fly was never removed, better fly climate should mean fewer")
say("   people (and perhaps more herder trouble); where it was removed that link should be weaker. 'cleared' = inside the 1975 area.")
s = d[north & d.muslim.notna()].copy()
s["tsi_c"] = s.tsi - s.tsi.mean()
s["cleared"] = s.inside
for lab, rhs in [("state fixed effects", "tsi_c + tsi_c:cleared + cleared | NAME_1"), ("+ rainfall, Muslim share", "tsi_c + tsi_c:cleared + cleared + rain + muslim | NAME_1")]:
    m = pf.feols(f"ldens ~ {rhs}", data=s, vcov={"CRV1": "NAME_1"})
    say(f"    log people per km2   {lab:<26} index {m.coef()['tsi_c']:+.2f} ({m.se()['tsi_c']:.2f})   index x cleared {m.coef()['tsi_c:cleared']:+.2f} ({m.se()['tsi_c:cleared']:.2f})   cleared {m.coef()['cleared']:+.2f} ({m.se()['cleared']:.2f})   n={m._N}")
    for dep in ["herder", "other"]:
        m = pf.fepois(f"{dep} ~ {rhs}", data=s, offset="lpop", vcov={"CRV1": "NAME_1"})
        say(f"    {dep:<6} events        {lab:<26} index {m.coef()['tsi_c']:+.2f} ({m.se()['tsi_c']:.2f})   index x cleared {m.coef()['tsi_c:cleared']:+.2f} ({m.se()['tsi_c:cleared']:.2f})   cleared {m.coef()['cleared']:+.2f} ({m.se()['cleared']:.2f})   n={m._N}")
say("  The same with the fly belts themselves instead of climate (Bourn's classes; reference = never in a belt), state fixed effects, rainfall, Muslim share")
for c in ["cleared", "vanished", "extant"]:
    s["b_" + c] = (s.bourn_class == c).astype(int)
m = pf.feols("ldens ~ b_cleared + b_vanished + b_extant + rain + muslim | NAME_1", data=s, vcov={"CRV1": "NAME_1"})
say("    log people per km2   " + "   ".join(f"{c} {m.coef()['b_' + c]:+.2f} ({m.se()['b_' + c]:.2f})" for c in ["cleared", "vanished", "extant"]) + f"   n={m._N}")
for dep in ["herder", "other"]:
    m = pf.fepois(f"{dep} ~ b_cleared + b_vanished + b_extant + rain + muslim | NAME_1", data=s, offset="lpop", vcov={"CRV1": "NAME_1"})
    say(f"    {dep:<6} events        " + "   ".join(f"{c} {m.coef()['b_' + c]:+.2f} ({m.se()['b_' + c]:.2f})" for c in ["cleared", "vanished", "extant"]) + f"   n={m._N}")

say("  Belts still there in 1980 against belts the programme cleared (the gap between the two, same controls), and without the belt west of Zaria")
s["b_any"] = s.b_cleared + s.b_vanished + s.b_extant
s2 = s.merge(g[["GID_2", "extant_name"]], on="GID_2")
for lab, q in [("all belts", s2), ("without the belt west of Zaria", s2[~((s2.bourn_class == "extant") & (s2.extant_name == "27 west of Zaria"))])]:
    m = pf.feols("ldens ~ b_any + b_vanished + b_extant + rain + muslim | NAME_1", data=q, vcov={"CRV1": "NAME_1"})
    line = f"    {lab:<32} log people per km2 {m.coef()['b_extant']:+.2f} ({m.se()['b_extant']:.2f})"
    for dep in ["herder", "other"]:
        m = pf.fepois(f"{dep} ~ b_any + b_vanished + b_extant + rain + muslim | NAME_1", data=q, offset="lpop", vcov={"CRV1": "NAME_1"})
        line += f"   {dep} {m.coef()['b_extant']:+.2f} ({m.se()['b_extant']:.2f})"
    say(line)

d.drop(columns=["muslim", "rain", "zone78in", "abc_in"]).round(4).to_csv(os.path.join(HERE, "data", "derived", "lga_better_maps.csv"), index=False)
open(os.path.join(HERE, "output", "better_maps_and_suitability.txt"), "w").write("\n".join(OUT) + "\n")
