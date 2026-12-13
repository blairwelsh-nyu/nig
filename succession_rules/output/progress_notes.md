# Progress notes

## Note 0: facts and prior work (2026-12-13)

- Facts table: see `facts_checked.md`. Two claims need correcting (volume dates; "all divisions").
- Prior work: four web searches (Nigeria declarations dataset; obaship succession empirical work;
  Ghana succession rules; Morgan commission) found no quantitative study of codified succession
  rules and no digitisation of these declarations. What exists is case-study history and law
  (Owo, Arogbo-Ijo, Ife, Dagbon, Ga, Akan). This is a web search, not a Scholar/SSRN search, so
  "nothing found" is weaker than "nothing exists". Not a stop on these grounds.

## Note A: inventory and digitisation (2026-12-13)

Done
- Inventory: five volumes, 339 pages, 279 declarations (Akoko 106, Ijebu 83, Egba 44, Owo 37,
  Ibadan 9). Same files on Commons and the National Library repository.
- Parsed to `data/built/declarations.csv` from the ABBYY text layer already in the PDFs
  (`code/01_parse_declarations.py`). Raw text of every entry is in
  `data/built/declarations_segments/`. Fields the parser could not read are blank and named in
  `parse_flags`; nothing was corrected by hand.
- Hand check: 28 entries (10%, seed 20261213) read off the page scans.
  `data/built/handcheck_error_rates.csv`:

  | field | wrong | blank | wrong or blank |
  |---|---|---|---|
  | n_ruling_houses | 7% | 7% | 14% |
  | rotation_unit | 0% | 4% | 4% |
  | rotation_specified | 14% | 0% | 14% |
  | rotation_order | 11% | 7% | 18% |
  | present_house_at_declaration | 0% | 7% | 7% |
  | n_kingmakers | 4% | 15% | 19% |
  | female line admitted / excluded | 11% | 0% | 11% |
  | declaration_date | 0% | 23% | 23% |
  | registration_date | 0% | 4% | 4% |

  These rates are optimistic: I fixed parser faults found in the first half of the sample and
  scored afterwards, so the sample is no longer a clean test. Three rule variables are above
  the brief's 5% line. The OCR itself is good (the errors are parsing of irregular entries,
  not misread characters), so a full read-through of 279 short entries would fix it.
  `house_names` and `kingmaker_titles` were not scored and are the weakest fields.
  `page` is the PDF page and can be off by one.
- Rule variation: `stageA_rule_variation.txt`.

Not done
- Geocoding (step 4), `present_lga`, later amendments (step 5), stool rank.
- `town` is empty for 93 entries whose title names no town (mostly quarter chiefs); the
  competent council is recorded instead.

What the inventory implies for Stages B-D
- The 279 are mostly not kings. About 98 are single-house titles and roughly 80 are quarter,
  ward or township chiefs and village bales. Recognisable first-rank stools number perhaps
  15-25 (Awujale, Alake, Olowu, Agura, Oshile, Olota, Olowo, Olufon, Akoko town heads).
- Coverage probe (`data/built/coverage_probe_enwiki.csv`): of 35 stools English Wikipedia
  answered for, 7 are mentioned in any article and 3 in three or more. 151 requests were
  rate-limited, so this is a small sample.
- Dated successions for small-town chiefs since 1957 are unlikely to be recoverable from the
  web. My estimate, not a measurement: 50-100 dated natural-death vacancies from these five
  volumes, against the brief's 150 floor for anything but NO-GO and 300 for GO.
