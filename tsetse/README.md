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
- `scripts/05_climate_tsi.py` builds the tsetse suitability index of Alsan (2015) for every LGA from ERA5
  climate (see `data/raw/era5_climatology/SOURCE.txt`; the 2.6 GB of climate files are not in the repo).
  The mortality and saturation-deficit formulas are written from memory and must be checked against her
  online appendix. Writes `data/derived/lga_climate_tsi.csv`.
- `scripts/06_better_maps_and_suitability.py` traces three better maps (`data/raw/campaign_maps/`): the
  eradication blocks of Na'isa (1979), Bourn's (1983) three classes of fly belt (cleared by the programme,
  faded without spraying, still infested in 1980) and his 1978 eradication zone. It checks traced areas
  against published ones and re-runs the comparisons with the suitability index. Needs the unzipped DHS
  files as an argument. Writes `output/better_maps_and_suitability.txt`,
  `data/derived/naisa1979_blocks_belts.geojson`, `bourn1983_belt_classes.geojson`,
  `bourn1983_zone1978.geojson`, `lga_better_maps.csv`.
- `scripts/07_other_outcomes.py` splits violence by type (farmer-herder clashes, raids, rustling, kidnapping,
  banditry, jihadist, communal) and looks at other outcomes: cattle (FAO GLW4 2020, clip in
  `data/raw/glw4_2020/`), child survival by year of birth (DHS 1990 and 2003 birth histories), land cover
  today (ESA WorldCover 2021), and the two halves of the belt west of Zaria. Needs the unzipped DHS files and
  the GLW4 cattle file as arguments. Writes `output/other_outcomes.txt`,
  `data/derived/lga_other_outcomes.csv`, `data/derived/lga_landcover_2021.csv`.
- `scripts/08_nigeria_watch_clashes.py` measures farmer-herder clashes with Nigeria Watch events tagged
  "cattle grazing" (fatal events, 2006-2026) and repeats the comparisons. The event records are not in the
  repo (the site's legal notice forbids republishing without consent); `scripts/nigeria_watch/` holds the two
  small scripts that fetched them from the public pages. Writes `output/nigeria_watch_clashes.txt` only.
- `scripts/09_dated_spraying.py` traces dated spraying areas: the north-east 1955-70 (Davies 1964, 1971) and the
  helicopter blocks 1971-76 with the country still infested in 1976 (Spielberger et al. 1977). The articles are
  not in the repo (`data/raw/spraying_articles/SOURCE.txt` has the citations). Writes
  `data/derived/spraying_dated.geojson`, `spielberger1977_window.geojson`, `lga_spray_dates.csv` and
  `output/dated_spraying.txt`.
- `scripts/10_drought_and_fly_barrier.py` tests whether dry years in the herding zone (LGAs at or north of 12N)
  raise clashes more in belts that were cleared or faded than in belts still infested in 1980, with LGA and
  year fixed effects (after McGuirk and Nunn 2025). Rainfall is CHIRPS by admin-2 unit from WFP
  (`data/raw/wfp_rainfall/SOURCE.txt`; the 158 MB file is not stored). Writes
  `data/derived/lga_wet_season_rain_1981_2026.csv` and `output/drought_and_fly_barrier.txt`.
- `scripts/11_ghana_burkina_and_recall.py` counts recorded violence around the 2006-13 campaigns in Ghana's
  Upper West and Burkina Faso's Boucle du Mouhoun (ACLED summaries from HDX, UCDP GED), and checks whether
  recall in the 2003 Nigeria DHS dates arrivals in the sprayed blocks back to before spraying. Writes
  `output/ghana_burkina_and_recall.txt`.
- `output/first_look.txt` is the earlier note written before the map was in hand.

Status: third look, and the idea is weaker than it was. With the better-placed block map the gap in
herder-related violence at the edge of the cleared area is no longer distinguishable from zero after
controls (-0.31, se 0.31; the -0.76 in script 03 came from a rougher map). The climate index does not
pick out where the fly was inside Nigeria. What does hold is a description: belts still infested in 1980
have about half the population density and about twice the herder-related violence of other LGAs today,
while belts the programme cleared look like everywhere else. That cannot be read as an effect of
spraying, because the fly survived where people were few. Dated spraying maps now cover the north-east 1955-70 and the
helicopter blocks 1971-76 (script 09); ground spraying in blocks B and C in 1970-76 is still undated.
Helicopter-sprayed and still-infested LGAs around Zaria and Bauchi do not differ today once states are
compared like with like, and no outcome here is measured before spraying. The earlier violence measure was mostly raids
attributed to Fulani militia, not farmer-herder clashes; split by type, the belts still infested in
1980 stand out for banditry, raids and kidnapping (script 07). Cattle, land cover and child survival
show nothing usable in cross-section. With Nigeria Watch's cleaner
measure of farmer-herder clashes the edge still shows nothing after controls, and clashes are highest
in belts that faded without spraying (the Middle Belt), not in cleared or surviving belts (script 08). Cluster-level survey values are never written to the repo.

Drought test (script 10): it does not support the barrier story. Clashes are lower, not higher, after dry
years in the herding zone; belts the programme cleared respond like land never in a belt (and hold only 26
Nigeria Watch events in twenty years); the one consistent interaction is in Middle Belt belts that faded without
spraying; and the placebo checks are not clean. What the idea still lacks is an outcome measured before spraying.
The candidate is the New Nigerian (Kaduna daily), 1966-2001, open access at East View's Global Press Archive;
not examined: the site refuses automated access (Cloudflare block, 6 December 2026), so it has to be searched by
hand in a browser or with East View's permission. Archivi.ng lists only PM News, TheNEWS and The Republic, its
robots file closes search to automated clients and its terms forbid scraping, so it is not a source for this.
Blair searched the New Nigerian by hand (`output/new_nigerian_search_counts.txt`): 365 results for 'herdsmen' in
1966-2001, 85 of them before 1980, and one result for a farmer-herder clash in the 1970s. Too thin; the newspaper
route to a pre-spraying measure of clashes is closed. In Nigeria the campaign has no usable violence outcome
measured before it.

Ghana and Burkina Faso (script 11): the campaigns there are recent, but almost no violence was recorded around
them (3 ACLED events in the Boucle du Mouhoun in 2006-13; none in Ghana's intervention area in UCDP), so event
data cannot carry a before-and-after design there either. Survey recall in Nigeria does not reach before 1976.
