# Handoff brief: is passage the prize? A first test with the Eid al-Adha calendar

Paste this into Claude Code, or save it as `passage_prize/docs/HANDOFF_passage_as_prize.md` in the `nig` repo and ask Claude Code to read it.

## The idea

Does the value of traffic through a road cause violence over who controls that road? The livestock trade gives a shock to traffic value on a known schedule. Exports for the Hajj start about 45 to 60 days before Eid al-Adha, and Eid moves about 11 days earlier each solar year, so over 25 years the surge falls in every season. That separates it from rainfall and harvest cycles.

Two cases:

- **Somalia.** Livestock moves along corridors to Berbera and Bosaso. Violence at and over checkpoints is the outcome.
- **Nigeria.** Livestock and cash move along north-south highways before Eid ("Sallah"). Road abductions are the outcome, and the classified file already exists.

The sign is open. More valuable traffic may mean more fighting over chokepoints, or traders and elders may keep roads quiet in exactly those weeks. Both are findings.

This task is a cheap descriptive check. Do not build the full design yet.

## Step 0: dates

Build a table of Eid al-Adha dates, 1997 to 2026, from a reliable published source. Do not rely on memory. Note that observed dates differ by a day across countries; use Saudi dates for Somalia and Nigerian announced dates for Nigeria where available, and record the source. Add Eid al-Fitr and Mawlid dates for placebo tests.

Also record, with sources:

- Saudi bans on Somali livestock: start and end of the 2000-2009 ban and the ban that began in late 2016, including the years it was lifted for the Hajj season. Sources disagree on some dates (September versus December 2016; end in 2020 versus 2022). List the disagreements instead of picking one silently.
- Hajj 2020 and 2021 attendance restrictions.

## Step 1: Nigeria (data already in the repo)

Inputs: `highway_kidnappings/data/derived/road_kidnappings_v2_combined.csv` and the full ACLED file.

1. Assign every event its distance in weeks to the nearest Eid al-Adha (negative before, positive after), window of plus or minus 12 weeks.
2. Outcomes, weekly: road abductions (tiers A and B, then all tiers); abductions whose notes mention traders, cattle, livestock, rams, or markets; all other abductions; attacks on civilians without abduction.
3. Model: Poisson with year and week-of-year fixed effects, event-time dummies for weeks -8 to +4. Because Eid moves, week-of-year effects are identified separately from event time. Report the pre-Eid window (-8 to -1) as one coefficient too.
4. Split by corridor type: north-south livestock corridors (for example Kano-Kaduna-Abuja-Lokoja, Maiduguri-Jos, Sokoto-Ilorin-Lagos routes) against the rest. Decide the corridor list before looking at results and write it down.
5. Placebos: the same model around Eid al-Fitr and around Christmas (fixed date, so only as a description).
6. 2023 caution: the cash shortage and elections fell in early 2023. Check results with 2023 dropped.

## Step 2: Somalia

1. Get ACLED for Somalia, 1997 to the present. This needs Blair's ACLED account through an environment variable, as in `00_acled_refresh.py`. If that fails, use UCDP GED and say so.
2. Classify checkpoint events from the notes: mentions of checkpoint, roadblock, isbaaro, illegal checkpoint, toll, tax collection on a road, and fighting "over control of" a checkpoint or road. Three tiers, as with the kidnapping classifier: (A) fighting over control of a checkpoint, (B) violence at a checkpoint, (C) checkpoint mentioned in passing. Print 100 random notes across tiers and excluded events for Blair to check.
3. Report how many tier A and B events there are by year. If there are too few before about 2010, say so; that limits which Saudi ban can be used.
4. Corridors: mark events within about 25 km of the main routes to Berbera and Bosaso (Burao-Berbera, Hargeisa-Berbera, Galkayo-Garowe-Bosaso, Beledweyne-Galkayo, and the Ethiopian Somali Region feeder routes) against events on other major roads (Mogadishu-Baidoa, Mogadishu-Kismayo). Fix the list first.
5. Same event-time model as Nigeria. Then three comparisons:
   - livestock corridors versus other corridors, in the pre-Eid window;
   - ban years versus non-ban years (the surge should vanish under a full ban);
   - 2020 and 2021 versus other years.
6. If the checkpoint map from the 2023 Rift Valley Institute, IPIS, and DIIS study is downloadable, save it and note its date. Do not scrape anything behind a login.

## Decision rule

- **Go:** a pre-Eid shift in the livestock-corridor series, in either direction, that is absent on other corridors and in placebo windows, in at least one country. Then the next step is corridor-level exposure shares and a proper shift-share design.
- **Weak:** right pattern but imprecise. Report the minimum detectable effect and event counts per window.
- **Stop:** flat. Say so plainly.

## Output

`passage_prize/output/eid_first_look.txt` with a three-line verdict at the top, the tables above, and one event-time figure per country. Stop and report to Blair before any further build.
