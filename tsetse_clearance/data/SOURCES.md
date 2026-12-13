# Sources

Nothing raw is stored here. Violence events (ACLED) and all rasters stay outside the repo.

- Spraying maps: `tsetse/data/derived/*.geojson` on branch `claude/sleepy-pasteur-g7ivtc` (traced from Davies 1964, 1971;
  Spielberger et al. 1977; Na'isa 1979; Bourn 1983). Cattle: the GLW4 2020 clip in the same branch.
- Land cover 1985-2022: GLC_FCS30D v1.1 (Zhang et al.), Zenodo record 15063683, tiles E5N10, E5N15, E10N10, E10N15
  read out of `GLC_FCS30D_19852022maps_E0-E5.zip` and `..._E10-E15.zip`. Cropland = classes 10, 11, 12, 20;
  built-up = 190; woodland = forest classes 51-92 and shrubland 120-122.
- Everything else (population, reserves, events, controls): the 1 km layers of `reserves_sanctuaries/code/01_build_layers.py`.
- Built-up area: GHSL GHS-BUILT-S R2023A, 30 arc-second, epochs 1975, 1990, 2020 (jeodpp.jrc.ec.europa.eu).
- Declassified photographs: US Geological Survey EarthExplorer search of Declass 1, 2 and 3 on 13 December 2026,
  box 6.5-14E, 8.5-13.5N. `declassified_frames.csv` holds the catalogue rows (id, date, camera, footprint, preview
  address, whether already scanned). No image is stored except one cut from a preview in `output/`.

## Literature check

Done by web search on 13 December 2026. Most publisher and archive hosts were blocked, so nearly every item was
seen only as a search summary. Opened: FAO pages (ILCA subhumid-zone symposium section 7; MacLennan in World
Animal Review; PAAT series 6) and PubMed abstracts of de Gier et al. 2020 (Acta Tropica 204:105328) and
Odeniran et al. 2025 (Acta Biotheoretica 73:1). Search summary only: Alsan 2015; Bourn 1983 thesis; Bourn et al.
2001; Putt et al. 1980; Baudron et al. 2011; Reid et al. 2000; Muriuki et al. 2005; Kazianga, Masters and
McMillan 2014; McGuirk and Nunn; Lowes and Montero 2021. "No study exists" rests on searches, not on a full
citation trawl.
- KH-9 previews (Declass 3, missions 1204-3 of 11 November 1972 and 1218-2 of 26 October 1983): browse images
  from ims.cr.usgs.gov, addresses in `declassified_frames.csv`. Not stored. Terrain: Mapzen/AWS terrain tiles,
  zoom 12. Land cover 2020: ESA WorldCover v100, tile N09E006.
- Landsat MSS Collection 1 Level-1 (terrain corrected), paths 203/053 and 189/053, from the public bucket
  gcp-public-data-landsat on storage.googleapis.com. Scene names are listed in `code/06_landsat_mss.py`. Not stored.
- Bauchi blocks: MSS paths 202/052-053 (Landsat 1-2) and 188/052-053 (Landsat 5), dates listed in `code/08_mss_five_blocks.py`.
