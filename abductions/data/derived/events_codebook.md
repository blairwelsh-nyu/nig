# events.csv: codebook

One row per ACLED event that is of type "Abduction/forced disappearance" or whose note mentions
abduction or kidnapping (9,751 rows). Source: ACLED Nigeria file to 6 December 2025. Built by
`scripts/01_build_events.py`. Nigeria Watch is not merged yet.

| Column | Meaning |
|---|---|
| acled_id | ACLED `event_id_cnty` |
| source | `ACLED` |
| event_date, year, admin1, admin2, admin3, location, latitude, longitude | from ACLED |
| geo_precision | ACLED: 1 exact place, 2 near or small area, 3 larger area |
| geo_imprecise | 1 if geo_precision is 2 or 3 |
| sub_event_type, actor1, fatalities | from ACLED |
| acled_abduction_type | 1 if ACLED's own type is abduction |
| abduction | `Y` an abduction occurs in the event; `R` rescue or release only; `N` none; `unclear` rule-coded and not settled |
| n_abducted | people abducted in the event; blank if the note gives no number (never imputed) |
| n_qual | `exact`, `atleast`, `approx`, `range` (lower bound used), `vague` (quantity word, no number), `none` |
| n_female | abducted women and girls, only where the note states it |
| female | `Y` women or girls among the abducted; `N` all stated to be male; `U` sex not stated |
| female_involved, all_male | 0/1 versions of the above, for events with abduction = Y |
| children | `Y`, `N`, `U` (read events only; `U` for rule-coded) |
| school | `Y` if taken from a school or as students, pupils or teachers at or travelling to school |
| perp | bandit, jihadist, pastoralist, separatist, cult_gang, delta_pirate, communal, state, unidentified, other |
| size_class | 1, 2-4, 5-14, 15+, no number |
| flag | `split` count spread over several events; `conflict` sources disagree; `unsure` |
| incident_id, places_in_incident | events sharing one note and date (one incident coded at several places) |
| coded_by | `read` (note read in full) or `rule` (text rules only) |
| read_reason | why the note was sent for reading (letters a-h, see script) |
| rule_check_sample | 1 if in the random 400 used to test the rules |

How notes were coded. Text rules (`scripts/rules.py`) were run on every note. 4,254 notes were then
read in full following `coding_instructions.md`: every note where the rules suggested 10 or more
abducted, gave no number, or flagged vague quantities, schools or women, plus a random 400 of the
rest. The reading was done by Claude reader agents, one pass, not double-coded; 14 notes were read
by the session author. All events with 15 or more abducted are read-coded.
