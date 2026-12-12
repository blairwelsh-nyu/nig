# The dual use of granular results: plan for the 2027 Nigerian elections (registered replication)

DRAFT for Blair, 12 December 2026. Not registered. Items marked **[decide]** need a decision before it is.

This carries the design in `HANDOFF_lagos_revealed_opposition.md` forward to 2027. Where it departs from
that brief, the change and the reason are given in section 11.

Scope and framing, decided by Blair on 12 December 2026. Lagos is the core: Lagos 2023 is the discovery
sample (`PLAN_2023_lagos_draft.md`, which also sets out the argument and the literatures in its section 0),
Lagos 2027 is the registered replication, and a survey in Lagos after 6 February measures intimidation
directly. Generality comes from registering the same test, before 16 January, in every state that meets
the rule in section 4. The claim is about counting and reporting votes at the unit level, which makes a
local defeat visible and attributable, not about the public portal.

## 1. Setting

Nigeria votes twice in three weeks at the same polling units with the same register:

- 16 January 2027: president and National Assembly.
- 6 February 2027: governors (28 states) and state assemblies (all states).

The January result sheet of every polling unit is signed in front of party agents, who receive copies, and is
sent to the electoral commission's public portal (Electoral Act 2026, s. 60(3)). So by the time of the February
vote, the party that controls a state knows, unit by unit, where it lost in January.

## 2. Question and hypotheses

Does revealing opposition support at the level of the polling unit draw coercion to that unit in the next
election?

"State party" means the party of the sitting governor on 16 January 2027 **[decide: list fixed before the
vote; note any governor who changed party after 2023]**. A unit is "revealed opposition" if the state
party's presidential candidate received fewer votes there in January than the best-placed other candidate.

- H1 (turnout). Turnout falls more between January and February in units revealed as opposition than in
  units the state party carried.
- H2 (no result). Units revealed as opposition are more likely to have no February result (no sheet, a
  cancelled sheet, or a sheet with zero votes).
- H3 (unit or place). If H1 holds among units that share a compound, specific units are being picked out. If
  it holds between compounds but not within them, whole locations are.
- H4 (reach). In Lagos, H1 is stronger for units close to motor parks, a rough proxy for where
  transport-union enforcers are present. Other states: not tested unless a comparable list exists.
- H5 (surprise). The jump in H1 appears in states where the governor's party lost or nearly lost the
  presidential vote in January, and is absent in states where it won comfortably and in the eight states
  with no governorship election.
- The 2023 plan's tests of whose votes fall, unit size, bunching of February margins above zero, ward
  thresholds and agent presence (its H3 and H7 to H10) are carried over unchanged, subject to the same
  decisions there.

The main rival explanation for H1 is not coercion. Supporters of a presidential candidate who lost
nationally may simply stay home three weeks later. Section 6 says which tests can and cannot tell these apart.

## 3. Data

| Item | Source | Status on 12 December 2026 |
|---|---|---|
| Unit list with codes, ward, LGA | Commission's register tables, published before each election | Typed tables exist for recent state elections; 2027 not yet seen |
| Registered voters per unit | Same tables | As above |
| January and February results per unit (votes by party, accredited voters, total cast, rejected) | Scanned result sheets (Form EC8A) on the commission's portal; typed files promised by Electrack (CC BY 4.0) | Sheets need no account (checked 12 Dec). Typed files not guaranteed. See `output/access_check_2026-12-12.txt` |
| Time each sheet appeared, and whether it was later replaced | Portal metadata | Was available for February 2023. To be captured from the first hours |
| Compound shared by units | Built from unit names within a ward (method and manual check in `output/first_look.txt`, item 6) | Built for Lagos 2023: 984 locations with 2+ units, 2,251 units |
| Motor parks, Lagos | OpenStreetMap | 41 mapped, too thin. **[decide: drop H4, or build a better list by hand]** |
| Incident reports for 6 February | Observer groups, press, ACLED | Inventory only; not an outcome in this plan |

