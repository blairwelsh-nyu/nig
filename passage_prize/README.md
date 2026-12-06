# Passage as prize: first look with the Eid al-Adha calendar

Does the value of traffic through a road cause violence over who controls it? The livestock trade before
Eid al-Adha gives a shock to traffic value on a date that moves about 11 days a year. Brief:
`docs/HANDOFF_passage_as_prize.md`. This is the cheap descriptive check only.

- `scripts/01_dates_and_bans.py`  holiday dates 1997-2026 (Saudi Umm al-Qura calendar, with the checks made),
  Saudi livestock bans and Hajj restrictions with sources and the points on which sources disagree
- `scripts/eidlib.py`             corridor lists (fixed before any result was seen), event time, the model
- `scripts/02_nigeria_eid.py`     Nigeria, ACLED file at the repo root
- `scripts/03_somalia_eid.py`     Somalia, UCDP GED 26.1 (ACLED was not available; see the script header)
- `scripts/04_first_look.py`      assembles `output/eid_first_look.txt`

Result: weak in Nigeria, flat in Somalia. Road abductions in Nigeria rise before Eid al-Adha and not before
Eid al-Fitr, but equally on and off the livestock highways, and the size depends on the seasonal adjustment.
UCDP cannot measure checkpoint violence in Somalia; that test needs an ACLED export.

Run from `passage_prize/` in order: `python -I scripts/01_dates_and_bans.py`, then 02, 03, 04.
