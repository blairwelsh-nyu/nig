# Coverage check to ask a data provider for (before buying anything)

Files: `corridors_250m_buffer.geojson` (68 road corridors in Nigeria, 250 m either side of the
centre line, WGS84), `corridors_lines.geojson`, `corridors.csv`.

For each corridor polygon and each calendar month from January 2019 to December 2024:

1. distinct devices (or vehicles) with at least one observation inside the polygon;
2. distinct devices observed at two or more points inside the polygon at least 20 km apart on the
   same day (a rough count of through trips);
3. the same two counts split into day (06:00–19:00) and night (19:00–06:00), Africa/Lagos time.

Country-level context: monthly active devices and pings for Nigeria over the same period.

Corridor `P003` (Gusau–Sokoto) has unreliable geometry and can be skipped.
