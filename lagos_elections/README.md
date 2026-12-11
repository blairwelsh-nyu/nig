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

Update, 11 December 2026. The same two-step structure repeats in five weeks: INEC's revised timetable puts
the presidential vote on 16 January 2027 and the governorship votes (Lagos and 27 other states) on
6 February 2027. Lagos is an open seat. Commentary on the Electoral Act 2026 says upload of polling-unit
results to INEC's portal is now mandatory (not checked against the Act). A civic project, Electrack, says
it will publish polling-unit spreadsheets. So the design could be run forwards, with the plan registered
before the votes, instead of rebuilt from the 2023 scans. Still not obtained for 2023: February votes
(typed files exist at Nigeria 2.0 but the host is not reachable from this environment) and March votes
(no typed file found again today). Nothing new was built.
