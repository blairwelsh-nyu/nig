# Lagos: were clearances aimed at areas that voted for the opposition?

First look at whether demolitions can be measured from space. Read the two files in `output/`.

- `scripts/01_building_loss.py`: cleared buildings 2016-2023 from Google's yearly building maps
  (needs the manifest files; see `../common/oblib.py`). Writes `data/derived/cleared_clusters.csv`,
  `data/derived/lga_year_cleared.csv`, `output/building_loss_first_look.txt`.
- `scripts/02_s2_clearance_test.py`: tests whether Sentinel-2 can see the same clearances, and
  tries 2023-2026. Writes `output/s2_clearance_test.txt`.
- `data/raw/wikipedia/lagos_pres_2023.html`: Wikipedia page with LGA results for 25 Feb 2023
  (CC BY-SA 4.0), fetched 6 Dec 2026.

Status: the building maps see clearances up to June 2023. Sentinel-2, in the simple form tried here,
does not see them reliably, so the period after the 2023 election is not yet measured. No vote data
below LGA level. Units are grid cells and LGAs; nothing here identifies a person.
