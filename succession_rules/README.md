# succession_rules

Do written succession rules decide how fast and how peacefully a vacant stool is filled?
Brief: Western State Chieftaincy Declarations, all divisions. Status: Stage A (inventory and
digitisation) done for the five volumes that are online; Stages B-D not started.

Read first: `output/succession_first_look.txt`, then `output/progress_notes.md` and
`output/facts_checked.md`.

- `data/raw/` five scanned volumes (public domain, National Library of Nigeria via Wikimedia
  Commons) and their `pdftotext -layout` text.
- `data/built/declarations.csv` one row per declaration. Blank = not read; see `parse_flags`.
  `ocr_confidence` is a token-shape heuristic, not an accuracy. `page` is the PDF page (+/-1).
- `data/built/declarations_segments/` raw text of each entry.
- `data/built/handcheck_truth.csv`, `handcheck_error_rates.csv` 10% check against the scans.
- `data/built/coverage_probe_enwiki.csv` partial Wikipedia mention probe.
- `code/01_parse_declarations.py`, `02_score_handcheck.py`, `03_summarise.py`,
  `04_coverage_probe.py` run in that order; 01-03 need only Python 3 and poppler.
