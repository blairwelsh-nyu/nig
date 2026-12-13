# Local government areas created in 1989, 1991 and 1996: specification fixed before any outcome is looked at

Written and committed on 13 December 2026, before the LGA creation table was finished and before any
regression at LGA level was run. Anything run later that is not listed here is labelled exploratory
in the write-up.

## Why this is being run

The state-level version (`new_states/output/first_look.txt`) found no effect of statehood and a
distance-to-capital gradient in infant deaths that was already there before the split. Many cuts were
run there without a plan. The LGA level has far more units (about 300 to 774) and three creation
dates, so it gets one plan, fixed here.

## Data

- Births: DHS birth histories 1990, 2003, 2008, 2013, 2018, 2023-24; children born at least 12 months
  before interview. Outcome: died before 12 months, per 1,000.
- Place: each survey cluster is put in a present-day LGA by its (displaced) GPS point and the HDX
  admin-2 boundaries. DHS moves points by up to 2 km (urban) or 5 km (rural, 1 in 100 up to 10 km),
  so some clusters near an LGA edge will be put in the wrong LGA. This weakens any effect; it is not
  corrected.
- LGA history: for each present-day LGA, the year it was created and the LGA it was carved from, taken
  from whatever source can be reached. LGAs with no usable history are left out, and the share left
  out is reported. No creation year is guessed.
- Headquarters: HDX admin-2 capital points. The headquarters that served a place in a given year is
  its own LGA's headquarters from the creation year on, and the parent's headquarters before
  (followed back through the chain if the parent was itself new).

## Primary tests (two, both reported whatever they show)

Sample: clusters in LGAs with known history, in a "family" (a parent of before 1989 and every LGA
carved out of it since) that had at least one creation in 1989, 1991 or 1996. Births from 20 years
before to 25 years after the family's first creation.

P1. `died ~ new x after | cluster + family x survey x birth year`
    where `new x after` = 1 if the birth is in an LGA that did not exist at the start of 1989 and the
    birth year is on or after that LGA's creation year.

P2. `died ~ distance | cluster + family x survey x birth year`
    where `distance` is the straight-line distance (in 10 km) from the cluster to the headquarters
    serving it in the birth year.

Survey weights; standard errors clustered by family. A result counts as a finding only if it is
significant at 5% after doubling the p-value for the two tests (p < 0.025).

## Checks that decide whether a primary result is believed

C1. Timing. P1 and P2 by 5-year bin around creation (reference: 5 to 1 years before). The bins before
    creation must be jointly indistinguishable from zero (p > 0.10) for a result to be read as an
    effect. This is the test the state-level result failed.
C2. Placebo date. Births before creation only, pretending creation came 8 years earlier.
C3. By wave: 1989, 1991, 1996 separately.
C4. Rural clusters only.
C5. Dropping the families that straddle a state created in 1991 or 1996.

## Secondary outcome (one)

S1. Women's years of schooling (DHS women's files), same clusters:
    `schooling ~ new x young | cluster + family x survey x birth year`, where young = aged 6 or under
    at the LGA's creation, compared with women aged 15 or over at creation (ages 7 to 14 left out).

## What will be said

- P1 or P2 passes with clean C1: worth a full project; say so.
- Neither passes: the administrative-unit idea is closed for the DHS outcomes, at both levels.
- A primary passes but C1 fails: reported as a pre-existing pattern, as at state level.
