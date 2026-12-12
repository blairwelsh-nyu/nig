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

**Update, 11 December 2026 (sources opened).** The two GitHub projects and four election sites were checked; see `output/access_check_2026-12-11.txt`. In short: one project is an index of 12,806 Lagos result-sheet photographs with votes read for only 20 of them; the other is code whose data file (11,911 Lagos units with votes and coordinates) is not included; the Nigeria 2.0 site did not answer; and there is still no typed file for the March 2023 governorship election. Two platforms built for 2027 (Electrack and NEIS) say they will publish typed polling-unit results, Electrack under CC BY 4.0.

**Update, 11 December 2026 (outside Lagos, and INEC's site).** INEC's published re-run lists give counts by LGA and do not name polling units, so they cannot serve as a unit-level outcome. INEC does publish clean unit-level registers (registered voters, cards collected) for the November 2023 governorship elections in Imo (4,758 units), Kogi (3,508) and Bayelsa (2,244), but no votes. Details in `output/access_check_2026-12-11.txt`.

**Update, 12 December 2026 (2027 data access).** See `output/access_check_2026-12-12.txt`. The Electoral Act 2026 (section 60(3)) requires each polling unit's result to be sent to INEC's portal, and the 2026 rules have presiding officers send both a scanned sheet and an electronic form with the figures. Scanned sheets are therefore very likely to be viewable by anyone with a portal account (about 92% of units in Osun, August 2026, per press reports). Typed figures are not guaranteed: INEC has not said it will publish the electronic form, and Electrack's results site is sign-in only today.

**Plan draft, 12 December 2026.** `docs/PLAN_2027_draft.md` is a draft of the plan to register before the 16 January 2027 vote. Items marked **[decide]** are open.

**Reading pilot, 12 December 2026.** `scripts/02_portal_pilot_fetch.py` fetches a small random sample of result sheets for one election from INEC's portal (which needs no sign-in), one request at a time, into a folder outside this repository. Sheets carry officers' names and are never stored here. The pilot was run on the Osun governorship election of 15 August 2026: 120 sheets from 15 randomly drawn wards, each read independently by two automated readers that transcribed counts only (no names). `scripts/03_pilot_reading_check.py` scores the readings and writes `output/pilot_reading_check.txt` (aggregates only). Headline: the unit code printed on the sheet matched the portal's filing on 120 of 120; the two readers agreed on all 15 party rows on 116 of 120 sheets and on the turnout inputs on 110 of 120; 90 of 120 sheets passed the rule fixed in advance (readers agree and rows sum to the written total), and 110 of 120 pass a looser rule written after seeing the results (rows may sum to box #7 instead, because officers left the table total blank on 19 sheets). No sheet has yet been checked against a person's reading, apart from three looked at by eye. One of the 120 was a cancellation form (EC 40G), not a result sheet.

**2023 Lagos sheets, 12 December 2026.** The portal still lists the 18 March 2023 Lagos governorship election with a result sheet for 13,322 of 13,325 units, and the 25 February 2023 presidential election. So the 2023 pair can be read with the same two-reader method, without waiting for 2027. No 2023 sheet has been opened yet. Details at the end of `output/access_check_2026-12-12.txt`.

**2023 Lagos reading pilot, 12 December 2026.** Sixty randomly drawn units in 15 randomly drawn Lagos wards: the March governorship sheet was saved for all 60 and the February presidential sheet for 53 (the other 7 are portal listings with no file behind them). 45 of the 113 photographs were sideways or upside down and were turned upright before reading. Scores are in `output/pilot_reading_check_lagos2023_gov.txt` and `output/pilot_reading_check_lagos2023_pres.txt` (aggregates only). Under the looser settlement rule, 52 of 60 governorship sheets and 46 of 53 presidential sheets were settled without a person. The readers agreed on total valid votes on 59 of 60 and 52 of 52 sheets, but on the handwritten registered-voters figure on only 56 of 60 and 38 of 52, which supports taking registered voters from the commission's register and not from the sheet. No comparison of March results by February result has been made; that waits for a registered plan. The 60 pilot units have been read before registration and should be flagged in it.

**2023 plan draft.** `docs/PLAN_2023_lagos_draft.md` is a draft plan for the backward-looking test on the 2023 Lagos elections, to be registered before the March 2023 sheets are read in bulk. It lists what has already been seen, fixes the reading rules from the pilots, and marks the decisions still open.

**Scope and framing, 12 December 2026 (Blair's decision).** Lagos is the core: Lagos 2023 as the discovery sample, Lagos 2027 as the registered replication, and a survey in Lagos after the February 2027 vote. Generality comes from registering the same test for 2027 in every state that meets a rule on January's state results; states where the governor's party wins comfortably, and states with no governorship election, are placebos. No other state is read for 2023. The framing is the dual use of unit-level counting: it stops fraud at aggregation and makes local defeat visible and attributable. Both plan drafts in `docs/` were revised to match.

**Surveys, 12 December 2026 (Blair's decision).** There will be a direct measure of intimidation. Both plans now say that surveys are planned, if feasible, to measure it. The survey designs themselves stay out of the two plans; each survey that is run gets its own registered plan. The working notes on timing (a 12-week ethics review; fieldwork about 5 April to 31 May 2027 for a voter survey) are in the commit history of `docs/PLAN_2027_draft.md`.
