"""Task 1: abduction event file from ACLED (Nigeria Watch is merged when a scrape is available).

Stages
  prep  <acled csv> <batch dir>   rule-code every candidate note, pick the notes that must be read,
                                  and write them in batches (batches hold ACLED text, so the batch
                                  directory is kept outside the repository)
  build <acled csv>               combine rule codes with the read codes in data/coded/read_codes.csv
                                  -> data/derived/events.csv, output/events_summary.txt

Candidates: sub_event_type "Abduction/forced disappearance", plus any other event whose note
mentions "abduct" or "kidnap".

Which notes are read in full (fixed before any outcome data were opened):
  a  rule count of 10 or more
  b  abduction-type event with no rule count
  c  other event with no rule count and a number of 10+, a vague quantity word, a school word or a
     female word in the note
  d  vague quantity word near the abduction verb
  e  school word and (rule count 5+ or none)
  f  more than one distinct count, largest 8+
  g  a number of 10+ in the note that the rule did not attach to the abduction
  h  female word and rule count 5 to 9
plus a random 400 of the remaining notes, to measure how often the rules are wrong.
Remaining notes keep their rule codes and are marked coded_by = "rule".

Run: python3 -I scripts/01_build_events.py prep <acled csv> <batch dir>
     python3 -I scripts/01_build_events.py build <acled csv>
"""
import sys, os, json
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules

HERE = os.path.dirname(os.path.abspath(__file__))
SEED, N_CHECK, BATCH = 20261212, 400, 265


def candidates(path):
    d = pd.read_csv(path, low_memory=False)
    d["notes"] = d["notes"].fillna("")
    ab = d["sub_event_type"] == "Abduction/forced disappearance"
    kw = d["notes"].str.contains(r"abduct|kidnap", case=False)
    c = d[ab | kw].copy()
    c["acled_abduction_type"] = (c["sub_event_type"] == "Abduction/forced disappearance").astype(int)
    R = pd.DataFrame([rules.code(x) for x in c["notes"]], index=c.index)
    c = pd.concat([c, R], axis=1)
    A = c["acled_abduction_type"] == 1
    sel = {
        "a": c.r_n >= 10,
        "b": c.r_n.isna() & A,
        "c": c.r_n.isna() & ~A & (c.r_any_num_ge10 | c.r_vague | c.r_school | c.r_fem_word),
        "d": c.r_vague,
        "e": c.r_school & ((c.r_n >= 5) | c.r_n.isna()),
        "f": (c.r_n_distinct > 1) & (c.r_n >= 8),
        "g": c.r_any_num_ge10 & (c.r_n < 10),
        "h": c.r_fem_word & (c.r_n >= 5) & (c.r_n < 10),
    }
    c["read_reason"] = ""
    for k, v in sel.items():
        c.loc[v, "read_reason"] += k
    rest = c.index[c["read_reason"] == ""]
    chk = pd.Series(rest).sample(N_CHECK, random_state=SEED).values
    c["rule_check_sample"] = 0
    c.loc[chk, "rule_check_sample"] = 1
    c["to_read"] = ((c["read_reason"] != "") | (c["rule_check_sample"] == 1)).astype(int)
    return c


