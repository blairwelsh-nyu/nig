# Handoff brief: highway kidnappings and road traffic in Nigeria

Paste this into Claude Code, or save it in the project folder and ask Claude Code to read it.

## The project

We are scoping a paper on whether road traffic shifts in the days and weeks after a kidnapping on a Nigerian road: less traffic on the attacked road, more on alternative routes, and a move from night to day travel. The design is a stacked event study at the road-segment by week level, pooled across many corridors.

The paper lives or dies on one question: does any traffic data source have usable coverage on the roads where kidnappings happen? Answer that before building anything large.

## What already exists

1. `nigeria_acled.csv` in the GitHub repo `blairwelsh-nyu/nig`: 41,901 ACLED events for Nigeria, January 1999 to 19 May 2025.
2. `acled_road_kidnappings_v1.csv` (Blair has this file; add it to the project folder): 1,447 abduction events tied to road travel, built from file 1 with the rules in the appendix below. Key columns: `tier`, `corridor_raw`, `corridor_std`, `traveller`, `geo_precision`, `notes`.
3. A Nigeria Watch scrape made in an earlier Claude Code session. It is not in the `nig` repo. Find it on this computer first; only re-scrape if it cannot be found.

## What the first pass found

- Tiers in file 2: A = notes name the corridor (807 events), B = highway or checkpoint without a usable name (64), C = victims were travelling but no road is mentioned (576).
- A hand check of 100 notes on the first version of the rules: A 26 of 30 correct, B 14 of 15, C 17 of 25, and 30 of 30 excluded abductions correctly excluded. The rules were tightened afterwards and not re-sampled.
- About 100 to 200 tier A and B events a year since 2020.
- Coordinates cannot identify road events: 86% of tier A and B events are coded to the nearest town (`geo_precision` 2). Assign events to roads by the corridor named in the notes, not by point.
- Events are spread thinly: 580 distinct corridor names, only 11 corridors with five or more events. Top corridors: Abuja–Kaduna (16), Damaturu–Maiduguri (16), Funtua–Gusau (15), Abuja–Lokoja (13), Gusau–Sokoto (10). Most events are on minor roads in Zamfara, Borno, Katsina, Kaduna, and Kogi.
- Known weaknesses of `corridor_std`: multi-town routes are collapsed to their first and last town; segments of one highway appear under different names; single-name roads ("Funtua road") are ambiguous.

## Tasks, in order

### 1. Events

- Refresh ACLED for Nigeria from 20 May 2025 to the present. ACLED needs Blair's own account; check ACLED's current API documentation for the login method. Ask Blair for credentials through an environment variable. Never write them into a file or commit them.
- Re-run the classification rules (appendix) on the full refreshed file so old and new events are coded the same way.
- Locate the Nigeria Watch scrape, apply equivalent rules to its event descriptions, and de-duplicate against ACLED (same LGA, within two days, similar victim description). Keep a `source` flag.
- Re-validate: draw 50 tier A, 25 tier B, 50 tier C, and 50 excluded abductions at random, print the notes, and have Blair or an RA mark each. Report precision by tier.

### 2. Road network

- Download the Nigeria OpenStreetMap extract (Geofabrik) and keep motorway, trunk, primary, and secondary roads.
- Build a gazetteer of town names from OpenStreetMap places and ACLED `location` values.
- For each tier A event, geocode the two corridor endpoints and route between them on the road graph to get the corridor geometry. Flag events where an endpoint is not found or the route is implausibly long.
- Merge corridor names that resolve to overlapping geometry into one parent corridor. Then recount events per corridor. This is the number that determines statistical power.
- For each corridor, compute the best alternative route and its extra distance. This is the substitutability measure for the heterogeneity test.
- For tier B and C events, assign a corridor only where the notes or the coded town make it unambiguous. Otherwise leave unassigned.

### 3. Traffic feasibility test (do this before any large pull)

