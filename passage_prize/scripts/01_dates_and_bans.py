"""
Passage as prize, step 0: holiday dates and the Saudi livestock bans.

Dates: Eid al-Adha (10 Dhu al-Hijjah), Eid al-Fitr (1 Shawwal) and Mawlid (12 Rabi al-awwal), 1997-2026, from the
Saudi Umm al-Qura calendar as implemented in the `hijridate` package (pip install hijridate).
Checks made on 6 Dec 2026, recorded in the `check` column:
  - Eid al-Fitr: Wikipedia's table of Umm al-Qura and Saudi announced dates, 2000-2026. The calendar date equals
    the Umm al-Qura column in every year; the announced date was one day earlier in 2004, 2007 and 2008.
  - Eid al-Adha, Nigeria: the Sultan of Sokoto's announced date equals the calendar date in 2012, 2017, 2020, 2021,
    2022, 2023 and 2026, and was one day later in 2016 (12 September). Other years are not checked.
  - Eid al-Adha, Saudi Arabia: no year-by-year list of announced dates could be read from here; a holiday-calendar
    site agrees for 2024 and 2025 and press reports of the court's announcement agree for 2026. Announced dates can
    differ from the calendar by a day. The analysis uses weeks, so a one-day error moves almost nothing.
  - Mawlid: not checked against announcements, and observed dates vary by country and tradition.

Bans and Hajj restrictions are typed in below from the sources listed in each row. Where sources disagree, both
versions are kept.

Run from passage_prize/:  python -I scripts/01_dates_and_bans.py
Writes data/derived/holiday_dates.csv and data/derived/saudi_bans_and_hajj.csv
"""
import os

import pandas as pd
from hijridate import Hijri

HERE = os.path.dirname(os.path.abspath(__file__))
DER = os.path.join(os.path.dirname(HERE), "data", "derived")
FITR_ANNOUNCED_EARLIER = {2004, 2007, 2008}
SULTAN_CHECKED = {2012, 2017, 2020, 2021, 2022, 2023, 2026}

rows = []
for hy in range(1416, 1449):
    for name, (m, dd) in {"eid_al_adha": (12, 10), "eid_al_fitr": (10, 1), "mawlid": (3, 12)}.items():
        g = Hijri(hy, m, dd).to_gregorian()
        date = pd.Timestamp(g.year, g.month, g.day)
        if not 1997 <= date.year <= 2026:
            continue
        check = "not checked"
        if name == "eid_al_fitr" and date.year >= 2000:
            check = ("Saudi announced date was one day earlier" if date.year in FITR_ANNOUNCED_EARLIER
                     else "equals Saudi announced date (Wikipedia table)")
        if name == "eid_al_adha" and date.year in SULTAN_CHECKED:
            check = "equals the Sultan of Sokoto's announced date for Nigeria"
        if name == "eid_al_adha" and date.year == 2016:
            check = "Sultan of Sokoto announced one day later (12 Sep 2016)"
        if name == "eid_al_adha" and date.year in (2024, 2025):
            check = "equals the Saudi date on a holiday-calendar site (calendarific)"
        rows.append(dict(holiday=name, hijri_year=hy, date=date.date(), source="Umm al-Qura calendar (hijridate)", check=check))
pd.DataFrame(rows).sort_values(["holiday", "date"]).to_csv(os.path.join(DER, "holiday_dates.csv"), index=False)

B = [
    ("saudi_ban", "1998-02", "1999-05", "Rift Valley Fever ban on livestock from Somalia; 16 months",
     "USDA GAIN report, Saudi Arabia Livestock Annual, Sept 1999: ban lifted May 1999 after 16 months (start month inferred from that)"),
    ("saudi_ban", "2000-09", "2009-11", "Rift Valley Fever ban; other Gulf buyers did not all follow, so exports did not stop",
     "VOA and Wikinews, Nov 2009: Saudi Arabia lifts the ban, in place since 2000. Wikinews calls it an eleven-year ban, "
     "which only fits if counted from 1998. The September 2000 start is from the handoff brief, not from a source read here"),
    ("saudi_ban", "2016-09 or 2016-12", "disputed",
     "Second Rift Valley Fever ban. START: September 2016 (a 2018 press article) or December 2016 (allAfrica, 9 Dec 2016; "
     "Wikipedia). END: 'lifted within a year' (press, 2018); or never formally lifted but suspended each Hajj season, with a "
     "temporary lifting in April 2020 (Wikipedia, Ministry of Livestock of Somaliland). No source read here confirms a full lifting "
     "in 2020 or 2022",
     "allAfrica 2016-12-09; The EastAfrican (lifting); diggers.news 2018-09-21; Wikipedia 'Ministry of Livestock (Somaliland)'"),
    ("hajj", "2020", "2020", "About 1,000 pilgrims, all already resident in Saudi Arabia (about 2.5 million in 2019)", "Al Jazeera; NPR"),
    ("hajj", "2021", "2021", "60,000 vaccinated citizens and residents of Saudi Arabia", "Al Jazeera; NPR"),
    ("hajj", "2022", "2022", "Cap of one million including foreign pilgrims; nearly 900,000 came", "Al Jazeera 2022-07-05 and 2023-01-10"),
]
pd.DataFrame(B, columns=["item", "start", "end", "what", "sources"]).to_csv(os.path.join(DER, "saudi_bans_and_hajj.csv"), index=False)
d = pd.DataFrame(rows)
print(d[d.holiday == "eid_al_adha"][["date", "check"]].to_string(index=False))
