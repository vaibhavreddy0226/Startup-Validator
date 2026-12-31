"""Offline understanding of spoken or typed numbers in English, Hindi and Telugu."""
import re
import unicodedata

_DIGITS = {ord(c): str(unicodedata.digit(c)) for c in "०१२३४५६७८९౦౧౨౩౪౫౬౭౮౯"}

_EN = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_HI = "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस".split()
_TE = "సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు పద్నాలుగు పదిహేను పదహారు పదిహేడు పద్దెనిమిది పంతొమ్మిది".split()
_TENS = {
    20: ["twenty", "बीस", "ఇరవై"], 25: ["पच्चीस"], 30: ["thirty", "तीस", "ముప్పై"],
    35: ["पैंतीस"], 40: ["forty", "चालीस", "నలభై"], 45: ["पैंतालीस"],
    50: ["fifty", "पचास", "యాభై", "ఏభై"], 60: ["sixty", "साठ", "అరవై"],
    70: ["seventy", "सत्तर", "డెబ్బై"], 75: ["पचहत्तर"], 80: ["eighty", "अस्सी", "ఎనభై"],
    90: ["ninety", "नब्बे", "తొంభై"],
}
_MULT = {
    "hundred": 100, "सौ": 100, "వంద": 100, "వందలు": 100, "నూరు": 100,
    "thousand": 1000, "k": 1000, "हज़ार": 1000, "हजार": 1000, "వేయి": 1000, "వేలు": 1000, "వెయ్యి": 1000, "వేల": 1000,
    "lakh": 100000, "lakhs": 100000, "lac": 100000, "लाख": 100000, "లక్ష": 100000, "లక్షలు": 100000, "లక్షల": 100000,
    "crore": 10000000, "करोड़": 10000000, "కోటి": 10000000, "కోట్లు": 10000000,
}
# Hindi 0-99 are irregular, so they are listed in order.
_HI_ALL = """शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस
बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस
चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ
साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी
अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानबे बानबे तिरानबे चौरानबे पचानबे छियानबे सत्तानबे अट्ठानबे निन्यानबे""".split()
_WORDS = {word: value for value, word in enumerate(_HI_ALL)}
_WORDS.update({"डेढ़": 1.5, "ढाई": 2.5})
for table in (_EN, _HI, _TE):
    for value, word in enumerate(table):
        _WORDS[word] = value
_WORDS.update({"पांच": 5, "छः": 6, "ఒక": 1})
for value, words in _TENS.items():
    for word in words:
        _WORDS[word] = value
_NONE = {"nothing", "none", "no", "nobody", "कुछ नहीं", "कोई नहीं", "नहीं", "ఏమీ లేదు", "ఎవరూ లేరు", "లేదు"}


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s)


_WORDS = {_norm(k): v for k, v in _WORDS.items()}
_MULT = {_norm(k): v for k, v in _MULT.items()}


def parse_number(text: str):
    """Return the first number found in the text, or None."""
    t = _norm(text).translate(_DIGITS).lower().strip()
    if t.strip(" .!।") in _NONE:
        return 0
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    tokens = re.findall(r"\d+(?:\.\d+)?|[^\s\d.,!?।₹/\-]+", t)
    groups = []  # [value, is_strong]; strong = contains digits or a multiplier
    total, current, started, strong = 0.0, 0.0, False, False

    def close():
        nonlocal total, current, started, strong
        if started:
            groups.append((total + current, strong))
        total, current, started, strong = 0.0, 0.0, False, False

    for tok in tokens:
        if re.fullmatch(r"\d+(?:\.\d+)?", tok):
            if started and current:
                close()
            current, started, strong = float(tok), True, True
        elif tok in _MULT and (started or tok != "k"):
            m = _MULT[tok]
            current = (current or 1) * m
            if m >= 1000:
                total, current = total + current, 0.0
            started = strong = True
        elif tok in _WORDS:
            current, started = current + _WORDS[tok], True
        elif tok != "and":
            close()
    close()
    if not groups:
        return None
    # digits or multipliers win; among plain words the largest wins ('one plate seventy')
    value = next((v for v, s in groups if s), max(v for v, _ in groups))
    return int(value) if value == int(value) else value


_EXPENSE = [_norm(w) for w in ("spent", "spend", "expense", "paid", "bought", "खर्च", "खरीद", "दिए", "ఖర్చు", "కొన్నాను", "కొన్నా", "కట్టాను", "kharch", "kharchu")]


def parse_entry(text: str):
    """'sold 12' / '300 खर्च' -> {'kind': 'sale'|'expense', 'value': n}."""
    value = parse_number(text)
    if value is None or value <= 0:
        return None
    low = _norm(text).lower()
    kind = "expense" if any(w in low for w in _EXPENSE) else "sale"
    return {"kind": kind, "value": value}


def redact(text: str) -> str:
    """Strip Aadhaar, PAN, phone and email before anything leaves the server."""
    t = text.translate(_DIGITS)
    t = re.sub(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b", "[PAN removed]", t)
    t = re.sub(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "[Aadhaar removed]", t)
    t = re.sub(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)", "[phone removed]", t)
    return re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email removed]", t)
