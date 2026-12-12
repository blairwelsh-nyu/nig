"""Does the household panel survey record what the idea needs? Reads the public metadata only.

The General Household Survey Panel (five waves, 2010-11 to 2023-24) is at the World Bank Microdata
Library, catalogue numbers 1002, 1952, 2734, 3557, 6410. The variable lists are public without login:
  https://microdata.worldbank.org/metadata/export/<number>/json
The data files themselves need a free account and acceptance of terms, and are not used here.

Usage: python -I 02_panel_variable_check.py <folder holding w_<number>.json>
Writes output/panel_variable_check.txt.
"""
import json, os, re, sys, io
src = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
WAVES = [(1002, "Wave 1, 2010-11"), (1952, "Wave 2, 2012-13"), (2734, "Wave 3, 2015-16"), (3557, "Wave 4, 2018-19"), (6410, "Wave 5, 2023-24")]
ITEMS = [("herbicide used on plot", r"herbicide"), ("organic fertiliser on plot", r"(?<!in)organic fert|organic or inorganic"),
         ("inorganic fertiliser on plot", r"inorganic fert|use.*fertilizer on"), ("animal traction on plot", r"traction"),
         ("grazing or crop residue", r"graz|residue|stubble|stover"),
         ("land dispute", r"dispute"), ("damage by livestock", r"damage caused by|destroyed by animals|animals destroy"),
         ("conflict or violence", r"conflict|violen|kidnap|bandit|insecur"),
         ("theft of crops or livestock", r"theft"), ("coordinates (offset)", r"latitude|longitude")]
out = io.StringIO()
def P(*a): print(*a); print(*a, file=out)
P("HOUSEHOLD PANEL SURVEY: WHAT IS RECORDED (from the public variable lists, not the data)\n")
for num, name in WAVES:
    d = json.load(open(os.path.join(src, f"w_{num}.json")))
    files = {f.get("file_id"): f for f in d.get("data_files", [])}
    P(f"{name} (catalogue {num}): {len(d['variables']):,} variables in {len(files)} files")
    for label, pat in ITEMS:
        hits = [(files.get(v.get("file_id"), {}).get("file_name"), v.get("name"), (v.get("labl") or "").strip())
                for v in d["variables"] if re.search(pat, v.get("labl") or "", re.I)]
        if hits:
            f, n, l = hits[0]
            cases = next((x.get("case_count") for x in files.values() if x.get("file_name") == f), None)
            P(f"  {label:30s} yes, {len(hits):3d} variables; first: {f}.{n} \"{l[:70]}\" (rows in file: {cases})")
        else:
            P(f"  {label:30s} not found")
    P("")
d = json.load(open(os.path.join(src, "w_6410.json")))
P("Wave 5 conditions of use (quoted):")
P("  " + d["study_desc"]["data_access"]["dataset_use"]["conditions"].replace("\n", "\n  "))
open(os.path.join(PROJ, "output", "panel_variable_check.txt"), "w").write(out.getvalue())
