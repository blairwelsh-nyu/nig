"""
Task 1: code Nigeria Watch kidnap events with the same rules and de-duplicate
against ACLED.

Input : data/raw/nigeria_watch/nigeria_watch_details.csv
          (scraped in an earlier session by scrape_nigeria_watch.py; detail pages
           were fetched only for events whose *title* matched kidnap|abduct|ransom|
           hostage|seized|captiv; Nigeria Watch records fatal events only;
           coverage June 2006 - Dec 2016)
        data/derived/acled_abductions_classified.csv  (from 01_classify_acled.py)
Output: data/derived/nigeria_watch_classified.csv
        data/derived/road_kidnappings_v2_combined.csv  (ACLED A/B/C + non-duplicate NW A/B/C)
        output/nigeria_watch_summary.txt

Abduction rule for Nigeria Watch (no ACLED event types): the description holds
'abducted'/'kidnapped' outside a rescue clause (same test as ACLED), or the
title starts with Kidnap/Abduct.
Extra NW-only exclusion 'kidnappers_killed': Nigeria Watch records deaths, and
many kidnap-titled records are kidnappers killed by police, troops or mobs with
no abduction in the event (the analogue of the 'pursuit of kidnappers' false
positive). Excluded when kidnappers are the ones killed and no victim is
described as abducted/kidnapped in the same event.
Tier: rules applied to the Description; if that gives no named corridor, the
Place field is searched for a named corridor (corridor_from = 'place').

Duplicate rule (handoff): same LGA, within two days, similar victim description.
  same state (title suffix vs ACLED admin1) AND LGA fuzzy match >= 85
  AND |date difference| <= 2 days AND text similarity >= 35 (token-set ratio on
  content words) -> duplicate; the ACLED record is kept.
"""
import os
import re
import sys

import pandas as pd
from rapidfuzz import fuzz

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import road_rules as rr  # noqa: E402

NW = os.path.join(PROJ, "data", "raw", "nigeria_watch", "nigeria_watch_details.csv")
AC = os.path.join(PROJ, "data", "derived", "acled_abductions_classified.csv")
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output")

STOP = set("""a an the of and in on at to by for from with was were is are be been
had has have that which who his her their they them it its as after before while
said reported according police also some other one two three four five six seven
eight nine ten number unspecified unidentified armed group gunmen persons person
people suspected around about""".split())


def norm_lga(s):
    s = str(s or "").lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(north|south|east|west|central|municipal|lga|local|government|area)\b", " ", s)
    return " ".join(s.split())


def content(s):
    return " ".join(w for w in re.findall(r"[a-z]+", str(s).lower()) if w not in STOP and len(w) > 2)


