# The dual use of granular results: plan for the 2023 Lagos elections (discovery sample)

DRAFT for Blair, 12 December 2026. Not registered. Items marked **[decide]** need a decision before it is.

This is the backward-looking half of the project. The forward-looking half is `PLAN_2027_draft.md`. The two
use the same measures and models wherever the data allow, so that 2027 is a replication of 2023.

Scope, decided by Blair on 12 December 2026: Lagos 2023 is the discovery sample. No other state is read for
2023. Generality comes from 2027, where the same test is registered for every state that meets a stated
rule (see the 2027 plan).

## 0. Argument

Counting and reporting votes in small units stops fraud at the aggregation stage. The same disaggregated
counts make a local defeat visible and attributable: to a place, and to the party agents responsible for
it. Manipulation then moves from the count to the voter. The claim is about counting and reporting at the
unit level, not about the public portal: parties see unit results through their own agents in any case.

Why a threshold. A party cannot observe what its unit agents and ward leaders do, only what their units
return. "Did you deliver your unit" is the yardstick, so an agent has reason to act on a unit lost by two
votes and not on one won by two. Demobilisation of the losing presidential candidate's supporters predicts
no such break. The jump at zero is therefore both the test of the mechanism and the answer to the main
rival explanation.

Literatures to engage (citations from memory; to be checked in a proper search before registration):
substitution between forms of fraud when one is made harder (Ichino and Schuendeln 2012; Callen and Long
2015; Asunka et al. 2019); monitoring of brokers and voters through polling-station aggregates (Rueda
2017; Larreguy, Marshall and Querubin 2016; Rundlett and Svolik 2016); and pre-election and election-day
coercion (Collier and Vicente 2014; Bratton 2008; Mares and Young 2016).

## 1. Setting

Lagos voted twice in three weeks in 2023, at the same 13,325 polling units with the same register:

- 25 February: president and National Assembly. The party governing Lagos (APC) lost the state narrowly.
- 18 March: governor and State House of Assembly. APC won the state by a wide margin on lower turnout.

Each unit's February result sheet was signed in front of party agents and posted on the electoral
commission's public portal. Observers, the press and the US State Department's human rights report describe
intimidation of voters on 18 March in parts of Lagos seen as opposition areas. Nobody has measured it unit
by unit, because the March sheets were never typed.

## 2. What has already been seen

Registration is only credible if this list is complete.

- The portal still holds a March sheet for 13,322 of 13,325 Lagos units (list requests, 12 Dec 2026).
- A reading pilot on 60 randomly drawn units in 15 randomly drawn wards: 60 March sheets and 53 February
  sheets were read twice by machine. Scores are in `output/pilot_reading_check_lagos2023_gov.txt` and
  `..._pres.txt`. Those files report, for the pilot units only, the median of votes cast over registered
  voters in each election (22% in February on 31 sheets, 20% in March on 47 sheets).
- Claude looked at one unit's pair of sheets while checking legibility.
- No comparison of March results by February result has been made, for the pilot units or any others.
- Public knowledge: state totals, press accounts, and one published analysis of turnout in one LGA.

The 60 pilot units are flagged. Every estimate is reported with and without them.

## 3. Hypotheses

"Lost unit" means a unit where APC's presidential candidate received fewer valid votes on 25 February than
the best-placed other candidate.

- H1 (turnout). Turnout fell more between February and March in lost units than in units APC carried, and
  the difference appears as a jump where the February margin crosses zero.
- H2 (no result). Lost units were more likely to have no usable March result.
- H3 (whose votes). The fall in lost units comes from votes for parties other than APC. APC's own votes do
  not fall there. This separates suppression of opposition voters from APC withdrawing its own effort.
- H4 (unit or place). If H1 holds among units sharing a compound, specific units were picked out. If it
  holds between compounds but not within them, whole locations were.
