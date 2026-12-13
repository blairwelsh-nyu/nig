"""Shared pieces: which states were split, capital coordinates (typed by hand, approximate), distances."""
import numpy as np, pandas as pd

# state today: (group = parent in 1990, side, year created or 0)
S = {"Imo": ("Imo", "old", 0), "Abia": ("Imo", "new", 1991),
     "Enugu": ("Anambra", "old", 0), "Anambra": ("Anambra", "new", 1991), "Ebonyi": ("Anambra", "new", 1996),
     "Edo": ("Bendel", "old", 0), "Delta": ("Bendel", "new", 1991),
     "Kano": ("Kano", "old", 0), "Jigawa": ("Kano", "new", 1991),
     "Sokoto": ("Sokoto", "old", 0), "Kebbi": ("Sokoto", "new", 1991), "Zamfara": ("Sokoto", "new", 1996),
     "Kwara": ("Kwara-Benue", "old", 0), "Benue": ("Kwara-Benue", "old", 0), "Kogi": ("Kwara-Benue", "new", 1991),
     "Oyo": ("Oyo", "old", 0), "Osun": ("Oyo", "new", 1991),
     "Adamawa": ("Gongola", "old", 0), "Taraba": ("Gongola", "new", 1991),
     "Borno": ("Borno", "old", 0), "Yobe": ("Borno", "new", 1991),
     "Rivers": ("Rivers", "old", 0), "Bayelsa": ("Rivers", "new", 1996),
     "Ondo": ("Ondo", "old", 0), "Ekiti": ("Ondo", "new", 1996),
     "Bauchi": ("Bauchi", "old", 0), "Gombe": ("Bauchi", "new", 1996),
     "Plateau": ("Plateau", "old", 0), "Nasarawa": ("Plateau", "new", 1996)}
# JUDGEMENT: Ebonyi was made from parts of Enugu and Abia; it is put in the Anambra group.
# JUDGEMENT: Kogi was made from parts of Kwara and Benue; both are its "old" side.

OLD = {"Imo": (5.485, 7.035), "Anambra": (6.44, 7.50), "Bendel": (6.335, 5.627), "Kano": (12.0, 8.52), "Sokoto": (13.06, 5.24),
       "Oyo": (7.39, 3.90), "Gongola": (9.21, 12.48), "Borno": (11.85, 13.16), "Rivers": (4.78, 7.01), "Ondo": (7.25, 5.20),
       "Bauchi": (10.31, 9.84), "Plateau": (9.92, 8.89)}
NEW = {"Abia": (5.53, 7.49), "Anambra": (6.21, 7.07), "Ebonyi": (6.32, 8.11), "Delta": (6.20, 6.73), "Jigawa": (11.76, 9.34),
       "Kebbi": (12.45, 4.20), "Zamfara": (12.17, 6.66), "Kogi": (7.80, 6.74), "Osun": (7.77, 4.56), "Taraba": (8.89, 11.37),
       "Yobe": (11.75, 11.96), "Bayelsa": (4.92, 6.26), "Ekiti": (7.62, 5.22), "Gombe": (10.29, 11.17), "Nasarawa": (8.49, 8.52)}
def km(lat1, lon1, lat2, lon2):
    p = np.pi / 180; a = np.sin((lat2-lat1)*p/2)**2 + np.cos(lat1*p)*np.cos(lat2*p)*np.sin((lon2-lon1)*p/2)**2
    return 12742 * np.arcsin(np.sqrt(a))

BIG = {"Lagos": (6.45, 3.39), "Ibadan": (7.39, 3.90), "Kano": (12.0, 8.52), "Kaduna": (10.52, 7.44), "Port Harcourt": (4.78, 7.01),
       "Benin City": (6.335, 5.627), "Maiduguri": (11.85, 13.16), "Zaria": (11.07, 7.71), "Aba": (5.11, 7.37), "Jos": (9.92, 8.89),
       "Ilorin": (8.50, 4.55), "Enugu": (6.44, 7.50), "Onitsha": (6.15, 6.79), "Abeokuta": (7.16, 3.35), "Sokoto": (13.06, 5.24),
       "Ogbomosho": (8.13, 4.24)}   # large cities around 1991, for a remoteness control

def add_capital_distance(cl):
    """Adds d_old, d_new (km to the old and to the present capital), gain (fall in distance, 100 km), d_big."""
    cl = cl.copy()
    def old_cap(r):
        if r.group == "Kwara-Benue": return (7.73, 8.54) if r.lon > 6.75 else (8.50, 4.55)
        return OLD[r.group]
    oc = cl.apply(old_cap, axis=1)
    cl["d_old"] = km(cl.lat, cl.lon, oc.str[0], oc.str[1])
    nc = cl.state.map(NEW)
    cl["d_new"] = np.where(cl.side == "new", km(cl.lat, cl.lon, nc.str[0].astype(float), nc.str[1].astype(float)), cl.d_old)
    cl["gain"] = (cl.d_old - cl.d_new) / 100
    cl["d_big"] = np.min([km(cl.lat, cl.lon, la, lo) for la, lo in BIG.values()], axis=0)
    return cl
