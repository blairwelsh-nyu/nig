# Abductions of women and girls in Nigeria: feasibility check

12 December 2026. Scoping pass only. Nothing here is a causal estimate.
Every number comes from the scripts in `scripts/` and is printed in `output/`.

## Summary

- **Paper A (re-analysis): go with changes, once the data arrive.** None of its tests could be run:
  the geocoded Afrobarometer rounds and the replication files are not in hand. The event file already
  bears on two of the criticisms (see section 2).
- **Paper B ("protective confinement"): stop in its present form.** The central comparison cannot be
  built from ACLED, the sample cannot detect an effect of a few points, and the first descriptive
  look does not show the pattern.

## 1. Data: found and missing

| Item | Status |
|---|---|
| ACLED Nigeria to 6 Dec 2025 (`nigeria.csv.zip`) | Found on the `main` branch (not on the working branch). 47,648 events. |
| DHS household and birth files, 2008, 2013, 2018, 2023-24 | Found in the repository. |
| DHS GPS files, 2018 and 2023-24 | Found: uploaded to the working branch on 11 December. 1,382 of 1,389 clusters located in 2018, all 1,380 in 2023-24. |
| DHS GPS files, 2008 and 2013 | **Missing.** Needed for the pre-trend check. |
| DHS individual and household-member files | **Missing.** Needed for wife-beating attitudes. Marriage, births, antenatal care and delivery were built from the household and birth files instead. |
| Nigeria Watch | **Missing for the period that matters.** The scrape in the repository covers June 2006 to December 2016 (21,603 listed events, details for 521), and Nigeria Watch records lethal events only. |
| Afrobarometer Rounds 7-9 with geocodes | **Missing.** Rounds 1-6 only. |
| JOP replication files | **Not on Dataverse.** Searches by title and author in the JOP collection returned nothing. |
| GRID3 schools and health facilities | Public on the Humanitarian Data Exchange (CC BY). Not downloaded; not needed yet. |
| CHIRPS rainfall | Found, 2005-2018 only. |

## 2. Event file (task 1)

Files: `data/derived/events.csv`, `data/derived/events_codebook.md`, `output/events_summary.txt`.

Method. 9,751 candidate events: 4,425 of ACLED's abduction type and 5,326 others whose note mentions
abduction or kidnapping. Text rules ran on all of them. 4,254 notes were then read in full: every
note that could describe a large event or where the rules were unsure, plus a random 400 of the
rest. The reading was done by Claude reader agents following `coding_instructions.md`, in one pass.
It is not double-coded and no human has checked it beyond a hand check of 36 notes.

What it shows.

- 7,864 events in which an abduction occurs. A number of people abducted is stated in 88% of them.
  (The earlier figure of 23% came from a cruder rule.)
- 845 events with 15 or more abducted, all read. They are 822 distinct incidents; 112 carry a count
  that ACLED spreads over several places.
- Rule check: in the random 400, the readers found no event of 10 or more that the rules had missed.
  Where both gave a number (300 notes) they agreed in 270 and differed by more than 2 in 14.

Events with 15 or more abducted, by year and who was taken:

| Year | Women or girls among them | All male | Sex not stated | Total |
|---|---|---|---|---|
| to 2018 | 15 | 3 | 26 | 44 |
| 2019 | 3 | 0 | 25 | 28 |
| 2020 | 10 | 1 | 43 | 54 |
| 2021 | 27 | 0 | 80 | 107 |
| 2022 | 35 | 1 | 95 | 131 |
| 2023 | 22 | 0 | 79 | 101 |
| 2024 | 42 | 0 | 114 | 156 |
| 2025 | 58 | 2 | 164 | 224 |
| All | 212 | 7 | 626 | 845 |

For 2019-23: 97 events with women or girls, in 50 LGAs and 12 states (Zamfara 24, Katsina 20,
Kaduna 18, Niger 16); 2 all-male; 322 with sex not stated. School abductions with 5 or more taken:
33 events in 27 LGAs, 18 of them in 2021. These are close to the first-pass leads.

Three things matter for both papers.

1. **Male-only large abductions barely exist in ACLED.** Seven events in 27 years, two in 2019-23.
   The comparison "female-targeted against male-only" cannot be made.
2. **"Sex not stated" is three quarters of large events.** So "women or girls mentioned" largely
   measures how much detail the note gives, not who was targeted.
3. **Female counts are thin.** Of the 212 large events with women or girls, the number of females is
   stated in 108, and 15 or more females are stated in 70. A threshold of 15 female victims, as in the
   JOP paper, cannot be applied to most events without imputation.

Source overlap: not done. No Nigeria Watch data for 2017 onward.

## 3. Power for Paper B (task 2)

File: `output/power.txt`. Window: 1 January 2019 to the 2023-24 interview. Large abductions with
geo_precision 3 are dropped (2 events).

Clusters and usual-resident girls aged 10-19 within 30 km:

| Area | 2018 clusters | 2018 girls | 2023-24 clusters | 2023-24 girls |
|---|---|---|---|---|
| Large abduction with women or girls (F) | 141 | 2,536 | 129 | 2,325 |
| All-male only (M) | 30 | 333 | 32 | 375 |
| Sex not stated only (U) | 296 | 3,855 | 319 | 4,125 |
| Not yet treated (first one after interview) | 120 | 1,527 | 133 | 1,827 |
| None | 795 | 11,447 | 767 | 11,227 |

