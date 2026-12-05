# Tasks 1–2 report: events and road network (stop point before task 3)

Date: 5 December 2026. Scripts and outputs: `highway_kidnappings/`. Numbers below come from `output/*.txt`.

## Bottom line

- **Corridor counts (the power number).** 617 distinct tier A corridor names resolve to **253 parent corridors**. Of these, **68 have 3 or more events (488 events)**, 31 have 5 or more (364), and 15 have 10 or more (264). Every parent with 3 or more events has at least 3 events since 2019.
- **Concentration.** 31% of all road kidnappings (A+B+C) and 45% of tier A events sit on the 68 parents with 3 or more events. The rest are on minor roads that could not be geocoded or routed, or on corridors with one or two events.
- **Not done yet.** The ACLED refresh (20 May 2025 to today) and the TomTom feasibility test both need your credentials. They also need three hosts this environment currently blocks. See "What I need from you" at the end.

## Task 1: events

### Classification rules (`scripts/road_rules.py`)

I re-implemented the appendix rules as a single module, so ACLED, the coming refresh, and Nigeria Watch are all coded identically. Run on the current ACLED file (41,901 events, to 19 May 2025):

| | v1 | v2 |
|---|---|---|
| Abductions | – | 6,228 |
| Tier A (named corridor) | 807 | 839 |
| Tier B (generic road) | 64 | 62 |
| Tier C (traveller only) | 576 | 599 |
| **Road-related total** | **1,447** | **1,500** |

1,415 of v1's 1,447 events keep the same tier. Where both versions put an event in tier A, 99.6% have the same `corridor_std`. The rule changes from v1, all deliberate:

1. **Rescue clauses.** The rescue/release/escape check is now limited to the same clause. Under the 80-character rule, "two escaped with injuries, while a woman … were abducted" counted as not an abduction. So did "the bus escaped, three Indians … were abducted" on the Lagos–Ibadan expressway.
2. **Rescue clashes now dropped.** Ten v1 tier A events are army–bandit clashes "rescuing kidnapped victims" on a road. They now drop out, as the written rule says. These are the "pursuit of kidnappers" false positives the brief warns about.
3. **"Coded separately" narrowed.** The exclusion applies only when the bracket refers to the abduction itself. It no longer fires on "the victims were later rescued [coded separately]", and never when the event's own sub-type is the abduction. Applied literally, it had removed 38 genuine road abductions.
4. **Tier B wording variants.** Added "along/on *a* road" and "set*ting* up a checkpoint/roadblock". Multi-word names ("Birnin Gwari"), capitalised road words ("Abuja–Lokoja Road") and bracketed asides inside "road between X (…) and Y" are now handled.

The full cross-tab is in `output/v1_v2_comparison.txt`, and the event-level comparison in `data/derived/v1_v2_event_comparison.csv`.

Road events per year (ACLED + Nigeria Watch):

| year | A | B | C |
|---|---|---|---|
| 2019 | 25 | 2 | 16 |
| 2020 | 92 | 8 | 26 |
| 2021 | 133 | 7 | 69 |
| 2022 | 123 | 16 | 131 |
| 2023 | 136 | 7 | 132 |
| 2024 | 205 | 11 | 135 |
| 2025 (to 19 May) | 106 | 8 | 45 |

### Nigeria Watch (`scripts/02_nigeria_watch.py`)

- **Where it was.** Found on branch `claude/nigeria-violence-analysis-b0v9e` of this repo, not re-scraped. The files are copied unchanged to `data/raw/nigeria_watch/`.
- **Limited use for this paper.** It covers **June 2006 to December 2016 only**, and Nigeria Watch records **fatal events only**. Detail pages were scraped only for events whose title matched kidnap/abduct/ransom/hostage, which gives 514 records after dropping 7 repeated ones.
- **Coding results.** 333 are abductions under the rules. I added one Nigeria Watch-only exclusion: 78 records where *kidnappers* are the ones killed, with no abduction in the event. That leaves **50 road events (26 A, 24 C)**. Their tier A quality is mixed: 24 of the 26 names come from the Place field, which sometimes gives where a body was found.
- **De-duplication.** Same state, LGA fuzzy match, within two days, and similar description. This matched 6 Nigeria Watch abductions to ACLED; 5 are true duplicates and one is a false match. **None of the 50 road events duplicates an ACLED event**, which fits ACLED's thin coverage of abductions before 2017.
- **Bottom line.** Nigeria Watch adds 50 fatal road kidnappings in 2006–16, before any plausible traffic-data window. It is kept with `source_db = NigeriaWatch`. Extending the scrape past 2016 is possible (the site is reachable from here), but I have not done it.

