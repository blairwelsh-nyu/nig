"""
Task 1: re-validation sample (handoff: 50 tier A, 25 tier B, 50 tier C, 50
excluded abductions, drawn at random; notes printed for Blair or an RA to mark).

The sheet is BLIND: the coder sees notes only, in shuffled order, and answers
the same questions for every item. The assigned tier is in a separate key file.
Score with 05_score_validation.py once the sheet is filled in.

Pool: ACLED + Nigeria Watch, as coded by 01 and 02.
  A/B/C  : data/derived/road_kidnappings_v2_combined.csv
  excluded: every abduction (ACLED and NW) not in a road tier, including those
            removed by an explicit exclusion rule and those with no road term.
Outputs:
  output/validation/validation_sheet.xlsx   (give this to the coder)
  output/validation/validation_key.csv      (do not give to the coder)
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
DER = os.path.join(PROJ, "data", "derived")
OUT = os.path.join(PROJ, "output", "validation")
SEED = 20261205
N = {"A_named_corridor": 50, "B_generic_road": 25, "C_traveller_only": 50, "excluded": 50}


def main():
    os.makedirs(OUT, exist_ok=True)
    road = pd.read_csv(os.path.join(DER, "road_kidnappings_v2_combined.csv"))
    ab = pd.read_csv(os.path.join(DER, "acled_abductions_classified.csv"))
    nw = pd.read_csv(os.path.join(DER, "nigeria_watch_classified.csv"))
    exc = pd.concat([
        ab[ab.tier.isna()].assign(source_db="ACLED"),
        pd.DataFrame({"event_id_cnty": "NW" + nw.evt_id.astype(str), "event_date": nw.start_date,
                      "admin1": nw.state, "admin2": nw.LGA, "location": nw.Place,
                      "notes": nw.Description, "exclusion": nw.exclusion, "tier": nw.tier,
                      "is_abduction": nw.is_abduction, "source_db": "NigeriaWatch"})
        .query("is_abduction == True and tier != tier")], ignore_index=True)
    exc["tier"] = "excluded"
    exc["exclusion"] = exc.exclusion.fillna("no_road_or_traveller_term")
    pool = pd.concat([road, exc], ignore_index=True)

    rng = np.random.default_rng(SEED)
    picks = []
    for t, n in N.items():
        sub = pool[pool.tier == t]
        idx = rng.choice(sub.index, size=min(n, len(sub)), replace=False)
        picks.append(pool.loc[idx])
    s = pd.concat(picks).sample(frac=1, random_state=SEED).reset_index(drop=True)
    s.insert(0, "item", np.arange(1, len(s) + 1))

    key = s[["item", "event_id_cnty", "source_db", "tier", "corridor_std", "exclusion"]]
    key.to_csv(os.path.join(OUT, "validation_key.csv"), index=False)

    sheet = s[["item", "event_id_cnty", "event_date", "admin1", "admin2", "location", "notes"]].copy()
    sheet["Q1_abduction_in_this_event"] = ""
    sheet["Q2_victims_taken_while_travelling_on_a_road"] = ""
    sheet["Q3_tier"] = ""
    sheet["Q4_road_named"] = ""
    sheet["Q5_comment"] = ""
    path = os.path.join(OUT, "validation_sheet.xlsx")
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        pd.DataFrame({"Instructions": [
            "Read each note and fill the five columns on the 'items' sheet. Do not look at any other file.",
            "Q1  Was someone abducted or kidnapped in THIS event (not an earlier abduction, not a rescue only)?  Y / N",
            "Q2  Were the victims taken while travelling on a road (on a highway, at a roadblock or checkpoint, from a vehicle in transit)?  Y / N / U (unclear)",
            "     Answer N for abductions from homes, farms, shops, schools, a parked or private vehicle in town, or a road construction site.",
            "Q3  A = the note names the road or the two towns it links; B = road or checkpoint, but no usable name; C = victims were travelling but no road is mentioned; X = not a road abduction (Q1 or Q2 is N)",
            "Q4  If A: write the road as named, e.g. 'Kaduna-Abuja'. Otherwise leave blank.",
            "Q5  Anything else (e.g. road mentioned only as where hostages were found).",
            "175 items: 50 / 25 / 50 / 50 drawn at random from four groups; the group is hidden.",
        ]}).to_excel(xw, sheet_name="instructions", index=False)
        sheet.to_excel(xw, sheet_name="items", index=False)
        ws = xw.sheets["items"]
        from openpyxl.styles import Alignment
        widths = {"A": 6, "B": 12, "C": 11, "D": 12, "E": 14, "F": 16, "G": 90, "H": 10, "I": 10, "J": 8, "K": 22, "L": 30}
        for col, w in widths.items():
            ws.column_dimensions[col].width = w
        for row in ws.iter_rows(min_row=2):
            row[6].alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "H2"
        xw.sheets["instructions"].column_dimensions["A"].width = 160
    print(key.tier.value_counts().to_string())
    print(key.source_db.value_counts().to_string())
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
