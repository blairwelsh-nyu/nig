# Super camps: what happened where the army left in 2019?

- `scripts/01_buildings_first_look.py`: built area 2016-2023 in rings around nine towns the army
  left in 2019 and ten it kept (Google's yearly building maps; needs the manifest files, see
  `../common/oblib.py`). Writes `data/derived/town_ring_built_share.csv` and
  `output/buildings_first_look.txt`.

Status: first look. Towns the army left shrink after 2019 and towns it kept grow; the countryside
around both loses buildings alike. The town lists are provisional. The real question, whether farming
continued where the state left, needs a cropland measure that has not been built.