### Re-validation (`output/validation/`)

- **The sheet.** `validation_sheet.xlsx` holds 175 notes: 50 A, 25 B, 50 C, and 50 excluded abductions, drawn at random (seed 20261205; 169 ACLED, 6 Nigeria Watch).
- **Blind marking.** The sheet is blind: the coder sees only the notes, in shuffled order, and answers the same five questions for every item. The assigned tiers are in `validation_key.csv`; don't give that file to the coder.
- **Scoring.** `python -I scripts/05_score_validation.py <filled sheet>` reports precision by tier (road precision, tier precision, corridor match for A, and the share of excluded items correctly excluded).

## Task 2: road network

- **OSM source.** Geofabrik is blocked here, so I used the Humanitarian OpenStreetMap Team's Nigeria exports on HDX (roads and populated places, refreshed 2 December 2026). It is the same OSM data, already split by theme.
- **Routing network.** Motorway, trunk, primary and secondary roads (29,092 ways). A second graph adding tertiary roads is used when its route is at least 10% shorter (54 of 632 routed events).
- **Gazetteer.** 27,953 names from OSM places plus 5,948 ACLED `location` values. Small alias table (Benin → Benin City). State names that aren't also towns ("Enugu–Kogi road") are dropped as endpoints.
- **Geocoding.** Names are matched exactly, then without spaces, then fuzzily. Among same-name candidates, cities and towns are preferred, since "Enugu–Nsukka road" means Enugu city, not a village called Enugu near the event. Hyphenated towns (Ado-Ekiti, Katsina-Ala) are re-joined.
- **Routes.** Every waypoint is routed in order (Benin/Asaba/Onitsha goes through Asaba). A single-name road ("Funtua road") is routed from the event's coded town to the named town when they are 5–250 km apart; otherwise it is left unassigned.

**Tier A outcomes (865 events):**

| outcome | events |
|---|---|
| In a parent corridor | 600 |
| Routed, but dropped from parents: route over 600 km, detour over 2× straight line, or likely misgeocoded | 24 |
| Endpoint not in gazetteer (mostly small villages, e.g. Akunnu–Ajowa, Assakio–Sabon Gida) | 117 |
| Single-name road that is a local street ("Airport Road", "Marian Road") or not found | 93 |
| Other (route under 3 km, off network, no location) | 31 |

ACLED's own points are often wrong. Four events "near Jakana on the Damaturu–Maiduguri road" are coded to a *different* Jakana, 99 km away in Bama LGA. So a distant event only disqualifies a route when one of its endpoints is also weak (a fuzzy match or a village-level place).

**Parent corridors.** Two routes merge when at least 60% of the shorter lies within 300 m of the longer and the longer is at most 3× the shorter. Merging collapses, for example, Abuja–Kaduna, Kaduna–Abuja, Abuja–Jere and Kaduna–Keffi into one corridor, while keeping Kaduna–Zaria separate. Files: `data/derived/parent_corridors.{csv,geojson}`, plus `parent_corridors_roadclass.csv`.

**Tier B/C assignment.** These events are assigned only when it's unambiguous. **Notes naming a trip** ("from Abuja to Kaduna") count if that route overlaps a parent and passes within 10 km of the coded point (30 events). **The coded town** counts if it lies within 3 km of exactly one parent corridor and more than 10 km from that corridor's end towns (86 events). The other 569 B/C events stay unassigned.

**Alternative routes.** For each parent I blocked every road within 300 m of its route (both carriageways), except within 5 km of the end towns, and re-routed. `alt_extra_km` is the extra distance. Examples: Abuja–Kaduna +107 km, Abuja–Lokoja +262 km, Funtua–Gusau +53 km, Benin–Ore +192 km.

