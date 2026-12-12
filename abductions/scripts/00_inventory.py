"""Data inventory for the abductions feasibility check: what is in the repository and what is not.

Run   : python3 -I scripts/00_inventory.py <acled csv, unzipped from origin/main:nigeria.csv.zip>
Output: output/inventory.txt
"""
import sys, os, glob, subprocess
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
L = []
def P(s=""):
    L.append(s); print(s)

a = pd.read_csv(sys.argv[1], low_memory=False)
P(f"ACLED file: {len(a)} events, {a.event_date.min()} to {a.event_date.max()}")
tracked = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True).stdout.split("\n")
on_main = subprocess.run(["git", "-C", ROOT, "ls-tree", "-r", "--name-only", "origin/main"], capture_output=True, text=True).stdout.split("\n")
P(f"nigeria.csv.zip on working branch: {'nigeria.csv.zip' in tracked}; on origin/main: {'nigeria.csv.zip' in on_main}")
for lab, pat in (("DHS household recodes", "NGHR"), ("DHS birth recodes", "NGBR"), ("DHS GPS files", "NGGE"), ("DHS covariate files", "NGGC"),
                 ("DHS individual recodes", "NGIR"), ("DHS household member recodes", "NGPR"), ("DHS full bundles", "NG_")):
    f = sorted(x for x in tracked if os.path.basename(x).startswith(pat) and x.endswith(".zip"))
    P(f"{lab}: {f if f else 'none'}")
P("Afrobarometer files: " + str(sorted(x for x in tracked if x.startswith("NIG_r"))))
ch = sorted(x for x in tracked if x.startswith("chirps"))
P(f"CHIRPS: {len(ch)} monthly files, {ch[0][12:16]} to {ch[-1][12:16]}" if ch else "CHIRPS: none")
nw = os.path.join(ROOT, "highway_kidnappings", "data", "raw", "nigeria_watch")
for f in ("nigeria_watch_list.csv", "nigeria_watch_details.csv"):
    d = pd.read_csv(os.path.join(nw, f), low_memory=False)
    P(f"Nigeria Watch {f}: {len(d)} rows, {d.start_date.min()} to {d.start_date.max()}")
open(os.path.join(HERE, "..", "output", "inventory.txt"), "w").write("\n".join(L) + "\n")
