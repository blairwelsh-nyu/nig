# Handoff brief: revealed opposition in Lagos, 2023. A first feasibility check

Paste this into Claude Code, or save it as `lagos_elections/docs/HANDOFF_lagos_revealed_opposition.md` in the `nig` repo and ask Claude Code to read it.

## The idea

On 25 February 2023 the Labour Party won Lagos State in the presidential election. Three weeks later, on 18 March 2023, the same voters at the same polling units voted for governor. Observers reported intimidation and suppression in areas the opposition had carried in February.

The question: does revealing opposition support at fine grain invite targeted coercion? The first election reveals where the opposition is strong; the second shows what happens there.

This task is a feasibility check. It ends with one figure and a short verdict. Do not build the full design yet.

## Step 1: find and assess the data

Check what exists before choosing. Do not rely on memory for URLs or file formats.

1. **Polling-unit results, February 2023 (presidential) and March 2023 (governorship), Lagos.** Candidates: INEC's results portal (IReV) and collations built from it (for example the Center for Collaborative Investigative Journalism collation used by Africa Elects, Stears, Dataphyte, Yiaga Africa). Record for each source: licence, number of Lagos units covered, whether figures were transcribed from result sheets by hand or by machine, and known error rates.
2. **Registered voters and accredited voters per unit**, for turnout. Lagos had about 13,000 polling units; report how many have usable figures in both elections.
3. **Polling-unit coordinates.** INEC geolocated its units before 2023; check whether that file is public. If not, units can be placed at ward level using ward boundaries.
4. **The same pair for 2019** (presidential on 23 February, governorship on 9 March). Unit-level results may not exist for 2019; ward or LGA level is acceptable for the placebo. Say what is available.
5. **Upload timing.** If any source records when each February result sheet appeared on the portal, keep it. It matters for a later test.

6. **Co-location.** Many Lagos polling units share one compound (several units at the same school). Build a location identifier from the unit name and address string and, where available, coordinates. Report how many locations host two or more units and how many units that covers. Print 50 random groupings for a manual check.
7. **Motor parks and garages.** Pull bus stations, motor parks, and garages for Lagos from OpenStreetMap, and check whether Lagos State publishes a list of parks under its Parks and Garages Management Committee (set up April 2022). Record what each source covers. This is a rough proxy for where transport-union touts are present; say so in the output.
8. **How voters were assigned to units.** Read INEC's own documents on the 2021 expansion of polling units and the earlier "voting points". Establish, with page references, whether voters at a location were split across units alphabetically by surname, by choice, or by another rule. Do not assume. If the rule was alphabetical or otherwise unrelated to politics, note it: it would make unit composition within a compound as good as arbitrary.
9. **Election-day incident reports.** List any geolocated, downloadable incident data for 18 March 2023 in Lagos (crowdsourced incident maps, Yiaga Africa, CDD, Situation Room, ACLED). Inventory only; do not classify text yet.

Do not scrape anything behind a login, and respect each site's terms. If a source needs an account, stop and ask Blair.

## Step 2: clean

- Match units across the two elections by INEC unit code, not by name.
- Flag units where votes cast exceed accredited voters or registered voters, where party totals do not sum, or where the March file is missing. Report counts. Do not drop them silently.
- Compute for each unit: February Labour share of the two-party (Labour plus APC) vote; February turnout; March turnout; March Labour share.

## Step 3: the feasibility figure

One figure, three panels:

1. **Binned scatter:** change in turnout (March minus February) against February Labour two-party share, with a vertical line at 50 percent. Show a local linear fit on each side.
2. **The same for 2019**, at whatever level the data allow.
3. **Missingness:** share of units with no March result, by February Labour share. Cancelled or disrupted units may simply be missing, and that is itself an outcome.

Then two numbers:

- The regression-discontinuity estimate at 50 percent (rdrobust, default bandwidth, clustered by ward), for turnout change and for missing March result. Also run the density test for sorting at the cutoff.
- The slope of turnout change on February Labour share, above and below 50 percent, with ward fixed effects.

## Step 3b: two extra tests (design borrowed from Trudeau, "How criminal governance undermines elections", AJPS forthcoming)

That paper compares voting booths inside the same polling station. The Lagos version:

1. **Within-compound comparison.** Re-run the slope of turnout change on February Labour share with location (compound) fixed effects instead of ward fixed effects, on the sample of locations with two or more units. Report it beside the ward fixed-effects slope. Cluster by location.
   - A slope that survives within compounds means the specific units that voted opposition lost more turnout than their neighbours in the same building: consistent with voters being profiled.
   - A slope that vanishes within compounds but holds between them means whole locations were targeted.
   - Report the within-compound standard deviation of February Labour share. If units in a compound barely differ, the test has no power; say so.
2. **Proximity to motor parks.** Interact February Labour share with distance from the unit (or its ward centroid, if coordinates are missing) to the nearest park or garage, in bands fixed in advance (under 500 m, 500 m to 2 km, over 2 km). Ward fixed effects. Run the same model on the 2019 pair where data allow.

Both are descriptive at this stage. Do not interpret either causally in the output.

## Step 4: what to check before believing anything

- **Mechanical turnout drop.** Turnout fell everywhere between the two elections. The question is the differential, not the level.
- **Ethnic composition.** A slope with no break at 50 percent suggests targeting by area reputation, not by revealed result. Report both honestly; a slope is still a finding but needs a different design.
- **Ceiling and floor.** Units with very high February turnout can only fall. Show results with February turnout controlled.
- **Data error.** If transcription error is concentrated in some LGAs, show results without them.

## Sensitive handling

Work with unit and ward aggregates only. Do not build or export any list that identifies individuals, and do not infer ethnicity for named people. If an ethnicity proxy is needed later, use published ward- or LGA-level sources and discuss it with Blair first.

## Decision rule

- **Go:** a visible break or a clear slope in 2023 that is absent in 2019, robust to the checks above. Say which of the two patterns in Step 3b the data show, and whether the motor-park gradient is present. Next steps would be classifying incident text, upload timing, interviews, and building loss from satellite footprints as a later outcome.
- **Weak:** right direction but fragile to data cleaning. Report what share of units drive it.
- **Stop:** flat, or the unit-level data are too incomplete to trust. Say so plainly.

## Output

`lagos_elections/output/first_look.txt` with a three-line verdict at the top, the data inventory from Step 1 (including the assignment rule with page references), the cleaning counts, the two estimates from Step 3, and the two tests from Step 3b; plus `first_look.png`. Stop and report to Blair before building anything further.