Reading the sheets. If no complete typed file exists, sheets are read by machine, twice, with rules fixed in
advance: party figures must sum to the stated total, figures must match the words, and total cast must not
exceed accredited voters. Sheets failing a rule or where the two readings differ go to a person. A random
sample of 500 sheets per election is typed by hand and the error rate is reported **[decide: budget]**.
Pilots on 120 Osun 2026 sheets and 113 Lagos 2023 sheets have been run (`output/pilot_reading_check*.txt`);
the reading rules that came out of them are set out in `PLAN_2023_lagos_draft.md`, section 4.

## 4. Sample

Decided in outline on 12 December 2026; the numbers in the rule are still open.

- Lagos: all units (13,325 in 2023), whatever happens in January.
- Test states: every state with a governorship election on 6 February where the governor's party's
  presidential candidate lost the state on 16 January, or won it by less than a stated margin
  **[decide: the margin; 5 points of valid votes is the working figure]**. The official state totals
  declared after 16 January decide membership; nothing else does.
- Placebo states: states with a governorship election where the governor's party won the January vote by
  more than that margin, and the eight states with no governorship election.

The rule uses January results, so the list of states is not known when the plan is registered. The rule
is what is registered.

Reading capacity. The number of test states cannot be known in advance, so a cap is registered too
**[decide]**: all units are read in Lagos; in every other test or placebo state a random sample of wards,
drawn by a seed fixed in the registered plan, with every unit in a drawn ward read. The share of wards is
set so that total reading outside Lagos does not exceed a stated number of units (working figure: 40,000
per election, about three times Lagos).

Capture. On each election night and the days after, unit lists and upload times are saved for all states.
Sheets are downloaded for Lagos and for sampled wards once the state lists are known. The 2023 sheets
were still on the portal in December 2026, so other sheets can be fetched later if needed.

No unit is dropped for bad data; see section 7.

## 5. Measures

- Margin (running variable): state party's share of valid votes in January minus the best-placed rival's
  share, in the unit. Positive means the state party carried the unit.
- Opposition share: one minus the state party's share of the two leading parties' votes in January.
- Turnout: total votes cast (valid plus rejected, from the sheet) divided by registered voters taken from the
  commission's published register, each election. **[decide]** This replaces accredited over registered as
  read from the sheet. Reason: on the mock-exercise sheets Blair opened on 12 December, the party table and
  its total are large and clear, while the small box holding registered and accredited voters is the hardest
  part to read (overwritten on one sheet, blurred on the other). Accredited voters are still read and used
  as a check.
- Outcome 1: turnout in February minus turnout in January.
- Outcome 2: no usable February result for a unit that had a January result.
- Secondary, descriptive only: state party's February share. It is not a test of coercion, because who turns
  out changes it.

## 6. Estimation

Fixed now; anything added later is reported as exploratory.

1. Discontinuity at a margin of zero. Local linear, triangular kernel, bandwidth chosen by the standard
   data-driven rule (rdrobust defaults), standard errors clustered by ward. Reported with: the density test
   for sorting at zero; the same estimate for January turnout, registered voters and (Lagos) 2023 February
   turnout, which should show no jump; half and double the bandwidth.
2. Slope. Outcome on opposition share, separately above and below one half, with ward fixed effects and
   January turnout as a control. Clustered by ward.
3. Within compound. Model 2 with compound fixed effects on units that share a compound, clustered by
   compound, beside the ward version. The within-compound spread of opposition share is reported first; if
   units in a compound barely differ, the test is called uninformative.
4. Motor parks (Lagos, if kept). Opposition share interacted with distance bands fixed in the original
   brief: under 500 m, 500 m to 2 km, over 2 km.

What each can show. A jump at zero (model 1) is hard to explain by voters staying home, because units just
either side of zero have nearly the same mix of voters; it points to someone acting on who won the unit. A
slope with no jump (model 2) is consistent with coercion aimed at an area's reputation and equally with
losers' supporters staying home. This plan cannot separate those two and will say so.

