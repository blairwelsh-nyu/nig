# AsPredicted draft: Lagos 2023

DRAFT for Blair, 12 December 2026. Not submitted. Square brackets mark choices still open. The long form is
`PLAN_2023_lagos_draft.md`; where the two differ, this file is the shorter statement of the same plan.

**1. Have any data been collected for this study already?**

It's complicated. The data are archival: official polling-unit result sheets for two elections in Lagos
State, Nigeria (president, 25 February 2023; governor, 18 March 2023), held as photographs on the electoral
commission's public portal. They have not been transcribed. In a reading pilot we transcribed both sheets
for 60 randomly drawn units out of 13,325. We have not compared March outcomes by February result for
those or any other units. The 60 units are flagged and all results are reported with and without them. We
will transcribe February in full, compute and freeze the running variable, and only then transcribe March.

**2. What's the main question being asked or hypothesis being tested in this study?**

Counting votes in small units makes a local defeat visible and attributable. We test whether the party
governing Lagos (APC) acted against polling units it had just lost. Hypothesis: turnout fell more between
the February and March elections in units APC narrowly lost in February than in units it narrowly won,
with a discontinuity where the February margin crosses zero.

**3. Describe the key dependent variable(s) specifying how they will be measured.**

Primary: change in turnout, in percentage points. Turnout is votes cast (valid votes plus rejected ballots,
from the result sheet) divided by registered voters, March minus February. Registered voters come from the
commission's 2023 register by polling unit [if obtained; otherwise the value given by most of the up to
four machine readings of the unit's two sheets].

Secondary: (a) no usable March result (no sheet, a cancellation form, or zero votes); (b) change in APC
votes and change in all other parties' votes, each over registered voters; (c) log change in votes cast.

**4. How many and which conditions will participants be assigned to?**

None; this is observational. The comparison is between units on either side of a zero February margin,
where the margin is APC's share of valid presidential votes in the unit minus the best-placed rival's.

**5. Specify exactly which analyses you will conduct to examine the main question/hypothesis.**

Sharp regression discontinuity at a margin of zero: local linear, triangular kernel, bandwidth chosen by
the mean-squared-error rule, robust bias-corrected confidence intervals, standard errors clustered by ward
(rdrobust defaults). We report the density test at zero; the same estimate for registered voters,
February turnout and whether the unit was created in 2021, which should show no jump; half and double the
bandwidth; the adjustment for mass points in the running variable; and a version leaving out units within
one vote of zero.

**6. Describe exactly how outliers will be defined and handled, and your precise rule(s) for excluding
observations.**

No unit is dropped as an outlier. Excluded from the discontinuity: units with no usable February sheet
(no margin can be computed) and units with an exactly tied February margin; both are counted and
described. Units whose sheet shows votes cast above registered voters, or party rows that do not sum to
the stated total, are kept and flagged, and results are repeated without them. Because a missing March
result may itself be an effect, the primary outcome is reported three ways: units with both sheets; a
missing March result counted as zero turnout; and trimming bounds.

**7. How many observations will be collected or what will determine sample size?**

All 13,325 polling units in Lagos State. There is no stopping rule. Each sheet is read twice by machine;
sheets on which the two readings disagree, or whose party rows do not sum, go to a person. [500] randomly
drawn sheets per election are typed by hand without sight of the machine readings, and the error rate is
reported.

**8. Anything else you would like to pre-register?**

Secondary analyses, each reported whatever the result: the discontinuity among units sharing a compound;
the slope of turnout change on February opposition share with ward fixed effects (descriptive, not
causal); the discontinuity above and below the median of [local-government-area Igbo share, source to be
fixed, or dropped], in State Assembly constituencies that were close in February against the rest, [in
smaller against larger units, and with against without an APC agent's signature on the February sheet];
[a density test for bunching of March margins just above zero among units lost in February; the
discontinuity at ward level]. The causal claim is limited to units near a tie. A power calculation will
be filed as an amendment after February is transcribed and before March is. A replication of the same
test in the 2027 elections is registered separately. The result sheets do not measure intimidation
directly. We plan surveys of voters in a sample of these units, if feasible, to measure it; each survey
will be registered separately before fieldwork.

**9. Title**

Granular results and targeted voter suppression: polling-unit evidence from Lagos, 2023

**10. Type of study**

Observational study using archival administrative records.