At 20 km the F group is 95 and 79 clusters; at 40 km, 186 and 177. Using only events with 15 or
more females stated, the F group at 30 km is 62 and 58 clusters.

School attendance among girls 10-19 is 59.8% with a cluster intraclass correlation of 0.40 (design
effect 6.3); within state and round it is 0.25. Smallest detectable changes at 30 km, 80% power:

| Comparison | Girls' attendance | Girl-boy gap |
|---|---|---|
| F against all clusters with no large abduction | 10.8 points (about 8 with state-by-round fixed effects) | 6.2 points |
| F against not-yet-treated only | 15.5 | 8.2 |
| F against areas of other large abductions | 12.4 | 6.8 |
| M against all clusters with no large abduction | 26.3 | 10.5 |

**Verdict: not large enough to detect an effect of a few percentage points.** The design can see a
change in the girl-boy gap of about 6 points or more, nothing smaller.

## 4. First look at outcomes for Paper B (task 3)

File: `output/first_look.txt`. Specification is in the header of `scripts/03_first_look.py` and was
written before the tables were run. Linear probability, 2018 against 2023-24, each kind of area
against clusters with no large abduction nearby. Weights are the DHS household weight (woman's
weight for antenatal care and delivery), rescaled so each round sums to its sample size. Standard
errors clustered by survey cluster.

School attendance, ages 10-19, 30 km, weighted per cent:

| | 2018 | 2023-24 | Change |
|---|---|---|---|
| F area, boys | 66.0 | 56.9 | -9.1 |
| F area, girls | 52.5 | 53.6 | +1.1 |
| Comparison, boys | 67.0 | 62.8 | -4.1 |
| Comparison, girls | 61.6 | 57.7 | -3.8 |

Change in each kind of area relative to comparison clusters, 30 km, with state-by-round fixed
effects, percentage points (standard error):

| Outcome | F: women or girls | M: all male | U: sex not stated | V: lethal violence, no abduction |
|---|---|---|---|---|
| Attendance, girls minus boys | +8.8 (3.0) | -1.9 (4.2) | +0.2 (2.4) | +1.2 (2.1) |
| Attendance, girls | +2.5 (6.3) | -19.5 (9.4) | -0.1 (3.4) | +1.5 (3.2) |
| Attendance, boys | -6.3 (5.9) | -17.6 (9.3) | -0.4 (3.3) | +0.3 (3.3) |
| Ever married 15-19, girls minus boys | -4.7 (5.2) | +10.3 (5.2) | +5.0 (3.6) | +7.1 (3.2) |
| Any birth, women 15-19 | -3.6 (4.7) | +11.1 (7.5) | +1.0 (2.5) | +3.4 (2.7) |
| Four or more antenatal visits | +1.6 (5.9) | -21.0 (9.8) | +2.2 (3.8) | -3.9 (3.2) |
| Facility delivery | -0.6 (5.2) | -8.6 (6.5) | -0.1 (3.1) | +0.2 (3.6) |

What this shows.

- In F areas girls' attendance did not fall relative to boys'. It rose by about 9 points relative to
  boys, because boys' attendance fell and girls' did not. The sign is the same at 20 km (+9.2) and
  40 km (+8.0), with and without fixed effects. This is the opposite of the confinement pattern.
- Early marriage and teenage births in F areas move down, not up, and not distinguishably from zero.
- Antenatal care and facility delivery in F areas show nothing once states are compared within
  themselves.
- Areas of large abductions with sex not stated, which are most of them, show no change in the
  girl-boy gap.
- The M column rests on two events and about 30 clusters. It should not be read.

What it does not show. These are raw comparisons of two cross-sections. Clusters are different
places in each round. The 2023-24 survey may have avoided the least safe areas (F clusters fall from
141 to 129). No pre-trend check was possible without the 2008 and 2013 GPS files. The attendance
result is not evidence that abductions raise girls' schooling.

## 5. Tests for Paper A (task 4)

Not run. All four need Afrobarometer Rounds 7-9 with geocodes, and the single-event test also needs
interview dates and enumeration areas.

## 6. Recommendations

**Paper A: go with changes.** Worth doing if the geocoded rounds can be had; the future-abduction
placebo and the before-and-after comparison are cheap once they are. Change the targeting test: it
cannot be female against male-only. It can only be "women or girls mentioned" against "sex not
stated", and that should be described as a reporting difference. Biggest risk: the geocoded
Afrobarometer files or the replication files do not arrive, and the note cannot be written without
them.

**Paper B: stop as framed.** Biggest risk, already realised: the treatment "abduction targeting
women and girls" cannot be told apart from "large abduction that happened to be reported in detail",
and there is no male-only group to compare with. On top of that the DHS design detects only changes
of about 6 points in the girl-boy gap, and the first look runs the other way. A version resting on
school abductions alone (33 events with 5 or more taken, 18 in one year) would be smaller still.

## 7. Open points for Blair

1. Afrobarometer Rounds 7-9 with geocodes: request from Afrobarometer, or already held?
2. Nigeria Watch for 2017-2025: is there a later scrape, or should one be made? It covers lethal
   events only, so it can check large abductions but not find non-lethal ones.
3. DHS GPS files for 2008 and 2013, and the individual files for 2018 and 2023-24.
4. The repository is public and now holds DHS survey and GPS files and ACLED data. Nothing from this
   check has been pushed.
5. The 845 large events are single-coded by reader agents. A human second pass on those rows would
   take a few hours and should come before any paper uses them.
