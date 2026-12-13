# New states of 1991 and 1996: borders and distance to the capital

First look. Read `output/first_look.txt`.

Run from this folder, passing the folder that holds the unzipped DHS files (not in the repo):
`python -I code/01_clusters_borders.py <dhs>`, then `02_first_look.py <dhs>`, `03_capital_distance.py <dhs>`, `04_more_outcomes.py <dhs>`,
and `05_afrobarometer_facilities.py` (reads the Afrobarometer files at the repo root).
Needs DHS 1990, 2003, 2008, 2013, 2018, 2023-24: GE (coordinates), BR (births), IR (women).
Packages: pandas, numpy, geopandas, statsmodels, pyfixest.
