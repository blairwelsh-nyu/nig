# US aid withdrawal, 2025: three non-violence angles, feasibility check

Checked 12 December 2026. Web searches, Wikipedia, and one open dataset
(Zenodo). No raw data is stored here. Findings marked "not opened" come from
search summaries only.

Already published or circulating: conflict (Science, May 2026), HIV deaths in
Zambia (NBER working paper 36054), night lights and food insecurity (IZA DP
18698), blame in a Malawi survey panel (Jablonski, Seim, Yeandle, SSRN).

## 1. Do voters punish their own government when a donor leaves?

Comparison: areas where US HIV support ran through USAID (stopped for months)
against areas where it ran through CDC (brief disruption).

| Item | Status |
|---|---|
| Zambia agency split | Found: CDC in Lusaka, Eastern, Southern, Western; USAID in the other six provinces. From a 2022 scoping report; not checked against a PEPFAR plan. A press summary of the NBER paper describes it the other way round (CDC north, USAID south). |
| Zambia vote, 13 Aug 2026 | Incumbent won with 60.5%. Constituency results exist (226 constituencies, redrawn from 156 in April 2026). Polling-station results: not confirmed. |
| Zambia baseline | In hand: open dataset with constituency results 1991-2021, ward-level councillor results 2011-2021, and registers for 13,529 polling stations in 2026. See `output/zambia_baseline.txt`. |
| Malawi agency split | 14 districts USAID, 14 CDC, Lilongwe shared (a 2020 notice; not opened). |
| Malawi vote, 16 Sep 2025 | Incumbent lost with 33%. District results official; 15,148 polling stations; station-level publication not confirmed. |
| Nigeria, Kenya split | Fragments only. Kenya: USAID led in 23 counties in 2022; no county list found. Nigeria: no clean state list found. |

Verdict: workable in Zambia only as a comparison near province borders, and
only if 2026 results below constituency level can be had. The two groups of
provinces differed before the freeze (see output). The contrast covers HIV
services only; other USAID programmes stopped in every province. Risk of a
null result is real. Competition: the Malawi team is the obvious one to do
votes next.

## 2. Does the state step in when aid leaves?

| Item | Status |
|---|---|
| Kenya | Best documented. Press reports: 41,170 US-paid health staff on county rolls in September 2024; Sh47.8bn a year to absorb them; counties resolved in August 2026 to absorb eligible workers; a new Kenya-US health deal with US money resuming in April 2026. County budget reports (Controller of Budget): not opened. |
| Nigeria | Press reports: Rivers State hired 1,000 health workers; the minister says state health budgets rose from N1.97tn (2023) to N3.3tn (2026); an extra $200m federally. Unverified claims. |
| Zambia, Uganda, Malawi | Nothing found on absorption in one search. |
| Exposure measure | Missing: staff or funding by county or state, or the agency list. |

Verdict: the largest question of the three and the best raw material, but only
47 counties or 36 states, and exposure by unit is not yet in hand. The new
bilateral health deals mean the withdrawal was partly temporary, which changes
what is being estimated.

## 3. What happens when a trusted broadcaster goes silent?

| Item | Status |
|---|---|
| Treatment | Clean and lasting. Voice of America's Africa services stopped on 15 March 2025, shortwave included. A court ordered staff back in March 2026; the return did not happen at scale (Wikipedia). |
| Exposure | Partial. An undated VOA page lists 24-hour FM transmitters in 20 French-speaking African cities. No full list of local stations that relayed VOA was found. The Hausa service relied on shortwave plus such local stations, so without that list there is no map of who lost it. |
| Outcome | Weakest part. Afrobarometer Round 10 ran January 2024 to mid-2025; Round 11 began July 2026 and runs into 2027, with a new module on Africa's place in international politics. Data come out well after fieldwork. The DHS programme has ended. |

Verdict: closest to the Egypt design and least crowded, but not doable now. It
needs the relay-station list and survey data that will not exist until
2027-28.

## Files

- `scripts/01_zambia_baseline.py`, `output/zambia_baseline.txt`: ruling-party
  vote share in 2016 and 2021 by province group, and polling stations in 2026.
  Input: Zambia Electoral Geospatial Dataset, Lighton Phiri, Zenodo,
  doi 10.5281/zenodo.21709654, CC BY 4.0 (not stored here).
