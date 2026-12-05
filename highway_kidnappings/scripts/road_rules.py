"""
Classification rules for road-related abductions (handoff appendix).

One module so that ACLED (old and refreshed) and Nigeria Watch descriptions are
coded with identical rules. Import `classify_note` or `classify_frame`.

Tiers
  A_named_corridor  notes name the corridor
  B_generic_road    highway / checkpoint / roadblock without a usable name
  C_traveller_only  victims travelling, no road term
  (None)            abduction but not road-related, or excluded

Matching is on the original-case text where capitals identify place names,
and on lower-cased text otherwise.
"""
import re

ABDUCTION_SUB = "Abduction/forced disappearance"
ABDUCTION_EVENT_TYPES = {"Violence against civilians", "Battles",
                         "Explosions/Remote violence"}

# ---------------------------------------------------------------- abduction
ABD_WORD = re.compile(r"\b(abducted|kidnapped)\b", re.I)
RESCUE_VERB = re.compile(r"\b(rescu\w*|releas\w*|freed|free|escap\w*|regain\w* (their )?freedom)\b", re.I)


CLAUSE_BREAK = re.compile(r"[.;,]|\bwhile\b|\bbut\b", re.I)


def has_abduction_word(text):
    """True if 'abducted'/'kidnapped' appears without a rescue, release or
    escape verb in the 80 characters before it *in the same clause*.
    ('rescuing two kidnapped victims' -> False;
     'two escaped, while a woman was abducted' -> True)"""
    for m in ABD_WORD.finditer(text):
        before = text[max(0, m.start() - 80):m.start()]
        # keep only the part of the window after the last clause break
        parts = CLAUSE_BREAK.split(before)
        if not RESCUE_VERB.search(parts[-1]):
            return True
    return False


def is_abduction(sub_event_type, event_type, notes):
    if sub_event_type == ABDUCTION_SUB:
        return True
    if event_type in ABDUCTION_EVENT_TYPES and has_abduction_word(notes):
        return True
    return False


# ---------------------------------------------------------------- tier A
ROAD_WORD = r"(?i:road|highway|expressway|express\s?way|route|axis|by-?pass)"
_NOT_ROAD = r"(?!(?i:road|highway|expressway|express|route|axis|bypass|by-pass)\b)"
# one capitalised token: Kaduna, Jama'a, Birnin, Ochadamu, U/Rogo
TOK = rf"(?:{_NOT_ROAD}[A-Z][\w'’]*(?:/[A-Z][\w'’]*)?)"
NAME = rf"{TOK}(?:\s+{TOK}){{0,3}}"            # up to four words: Talata Mafara
SEP = r"\s*[-–—/]\s*"

# 1. X-Y road (two or more names joined by hyphen / dash / slash)
P_JOINED = re.compile(rf"({NAME}(?:{SEP}{NAME})+)\s+(?:[Tt]runk\s+[A-Z]\s+)?{ROAD_WORD}\b")
# 2. road between X and Y / linking X and Y / from X to Y
P_BETWEEN = re.compile(
    rf"\b{ROAD_WORD}\s+(?:that\s+|which\s+)?(?:between|linking|connecting|links|connects)\s+"
    rf"(?:the\s+)?({NAME})\s+(?:\([^)]{{0,60}}\)\s+)?(?:and|with|to)\s+({NAME})")
P_FROMTO = re.compile(rf"\b{ROAD_WORD}\s+from\s+({NAME})\s+(?:\([^)]{{0,60}}\)\s+)?to\s+({NAME})")
# 3. along/on/at/near (the) X road
P_ALONG = re.compile(rf"\b(?:along|on|at|near|around|by)\s+(?:the\s+)?({NAME})\s+{ROAD_WORD}\b")

ROAD_WORD_RE = re.compile(rf"\s*\b{ROAD_WORD}\b\s*$", re.I)
# capitalised words that are not place names
GENERIC = {"the", "federal", "state", "trunk", "major", "main", "express", "highway",
           "road", "expressway", "local", "government", "area", "lga", "a", "an",
           "this", "that", "same", "old", "new", "east", "west",
           "north", "south", "central", "inner", "outer", "busy", "bypass", "on", "at",
           "along", "near", "in", "of", "and", "unidentified", "armed", "gunmen",
           "bandits", "police", "army", "military", "nigerian", "nigeria", "boko",
           "haram", "iswap", "fulani", "zamfara", "communal", "militia", "jas"}
# leading words that are not part of the name
LEAD_DROP = {"the", "on", "at", "along", "near", "in", "of", "and", "from", "to",
             "around", "by", "busy", "major"}


def _clean_name(s):
    s = s.strip(" ,.;:()[]'\"")
    words = s.split()
    while words and words[0].lower() in LEAD_DROP:
        words = words[1:]
    s = " ".join(words)
    if not s or all(w.lower().strip("'’") in GENERIC for w in s.split()):
        return None
    return s


def _title(s):
    s = re.sub(r"['’]", "", s)                       # Jama'a -> Jamaa (as v1)
    return " ".join(w[:1].upper() + w[1:].lower() if not re.search(r"[/]", w) else w
                    for w in s.split())


def corridor_std(names):
    """Strip road word, title-case, join first and last name alphabetically."""
    names = [_title(n) for n in names if n]
    names = [n for n in names if n]
    if not names:
        return None
    if len(names) == 1:
        return names[0]
    a, b = names[0], names[-1]
    if a == b:
        return a
    return "–".join(sorted([a, b]))


