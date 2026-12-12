"""Text rules for a first coding of ACLED notes about abductions.

These rules are a first pass only. Events that could be large, and every event
where the rules are unsure, are then read (see 01_build_events.py). Where a
note gives no number the count is left missing; nothing is imputed.
"""
import re

UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
         "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
         "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
        "eighty": 80, "ninety": 90}
NUMWORD = r"(?:" + "|".join(list(TENS) + list(UNITS)) + r")"
NUM = (r"(?:\d{1,3}(?:,\d{3})+|\d+|(?:" + "|".join(TENS) + r")[- ](?:" + "|".join(list(UNITS)[:9]) + r")|"
       + NUMWORD + r"(?:\s+hundred)?|a\s+hundred|a\s+dozen|hundred)")
HEDGE = (r"(?:at\s+least|about|around|over|more\s+than|no\s+fewer\s+than|no\s+less\s+than|not\s+less\s+than|nearly|"
         r"approximately|roughly|some|up\s+too?|an\s+estimated|estimated|close\s+to|another|other|additional|all|the)")
VERB = (r"(?:abducted|kidnapped|abducting|kidnapping|abduct|kidnap|seized|took\s+hostage|taken\s+hostage|whisked\s+away|"
        r"took\s+away|carted\s+away|made\s+away\s+with|went\s+away\s+with|taken\s+away|taken\s+captive|took\s+captive|"
        r"carried\s+away|marched\s+away|held\s+hostage|taking\s+away|taking\s+hostage)")
FEM = (r"(?:women|woman|girls?|females?|wives|wife|schoolgirls?|housewives|housewife|mothers?|daughters?|ladies|lady|"
       r"brides?|nuns?|widows?|sisters?|pregnant|bridesmaids?|maidens?)")
MALE = r"(?:men|man|males?|boys?|schoolboys?|husbands?|sons?|brothers?|fathers?|monarchs?|imams?|pastors?|priests?)"
VAGUE = (r"(?:several|many|scores|dozens|numerous|unspecified\s+number|unknown\s+number|undisclosed\s+number|"
         r"unconfirmed\s+number|an?\s+number\s+of|multiple|hundreds|unreported\s+number|yet-to-be|"
         r"yet\s+to\s+be\s+(?:determined|ascertained)|unidentified\s+number)")
SCHOOL = (r"(?:school|student|pupil|teacher|college|universit|polytechnic|seminar(?:y|ian)|islamiyya|islamiyah|tsangaya|"
          r"almajir|boarding|hostel|dormitor|lecturer|principal|academy|undergraduate|corps\s+member|nysc)")


def to_int(s):
    s = s.lower().strip().replace(",", "")
    if s.isdigit():
        return int(s)
    s = re.sub(r"\s+", " ", s)
    if s in ("a hundred", "hundred"):
        return 100
    if s == "a dozen":
        return 12
    m = re.match(r"^(\w+) hundred$", s)
    if m and m.group(1) in UNITS:
        return UNITS[m.group(1)] * 100
    if s in UNITS:
        return UNITS[s]
    if s in TENS:
        return TENS[s]
    m = re.match(r"^(\w+)[- ](\w+)$", s)
    if m and m.group(1) in TENS and m.group(2) in UNITS:
        return TENS[m.group(1)] + UNITS[m.group(2)]
    return None


_after = re.compile(VERB + r"\s+(?:" + HEDGE + r"\s+)*(" + NUM + r")\b(?!\s*(?:million|naira|billion|thousand|km|kilomet|hours|days|weeks|months|years|am\b|pm\b|%))", re.I)
_list = re.compile(r"(?:\s+[a-z'\-]+){0,4}?\s*(?:,|and|plus)\s+(?:" + HEDGE + r"\s+)*(" + NUM + r")\b(?=(?:\s+[a-z'\-]+){0,3})", re.I)
_before = re.compile(r"\b(" + NUM + r")\b(?:\s+(?!and\b|killed\b|died\b|dead\b|wounded\b|injured\b)[a-z'\-]+){0,5}?\s+(?:were|was|are|got|being|been|reportedly|also)\s+(?:reportedly\s+|also\s+|later\s+)?(?:abducted|kidnapped|taken\s+(?:away|hostage|captive)|seized|whisked\s+away)", re.I)
_of = re.compile(r"(?:abduction|kidnap(?:ping)?)\s+of\s+(?:" + HEDGE + r"\s+)*(" + NUM + r")\b(?!\s*(?:million|naira))", re.I)
_single = re.compile(VERB + r"\s+(?:an?|the|one)\s+(?!number|group|unspecified|unknown|undisclosed|yet|few|lot|couple|total|dozen|hundred)", re.I)
_single2 = re.compile(r"\b(?:an?|one)\s+(?:[a-z'\-]+\s+){0,4}(?:was|got)\s+(?:reportedly\s+)?(?:abducted|kidnapped)", re.I)
_femnum = re.compile(r"\b(" + NUM + r")\b\s+(?:[a-z'\-]+\s+){0,2}?" + FEM + r"\b", re.I)
_vague = re.compile(VERB + r"\s+(?:and\s+\w+\s+)?(?:an?\s+)?(?:" + HEDGE + r"\s+)*" + VAGUE + r"\b|\b" + VAGUE + r"\s+(?:[a-z'\-]+\s+){0,4}(?:were|was)\s+(?:abducted|kidnapped|taken)", re.I)
_notact = re.compile(r"(?:rescued?|freed|released?|regained\s+freedom|escaped)\b", re.I)
_antik = re.compile(r"(?:suspected\s+kidnappers?|kidnappers?\b|kidnap\s+suspects?|kidnap\s+kingpin|kidnapping\s+(?:gang|syndicate|ring)|"
                    r"against\s+(?:the\s+)?(?:kidnap|abduction)|over\s+(?:the\s+)?(?:kidnap|abduction|incessant|rising|spate))", re.I)


