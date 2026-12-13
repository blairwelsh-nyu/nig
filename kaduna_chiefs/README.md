# Kaduna 2017 removal of district and village heads: first look

Feasibility check. Verdict and findings: `output/kaduna_first_look.txt`. Facts check: `output/facts_checked.md`.

- `data/chiefdoms.csv`, `data/districts_2018.csv`, `data/lga_crosswalk.csv`: hand-built, with sources. Missing counts are left blank.
- `code/01_build_panel.py`: LGA-by-month panel from the ACLED export at the repo root; downloads HDX boundaries to `data/raw/` (not committed).
- `code/02_first_look.py`: descriptives, stand-in regression, figure.

Run from this folder: `python -I code/01_build_panel.py`, then `python -I code/02_first_look.py`.
Packages: pandas, numpy, geopandas, statsmodels, matplotlib.