def find_named_corridor(notes):
    """Return (corridor_raw, corridor_std) or (None, None)."""
    # 1. joined names
    for m in P_JOINED.finditer(notes):
        raw = m.group(0)
        parts = [_clean_name(p) for p in re.split(SEP, m.group(1))]
        parts = [p for p in parts if p]
        if parts:  # one surviving name -> single-name corridor
            return raw.strip(), corridor_std(parts)
    # 2. between / linking / from-to
    for pat in (P_BETWEEN, P_FROMTO):
        m = pat.search(notes)
        if m:
            parts = [_clean_name(m.group(1)), _clean_name(m.group(2))]
            parts = [p for p in parts if p]
            if len(parts) == 2:
                return m.group(0).strip(), corridor_std(parts)
    # 3. along X road (single name)
    for m in P_ALONG.finditer(notes):
        name = _clean_name(m.group(1))
        if name:
            raw = (m.group(0).split(None, 1)[1]).strip()
            raw = re.sub(r"^the\s+", "", raw)
            return raw, corridor_std([name])
    return None, None


# ---------------------------------------------------------------- tier B / C
P_GENERIC_ROAD = re.compile(
    r"\b(highway|expressway|express way|federal road|road ?block|"
    r"illegal (vehicle )?check ?points?|(set|setting|sets) up an? (illegal )?(check ?point|road ?block)|"
    r"(mounted|mounting) an? (road ?)?(blockade|check ?point)|(blocked|blocking) the road|"
    r"along (the|a) road|on (the|a) road)\b")
P_TRAVELLER = re.compile(
    r"\b(travell?ers?|travell?ing|commuters?|passengers?|motorists?|drivers?|bus(es)?|"
    r"commercial vehicles?|vehicles?|convoy|in transit|on (his|her|their) way|"
    r"returning (from|to|home)|en ?route|while driving|intercepted|waylaid|ambush\w*)\b")

# ---------------------------------------------------------------- exclusions
P_FROM_HOME = re.compile(
    r"\b(abducted|kidnapped)\b[^.]{0,60}?\bfrom (his|her|their|the|its) "
    r"(own )?(home|homes|residence|house|houses|farm|farms|shop|palace)\b")
P_EXCL_MISC = re.compile(r"rescue operation|abandoned[^.]{0,80}abductees|hideout along")
P_ABD_ANY = re.compile(r"\b(abduct\w*|kidnap\w*)\b")
# a follow-up (rescue, release, killing, ransom, clash) is what the bracket refers to
P_FOLLOWUP = re.compile(r"\b(rescu\w*|releas\w*|freed|escap\w*|killed|kill|found|ransom|clash\w*|"
                        r"invaded|regain\w*|died)\b")


def abduction_coded_separately(low):
    """The abduction itself is coded as another event: the sentence holding
    'coded separately' mentions the abduction and no follow-up action."""
    for sent in re.split(r"(?<=[.;])\s+", low):
        if "coded separately" in sent and P_ABD_ANY.search(sent) and not P_FOLLOWUP.search(sent):
            return True
    return False


def classify_note(notes, abduction_subtype=False):
    """Tier, corridor and flags for one abduction note. Abduction status is
    decided separately (is_abduction). If the event is itself coded as an
    abduction, 'coded separately' cannot refer to the abduction."""
    notes = notes or ""
    low = notes.lower()
    trav = bool(P_TRAVELLER.search(low))
    out = {"tier": None, "corridor_raw": None, "corridor_std": None,
           "traveller": trav, "exclusion": None}

    if P_FROM_HOME.search(low) and not trav:
        out["exclusion"] = "from_home_no_traveller"
    elif P_EXCL_MISC.search(low):
        out["exclusion"] = "rescue_or_hideout"
    elif not abduction_subtype and abduction_coded_separately(low):
        out["exclusion"] = "abduction_coded_separately"
    if out["exclusion"]:
        return out

    raw, std = find_named_corridor(notes)
    if raw:
        out.update(tier="A_named_corridor", corridor_raw=raw, corridor_std=std)
    elif P_GENERIC_ROAD.search(low):
        out["tier"] = "B_generic_road"
    elif trav:
        out["tier"] = "C_traveller_only"
    return out


def classify_frame(df, notes_col="notes", sub_col="sub_event_type", type_col="event_type",
                   abduction=None):
    """Add is_abduction, tier, corridor_raw, corridor_std, traveller, exclusion.
    If `abduction` is a boolean Series it overrides the ACLED abduction rule
    (used for Nigeria Watch, which has no event types)."""
    import pandas as pd
    d = df.copy()
    notes = d[notes_col].fillna("").astype(str)
    if abduction is None:
        d["is_abduction"] = [is_abduction(s, t, n) for s, t, n in
                             zip(d[sub_col], d[type_col], notes)]
    else:
        d["is_abduction"] = abduction.values
    subs = d[sub_col] if sub_col in d else pd.Series([None] * len(d), index=d.index)
    res = [classify_note(n, s == ABDUCTION_SUB) if a else
           {"tier": None, "corridor_raw": None, "corridor_std": None,
            "traveller": None, "exclusion": None}
           for n, a, s in zip(notes, d["is_abduction"], subs)]
    res = pd.DataFrame(res, index=d.index)
    for c in res.columns:
        d[c] = res[c]
    return d
