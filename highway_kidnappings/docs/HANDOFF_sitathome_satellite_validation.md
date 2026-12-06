# Handoff brief: can satellites see the Monday sit-at-home?

Paste this into Claude Code, or save it as `highway_kidnappings/docs/HANDOFF_sitathome_satellite_validation.md` and ask Claude Code to read it.

## Why this matters

`output/sitathome_compliance.txt` shows a 33-point Monday drop in movement in the South-East from 9 August 2021, sharp at the zone boundary. The Meta series stops on 22 May 2022 and resumes on 18 August 2026. The shocks the paper needs fall in the gap: Kanu's order to Ekpa to stop (July 2023), Ekpa's arrest in Finland (check the date), Kanu's conviction (check the date), and the cancellation of 9 February 2026.

The question for this task: does any daily satellite product reproduce the known 2021-22 Monday gap? If one does, it can carry the series through 2022-2026. If none does, say so plainly and stop.

## Benchmark

`data/derived/sitathome_lga_week.csv` (Monday minus median of Tuesday to Friday, by LGA and week). A satellite product passes only if it recovers this gap in the same places and weeks.

## Units of analysis

- Treated cities: Onitsha, Aba, Enugu, Owerri, Umuahia, Awka, Nnewi, Abakaliki.
- Control cities: Asaba, Benin City, Port Harcourt, Uyo, Calabar, Makurdi, Warri.
- Use built-up footprints (GHSL or WorldPop urban extents), not LGA polygons, so rural pixels do not dilute the signal.

## Candidates, in order

### 1. Sentinel-5P TROPOMI tropospheric NO2 (first priority)

- Daytime overpass near 13:30 local, daily, from mid-2018. Traffic is the main urban NO2 source, so a traffic shutdown should show.
- Use the Level 2 offline product with the recommended quality filter. Read the current product documentation for the filter value and for the 2019 resolution change; do not rely on memory.
- Access routes to try: Google Earth Engine, Copernicus Data Space, NASA GES DISC, the public Sentinel-5P bucket on AWS, Microsoft Planetary Computer. Check which this environment can reach before choosing. Credentials come from Blair through environment variables. Never write them to a file or commit them.
- Outcome: log mean NO2 column over the city footprint, by day. Keep the pixel count and cloud fraction for each city-day.

### 2. VIIRS Black Marble daily night lights (VNP46A2)

- Overpass near 01:30 local. The image dated Tuesday records Monday night. Test both the same-date and next-date alignment.
- Prior is weak: the sit-at-home is a daytime shutdown, and grid supply is erratic. Run it because it is cheap, not because it is likely to work.

### 3. Sentinel-2 on Monday passes (only if 1 and 2 fail)

- A given place gets a Monday pass about every 35 days per orbit track, fewer after cloud. Count usable Monday scenes for Onitsha and Aba before doing anything else.
- If there are enough, measure trucks on the Onitsha-Enugu and Enugu-Port Harcourt expressways with the Fisser et al. (2022) method (`hfisser/S2TD`).

### 4. Non-satellite bridges worth ten minutes each

- Google Community Mobility Reports: state-level, daily, ended in October 2022. Check whether the Nigeria file covers the five South-East states. It would add all states and about five more months.
- Draft a short data request to Meta's Data for Good programme for Nigeria movement data, 2022-2026. Do not send it; give it to Blair.

## Tests for each product

1. **Positive control.** Is the ordinary Sunday dip visible in these cities before 2021? If the instrument cannot see Sundays, it cannot see Mondays. Stop there for that product.
2. **Main test.** City-by-weekday and date fixed effects, treated x after 9 August 2021 x Monday, clustered by city. Window: 9 August 2021 to 22 May 2022, with January 2019 to July 2021 as the pre-period.
3. **Placebos.** Same model on control cities; same model with a false start date of 9 August 2019; Tuesday to Friday coefficients should be near zero.
4. **Agreement with the benchmark.** Correlate the satellite Monday gap with the Meta Monday gap across city-weeks. Report the correlation and a scatter.
5. **Known single days.** 31 May 2021 and the non-Monday shutdowns listed in part B of `sitathome_compliance.txt` (for example 14 September and 21 October 2021) should show up.
6. **Missing data.** Report the share of city-Mondays lost to cloud by month. The rainy season (April to October) is the risk.

## Decision rule

- **Pass:** the Monday coefficient has the right sign with a t-statistic above 3, placebos are null, and the correlation with the Meta gap is clearly positive. Then extend the series to the present and plot it with the 2023, 2024, 2025, and 2026 dates marked.
- **Partial:** right sign but noisy. Report the minimum detectable effect and what pooling (all cities, monthly bins) buys.
- **Fail:** say so. The paper then depends on Meta access.

## Two fixes to the existing analysis while you are there

- In `sitathome_border.png` every inside LGA sits within about 20 km of the boundary. Check that distance is measured to the outer boundary of the five-state zone, not to the nearest state line.
- The 2021-22 outcome (change in movement) and the 2026 outcome (share at home) are different measures. Add a note to the output, and check whether any measure is available in both periods.

## Output

`output/sitathome_satellite_validation.txt` with the tables above, one figure per product, and a three-line verdict at the top. Stop and report to Blair before any pull larger than the validation window.
