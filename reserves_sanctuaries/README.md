# State-made wilderness: reserves and armed-group sanctuaries

Feasibility check, 13 December 2026. Question: does legal reservation (forest, game and grazing reserves), and not
tree cover alone, predict where bandit and insurgent violence concentrates in northern Nigeria?

Start with `output/reserves_first_look.txt`. The verdict is in its first lines: NO-GO as a desk study, because gazette
years, de-gazettements and a located list of never-gazetted reserves cannot be assembled from online sources; on the
evidence alone it would be PARTIAL.

| File | What it is |
|---|---|
| `output/reserves_first_look.txt` | Verdict, findings, limits, archive work needed |
| `output/numbers.txt` | Every table behind it |
| `output/facts_checked.md` | The five claims in the brief, with sources |
| `output/fig_gradient.png` | Distance gradient around large reserves and around unreserved woodland |
| `output/table_main.csv` | Model coefficients with both kinds of standard error |
| `output/polygon_check.png`, `.csv` | 20 reserve polygons against satellite land cover |
| `output/band_shares.csv`, `boundary_jumps.csv`, `event_study.csv` | Tables behind sections 1, 4-5 and 6 |
| `data/SOURCES.md` | Where each input came from |
| `data/grazing_reserves_fudeco.csv` | 413 grazing reserves with gazetted / not gazetted status, parsed from a public PDF |
| `data/gazette_years_found.csv`, `dereservations_found.csv` | What little could be found; mostly unverified |
| `data/large_reserve_complexes_north.csv` | The 126 large northern reserve complexes used, with cropland class |
| `data/provincial_capitals_1950s.csv` | Hand-built |

Scripts, in order (`<work>` is a folder of downloaded inputs laid out as in `data/SOURCES.md`; nothing raw is
committed, including ACLED and the reserve polygons):

    python -I code/01_build_layers.py <work> <repo root>     # 1 km layers and 5 km blocks
    python -I code/02_grazing_list.py <work> <repo root>     # grazing reserve list
    python -I code/03_analysis.py <work> <repo root>         # about 25 minutes
    python -I code/04_polygon_check.py <work> <repo root>
    python -I code/05_figure.py <repo root>

Needs geopandas, rasterio, scipy, statsmodels, matplotlib, pyarrow, xarray, netCDF4, pypdf.
Earlier work on the same idea is in `forest_reserves/` on branch `claude/sleepy-pasteur-g7ivtc`.