- H5 (ethnic composition, included at Blair's instruction). The jump in H1 is larger in local government areas with a larger Igbo share of
  residents. See section 5 for the measure, which is not yet fixed.
- H6 (stakes). The jump in H1 is larger in State Assembly constituencies where the February vote was close
  between APC and its nearest rival.

Added on 12 December after review comments. Blair set the framing these follow from; the specific tests
are Claude's proposals **[decide: confirm or strike each]**.

- H7 (granularity). The jump in H1 is larger in smaller units, where the count says more about each voter.
  Lagos has 4,854 units created in the 2021 expansion alongside 8,471 older ones, so size varies widely.
- H8 (a binary target: bunching). Among units lost in February, March margins bunch just above zero. A
  party responding smoothly to opposition strength produces no bunching.
- H9 (a binary target: wards). Ward leaders answer for wards. Ward-wide March outcomes jump where the
  ward's February margin crosses zero.
- H10 (someone to hold responsible). The jump in H1 is larger where an APC agent signed the February
  sheet. Presence of a signature is coded yes or no; no name is recorded.

The main rival explanation is unchanged from the 2027 plan: supporters of a candidate who lost nationally
may stay home three weeks later without anyone threatening them. Section 7 says what can separate the two.

## 4. Data

| Item | Source | Status on 12 December 2026 |
|---|---|---|
| Unit list with codes, ward, LGA, State Assembly constituency | Commission's portal | In hand for all 13,325 units |
| February votes by party | Result sheets on the portal; volunteer transcription (Nigeria 2.0) as a cross-check | Sheets reachable. In 15 sampled wards 7% of February listings have no file behind them. Volunteer file not yet obtained **[Blair to download]** |
| March votes by party | Result sheets on the portal | Reachable for 13,322 units |
| Registered voters per unit | Commission's register of voters by polling unit, 2023 | Not yet found **[open]**. Fallback in section 5 |
| Compound shared by units | Built from unit names within a ward | Built: 984 locations with 2+ units, 2,251 units |
| Ethnic composition by LGA | See section 5 | Not fixed **[decide]** |
| Reported incidents on 18 March | ACLED | 15 election-related events in Lagos on 17 to 19 March 2023. Descriptive only |

Reading the sheets. Fixed in advance, from the pilots:

1. Each photograph is turned upright by a first machine pass (45 of 113 pilot photographs were not).
2. Two machine readers transcribe counts independently. No name is transcribed.
3. A sheet is settled without a person when the two readers agree on every party row, and the rows sum
   either to the table total or to the "total valid votes" count, whichever both readers agree on. (The
   second branch was added after the Osun pilot showed officers often leave the table total blank.)
4. Every other sheet goes to a person, who also sees both readings.
5. A random sample of 500 sheets per election is typed by hand without sight of the readings, and the error
   rate of the settled sheets is reported **[decide: who types, and budget]**.

Order of work. February is read in full first. The margin is computed and frozen, the share of units near
zero is counted, and section 9 (power) is filled in and registered as an amendment. Only then is March read.

## 5. Measures

- Margin (running variable): APC's share of valid votes on 25 February minus the best-placed rival's share,
  in the unit.
- Votes cast: valid votes plus rejected ballots, from the sheet.
- Registered voters: from the commission's 2023 register by polling unit if it can be found. If not, from
  the sheets: the register is the same in both elections, so each unit has up to four machine readings of
  one number (two readers, two sheets). The value given by most readings is used; ties go to a person. In
  the pilot the readers disagreed on this count far more than on votes (agreement on 38 of 52 February
  sheets), which is why it is not taken from a single sheet.
- Outcome 1: votes cast over registered voters in March, minus the same in February.
- Outcome 1b, needing no register: log of votes cast in March minus log of votes cast in February.
- Outcome 2: no usable March result (no sheet, a cancellation form, or zero votes) for a unit with a
  February result.
- Outcome 3 (for H3): change in APC votes, and change in all other parties' votes, each over registered
  voters.
- Ethnic composition (for H5) **[decide]**. Only published or survey-based figures for whole LGAs or wards;
  nothing is inferred about any person, and no names are used. No published table of residents' origin by
  Lagos LGA was found in one search. Candidates: (a) share of Igbo respondents by LGA in the 2018
  Demographic and Health Survey, which gives 20 coarse values from small samples and is derived from
  restricted data, so LGA shares would need Blair's approval before going into the public repository;
  (b) a Lagos State Bureau of Statistics household survey table, if one exists. If neither is usable, H5 is
  dropped from the registered plan and said to be dropped.
- Stakes (for H6): in each State Assembly constituency, the absolute February margin between APC and its
  nearest rival, summed over the constituency's units. "Close" is the bottom third of constituencies.

## 6. Sample

All 13,325 Lagos units. A unit enters the discontinuity only if it has a usable February sheet, since the
margin comes from it. Units without one are counted and described (in March 2023, 470 lacked a February
sheet, 200 of them in Eti-Osa).

Lagos only (decided 12 December 2026; see the scope note at the top).

## 7. Estimation

Fixed now; anything added later is reported as exploratory.

1. Discontinuity at a margin of zero, for outcomes 1, 1b, 2 and 3. Local linear, triangular kernel,
   bandwidth by the standard data-driven rule (rdrobust defaults), standard errors clustered by ward.
   Reported with: the density test at zero; the same estimate for registered voters, February turnout and
   whether the unit was newly created, none of which should jump; half and double the bandwidth.
2. Slope. Outcome on February opposition share, separately on each side of one half, with ward fixed
   effects and February turnout as a control. Clustered by ward.
3. Within compound. Model 2 with compound fixed effects, clustered by compound. The within-compound spread
   of opposition share is reported first; if units in a compound barely differ, the test is called
   uninformative.
4. Heterogeneity (H5, H6, H7, H10). Model 1 estimated separately above and below the median of the LGA
   Igbo share; for close and other constituencies; above and below the median of registered voters; and
   with and without an APC agent's signature in February. Each is reported as the difference between the
   two jumps with its standard error.
5. Within compound at the cutoff. Model 1 on units that share a compound, with compound fixed effects.
   The number of compounds holding units on both sides of zero is reported first; if it is small the test
   is called uninformative.
6. Bunching (H8). Density test at zero on the March margin, for units lost in February and, as a
   comparison, for units won in February.
7. Wards (H9). Model 1 with the ward as the unit: ward February margin as the running variable, ward
   turnout change as the outcome, standard errors clustered by LGA. There are 245 wards, so this is a
   weak test and is reported as such.

Lumpy margins. Median votes cast per unit is near 100, so the margin moves in steps and exact ties occur.
The margin is also computed in votes. Exact ties are counted and left out of model 1. Model 1 is repeated
with the adjustment for mass points in the running variable, and leaving out units within one vote of zero.

Exploratory only: whether the unit's February sheet was on the public portal by 4 March 2023 (12,855 of
13,325 were). This cannot identify an effect of publication, because agents held paper copies and because
470 units, 200 of them in one LGA, is too few and too clustered.

