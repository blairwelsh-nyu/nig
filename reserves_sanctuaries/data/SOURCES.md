# Data sources (all fetched 13 December 2026; raw files are not stored in the repo)

| Layer | Source | Notes |
|---|---|---|
| Reserve polygons | World Database on Protected and Conserved Areas, December 2026, UNEP-WCMC and IUCN; public feature service linked from https://data.humdata.org/dataset/unep_wdpca_nga | 974 polygons and 31 points for Nigeria. Licence does not allow redistribution, so polygons are not committed. `large_reserve_complexes_north.csv` lists names, WDPCA site ids and my own measures only. |
| Violence | ACLED Nigeria file to 6 Dec 2025 (`nigeria.csv.zip` on main); abduction coding from `abductions/data/derived/events.csv` on branch `claude/sleepy-pasteur-g7ivtc` | Political violence 2010 onward. Nigeria Watch is not used: its events are placed in LGAs only. |
| Population | WorldPop 1 km, 2000, 2010, 2020 (data.worldpop.org) | 2010 is the baseline; 2020 for present-day density. |
| Admin boundaries | GADM 4.1 (geodata.ucdavis.edu), Nigeria levels 1 and 2; Benin, Niger, Chad, Cameroon level 0 for the border | |
| Canopy 2000 and loss | Hansen Global Forest Change v1.11 (storage.googleapis.com/earthenginepartners-hansen) | 30 m, averaged to 1 km. |
| Land cover today | ESA WorldCover 2020 v100 (public S3 store) | Read at about 160 m for the grid and 80 m for the polygon check. |
| Elevation, ruggedness | Mapzen terrain tiles, zoom 8 (s3.amazonaws.com/elevation-tiles-prod), about 300 m | Ruggedness = standard deviation of elevation inside each 1 km cell. |
| Rainfall | CHIRPS monthly 2005-2018, already on main | Mean annual total. Stands in for crop suitability: FAO GAEZ could not be reached. |
| Historical population | HYDE 3.3 population density, 1900 and 1950, Zenodo mirror 10.5281/zenodo.23208896 | About 9 km cells: too coarse for boundary tests. |
| Tsetse | G. morsitans belts digitised from Davies (1977) earlier in this repo (`tsetse/data/derived/morsitans_belts_fig1_1a.geojson`, other branch) | Belts as mapped in the 1970s, not a suitability index. |
| Roads, rivers, railways, towns | OpenStreetMap via HOT exports on HDX (production-raw-data-api.s3.amazonaws.com), refreshed December 2026 | Railways: lines named as standard gauge, Abuja, Maradi or Itakpe dropped as recent. |
| Provincial capitals | `provincial_capitals_1950s.csv`, hand-built: the twelve Northern Region provinces and regional capitals, coordinates from general knowledge | Checked against no archival source. |
| Settlements, schools, health facilities | GRID3 Nigeria settlement extents v3.1, education facilities, health facilities v4.0 (HDX) | |
| Night lights | Chen et al., NPP-VIIRS-like night lights v2, 2012 and 2020 (Harvard Dataverse doi:10.7910/DVN/YGIVCD) | NASA and EOG hosts could not be reached. |
| Grazing reserves | FUDECO, "List of grazing reserves in Nigeria" (https://fudeco-ngo.org/wp-content/uploads/2024/07/Grazing-reserves-in-Nigeria.pdf) | Parsed into `grazing_reserves_fudeco.csv`. Name, LGA, state, size, gazetted or not. No coordinates and no years. |
| De-gazettements | PADDDtracker Data Release 2.1 (Zenodo 10.5281/zenodo.4974336) plus scattered cases | `dereservations_found.csv`. |
| Gazette years | Scattered secondary sources | `gazette_years_found.csv`. Most rows are from search summaries and are not verified against a gazette. |

Not reached: FAO GAEZ, NASA/EOG night lights, GRIP roads (OSM used instead), IUCN 1987 and 1992 directories
(archive.org, portals.iucn.org), World Bank 1992 Forestry Sector Review, gazettes.africa.