- TomTom Traffic Stats is the first candidate. Read the current API documentation first; do not rely on memory for endpoints or quotas. It needs Blair's API key, supplied through an environment variable.
- Pilot on six corridors that span the range: Abuja–Kaduna, Abuja–Lokoja, Funtua–Gusau, Gusau–Sokoto, Damaturu–Maiduguri, and Benin–Auchi.
- For each, request weekly route statistics for eight weeks before and eight weeks after two or three well-documented incidents, and the same weeks one year earlier as a placebo window.
- The outcome that matters is the probe sample size per segment per week, not speed. Checkpoints after an attack slow traffic mechanically, so speed is confounded.
- Report, per corridor: median weekly probe count, share of weeks with zero probes, and whether counts are stable enough to detect a 10 to 20 percent change.
- The free tier has a limited quota. Estimate the number of requests and confirm with Blair before spending it.

### 4. Decision point

Stop and report to Blair after task 3. Three outcomes:

- Probe counts are usable on most pilot corridors: proceed to the full pull for all corridors with three or more events.
- Usable only on major highways: restrict the paper to those corridors and say what share of events that keeps.
- Not usable: test the fallbacks. These are Sentinel-2 moving-truck detection (Fisser et al. 2022, relative truck counts only, cloud problems in the rainy season), Abuja–Kaduna rail passenger figures as a mode-substitution outcome, and the NBS Transport Fare Watch monthly state-level fares.

### 5. If it proceeds

- Panel: corridor segment by week, with event dates, probe counts, and night versus day share.
- Estimator: stacked event study with matched never-attacked or not-yet-attacked segments in the same state as controls.
- Tests: (a) attacked segment versus controls, (b) alternative-route segments, (c) heterogeneity by detour cost, (d) night share of traffic.
- A useful shock: the Abuja–Kaduna rail line was suspended from late March to December 2022 after the train attack, which removed the main substitute for that road.

## Ground rules

- Keep raw data untouched; write derived files to a separate folder with the script that made them.
- Credentials only through environment variables. Nothing secret in the repo.
- Ask before any paid or quota-limited request.
- Report counts and coverage honestly, including where a source turns out to be too thin.

## Appendix: classification rules used for `acled_road_kidnappings_v1.csv`

Applied to the ACLED `notes` field (lower-cased except where capitals are needed for place names).

**Abduction event.** `sub_event_type` is "Abduction/forced disappearance", or the event type is Violence against civilians, Battles, or Explosions/Remote violence and the notes contain "abducted" or "kidnapped", excluding notes where a rescue, release, or escape verb precedes the abduction word within 80 characters.

**Named corridor (tier A).** Any of:
- two or more capitalised place names joined by a hyphen, dash, or slash, followed by road, highway, expressway, express way, route, axis, or bypass;
- "road/highway/expressway between X and Y" (also "linking", "from X to Y");
- "along/on/at/near (the) X road/highway/expressway".

`corridor_std` strips the road word, title-cases the names, and joins the first and last place names in alphabetical order.

**Generic road (tier B).** No named corridor, but the notes contain: highway, expressway, federal road, roadblock, illegal (vehicle) checkpoint, set up a checkpoint, mounted a blockade or checkpoint, blocked the road, along the road, or on the road.

**Traveller only (tier C).** No road term, but the notes contain: traveller(s), travelling, commuters, passengers, motorists, driver(s), bus, commercial vehicle, vehicle(s), convoy, in transit, on their way, returning from/to/home, en route, while driving, intercepted, waylaid, or ambush.

**Exclusions applied to all tiers.**
- abducted "from his/her/their/the home, residence, house, farm, shop, or palace" with no traveller term;
- "rescue operation", "abandoned ... abductees", or "hideout along";
- the abduction itself is marked "coded separately".

**Known false positives to watch for.** Urban abductions from a parked or private vehicle, abductions at a road construction site, clashes during pursuit of kidnappers, and notes that mention a road only as the place hostages were later found.
