# Ransom market in Nigeria

Does kidnapping for ransom respond to the means of payment? First build: an event study around the
early-2023 cash shortage (banknote swap), using the ACLED file at the repo root.

- `scripts/01_cash_shortage_event_study.py` writes `output/cash_shortage_event_study.txt`,
  `output/cash_shortage_weekly.png` and `output/ransom_amounts.csv` (naira amounts parsed from
  abduction narratives; rough, demanded and paid amounts separated by keyword only).

Status: first look. One national shock, six weeks, with elections in and just after the window.

- `scripts/02_local_cash_scarcity_tests.py` writes `output/local_cash_scarcity_tests.txt`: four public
  measures of local cash scarcity (state share without a bank account, DHS 2018; governors who kept old
  notes in use; mobile internet in use, Ookla Q4 2022; distance to the Niger border, where CFA francs
  replaced naira) against the abduction fall. Small public aggregates it fetches are kept in `data/`
  (DHS API; Ookla open data, CC BY-NC-SA 4.0).

Result of the second build: none of the four separates places. The state measures pick up a northern
trend that is also in the placebo outcome and continues after the shortage. The border contrast looks
large in the regression but rests on 17 abductions and does not stand out against placebo windows.
The binding limit is the outcome, not the measure: 74 recorded abductions in the six weeks.

Ransom amounts in `output/ransom_amounts.csv` are not reliable enough to carry any result.
