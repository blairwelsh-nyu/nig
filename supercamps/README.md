# Super camps: what happened where the army left in 2019?

- `scripts/01_buildings_first_look.py`: built area 2016-2023 in rings around nine towns the army
  left in 2019 and ten it kept (Google's yearly building maps; needs the manifest files, see
  `../common/oblib.py`). Writes `data/derived/town_ring_built_share.csv` and
  `output/buildings_first_look.txt`.
- `scripts/02_cropland_first_look.py`: cropland 2017-2026 around the same towns. Sentinel-2
  composites for five windows of the farming year at 40 m, and a classifier trained on ESA
  WorldCover's 2020 and 2021 cropland. Composites are cached in `data/derived/_s2/` (about 3 GB,
  not committed; the script rebuilds them in about 15 minutes). Writes
  `data/derived/town_ring_cropland.csv`, `data/derived/town_km_cropland.csv` and
  `output/cropland_first_look.txt`.
- `scripts/03_dry_season_green.py`: land green in March-April (irrigation, river and lake margins),
  from the same composites. Added after seeing script 02's result. Writes
  `data/derived/town_dry_season_green.csv` and `output/dry_season_green.txt`.

Status: first look, no support. Towns the army left shrink after 2019 and towns it kept grow, which
is close to mechanical. Cropland shows no difference between the two groups once the three towns
where troops returned are set aside, and the cropland measure mostly follows rainfall. The town
lists are provisional (the army never published its camps), and the towns it left had little
rain-fed farming to begin with. The idea needs the real list of camps closed and kept before
anything else is worth building.
