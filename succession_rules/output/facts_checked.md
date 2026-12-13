# Facts checked (all accessed 2026-12-13)

| Claim in brief | Result | Source |
|---|---|---|
| Scanned volumes exist on Wikimedia Commons for at least Ijebu, Egba, Akoko | **Holds, and more.** Five files: Akoko, Egba, Ibadan, Ijebu, Owo. Commons search for the title returns no others. They sit in `Category:PD Nigeria - Government Publications` (no category of their own). | Commons API search, `File:WESTERN STATE CHIEFTAINCY DECLARATIONS ... (1957).pdf` |
| Each entry lists ruling houses, order of rotation, often the present or next house | **Mostly holds.** 183 of 279 entries are by ruling house; 78 rotate among quarters, wards, townships, families or a village instead; 98 have a single house, so no rotation. Where a rotation is given the present (or last) house is nearly always named; an explicit "next" house is rare (8 entries). | `data/built/declarations.csv` |
| Egba volume has stools with two, three and six houses and one rotating among townships | **Holds.** Alake 2; Oniro, Oshile, Olota 3; Olowu 6; and 16 Egba titles (Osi Egba, Oganla Egba ...) rotate among townships, not one. | Egba volume, parsed |
| Ife: 1957 declaration, four houses, fixed order; second declaration 1980 | **Consistent with search-result summaries** of the Guardian piece and a Vanguard article; I did not open the article text itself. Ife is not in any volume found. | guardian.ng "Erring on the law to fill Ooni stool (2)"; vanguardngr.com "51st Ooni: how Giesi ruling house came tops" |
| Governor must approve; Alaafin vacant about 18 months or more after April 2022 | **Holds; longer than stated.** Death 22 April 2022; governor signed approval 10 January 2025; staff of office 13 January 2025; coronation 5 April 2025. About 33 months to approval. | saharareporters.com 2025-01-13; guardian.ng; dailytrust.com (search-result summaries) |
| Awujale stool held up 2025-26 | **Holds.** Ogun government stopped the process in December 2025 and again on 20 January 2026, citing petitions and security reports. Nothing later found. | allafrica.com 202512180454, 202601210434; guardian.ng |
| Morgan Chieftaincy Review Commission (1977) revised some declarations | **Holds for at least one stool** (Agadagba of Arogbo-Ijo, Ondo State: ruling house changed at the 1977 commission). Article: F. George, Awka Journal of History 3(1), April 2025. Only the introduction was read. | nigerianjournalsonline.com AJOH article 6181 |

## Things in the brief that do not hold

- **"(1957)" in the titles is the year of the Chiefs Law, not of the volumes.** Registration dates
  inside run from 1956 to 1969 (161 of 279 in 1958), so the volumes were compiled about 1969-70
  and already include five amended declarations made under section 9A.
- **"All Western State divisions" cannot be met from online scans.** Only five divisional volumes
  are online (Commons and the National Library of Nigeria repository hold the same five files,
  byte for byte). Nothing was found for Oyo, Oshun, Ife, Ilesha, Ekiti (N/S/C/W), Ondo, Okitipupa,
  Egbado, Remo, Ibarapa, Epe/Ikeja/Badagry. The repository also holds Western Region gazettes
  (1955, 1959, 1964, 1976) which may print individual declarations; not examined.
- **The Ibadan volume is 11 pages with nine minor declarations** (Bales of Lagun, Lalupon, Erunmu,
  Onijaiye ...). The Olubadan is not in it.

## Licence

Commons marks all five as public domain (`PD-Nigeria`, government publication, credit National
Library of Nigeria). The National Library repository attaches only its deposit licence. On that
basis the five PDFs and their text layers are committed in `data/raw/`.

## Sources not reached

- commons.wikimedia.org and en.wikipedia.org rate-limited some requests; the Commons licence query
  succeeded on retry, the Wikipedia coverage probe answered for only 35 of 186 stools.
- Google Scholar, SSRN and APSA Preprints were not queried directly (not on the network allowlist);
  the prior-work search used general web search only.
- HathiTrust and Internet Archive were not searched for further volumes (same reason).
