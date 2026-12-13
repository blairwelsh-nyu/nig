# LGA creation 1989, 1991, 1996 and infant deaths: pre-specified test

VERDICT: no effect. Neither pre-specified test is near significance. Being born after one's LGA was created
changes infant deaths by +5.7 per 1,000 (se 6.1, p = 0.36); each 10 km of distance to the serving
headquarters by +0.8 (se 1.5, p = 0.62). The administrative-unit idea is closed for DHS outcomes at both
state and LGA level.

Numbers: `output/prespecified_numbers.txt`. Plan, fixed and committed before any LGA regression: `PRESPECIFICATION.md`.

## What was built

`data/lga_history.csv`: for each of 768 present-day LGAs (FCT left out), creation wave and parent.

| Wave | LGAs | How dated |
|---|---|---|
| before 1989 | 239 | in the 1986 yearbook list |
| 1989 | 115 | in the 1991 handbook list, not the yearbook |
| 1991 | 139 | in the November 1991 census table, not the handbook |
| 1996 | 180 | not in the census table |
| older, year unknown | 95 | Abia, Imo, Delta, Edo, Kaduna, Katsina, Lagos: the yearbook prints no list for their parent states |

The census table reproduces the published total of 589 LGAs. Sources, all scans in the National Library of
Nigeria repository (nigeriareposit.nln.gov.ng), read 13 December 2026:

- 1991 census provisional results by LGA, printed in Citizen magazine, 30 March and 6 April 1992. Transcribed by
  eye from the page images: `data/sources/census1991_lgas.txt`.
- Nigeria 1991 Official Handbook, and The Nigeria Year Book (1986 text): read for the earlier lists; the coding is
  in `data/sources/lga_waves.txt`.

Sources tried and not usable: Wikipedia (a creation year on about 1 LGA page in 6; download throttled),
Wikidata (90 of 820 items dated), the 2004 Laws of Nigeria site (no creation decrees), the 1991 gazette volume
in the repository (wrong issues), HDX (present-day boundaries only).

## Weak points, in order of importance

1. Parents. A source names the parent for 83 new LGAs (census footnotes such as "Biu including Kwaya-Kusar",
   and one name split in two). For 25 more a shared name gives it. For the other 326 the parent is the
   earlier LGA with the longest shared boundary; on the 83 known cases that rule is right 53% of the time.
   So test P2 (distance) and the "family" cells are noisy for most new LGAs. P1 needs only the creation year.
2. Which half of a split continued is a judgement (the half with the old headquarters town, as far as I know
   it). Listed under `alias` in `lga_waves.txt`.
3. Seven states drop out with their LGAs (pre-1989 status unknown). 188 families remain.
4. Headquarters points are missing for 130 LGAs; 884 of 3,449 clusters lack a distance and drop from P2.
5. 40% of clusters lie within 2 km of their LGA's edge and DHS displaces points by 2 to 5 km, so many are
   placed in the wrong LGA. All of this pushes estimates toward zero: the result is "no effect detectable
   with these data", and an effect of a few deaths per 1,000 cannot be ruled out.
6. Ekpe-Atai (Akwa Ibom, 1989) has no identified present-day successor.

## Results (infant deaths per 1,000; 290,594 births, 3,447 clusters, 188 families)

| Test | Estimate (se) | p |
|---|---|---|
| P1 new LGA x born after creation | +5.7 (6.1) | 0.36 |
| P2 distance to serving headquarters, per 10 km | +0.8 (1.5) | 0.62 |
| C1 bins before creation, jointly | | 0.23 (P1), 0.58 (P2) |
| C2 placebo date | +5.8 (11.7); +1.3 (2.9) | 0.62; 0.65 |
| C3 P1 by wave: 1989, 1991, 1996 | -13.5 (15.1); +22.3 (11.6); +11.2 (9.4) | 0.37; 0.06; 0.23 |
| C4 rural only | +7.7 (7.7); +0.2 (1.7) | 0.32; 0.89 |
| C5 one-state families | +5.8 (6.4); +0.6 (1.7) | 0.36; 0.71 |
| S1 women's schooling, new x young | +0.2 years (0.2) | 0.14 |

New-LGA clusters moved from 35.9 km to 15.4 km from their headquarters on average (median fall 17 km).

Not pre-specified (added after seeing how few parents are stated): with 1991-state cells P1 is +2.7 (4.7).
Restricting P2 to parents that are stated or share a name gives -8.2 (3.4), p = 0.018: more deaths where the
headquarters came closer. It is the wrong sign for an access story, one of several unplanned cuts, and the
bin 20 years before creation is already +19.5 (11.1). I do not read it as an effect.

## Files

- `code/00_build_history.py` builds the history; `01_clusters_lga.py` places clusters; `02_prespecified.py` runs the tests.
- DHS microdata and cluster coordinates are not committed; page scans are not committed.