What each can show. A jump at zero is hard to explain by voters staying home, because units just either
side of zero have nearly the same voters. With H3 it points to action against opposition voters in units
known to have been lost. A slope without a jump is equally consistent with demobilisation, and the paper
will say so.

Direct measure of intimidation. The sheets measure turnout and vote counts, not intimidation. The project
plans a direct measure: surveys of voters in a sample of Lagos units, run if feasible, asking about
intimidation at and around the polling unit. Each survey is registered in its own plan before fieldwork,
and its sample is drawn from the units in this plan so that survey answers can be set against the unit's
February result. If no survey is run, the claim from this plan alone is "targeting on revealed results",
and the paper will use that wording.

Scope of the causal claim. Model 1 is a regression discontinuity and is causal for one thing: the effect
of a unit being narrowly lost, not narrowly won, on what happens there three weeks later. It says nothing
causal about opposition strongholds, which sit far from zero and are where most accounts of March 2023
place the intimidation. Models 2 and 3 describe the strongholds and are not causal. The jump also includes
voters' own reactions to their unit's result; H3, H8 and H10 are what attribute it to
party action. Two assumptions are stated, not proved: that party actors think in units won and lost, and
that February results near zero were not tipped by local machines (the density and balance checks bear on
the second).

## 8. Data problems, handled in the open

Counts are reported for each and no unit is dropped silently:

- no February file, or no March file;
- a photograph that is not a result sheet, or a sheet whose printed unit code differs from the unit it is
  filed under (seen on 1 of 60 March and 2 of 53 February pilot sheets);
- party rows that do not sum to the stated total; votes cast above accredited or registered voters;
- sheets no person can read.

Because a missing March result may itself be an effect, outcome 1 is reported three ways: on units with
both sheets; with a missing March result counted as zero turnout; and with bounds that trim the side of the
cutoff with fewer missing units.

## 9. Power

Not yet computed. Filled in after February is read and before March is: it needs the number of units near a
margin of zero, which February alone gives, and an assumed spread of turnout change, taken from the 2026
Osun pilot (8.3 points within wards for the level) and stated as an assumption.

## 10. What will be reported whatever the result

Every estimate in section 7 for every outcome, the validity checks, the counts in section 8, and the
hand-checked error rate. A flat result is a result: it would say that the turnout collapse of March 2023
was not directed at the units revealed as lost in February.

## 11. Handling and ethics

Unit, ward and LGA totals only. Sheets carry officers' and agents' names and are kept outside the
repository; counts alone are transcribed. No list that identifies a person. Ethnic composition only for
whole LGAs or wards, from published or survey sources, never inferred for individuals. Nothing is taken
from a site against its terms or its robots file. **[decide: confirm with the ethics board that public
official tallies need no review.]**

## 12. Open decisions and steps

| Step | Who |
|---|---|
| Scope | Decided: Lagos only for 2023 |
| Confirm or strike H7 to H10 | Blair |
| Literature search to check the citations in section 0 | Claude |
| Ethnic composition measure, or drop H5 | Blair, options from Claude |
| Download the volunteer February file; look for the 2023 register by polling unit | Blair, Claude |
| Where the full download and reading run (about 60 GB per election; about 530 million tokens) | Blair |
| Hand-typing of 500 sheets per election | Blair to arrange |
| Register this plan, then read February, amend with power, then read March | Both |
