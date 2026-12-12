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

- `scripts/02_remoteness_test.py` writes `output/remoteness_test.txt` and `data/derived/remoteness_models.csv`:
  the same gradient on 5 km blocks with controls for remoteness and woodland, and beside large woodland
  that was never reserved. Needs `statsmodels`, the OpenStreetMap files in `highway_kidnappings/data/raw/osm`
  and ESA WorldCover 2020 (read from its public store and cached in the work folder).
- `scripts/03_boundary_profile.py` writes `output/boundary_profile.txt`: woodland and population by distance
  to the reserve line, inside and out. Added after script 02.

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

Remoteness test, 12 December 2026 (script 02). Mixed. Comparing across districts, the gradient is not
remoteness: with controls for population, population within 25 km, distance to roads and towns and woodland
cover, blocks within 5 km of a large reserve still have about five times the events of blocks beyond 40 km
(rate ratio 5.0, interval 2.9 to 8.6), and large woodland that was never reserved shows much less (1.5,
interval 0.9 to 2.5, for blocks within 5 km of it). Comparing blocks inside the same LGA, the reserve
gradient is gone (1.1, interval 0.6 to 2.0; 1.4 on precisely located events), while being in or beside
unreserved woodland still matters (abductions about 3 to 4 times higher inside it). So reserves mark out
violent districts, but inside a district violence follows bush of any kind, not the reserve line. In 2010-17
the reserve gradient was about half as steep (2.6 within 5 km).

Boundary profile (script 03). Woodland cover is flat at about 23% from 3 to 10 km outside reserve lines and
climbs steadily from the line inward (28% just outside, 33% just inside, 64% at 10 km in); population density
falls the same way (99 people per sq km just outside, 80 just inside, 32 at 10 km in). A kink at the line,
not a jump. That fits reserves having kept the bush, with encroachment at the edges and boundaries that are
only roughly mapped.

Reading: the idea that survives is "reservation kept large blocks of empty bush, and bush shelters
bandits", with the reserve line as the source of variation in bush. That makes the dates and the
never-gazetted proposals more important, not less, and it calls for an outcome that does not depend on
where a report places an event.