def main():
    d = pd.read_csv(NW)
    n0 = len(d)
    d = d.drop_duplicates("evt_id").reset_index(drop=True)   # scrape contains repeated records
    print(f"Nigeria Watch: dropped {n0 - len(d)} repeated evt_id rows")
    d["state"] = d.Title.str.extract(r",\s*([^,]+)$")[0].str.strip()
    desc = d.Description.fillna("")
    title_kid = d.Title.fillna("").str.match(r"\s*(kidnap|abduct)", case=False)
    abd = pd.Series([rr.has_abduction_word(t) for t in desc]) | title_kid

    P_KIDNAPPER_KILLED = re.compile(
        r"(kidnappers?|kidnap gang|abductors?)\b[^.]{0,80}\b(shot dead|killed|lynched|set ablaze|"
        r"gunned down|neutrali[sz]ed|died)|(shot dead|killed|lynched|set ablaze|gunned down)"
        r"[^.]{0,60}\b(kidnappers?|kidnap gang|suspected kidnapper)", re.I)
    P_VICTIM = re.compile(r"\b(was|were|been|being|got|get)\s+(abducted|kidnapped)|"
                          r"\b(abducted|kidnapped)\s+(a|an|the|\d+|his|her|their|two|three|four|five|some|several|many)\b", re.I)
    rows = []
    for i, r in d.iterrows():
        dsc = r.Description if isinstance(r.Description, str) else ""
        if abd[i] and P_KIDNAPPER_KILLED.search(dsc) and not (
                P_VICTIM.search(dsc) and not re.search(r"rescu|freed|releas", dsc, re.I)):
            rows.append(dict(is_abduction=True, exclusion="kidnappers_killed",
                             traveller=bool(rr.P_TRAVELLER.search(dsc.lower()))))
            continue
        if not abd[i]:
            rows.append(dict(is_abduction=False))
            continue
        res = rr.classify_note(r.Description or "", abduction_subtype=True)
        res["corridor_from"] = "description" if res["tier"] == "A_named_corridor" else None
        if res["exclusion"] is None and res["tier"] != "A_named_corridor" and isinstance(r.Place, str):
            raw, std = rr.find_named_corridor(r.Place)
            if raw:
                res.update(tier="A_named_corridor", corridor_raw=raw, corridor_std=std,
                           corridor_from="place")
            elif res["tier"] is None and rr.P_GENERIC_ROAD.search(r.Place.lower()):
                res["tier"] = "B_generic_road"
        res["is_abduction"] = True
        rows.append(res)
    c = pd.concat([d, pd.DataFrame(rows)], axis=1)
    c["event_date"] = pd.to_datetime(c.start_date)

    # ---------------- de-duplicate against ACLED abductions
    a = pd.read_csv(AC, parse_dates=["event_date"])
    a = a[(a.event_date >= "2006-05-01") & (a.event_date <= "2017-01-31")]
    a["lga_n"] = a.admin2.map(norm_lga)
    a["txt"] = a.notes.map(content)
    c["lga_n"] = c.LGA.map(norm_lga)
    c["txt"] = c.Description.map(content)
    match_id, match_score = [], []
    for _, r in c.iterrows():
        best, bid = 0, None
        if r.is_abduction:
            cand = a[(a.admin1.str.lower() == str(r.state).lower()) &
                     ((a.event_date - r.event_date).abs() <= pd.Timedelta(days=2))]
            for _, q in cand.iterrows():
                lga_ok = fuzz.ratio(r.lga_n, q.lga_n) >= 85 if r.lga_n and q.lga_n else False
                txt = fuzz.token_set_ratio(r.txt, q.txt)
                if lga_ok and txt >= 35 and txt > best:
                    best, bid = txt, q.event_id_cnty
        match_id.append(bid)
        match_score.append(best if bid else None)
    c["acled_duplicate_of"] = match_id
    c["dup_text_score"] = match_score
    c["source_db"] = "NigeriaWatch"
    c.drop(columns=["lga_n", "txt"]).to_csv(os.path.join(DER, "nigeria_watch_classified.csv"), index=False)

    # ---------------- combined road file
    ar = pd.read_csv(os.path.join(DER, "acled_road_kidnappings_v2.csv"))
    nw = c[c.tier.notna() & c.acled_duplicate_of.isna()].copy()
    nw_out = pd.DataFrame({
        "event_id_cnty": "NW" + nw.evt_id.astype(str),
        "event_date": nw.event_date.dt.strftime("%Y-%m-%d"),
        "year": nw.event_date.dt.year,
        "event_type": None, "sub_event_type": None,
        "admin1": nw.state, "admin2": nw.LGA, "location": nw.Place,
        "latitude": None, "longitude": None, "geo_precision": None,
        "fatalities": nw.deaths, "notes": nw.Description,
        "source": nw["Sources of information"],
        "tier": nw.tier, "corridor_raw": nw.corridor_raw, "corridor_std": nw.corridor_std,
        "traveller": nw.traveller, "source_db": "NigeriaWatch",
    })
    comb = pd.concat([ar, nw_out], ignore_index=True)
    comb.to_csv(os.path.join(DER, "road_kidnappings_v2_combined.csv"), index=False)

    L = []
    p = L.append
    p(f"Nigeria Watch detail records: {len(c)} ({c.event_date.min():%Y-%m-%d} to {c.event_date.max():%Y-%m-%d}); all are fatal events")
    p(f"Abductions by rule: {int(c.is_abduction.sum())}")
    p("Exclusions:\n" + c.exclusion.value_counts().to_string())
    p("Tiers (before de-duplication):\n" + c.tier.value_counts().to_string())
    p(f"Tier A corridor found in Place field rather than description: {int((c.corridor_from == 'place').sum())}")
    road = c[c.tier.notna()]
    p(f"Road-related NW events matched to an ACLED abduction (duplicates): {int(road.acled_duplicate_of.notna().sum())} of {len(road)}")
    p(f"All NW abductions matched to ACLED: {int(c.acled_duplicate_of.notna().sum())} of {int(c.is_abduction.sum())}")
    p("NW road events added (by year):\n" + nw_out.groupby(["year", "tier"]).size().unstack(fill_value=0).to_string())
    p("\nCombined road file: " + comb.groupby(["source_db", "tier"]).size().to_string())
    txt = "\n".join(L)
    open(os.path.join(OUT, "nigeria_watch_summary.txt"), "w").write(txt)
    print(txt)
    dups = c[c.acled_duplicate_of.notna()]
    if len(dups):
        print("\nDuplicate pairs (for checking):")
        aa = a.set_index("event_id_cnty")
        for _, r in dups.iterrows():
            print(f"  NW {r.start_date} {r.LGA}: {str(r.Description)[:110]}")
            q = aa.loc[r.acled_duplicate_of]
            print(f"  AC {q.event_date:%Y-%m-%d} {q.admin2}: {str(q.notes)[:110]}  [score {r.dup_text_score:.0f}]\n")


if __name__ == "__main__":
    main()