def code(note):
    """Return dict of rule-based codes for one note."""
    n = re.sub(r"\s+", " ", note or "")
    nums, how = [], []
    for m in _after.finditer(n):
        v = to_int(m.group(1))
        if v is None:
            continue
        tot, pos = v, m.end()
        for _ in range(4):   # "seven women and three men"
            m2 = _list.match(n, pos)
            if not m2:
                break
            v2 = to_int(m2.group(1))
            if v2 is None:
                break
            tot += v2; pos = m2.end()
        nums.append(tot); how.append("after_verb")
    for rx, lab in ((_before, "before_verb"), (_of, "abduction_of")):
        for m in rx.finditer(n):
            v = to_int(m.group(1))
            if v is not None:
                nums.append(v); how.append(lab)
    single = bool(_single.search(n) or _single2.search(n))
    vague = bool(_vague.search(n))
    fem_word = bool(re.search(r"\b" + FEM + r"\b|\b(?:she|her)\b", n, re.I))
    male_word = bool(re.search(r"\b" + MALE + r"\b|\b(?:he|him|his)\b", n, re.I))
    femn = [to_int(m.group(1)) for m in _femnum.finditer(n)]
    femn = [x for x in femn if x is not None]
    out = {
        "r_has_verb": bool(re.search(VERB, n, re.I)),
        "r_n": max(nums) if nums else (1 if single and not vague else None),
        "r_n_all": ";".join(f"{a}:{b}" for a, b in zip(nums, how)),
        "r_n_distinct": len(set(nums)),
        "r_vague": vague,
        "r_single": single,
        "r_fem_word": fem_word,
        "r_male_word": male_word,
        "r_fem_n": sum(femn) if femn else None,
        "r_school": bool(re.search(SCHOOL, n, re.I)),
        "r_release_word": bool(_notact.search(n)),
        "r_antikidnap_word": bool(_antik.search(n)),
        "r_any_num_ge10": any(10 <= (to_int(x) or 0) and not (1990 <= (to_int(x) or 0) <= 2030)
                              for x in re.findall(r"\b(" + NUM + r")\b(?!\s*(?:million|naira|billion|thousand|km|kilomet|hours|days|weeks|months|years|year|January|February|March|April|May|June|July|August|September|October|November|December|LGAs?|communities|villages|am\b|pm\b|%))", n, re.I)),
    }
    return out


def perpetrator(actor1, actor2, inter1, note):
    a = f"{actor1} | {actor2}".lower()
    t = (note or "").lower()
    if re.search(r"boko haram|iswap|islamic state|jas\b|ansaru|lakurawa|jnim|mahmuda", a):
        return "jihadist"
    if re.search(r"fulani", a):
        return "pastoralist_militia"
    if re.search(r"(zamfara|katsina|kaduna|niger|sokoto|kebbi|kano|plateau|kogi|nasarawa|kwara|bauchi|taraba|benue|fct|jigawa|gombe|adamawa|yobe|borno) (communal )?militia", a) or re.search(r"\bbandit", t):
        return "bandit_militia"
    if re.search(r"ipob|esn|biafra|ambazon|unknown gunmen", a):
        return "separatist"
    if re.search(r"cult|black axe|vikings|aiye|eiye|icelander|greenlander|gang", a):
        return "cult_or_gang"
    if re.search(r"pirate|niger delta|mend\b|avengers|sea robbers", a):
        return "delta_militant_or_pirate"
    if re.search(r"unidentified armed group", a):
        return "unidentified"
    if re.search(r"communal militia|ethnic militia|militia", a):
        return "other_militia"
    if re.search(r"military forces|police forces|dss|civilian jtf|vigilante|amotekun|hisbah", a):
        return "state_or_auxiliary_only_named"
    return "other"