### The six pilot corridors

| corridor | events (A+B/C) | since 2019 | route km | detour if closed |
|---|---|---|---|---|
| Abuja–Kaduna | 37 (22+15) | 33 | 196 | +107 km |
| Funtua–Gusau | 34 (31+3) | 34 | 110 | +53 km |
| Gusau–Sokoto ⚠ | 20 (20+0) | 19 | 286 | +115 km |
| Damaturu–Maiduguri | 18 (16+2) | 18 | 134 | +88 km |
| Benin–Auchi | 17 (15+2) | 15 | 130 | +33 km |
| Abuja–Lokoja | 17 (15+2) | 17 | 199 | +262 km |

⚠ **Gusau–Sokoto geometry is wrong.** The HOT export has **no roads at all within about 15 km of Talata Mafara and Maradun**, which look like a hole in the export. So the Gusau–Sokoto route goes north via Kaura Namoda and Shinkafi, and some Shinkafi corridors merged into it. Only 3 of 317 frequently-coded ACLED towns have this problem, but this is one of them. It needs cross-checking against Geofabrik before the TomTom pilot uses that geometry.

### Caveats on the counts

- **The share on trunk and primary roads is partly mechanical.** 60 of the 68 parents with 3 or more events are trunk/primary routes, holding 463 events. But routing uses only motorway–secondary roads (plus tertiary as a fallback), so events on minor roads mostly drop out at the "endpoint not found" stage rather than becoming minor-road corridors.
- **The shortcut assumption.** If TomTom turns out to be usable only on major highways, the loss *among routed corridors* is small. The real loss is the 233 tier A events and 569 tier B/C events that never got a corridor.
- **Remaining weaknesses.** Endpoint geocoding for small villages (117 events). Single-name roads. ACLED town codes that sit off the road. And corridor counts that are still within-sample: a new refresh adds about 18 months of events, roughly 300–400 road events at the 2024 rate.

## Task 3 preparation (no API calls made)

`scripts/06_tomtom_pilot_plan.py` → `output/tomtom_pilot/`:

- **Incidents.** Three per pilot corridor, chosen as the largest stated victim counts from 2019 on, with non-overlapping 16-week windows (18 incidents). For example: Kaduna–Abuja expressway, 6 Jan 2024 (85 abducted); Damaturu–Maiduguri, 2 Jan 2021 (50); Abuja–Lokoja, 31 Aug 2023 (40). `pilot_candidates.csv` lists every candidate, so you can swap in better-documented ones.
- **Windows.** Weeks −8 to +7 around each incident, plus the same weeks one year earlier as a placebo: 576 weekly date ranges in total, over 1,054 km of route (`pilot_corridors.geojson`).
- **Request count.** It depends on TomTom's job limits, which I could not read. If one Route Analysis job can carry 16 weekly date ranges, that's 36 jobs (72 if day and night have to be separate jobs). If each job takes one date range, it's 576–1,152. I'll confirm the exact number with you before spending any quota.

## What I need from you before task 3

1. **Network access** for this cloud environment. These hosts are currently blocked:
   - `acleddata.com` (ACLED API and documentation)
   - `api.tomtom.com` and `developer.tomtom.com` (Traffic Stats API and documentation)
   - optionally `download.geofabrik.de`, to cross-check the Talata Mafara hole
2. **ACLED login** as environment variables `ACLED_USERNAME` (the account e-mail) and `ACLED_PASSWORD`. Also tell me whether your account tier gives event-level data for the last 12 months; some tiers only get older data. `scripts/00_acled_refresh.py` is written but not run, and its endpoints are unverified until I can read ACLED's docs.
3. **TomTom API key** as `TOMTOM_API_KEY`. Also tell me whether your account has Traffic Stats enabled, and what quota or plan it is on.
4. **Pilot incidents.** Keep the 18 in `output/tomtom_pilot/pilot_incidents.csv`, or swap some for incidents you know are well documented.
5. **The validation sheet**, filled in by you or an RA: `output/validation/validation_sheet.xlsx`.
