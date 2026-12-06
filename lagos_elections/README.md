# Lagos: does revealed opposition invite coercion?

Feasibility check for the brief in `docs/HANDOFF_lagos_revealed_opposition.md`. Read
`output/first_look.txt` first: verdict, data inventory and what is missing.

- `scripts/01_inventory.py` writes `output/inventory_counts.txt` and `output/colocation_50_random.txt`
  from a clone of a public project holding INEC results-portal metadata for February 2023 (no vote
  counts), an OpenStreetMap export, and the ACLED file at the repo root.
- `data/derived/lagos_osm_bus_stations.csv`: 41 mapped bus stations and motor parks in Lagos State
  (c) OpenStreetMap contributors, ODbL.

Status: stopped at the inventory. No polling-unit vote counts were obtained for either election, so
no figure or estimate exists. Units and wards only; nothing here identifies a person.
