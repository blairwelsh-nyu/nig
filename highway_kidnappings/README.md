# Highway kidnappings and road traffic in Nigeria

Scoping work for the paper described in `docs/HANDOFF_highway_kidnappings.md`.
Status and findings so far: `output/REPORT_tasks1_2.md`.

## Layout

```
docs/                     handoff brief
data/raw/                 inputs, never edited
  acled_road_kidnappings_v1.csv     first-pass file (from Blair)
  nigeria_watch/                    scrape from an earlier session (branch
                                    claude/nigeria-violence-analysis-b0v9e), copied unchanged
  osm/                              HOT OSM roads + places (not committed; 00_download_osm.sh)
  acled_refresh_*.csv               written by 00_acled_refresh.py (not yet run)
  meta_movement_distribution/       Nigeria rows of Meta's Movement Distribution Maps (HDX, CC BY);
                                    HDX keeps only ~90 days, so re-run 09 at least every two months
data/derived/             everything the scripts write
output/                   reports, validation sheet, TomTom pilot plan
scripts/                  one script per step, run from this folder in order
```

The raw ACLED file is `../nigeria_acled.csv` at the repo root.

## Scripts (run from `highway_kidnappings/`, e.g. `python -I scripts/01_classify_acled.py`)

| step | script | writes |
|---|---|---|
| 0 | `00_download_osm.sh` | `data/raw/osm/*.parquet` |
| 0 | `00_acled_refresh.py` (needs `ACLED_USERNAME`, `ACLED_PASSWORD`; endpoints unverified) | `data/raw/acled_refresh_*.csv` |
| 1 | `road_rules.py` | classification rules (module, shared by 01 and 02) |
| 1 | `01_classify_acled.py` | `acled_abductions_classified.csv`, `acled_road_kidnappings_v2.csv`, `output/v1_v2_comparison.txt` |
| 1 | `02_nigeria_watch.py` | `nigeria_watch_classified.csv`, `road_kidnappings_v2_combined.csv` |
| 1 | `04_validation_sample.py` | `output/validation/validation_sheet.xlsx` (blind) + `validation_key.csv` |
| 1 | `05_score_validation.py` | precision by tier, once the sheet is filled in |
| 2 | `03_road_network.py` (about 6 min) | `gazetteer.csv`, `event_corridors.csv`, `corridor_routes.geojson`, `parent_corridors.{csv,geojson}` |
| 2 | `07_corridor_summary.py` | `parent_corridors_roadclass.csv`, `output/summary_tasks1_2.txt` |
| 3 | `06_tomtom_pilot_plan.py` (no API calls) | `output/tomtom_pilot/*` |
| 3 | `08_tomtom_route_analysis.py` (`plan` is a dry run; `submit --yes` uses one report; needs `TOMTOM_API_KEY`) | `output/tomtom_pilot/job_body.json`, `data/raw/tomtom/job_<id>/` |
| alt | `09_meta_movement_distribution.py` (free public download, no key) | `data/raw/meta_movement_distribution/nga_*.csv.gz`, `output/meta_movement_distribution_summary.txt` |
| alt | `10_meta_movement_range.py` (free public download, no key) | `data/raw/meta_movement_range/` (216 LGAs, daily, Mar 2020 – May 2022) |
| alt | `11_mrm_event_study.py` | `mrm_lga_crosswalk.csv`, `mrm_event_study_{events,coefs}.csv`, `output/mrm_event_study.{txt,png}` |
| alt | `12_coverage_request.py` (no API calls) | `output/coverage_request/` (68 corridor shapes and the counts to ask a data provider for) |
| other | `20_colombia_download.py` (free public downloads, no key) | `data/raw/colombia/` (ANI monthly toll traffic, Ministry of Defence events, municipality boundaries) |
| other | `21_colombia_event_study.py` | `colombia_toll_locations.csv`, `colombia_toll_month.csv`, `colombia_event_study_coefs.csv`, `output/colombia_event_study.{txt,png}` |
| other | `30_sitathome_download.py` (free public downloads, no key) | `data/raw/ucdp/ged261_nigeria.csv.gz`, `data/raw/gadm/` (LGA boundaries, not committed) |
| other | `31_sitathome_compliance.py` | Monday sit-at-home compliance in the South-East: `sitathome_lga_week.csv`, `sitathome_lga_summary.csv`, `sitathome_lga_summary_2026.csv`, `output/sitathome_compliance.txt`, `output/sitathome_{weekly,border,tests}.png` |

Python packages: pandas, numpy, pyarrow, shapely 2, scipy, rapidfuzz, unidecode, openpyxl, requests, pyfixest, matplotlib, pyproj, geopandas.

## Ground rules

Credentials only through environment variables. No paid or quota-limited request without Blair's approval.
