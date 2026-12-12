# Coding instructions for reading ACLED notes on abductions

One row per event. Code only what the note says. Do not guess and do not impute.
Each input line has: id, date, type, actor1, actor2, note.

Output: a CSV with exactly this header and one row per input line, same order:

    id,abduction,n_total,n_qual,n_female,female,children,school,perp,flag

Columns

- `id`: copied exactly from the input.
- `abduction`
  - `Y`: at least one person is abducted, kidnapped or taken away in this event.
  - `R`: the note only describes a rescue, release, escape or ransom payment for people taken earlier, with no new abduction.
  - `N`: no abduction happens. Examples: a protest about kidnapping, arrest or killing of suspected kidnappers, an attempt that failed with nobody taken, a passing mention.
- `n_total`: number of people abducted in this event, as an integer. Leave blank if the note gives no number.
  If `abduction` is `R` or `N`, leave blank.
  - "seven women and three men" is 10. "a couple and their two children" is 4. "a man" is 1.
  - "at least 39", "about 56", "over 100": write 39, 56, 100.
  - A range ("7 to 9"): write the lower number.
  - "several", "many", "scores", "dozens", "an unspecified number", "others": leave blank.
  - "killed 5 and abducted many others": leave blank.
  - If the note says the total is spread over several events or places, write the total given and put `split` in `flag`.
  - Count people taken, including any later released, rescued or killed. Do not count people killed or wounded on the spot.
- `n_qual`: `exact`, `atleast` (at least, over, more than, no fewer than), `approx` (about, around, nearly, up to),
  `range` (lower bound used), `vague` (a quantity word but no number), `none` (no quantity information, or abduction is R or N).
- `n_female`: number of abducted women and girls, only if the note states it or it follows directly
  ("his wife and two daughters" is 3; "40 women" is 40; "a couple" is 1; "five people including two women" is 2). Otherwise blank.
- `female`
  - `Y`: the note says at least one abducted person is a woman or girl (women, girls, wife, daughter, bride, female, nursing mother, schoolgirl, "she", "her").
  - `N`: the note makes clear every abducted person is male ("all men", "three men", "a male civilian", "two boys", a single victim referred to as "he" or "him", or a single victim whose role is stated as male such as "a husband", "his son").
  - `U`: sex not stated ("three people", "a farmer", "villagers", "students", "passengers", a named person whose sex is not given). Titles such as pastor, imam, chief, monarch, priest count as `U` unless a pronoun or other word settles it. A Catholic priest or "Reverend Father" counts as `N`; a nun or "Reverend Sister" counts as `Y`.
  - If `abduction` is `R` or `N`, write `U`.
- `children`: `Y` if the note says any abducted person is a child, minor, pupil, baby, toddler, boy or girl; `N` if it says all are adults; otherwise `U`.
- `school`: `Y` if people are taken from a school, college, university, seminary or Islamic school, or are students, pupils or teachers taken at school or on the way to or from it. Otherwise `N`. A lecturer taken from home is `N`.
- `perp`: who abducted, from the note and actors: `bandit` (north-west or north-central armed "bandit" militias, e.g. "Zamfara militia", "Katsina militia", "Kaduna militia", "Niger militia", "Sokoto militia"), `jihadist` (Boko Haram, ISWAP, Ansaru, Lakurawa and similar), `pastoralist` (Fulani pastoralist militia or herders), `separatist` (IPOB, ESN, "unknown gunmen" in the south-east when so described, Ambazonian), `cult_gang` (cult groups, criminal gangs), `delta_pirate` (Niger Delta militants, pirates, sea robbers), `communal` (other communal or ethnic militia), `state` (police, military, security agencies or their auxiliaries doing the taking), `unidentified` (unidentified armed group or gunmen), `other`.
  If `abduction` is `R` or `N`, give the group whose abduction or kidnapping the note is about, or `other`.
- `flag`: blank, or one or more of these separated by `;`: `split` (count spread over events), `conflict` (sources disagree on whether or how many were taken; code the figure the note treats as reported and flag it), `unsure` (you could not decide).

Rules of work

- Read every note. Do not write or run code, regular expressions or scripts to do the coding. The point of this task is human-style reading.
- Do not skip rows. The output must have exactly as many data rows as the input has lines.
- No commas inside fields. No quotes. No extra columns. No commentary in the file.

Clarifications (added after the first eight batches; the first readers followed the same conventions)

- A note that only refers to an abduction "coded separately" (it happened in another event, place or day) is `N` for this event, or `R` if this event is the rescue or release of those people.
- An attempted abduction that was stopped, with nobody taken away, is `N`.
- People taken and then freed or rescued within the same event still count: `Y`, with the number taken.
- "Feared abducted", "might have been kidnapped", "missing": `N` with flag `unsure`, unless the note treats the abduction as reported fact.
- The Mahmuda group (Kwara and Niger states) is `jihadist`.
