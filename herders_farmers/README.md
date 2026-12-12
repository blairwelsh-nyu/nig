# Herders and farmers: did farm modernisation end the bargain?

Idea: herders and farmers used to trade stubble grazing for manure. Cheap weedkiller and subsidised
fertiliser may have removed the farmer's reason to host cattle. Does herder-related violence rise where
those inputs spread?

- `scripts/01_state_first_look.py` writes `output/state_first_look.txt` and
  `data/derived/state_year_panel.csv`: herder-related ACLED events by state and year against each
  state's crop mix in 1999-2004 (HarvestStat Africa).

Status: state-level first look only, and it does not support the idea. States heavier in maize and
rice saw less growth in herder-related violence, not more, and violence did not shift toward the
months after harvest. The crop-mix measure is a poor stand-in for herbicide use (it ranks Lagos
highest), so this is a weak test. The real test needs the household panel survey, which records
herbicide, fertiliser and manure by plot and has not been obtained.

- `scripts/02_panel_variable_check.py` writes `output/panel_variable_check.txt`: which of the five waves of
  the household panel survey (2010-11 to 2023-24) record what the idea needs, read from the World Bank
  Microdata Library's public variable lists. No survey data were downloaded.

Update, 12 December 2026. The household panel does record herbicide use by plot in all five waves, with
organic fertiliser by plot from wave 3 and animal traction by plot throughout, and offset coordinates for
each enumeration area. It has no direct question on grazing of crop residue. Outcomes inside the survey are
thin: land disputes (wave 2), compensation paid for damage by the household's own livestock (waves 4-5),
theft. So the survey can measure where and when weedkiller spread; clashes would still come from event data
matched to the survey's roughly 500 enumeration areas. The data need a free account and acceptance of terms.
