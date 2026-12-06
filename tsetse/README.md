# Tsetse eradication and herder-farmer violence

Idea: clearing tsetse from northern Nigeria (1955-1978) let cattle stay year-round. Did the edge of
the cleared area become today's line of herder-farmer conflict?

- `scripts/01_reclaimed_area.py` traces the area reclaimed by 1975 from a map in Majekodunmi (2012),
  after Davies (1977), and writes `data/derived/reclaimed_1975.geojson`.
- `scripts/02_frontier_first_look.py` compares herder-related and other violence per person by
  distance to the southern and western edge. Writes `output/frontier_first_look.txt` and
  `data/derived/lga_frontier.csv`.
- `scripts/03_blocks_belts_religion.py` traces the eradication blocks A to E and the fly belts from
  Figure 1.3 of the thesis (after Jordan 1986), builds Muslim share from the 1990 and 2003 DHS
  clusters and rainfall from CHIRPS, and re-tests the edge. Needs the unzipped DHS files as an
  argument (not in the repo). Writes `output/blocks_belts_religion.txt`,
  `data/derived/blocks_belts_fig1_3.geojson`, `data/derived/lga_blocks_belts.csv`,
  `data/derived/lga_rainfall.csv`.
- `scripts/04_national_belts.py` traces every savanna-tsetse belt in the country from Figure 1.1a
  (after Davies 1977) and compares belts cleared by 1975 with belts never cleared. Writes
  `output/national_belts.txt`, `data/derived/morsitans_belts_fig1_1a.geojson`,
  `data/derived/lga_national_belts.csv`.
- `output/first_look.txt` is the earlier note written before the map was in hand.

Status: second look. The reclaimed area is blocks A, B and C; the edge is where the programme
stopped short of blocks D and E. Herder-related violence is lower just inside that line, and this
survives Muslim share, rainfall and state fixed effects (-0.76 log points, se 0.34). Religion and
rainfall do not jump at the line. It is not specific to fly belts: across the country, uncleared
belts are no more violent than other land outside the reclaimed area. Still missing: the dates
each block was sprayed (Bourn 1983, Davies 1964 and 1971, Jordan 1986), which this environment
could not reach. Cluster-level survey values are never written to the repo.
