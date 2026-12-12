# Forest reserves and banditry

Idea: the colonial and early post-colonial state set aside about a tenth of Nigeria as forest
reserves, land where settlement and farming were forbidden. Did those emptied areas become the
bases of today's bandits, and is violence higher around them for that reason?

- `scripts/01_first_look.py` writes `output/first_look.txt` and `data/derived/band_table.csv`:
  political violence, abductions and deaths (ACLED) by distance from the nearest reserve, against
  land and population, before and after 2018. The specification is in the script header and was
  fixed before running. Inputs are not stored here: reserve boundaries are from the World Database
  on Protected and Conserved Areas (UNEP-WCMC and IUCN, December 2026, via its public map service;
  the licence does not allow redistribution) and the ACLED file is the newer one on `main`.

Status: first look, descriptive only. Boundaries exist for 959 reserves (920 forest reserves, 21 game
reserves, 16 national parks), 132,649 sq km as mapped. In the six bandit states, recorded violence per
person in 2018-25 is highest within 5 km of a large reserve and falls with distance: 52.5 events per
100,000 people within 5 km, 39-40 at 5-20 km, 23.3 at 20-40 km, 10.4 beyond 40 km. The same ordering
holds for precisely located events (25.6, 17-18, 10.3, 4.8) and for abductions. Outside those states it
is much flatter (17.6, 10.9, 10.1, 14.0, 10.7). A weaker gradient is already there in 2010-17 on 459
events. This is a pattern, not an effect: reserves were put on remote, thinly peopled land.

What is missing: dates. Only 35 of the 959 reserves carry a designation year in the database, and no
list of reserves that were proposed but never gazetted was found online (one search, plus an FAO
chapter that lists proposed game reserves only). Those have to come from the Northern Region and
federal gazettes and the Forestry Department's annual reports. One search found no causal study of
reserves and banditry, only commentary and a research proposal (Olaniyan).
