# Tsetse clearance, development and violence: first look

Did land cleared of tsetse in 1955-76 develop differently from land left infested, and does the history of
clearance line up with violence today? Read `output/first_look.txt` first (verdict in its first lines).

- `code/01_build.py` lays the dated spraying maps over land cover 1985-2022 and the 1 km layers of `reserves_sanctuaries`.
- `code/02_analysis.py` writes `output/numbers.txt` and the tables beside it.
- `data/SOURCES.md` lists sources and what the literature check could and could not open.
- `code/03_builtup_1975.py` writes `output/builtup_1975.txt`.
- `output/corona_look.txt`: what declassified satellite photographs exist before and after spraying, by area.
- `code/kh9/` fixes KH-9 preview frames to the ground (set `FLY_WORK` to the work dir; run `dem12.py`, then
  `rectify.py D3C1204-300372A`, `mosaic.py 1972 D3C1204-300372A`, `rect83.py D3C1218-200809A`).
  `code/05_cleared_1972.py` measures open land in 1972 by 1 km cell. Read `output/kh9_pilot.txt`.
- `code/06_landsat_mss.py` and `code/07_mss_analysis.py`: open land from Landsat MSS 1972-87 on each side of the
  block edge. Read `output/mss_before_after.txt`; it corrects the open-land numbers of the KH-9 pilot.
- `code/08_mss_five_blocks.py`: the same before-and-after for the five helicopter blocks with a scene from before
  spraying. Read `output/mss_five_blocks.txt`.
