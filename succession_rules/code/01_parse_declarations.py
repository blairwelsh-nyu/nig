#!/usr/bin/env python3
"""Parse the Western State Chieftaincy Declarations volumes into one row per declaration.

Input : data/raw/wscd_<division>.txt  (pdftotext -layout of the scanned volumes; the PDFs carry
        an ABBYY FineReader text layer, so no fresh OCR is run here)
Output: data/built/declarations.csv
        data/built/declarations_segments/<stool_id>.txt  (raw text of each entry, for hand checks)

Nothing unreadable is silently fixed: a field the parser cannot read is left empty and named in
`parse_flags`. `ocr_confidence` is a heuristic (share of dictionary-like tokens in the entry),
not a measured accuracy; the measured error rate comes from the hand check (03_handcheck).
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
BUILT = ROOT / "data" / "built"
SEG = BUILT / "declarations_segments"

DIVISIONS = {
    "akoko": ("Akoko", "Ondo"),
    "egba": ("Egba", "Ogun"),
    "ibadan": ("Ibadan", "Oyo"),
    "ijebu": ("Ijebu", "Ogun"),
    "owo": ("Owo", "Ondo"),
}
VOLUME = "Western State Chieftaincy Declarations, {} Division"

NUM = {w: i for i, w in enumerate(
    "no one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUM.update({"thirty": 30, "forty": 40, "fifty": 50, "a": 1, "an": 1, "only": 1})
MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october november december".split())}

HEADER = re.compile(r"^.{0,25}?(AMENDED\s+)?D[EB]CLARATI[O0]N[S]?\s+(MADE|RECORDED|OF|UNDER|IN)\b", re.M)
REGISTERED = re.compile(r"Regist\w+ this", re.I)


def to_int(word):
    word = word.lower().strip()
    if word.isdigit():
        return int(word)
    if word in NUM:
        return NUM[word]
    m = re.fullmatch(r"(twenty|thirty|forty|fifty)[- ]?(\w+)", word)
    if m and m.group(2) in NUM:
        return NUM[m.group(1)] + NUM[m.group(2)]
    return None


def squash(s):
    return re.sub(r"\s+", " ", s).strip()


def parse_date(text):
    """'11th day of July, 1963' -> '1963-07-11'; '' if unreadable."""
    m = re.search(r"(\d{1,2})\s*(?:st|nd|rd|th|lh|ih)?['’]?\s+day\s*['’]?\s+of\s+([A-Za-z]+)[,.]?\s+(\d{4})", text)
    if not m or m.group(2).lower() not in MONTHS:
        return ""
    y = int(m.group(3))
    if not 1955 <= y <= 1980:
        return ""
    return f"{y:04d}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"


ITEM = re.compile(
    r"(?:^|\s{2,})[\(\[{]?(\d{1,2}|[a-hA-H]|[ivxIVX]{1,4})[\.\)\]}]{1,2}\s+"
    r"(?=[A-Z‘'\"])(.+?)(?=\s{3,}|$)", re.M)


ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12}


def label_value(lab):
    lab = lab.lower()
    if lab.isdigit():
        return int(lab)
    if lab in ROMAN and lab not in ("v", "x") or lab in ("v", "x"):
        return ROMAN.get(lab)
    if len(lab) == 1:
        return ord(lab) - 96
    return None


def items(block):
    """Enumerated list items, re-ordered by their printed label when the labels are clean."""
    out = []
    for m in ITEM.finditer(block):
        t = squash(m.group(2)).strip(" .;,:")
        if 1 < len(t) < 90:
            out.append((label_value(m.group(1)), t))
    vals = [v for v, _ in out]
    if out and None not in vals and len(set(vals)) == len(vals):
        out.sort(key=lambda x: x[0])
    return [t for _, t in out]


def clean_house(t):
    t = re.sub(r"[\(\{\[—-]+\s*(the\s*)?(present|next|out-?going|last)[^\)\}\]]*[\)\}\]'’]*\.?", "", t, flags=re.I)
    t = re.sub(r"\b(ruling\s+)?house\b", "", t, flags=re.I)
    return squash(t).strip(" .;,:-—")


def find(pattern, text, flags=re.I | re.S):
    return re.search(pattern, text, flags)


def parse_entry(seg):
    r, flags = {}, []
    flat = squash(seg)

    # ---- title ---------------------------------------------------------------------------
    m = find(r"(?:SELECTI[OC]N|APPOINTMENT|SUCCESSION|SECCUSSION)\s*(?:TO|OF|FOR)\s+(?:THE\s+)?(.{3,80}?)\s+CHIEF\w*", flat[:700], re.S)
    if not m:
        m = find(r"IN RESPECT OF\s+(?:THE\s+)?(.{3,80}?)\s+(?:CHIEF\w*|Region|In exercise|FOR WHICH)", flat[:700], re.S)
    if not m:
        m = find(r"REGULATING\s+(?:THE\s+)?(?:S\w+ION\s+(?:TO|OF)\s+)?(?:THE\s+)?([A-Z][A-Z .,'-]{2,60}?)\s+(?:CH\w{4,9}CY|\()", flat[:700], 0)
    full = squash(m.group(1)) if m else ""
    if not full:
        for ln in seg.splitlines()[:6]:
            t0 = ln.strip()
            if len(t0) > 5 and t0.upper() == t0 and "DECLARATION" not in t0 and re.search(r"[A-Z]{3}", t0):
                full = re.sub(r"^CHIEF\s+", "", squash(t0))
                flags.append("title_from_bare_heading")
                break
    full = re.sub(r"\s+TITLE$", "", full)
    r["title_raw"] = full
    if not full or not full.isupper():
        flags.append("title")
    t = re.match(r"(.+?)\s+OF\s+(.+)", full)
    if t:
        r["stool_title"], r["town"] = t.group(1).title(), t.group(2).title()
    else:
        parts = full.split()
        if len(parts) == 2 and parts[0] in ("BALE", "OLOJA", "OBA"):
            r["stool_title"], r["town"] = parts[0].title(), parts[1].title()
        else:
            r["stool_title"], r["town"] = full.title(), ""
    m = find(r"(?:Committee|Chairman)\s+of\s+the\s+([A-Z][\w’' -]{2,40}?)\s+(Local|District|Divisional)\s+Council", flat) or \
        find(r"\bthe\s+([A-Z][\w’' -]{2,40}?)\s+(Local|District|Divisional)\s+Council", flat)
    r["competent_council"] = f"{squash(m.group(1))} {m.group(2)} Council" if m else ""
    if not r["town"]:
        flags.append("town_not_in_title")
    r["amended_declaration"] = int(bool(re.search(r"AMENDED\s+DECLARATION|SECTION\s+9\s?A", flat[:300])))
    m = find(r"SECTION\s+([0-9]+\s?[A-Z]?(?:\s*\(\d\))?(?:\s+AND\s+\(\d\))?)", flat[:300], re.S)
    r["section"] = squash(m.group(1)) if m else ""

    # ---- ruling houses (or wards / quarters / townships / villages / families) ----------------
    n_h, unit = None, ""
    UNIT = r"(ruling\s*-?\s*hous|ward|quarter|sub-quarter|village|township|famil|section)"
    m = find(r"(?:\bis|are|arc)\s*(?:only\s+)?(?:(\d+)\s*\(\s*)?([a-z]+)\)?\s*(?:\(\d+\)\s*)?(?:f\s+)?"
             r"(?:extended\s+families\s+or\s+)?[\s-]*(?:[rl]uling[\s.-]*)?(hous|ward|quarter|sub-quarter|village|township|famil|section)", flat)
    if m and (m.group(1) or to_int(m.group(2)) is not None):
        n_h = int(m.group(1)) if m.group(1) else to_int(m.group(2))
        unit = {"hous": "house", "ward": "ward", "quar": "quarter", "sub-": "quarter", "vill": "village",
                "town": "township", "fami": "family", "sect": "section"}[m.group(3).lower()[:4]]
    if n_h is None:
        m = find(r"(?:selected|made)\s+(?:for\s+the\s+chieftaincy\s+)?from\s+(?:any\s+of\s+)?(?:the\s+following|(\w+))\s+(quarter|ward|village|township)s"
                 r"|rotation\s+on\s+the\s+(\w+)\s+(quarter|ward)s|(quarter|village|ward)s\s+which\s+ma\w\s+present", flat)
        if m:
            unit = (m.group(2) or m.group(4) or m.group(5)).lower()
            n_h = to_int(m.group(1) or m.group(3) or "")
            if n_h is None:
                n_h = -1          # count the listed units below
    if n_h is None:
        m = find(r"number\s+of\s+(?:the\s+)?(quarter|ward|ruling\s+hous|village|famil)\w*\s+(?:which|that|who)\s+ha\w+\s+the\s+right.{0,80}?(?:is|shall be|are)\s+(\w+)", flat)
        if m and to_int(m.group(2)) is not None:
            n_h, unit = to_int(m.group(2)), {"rul": "house", "qua": "quarter", "war": "ward", "vil": "village", "fam": "family"}[m.group(1).lower()[:3]]
    if n_h is None:
        if find(r"not\s+confined\s+to\s+any\s+(ruling\s+house|family|quarter)|no\s+ruling\s+hous", flat):
            n_h, unit = 0, "none"
        elif find(r"is\s+the\s+only\s+(ruling\s+house|family|quarter)|only\s+(one\s+)?(ruling\s+)?(house|family|quarter)\s+(with|from|which|having)|made\s+from\s+\w+\s+township\s+only|[Oo]n\S{0,3}\s+one\s+[Qq]uarter\s+from\s+which", flat):
            n_h = 1
            unit = "quarter" if find(r"(only|one)\s+quarter", flat) else "township" if find(r"township\s+only", flat) else "family" if find(r"only\s+family", flat) else "house"
        elif find(r"following\s+(eligible\s+)?townships|eligible\s+townships", flat):
            unit = "township"
        elif find(r"succession\s+to\s+the\s+\w+\s+is\s+by\s+age|eldest\s+indigenous", flat):
            n_h, unit = 0, "none"
        elif find(r"\bquarters?\b.{0,80}(rotat|turn|entitled)|rotat.{0,80}quarters?", flat):
            unit = "quarter"
            flags.append("n_ruling_houses")
        else:
            flags.append("n_ruling_houses")
    elif n_h == 0:
        unit = "none"
        m = find(r"\b(\w+)\s+ruling\s+(quarter|ward|famil)", flat)
        if m and to_int(m.group(1)):
            n_h, unit = to_int(m.group(1)), {"q": "quarter", "w": "ward", "f": "family"}[m.group(2)[0].lower()]
    # block boundaries, by key phrases rather than OCR-mangled clause numerals
    p_house = find(r"ruling\s*-?\s*hous\w*|following\s+(?:eligible\s+)?townships|identity\s+of\s+(?:each|the)|(?:villages|quarters|wards)\s+which\s+ma\w\s+present|selected\s+(?:for\s+the\s+chieftaincy\s+)?from\s+|names\s+of\s+the\s+ruling", seg)
    p_rot = find(r"order\s+of\s+rotation|strict\s+rotation|in\s+rotation", seg)
    p_elig = find(r"persons?\s+who\s+may\s+be\s+proposed|qualifi\w+\s+(?:as|to be)\s+candidates?|may\s+be\s+proposed\s+as\s+candidate", seg)
    p_km = find(r"there\s+(?:is|are)\s+[\w-]+\s*(?:\(\w+\)\s*)?king-?\s?makers?|shall\s+be\s+(?:the\s+)?king-?\s?makers?|king-?\s?makers?\s+(?:are|shall be|is)\b|persons\s+entitled\s+to\s+select|(?:sole|only)\s+king-?\s?maker|is\s+the\s+king-?\s?maker", seg)
    p_meth = find(r"method\s+of\s+(?:nomination|selection|appointment)", seg)
    ends = sorted(p.start() for p in (p_rot, p_elig, p_km, p_meth) if p)

    def block(start_match, min_after=0):
        if not start_match:
            return ""
        s = start_match.start()
        nxt = [e for e in ends if e > s + min_after]
        return seg[s:(nxt[0] if nxt else s + 1500)]

    house_names = []
    if p_house and unit not in ("", "none"):
        hb = block(p_house)
        house_names = [clean_house(x) for x in items(hb)]
        house_names = [h for h in house_names if len(h) > 2 and h.lower() not in ("the", "the only")]
        if n_h and n_h > 0 and len(house_names) > n_h:
            house_names = house_names[:n_h]       # items past the stated count are spill-over from the next clause
            flags.append("house_list_truncated_to_count")
        if n_h == 1 and not house_names:
            m = find(r"ruling\s+house\s+is\s*:?\s*[-—]*\s*(?:the\s+)?([A-Z][\w’' -]{2,60}?)(?:\s+(?:ruling\s+)?house|[.\n]|\s{3,})", hb)
            if m:
                house_names = [clean_house(m.group(1))]
    if unit == "township" and n_h is None or n_h == -1:
        n_h = len(house_names) or None
        flags.append("n_units_counted_from_list" if n_h else "n_ruling_houses")
    r["n_ruling_houses"] = "" if n_h is None else n_h
    r["rotation_unit"] = unit
    r["house_names"] = "; ".join(house_names)
    if unit not in ("", "none") and n_h and len(house_names) != n_h:
        flags.append("house_names")

    # ---- rotation -------------------------------------------------------------------------
    rot_block = block(p_rot, 20)
    rot_items = items(rot_block) if rot_block else []
    if rot_block and len(rot_items) < 2 and (n_h or 0) > 1:
        body = rot_block.split(":", 1)[1] if ":" in rot_block else ""
        cand = [squash(x).strip(" .;,:") for x in re.split(r"\n|\.\s+(?=[A-Z])", body)]
        cand = [c for c in cand if 2 < len(c) < 70 and c[0].isupper() and not re.search(r"\b(shall|The persons|who may)\b", c)]
        if len(cand) >= 2:
            rot_items = cand[:n_h]
    n_units = n_h or 0
    rot_items = [x for x in rot_items if len(x) > 2 and x.lower() != "the"]
    if n_units > 1 and len(rot_items) > n_units:
        rot_items = rot_items[:n_units]
    not_app = bool(find(r"rotation.{0,60}(not\s+appl|does\s+not\s+arise|no\s+rotation)|no\s+order\s+of\s+rotation", flat))
    if n_units <= 1 or not_app:
        r["rotation_specified"] = 0
        rot_items = [] if n_units <= 1 else rot_items
    elif p_rot and len(rot_items) >= 2:
        r["rotation_specified"] = 1
    elif p_rot:
        r["rotation_specified"] = 1
        flags.append("rotation_order")
    elif find(r"from\s+the\s+other\s+house|in\s+(strict\s+)?rotation|rotational", flat):
        r["rotation_specified"] = 1
        flags.append("rotation_stated_without_list")
    else:
        r["rotation_specified"] = 0
    r["rotation_order"] = "; ".join(clean_house(x) for x in rot_items) if r["rotation_specified"] else ""
    present = [clean_house(x) for x in rot_items if re.search(r"present|out-?going|last", x, re.I)]
    nxt = [clean_house(x) for x in rot_items if re.search(r"\bnext\b", x, re.I)]
    if not present:
        m = find(r"([A-Z][\w’' -]{2,40}?)\s*[\(\{\[—-]+\s*(?:the\s*)?present\s*(?:ruling|holder|quarter)", seg, re.S)
        if m:
            present = [clean_house(m.group(1))]
    r["present_house_at_declaration"] = present[0] if present else ""
    r["next_house_named"] = int(bool(nxt) or bool(find(r"\(\s*next\s+(ruling\s+)?(house|township)", flat)))
    r["next_house"] = nxt[0] if nxt else ""

    # ---- eligibility ----------------------------------------------------------------------
    eb = squash(block(p_elig, 20))[:900] or flat
    rules = []
    EXCL = r"(cannot|can\s+not|not|never|no)\s+(?:\w+\s+){0,3}devolved?\s+(?:up)?on\s+(?:the\s+|a\s+)?fema|male\s+line\s+only|not\s+female|female\s+line\s+is\s+not"
    ADM = r"(may|can|could|shall)\s+(?:only\s+)?devolve\s+(?:up)?on\s+(?:the\s+)?fema|both\s+the\s+male\s+line\s+and|female\s+descendant\s+shall|son\s+of\s+a\s+fema\w+\s+person|father\s+or\s+mother"
    if find(ADM, flat):
        rules.append("female line admitted (usually only failing a male-line candidate)")
    elif find(EXCL, flat):
        rules.append("male line only; female line excluded")
    elif find(r"male\s+line", flat):
        rules.append("male line")
    elif find(r"\bsons?\b|male\s+descend|\bmale\s+(member|adult)", eb):
        rules.append("sons / male members")
    if find(r"eldest|oldest|most\s+senior|seniority", eb):
        rules.append("seniority")
    r["eligibility_rules"] = "; ".join(rules)
    if not rules:
        flags.append("eligibility")

    # ---- kingmakers -----------------------------------------------------------------------
    n_k = None
    m = find(r"there\s+(?:is|are|shall be)\s+(?:only\s+)?(?:\d+\s*\()?([\w-]+)\)?\s*(?:\(\w+\)\s*)?king-?\s?makers?", flat)
    if m:
        n_k = to_int(m.group(1))
    if n_k is None and find(r"(?:sole|only)\s+king-?\s?maker|is\s+the\s+king-?\s?maker\b", flat):
        n_k = 1
    if n_k is None:
        m = find(r"persons\s+entitled\s+to\s+select.{0,60}?shall\s+be\s+(\w+)", flat)
        if m:
            n_k = to_int(m.group(1))
    kb = block(p_km, 20)
    k_titles = [x for x in items(kb) if not re.search(r"\b(shall|the\s+method|candidate)\b", x)]
    if n_k is None and k_titles:
        n_k = len(k_titles)
        flags.append("n_kingmakers_counted")
    if n_k is None:
        if not find(r"king-?\s?maker", flat):
            flags.append("no_kingmakers_clause")
        elif find(r"shall\s+be\s+(?:the\s+)?king-?\s?makers", flat):
            flags.append("n_kingmakers_described_not_counted")
        else:
            flags.append("n_kingmakers")
    r["n_kingmakers"] = "" if n_k is None else n_k
    r["kingmaker_titles"] = "; ".join(k_titles[:40])
    if n_k and k_titles and len(k_titles) != n_k and "n_kingmakers_counted" not in flags:
        flags.append("kingmaker_titles")

    # ---- method ---------------------------------------------------------------------------
    mb = squash(seg[p_meth.start():p_meth.start() + 1200]) if p_meth else flat
    if find(r"majority\s+(?:of\s+)?vote|majority\s+of\s+(?:the\s+)?king|voting|by\s+vote", mb):
        method = "vote"
    elif find(r"unanim|consensus|general\s+agreement", mb):
        method = "consensus"
    elif find(r"select|appoint|nominat|choose", mb):
        method = "selection"
    else:
        method = ""
        flags.append("method")
    if find(r"\bIfa\b|oracle", flat):
        method += "+oracle"
    r["method"] = method

    # ---- dates ----------------------------------------------------------------------------
    m_made = find(r"(?:signed|\bmade|dated)\b.{0,260}?this\s+(.{5,60}?\d{4})", flat)
    m_app = find(r"Approved\b.{0,80}?this\s+(.{5,60}?\d{4})", flat)
    m_reg = find(r"Regist\w+\s+this\s+(.{5,60}?\d{4})", flat)
    i_app = m_app.start() if m_app else (m_reg.start() if m_reg else len(flat))
    i_made = max(flat.rfind("Made ", 0, i_app), flat.rfind("MADE ", 0, i_app), flat.rfind("M \\de", 0, i_app))
    made_txt = flat[i_made:i_app] if i_made >= 0 else ""
    r["declaration_date"] = parse_date(made_txt.split(" this ")[-1]) if " this " in made_txt else ""
    if not r["declaration_date"]:
        m = find(r"\bon\s+(\d{1,2})\w{0,2}\s+day\s+of\s+([A-Za-z]+),?\s+(\d{4})", made_txt)
        r["declaration_date"] = parse_date(f"{m.group(1)} day of {m.group(2)}, {m.group(3)}") if m else ""
    r["approval_date"] = parse_date(m_app.group(1)) if m_app else ""
    r["registration_date"] = parse_date(m_reg.group(1)) if m_reg else ""
    for k in ("declaration_date", "registration_date"):
        if not r[k]:
            flags.append(k)

    # ---- OCR heuristic ----------------------------------------------------------------------
    toks = re.findall(r"\S+", flat)
    good = sum(bool(re.fullmatch(r"[\(\[]?[A-Za-z][A-Za-z'’-]*[\)\].,;:]*|\d+[.,)]*|\([ivx\d]+\)", t)) for t in toks)
    r["ocr_confidence"] = round(good / max(len(toks), 1), 3)
    r["parse_flags"] = "; ".join(flags)
    return r


FIELDS = ["stool_id", "stool_title", "town", "title_raw", "division_1957", "present_state", "present_lga",
          "competent_council", "n_ruling_houses", "house_names", "rotation_specified", "rotation_order",
          "present_house_at_declaration", "next_house_named", "next_house", "rotation_unit",
          "n_kingmakers", "kingmaker_titles", "eligibility_rules", "method", "declaration_date",
          "approval_date", "registration_date", "amended_declaration", "section", "volume", "page",
          "ocr_confidence", "parse_flags"]


def main():
    SEG.mkdir(parents=True, exist_ok=True)
    for old in SEG.glob("*.txt"):
        old.unlink()
    rows = []
    for key, (division, state) in DIVISIONS.items():
        text = (RAW / f"wscd_{key}.txt").read_text(errors="replace")
        page_starts = [0] + [m.end() for m in re.finditer("\f", text)]
        starts = [m.start() for m in HEADER.finditer(text)]
        # an entry whose header the OCR mangled is glued to the one before it: split after each
        # "Registered this ..." line at the next mostly-upper-case line
        extra = []
        for i, s0 in enumerate(starts):
            e0 = starts[i + 1] if i + 1 < len(starts) else len(text)
            regs = list(REGISTERED.finditer(text, s0, e0))
            for rg in regs[:-1]:
                for ln in re.finditer(r"^.*$", text[rg.end():min(rg.end() + 900, e0)], re.M):
                    t = ln.group(0).strip()
                    if ln.start() > 0 and len(t) >= 15 and sum(c.isupper() for c in t) > 0.6 * sum(c.isalpha() for c in t) and "PERMANENT" not in t.upper():
                        extra.append(rg.end() + ln.start())
                        break
        starts = sorted(set(starts + extra))
        for i, s in enumerate(starts):
            e = starts[i + 1] if i + 1 < len(starts) else len(text)
            seg = text[s:e].replace("\f", "\n")
            row = parse_entry(seg)
            n_reg = len(REGISTERED.findall(seg))
            if n_reg > 1:
                row["parse_flags"] = "; ".join(filter(None, [row["parse_flags"], f"segment_holds_{n_reg}_registrations"]))
            row.update(stool_id=f"{key}_{i + 1:03d}", division_1957=division, present_state=state,
                       present_lga="", volume=VOLUME.format(division),
                       page=sum(1 for p in page_starts if p <= s + len(seg) - len(seg.lstrip())))
            (SEG / f"{row['stool_id']}.txt").write_text(seg)
            rows.append(row)
    with open(BUILT / "declarations.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} declarations written")
    from collections import Counter
    c = Counter(fl.split("_holds")[0] for r in rows for fl in r["parse_flags"].split("; ") if fl)
    for k, v in c.most_common():
        print(f"  flag {k:28s} {v}")
    print("  by division:", dict(Counter(r["division_1957"] for r in rows)))


if __name__ == "__main__":
    main()
