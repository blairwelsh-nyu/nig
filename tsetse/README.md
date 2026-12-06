# Tsetse eradication and herder-farmer violence

Idea: clearing tsetse from northern Nigeria (1955-1978) let cattle stay year-round. Did the edge of
the cleared area become today's line of herder-farmer conflict?

- `scripts/01_reclaimed_area.py` traces the area reclaimed by 1975 from a map in Majekodunmi (2012),
  after Davies (1977), and writes `data/derived/reclaimed_1975.geojson`.
- `scripts/02_frontier_first_look.py` compares herder-related and other violence per person by
  distance to the southern and western edge. Writes `output/frontier_first_look.txt` and
  `data/derived/lga_frontier.csv`.
- `output/first_look.txt` is the earlier note written before the map was in hand.

Status: first look. Herder-related violence is about twelve times higher just outside the southern
edge than just inside it, also within Kaduna State alone. The edge runs close to the old boundary
between the emirate north and the Middle Belt, and this check cannot separate the two.
