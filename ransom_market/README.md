# Ransom market in Nigeria

Does kidnapping for ransom respond to the means of payment? First build: an event study around the
early-2023 cash shortage (banknote swap), using the ACLED file at the repo root.

- `scripts/01_cash_shortage_event_study.py` writes `output/cash_shortage_event_study.txt`,
  `output/cash_shortage_weekly.png` and `output/ransom_amounts.csv` (naira amounts parsed from
  abduction narratives; rough, demanded and paid amounts separated by keyword only).

Status: first look. One national shock, six weeks, with elections in and just after the window.