5. Test against placebo states (H5). Model 1 pooled over test states with state fixed effects, and the
   same over placebo states; the difference between the two jumps with its standard error. The slope of
   model 2 is compared in the same way: if it is as steep where no governorship is at stake,
   demobilisation is the simpler reading.

Survey (Lagos only). After 6 February, voters around a sample of units close to a margin of zero in
January are asked about threats, party agents and thugs at the unit, vote buying, and why they did
or did not vote, with indirect formats for sensitive items; party unit agents and ward executives are
asked how they are assessed, including a paired vignette (a unit lost by two votes against one won by
two). Sample size, instrument and analysis are registered separately once the ethics application is
approved.

Timing of the survey. Blair's board usually takes up to 12 weeks. An application submitted by 19 December
2026 would be decided by about 13 March 2027; one submitted by 9 January, by about 3 April. Fieldwork is
planned for 5 April to 31 May 2027, eight to sixteen weeks after the vote. That is after the January
margins are read and the sample is drawn, and after Ramadan (about 8 February to 9 March; dates to be
checked). The application describes the sample by rule (units within a stated distance of a zero margin
in January), since the units themselves cannot be known until then. Any Nigerian ethics approval runs in
parallel **[Blair: which body, and its turnaround]**. The module for party agents and ward executives
does not depend on the 2027 result and can be fielded in the same window or later.

## 7. Data problems, handled in the open

Counts are reported for each of these and no unit is dropped silently:

- total cast above accredited voters, or accredited above registered;
- party figures that do not sum to the stated total;
- sheet missing, illegible, or replaced after first upload (first and last versions are both kept);
- unit codes that do not match between the two elections.

Estimates are shown on all units with usable figures, and again leaving out any LGA where the hand-checked
error rate is more than twice the state's average.

## 8. Power

Not yet computed. It needs the spread of turnout change across units and the share of units near a margin of
zero, which no file in hand provides. To be filled from the first usable file (Lagos February 2023, Osun
August 2026, or the January 2027 figures before February is seen) and written here before registration of
the February analysis.

## 9. What will be reported whatever the result

The four estimates of section 6 for both outcomes, the checks listed with model 1, the counts of section 7,
and the hand-checked error rate. A flat result is a result: it would say that fine-grained results, now
published by law, were not used to target units in these states in 2027.

## 10. Handling and ethics

Unit and ward totals only. No list that identifies a person; no inference of anyone's ethnicity. Ethnic
composition, if needed, comes only from published ward or LGA sources and after discussion with Blair.
Nothing is taken from a site against its terms or its robots file. **[decide: confirm with the ethics board
that public official tallies need no review.]**

## 11. Changes from the original brief

- Forward-looking and registered in advance, because the March 2023 unit figures were never typed by anyone.
- "Labour share" becomes "share against the state party", so the design carries to states other than Lagos.
- The 2019 comparison is dropped (no unit data found). Placebo states take its place.
- Sample: Lagos plus states chosen by a rule on January's state results, not a fixed list.
- Framing: the dual use of unit-level counting, not publication on the portal.
- The figure and estimates of the brief's step 3 are unchanged in form.

## 12. Timetable

| By | Step | Who |
|---|---|---|
| Done | No portal account is needed; mock exercise seen; no terms page exists | Blair, Claude |
| 19 December | Decisions marked above; email to Electrack | Blair |
| 23 December | Unit list for chosen states; compound identifier (reading pilots done) | Claude |
| 9 January | Plan registered (OSF or EGAP) | Blair, text from this draft |
| 16 to 20 January | January sheets captured with times; margin computed and frozen | Claude |
| Before 6 February | Power filled in; any change to the plan registered as an amendment | Both |
| 6 to 12 February | February sheets captured | Claude |
| By 9 January at the latest | Ethics application for the Lagos survey submitted (12 weeks' review) | Blair, text from Claude if wanted |
| March | Reading, hand check, estimates; survey sample drawn from January margins | Both |
| 5 April to 31 May | Survey fieldwork in Lagos | Blair's field partner |
