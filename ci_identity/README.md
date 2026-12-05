# Côte d'Ivoire: legal identity after the 2002–2011 partition

First check of whether children born in the former rebel-held zone during the partition still lacked
birth certificates in 2018–19.

- `scripts/01_certificate_first_check.py` runs the check. Results: `output/certificate_first_check.txt`,
  `output/certificate_by_birth_year.png`.
- Data are not in this repo. Download the EHCVM 2018–2019 Stata files from the World Bank Microdata
  Library (catalogue 4292) and pass the unzipped folder to the script.
- Zone coding is a rough departement-level coding of the ceasefire line and needs replacing with a
  digitised line before any real use.

Result: no war-specific gap. The rebel-zone minus government-zone difference in certificate holding is
about the same for children born 2004–2010 as for children born 2012–2018 (difference-in-differences
+2.5 points, standard error 4.5).