if __name__ == "__main__":
    stage, acled = sys.argv[1], sys.argv[2]
    c = candidates(acled)
    if stage == "prep":
        bdir = sys.argv[3]
        os.makedirs(bdir, exist_ok=True)
        r = c[c.to_read == 1].sample(frac=1, random_state=SEED)     # shuffle so batches are alike
        print("candidates", len(c), "| to read", len(r), "of which rule-check sample", int(r.rule_check_sample.sum()))
        nb = -(-len(r) // BATCH)
        for b in range(nb):
            part = r.iloc[b * BATCH:(b + 1) * BATCH]
            with open(os.path.join(bdir, f"batch_{b:02d}.jsonl"), "w") as f:
                for _, x in part.iterrows():
                    f.write(json.dumps({"id": x["event_id_cnty"], "date": x["event_date"], "type": x["sub_event_type"],
                                        "actor1": x["actor1"], "actor2": x["actor2"] if isinstance(x["actor2"], str) else "",
                                        "note": x["notes"]}) + "\n")
            print(f"batch_{b:02d}", len(part))
    elif stage == "build":
        rc = pd.read_csv(os.path.join(HERE, "..", "data", "coded", "read_codes.csv"), dtype=str, keep_default_na=False)
        rc = rc.drop_duplicates("id").set_index("id")
        c = c.set_index("event_id_cnty")
        miss = sorted(set(c.index[c.to_read == 1]) - set(rc.index))
        extra = sorted(set(rc.index) - set(c.index))
        L = []
        def P(s=""):
            L.append(s); print(s)
        P(f"ACLED file: {len(c)} candidate events, {int(c.acled_abduction_type.sum())} of ACLED type "
          f"'Abduction/forced disappearance', {int((c.acled_abduction_type == 0).sum())} other events mentioning abduction or kidnapping")
        P(f"selected for reading: {int(c.to_read.sum())} (of which {int(c.rule_check_sample.sum())} random rule-check sample); "
          f"read codes found for {int(c.index.isin(rc.index).sum())}; still unread: {len(miss)}; read ids not in file: {len(extra)}")
        num = lambda s: pd.to_numeric(s.replace("", pd.NA), errors="coerce")
        r = rc.reindex(c.index)
        read = r["abduction"].notna()
        c["coded_by"] = ["read" if x else "rule" for x in read]
        # abduction occurred
        rule_occ = pd.Series("unclear", index=c.index)
        rule_occ[(c.acled_abduction_type == 1) | c.r_n.notna()] = "Y"
        c["abduction"] = r["abduction"].where(read, rule_occ)
        c["n_abducted"] = num(r["n_total"].fillna("")).where(read, c.r_n)
        c["n_qual"] = r["n_qual"].where(read, c.r_vague.map({True: "vague", False: ""}))
        rule_f = c.r_fem_n.where(c.r_fem_n <= c.r_n)
        c["n_female"] = num(r["n_female"].fillna("")).where(read, rule_f)
        c["female"] = r["female"].where(read, c.r_fem_word.map({True: "Y", False: "U"}))
        c["children"] = r["children"].where(read, "U")
        c["school"] = r["school"].where(read, c.r_school.map({True: "Y", False: "N"}))
        rp = pd.Series([rules.perpetrator(a, b, i, n) for a, b, i, n in zip(c.actor1, c.actor2, c.inter1, c.notes)], index=c.index)
        rp = rp.replace({"bandit_militia": "bandit", "pastoralist_militia": "pastoralist", "cult_or_gang": "cult_gang",
                         "delta_militant_or_pirate": "delta_pirate", "other_militia": "communal",
                         "state_or_auxiliary_only_named": "other"})
        c["perp"] = r["perp"].where(read, rp)
        c["flag"] = r["flag"].where(read, "")
        c.loc[c.abduction != "Y", ["n_abducted", "n_female"]] = pd.NA
        c["all_male"] = ((c.female == "N") & (c.abduction == "Y")).astype(int)
        c["female_involved"] = ((c.female == "Y") & (c.abduction == "Y")).astype(int)
        c["size_class"] = pd.cut(c.n_abducted, [0, 1, 4, 14, 1e6], labels=["1", "2-4", "5-14", "15+"]).astype(object).where(c.n_abducted.notna(), "no number")
        c["geo_imprecise"] = (c.geo_precision >= 2).astype(int)
        # one ACLED note is sometimes repeated over several places with a single count ("spread across 17 events")
        key = c.event_date.astype(str) + "|" + c.notes.str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
        c["incident_id"] = key.map({k: i for i, k in enumerate(pd.unique(key))})
        c["places_in_incident"] = c.groupby("incident_id")["incident_id"].transform("size")
        keep = ["event_date", "year", "admin1", "admin2", "admin3", "location", "latitude", "longitude", "geo_precision",
                "geo_imprecise", "sub_event_type", "acled_abduction_type", "actor1", "fatalities", "abduction", "n_abducted",
                "n_qual", "n_female", "female", "female_involved", "all_male", "children", "school", "perp", "size_class",
                "flag", "incident_id", "places_in_incident", "coded_by", "read_reason", "rule_check_sample"]
        ev = c[keep].reset_index().rename(columns={"event_id_cnty": "acled_id"})
        ev.insert(1, "source", "ACLED")
        ev.to_csv(os.path.join(HERE, "..", "data", "derived", "events.csv"), index=False)

        # comparison events for task 3: lethal violence with no abduction in the event
        full = pd.read_csv(acled, low_memory=False)
        yes = set(ev.loc[ev.abduction == "Y", "acled_id"])
        v = full[(full.fatalities >= 10) & ~full.event_id_cnty.isin(yes)
                 & full.event_type.isin(["Battles", "Violence against civilians", "Explosions/Remote violence"])]
        v[["event_id_cnty", "event_date", "year", "admin1", "admin2", "latitude", "longitude", "geo_precision", "event_type",
           "fatalities"]].rename(columns={"event_id_cnty": "acled_id"}).to_csv(
            os.path.join(HERE, "..", "data", "derived", "violence_events.csv"), index=False)

        y = ev[ev.abduction == "Y"]
        P()
        P(f"Events in which an abduction occurs: {len(y)} (read {int((y.coded_by == 'read').sum())}, rule {int((y.coded_by == 'rule').sum())}); "
          f"rescue or release only: {int((ev.abduction == 'R').sum())}; no abduction: {int((ev.abduction == 'N').sum())}; "
          f"not settled by rule: {int((ev.abduction == 'unclear').sum())}")
        P(f"With a number of people abducted: {int(y.n_abducted.notna().sum())} ({100 * y.n_abducted.notna().mean():.0f}%); "
          f"quantity word but no number: {int((y.n_abducted.isna() & (y.n_qual == 'vague')).sum())}")
        P()
        P("A. Abduction events by year and size")
        P(pd.crosstab(y.year, y.size_class)[["1", "2-4", "5-14", "15+", "no number"]].to_string())
        big = y[y.n_abducted >= 15]
        P()
        P(f"B. Events with 15 or more abducted: {len(big)} (all read: {bool((big.coded_by == 'read').all())}); "
          f"distinct incidents (one note repeated over several places counted once): {big.incident_id.nunique()}; "
          f"flagged as a count spread over several events: {int(big.flag.fillna('').str.contains('split').sum())}")
        sx = big.female.map({"Y": "women or girls among them", "N": "all male", "U": "sex not stated"})
        P(pd.crosstab(big.year, sx, margins=True).to_string())
        P()
        P("   of the 15+ events with women or girls: number of females stated in "
          f"{int(big[(big.female == 'Y')].n_female.notna().sum())} of {int((big.female == 'Y').sum())}; "
          f"15 or more females stated in {int((big.n_female >= 15).sum())}")
        P("   15+ by perpetrator: " + str(big.perp.value_counts().to_dict()))
        P("   15+ school-related: " + str(int((big.school == 'Y').sum())) + "; geo_precision: " + str(big.geo_precision.value_counts().sort_index().to_dict()))
        w = big[(big.year >= 2019) & (big.year <= 2023)]
        P()
        P("C. 2019-23, events with 15+ abducted")
        for lab, s in (("women or girls among them", w[w.female == "Y"]), ("all male", w[w.female == "N"]), ("sex not stated", w[w.female == "U"])):
            P(f"   {lab:26s} {len(s):4d} events in {s.admin2.nunique():3d} LGAs, {s.admin1.nunique():2d} states; top states {s.admin1.value_counts().head(5).to_dict()}")
        sch = y[(y.school == "Y") & (y.year >= 2019) & (y.year <= 2023)]
        P(f"   school-related abductions 2019-23: {len(sch)} events; with 5+ abducted {int((sch.n_abducted >= 5).sum())} "
          f"in {sch[sch.n_abducted >= 5].admin2.nunique()} LGAs; by year {sch[sch.n_abducted >= 5].year.value_counts().sort_index().to_dict()}")
        P()
        P("D. How good are the rules? Random sample of notes the rules did not send for reading")
        k = c[(c.rule_check_sample == 1) & read].copy()
        kr = r.loc[k.index]
        rn, hn = k.r_n, num(kr["n_total"])
        occ_rule = (k.acled_abduction_type == 1) | k.r_n.notna()
        P(f"   sample read: {len(k)}")
        P(f"   reader says an abduction occurs: {int((kr.abduction == 'Y').sum())}; rule agrees on occurrence in "
          f"{int(((kr.abduction == 'Y') == occ_rule).sum())} of {len(k)}")
        both = (kr.abduction == "Y") & hn.notna() & rn.notna()
        P(f"   both give a number: {int(both.sum())}; same number: {int((hn[both] == rn[both]).sum())}; "
          f"differ by more than 2: {int(((hn[both] - rn[both]).abs() > 2).sum())}")
        P(f"   reader finds 15+ where the rule did not: {int(((hn >= 15) & (kr.abduction == 'Y')).sum())}; reader finds 10+: {int(((hn >= 10) & (kr.abduction == 'Y')).sum())}")
        P(f"   reader finds a number where the rule had none: {int(((kr.abduction == 'Y') & hn.notna() & rn.isna()).sum())}; "
          f"rule had a number where the reader left it blank or saw no abduction: {int((rn.notna() & (hn.isna())).sum())}")
        fy = kr.female == "Y"
        P(f"   reader says women or girls among abductees: {int(fy.sum())}; rule female word present in {int((fy & k.r_fem_word).sum())} of these; "
          f"rule female word present but reader does not say female abductee: {int((~fy & k.r_fem_word).sum())}")
        P()
        P("E. Flags among read events: " + str(pd.Series(";".join(r.loc[read, "flag"].fillna("")).split(";")).replace("", pd.NA).dropna().value_counts().to_dict()))
        P("   geo_precision among abduction events: " + str(y.geo_precision.value_counts().sort_index().to_dict()))
        P()
        P(f"Comparison file of lethal violence without abduction (10+ deaths): {len(v)} events, {int(((v.year >= 2019) & (v.year <= 2023)).sum())} in 2019-23")
        P("Nigeria Watch: not merged. The scrape in the repository stops at 2016 and holds lethal events only.")
        open(os.path.join(HERE, "..", "output", "events_summary.txt"), "w").write("\n".join(L) + "\n")
