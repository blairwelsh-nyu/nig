# Does revealed opposition invite coercion? Plan for the 2027 Nigerian elections

DRAFT for Blair, 12 December 2026. Not registered. Items marked **[decide]** need a decision before it is.

This carries the design in `HANDOFF_lagos_revealed_opposition.md` forward to 2027. Where it departs from
that brief, the change and the reason are given in section 11.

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

**[decide]** Recommended: Lagos (13,325 units in 2023) plus up to three other states, chosen by a rule
written down before 16 January, not by what happens on the day. A candidate rule: governorship contested on
6 February, at least 3,000 units, and the state party's candidate lost the state in the 2023 presidential
vote. Lagos alone is the fallback if reading capacity is short.

All units on the commission's list are in the sample. None is dropped for bad data; see section 7.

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

Comparison that does not rely on the jump **[decide: keep or drop]**: eight states hold no governorship
election on 6 February, only assembly votes. If the slope in model 2 is as steep there as in states where the
governorship is at stake, demobilisation is the simpler reading.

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
- The 2019 comparison is dropped (no unit data found). The no-governorship states take its place, if kept.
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
| March | Reading, hand check, estimates | Both |
