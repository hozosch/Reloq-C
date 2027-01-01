"""Generate character features for the ReLoq input alphabets.

The spelling is a Western byte in the language's symbol inventory. Use
Unicode for case and vowel decomposition. Translate the result to the
field names and indices of the consuming grammar only at the end.
"""

from unicodedata import normalize

LANGUAGES = {
    "dede61": "de", "engb61": "en", "enus61": "en",
    "eses61": "es", "esmx61": "es", "fifi": "fi",
    "frca61": "fr", "frfr61": "fr", "itit61": "it", "jajp61": "ja",
    "kokr61": "ko", "ptbr": "pt", "zhcn61": "zh", "zhtw61": "zh",
}
VOWELS = "aeiou"
GRAVE, ACUTE, CIRCUMFLEX, DIAERESIS = "\u0300", "\u0301", "\u0302", "\u0308"


def accent(lang, char, base, mark):
    vowel = base in VOWELS
    if lang == "es":
        return "yes" if vowel and mark == ACUTE else "~yes"
    if lang == "it":
        stressed = (vowel and mark == GRAVE) or (base in "eo" and mark == ACUTE)
        return "yes" if stressed else "~yes"
    if lang == "pt":
        if vowel and mark == ACUTE:
            return "acute"
        if base in "aeo" and mark == CIRCUMFLEX:
            return "circ"
        return "none"
    # Both French grammars treat capital U with acute as unmarked.
    if lang == "fr" and vowel and char != "Ú":
        return {GRAVE: "grave", ACUTE: "acute", CIRCUMFLEX: "circ",
                DIAERESIS: "trema"}.get(mark, "undefined")
    return "undefined"


def classify(lang, raw):
    # The grammar alphabet has a multi-character gap marker. Two C1
    # positions lack a Unicode mapping, but one still separates words.
    char = raw.encode("latin1").decode("cp1252", "replace") if len(raw) == 1 else "\0"
    lower = char.lower()
    decomposed = normalize("NFD", lower)
    base, mark = decomposed[0], decomposed[1:]
    case = group = letter = jamo = "undefined"
    asian = lang in ("ja", "ko", "zh")
    if "0" <= char <= "9":
        group = "digit"
    elif char in "¼½¾":
        group = "fraction"
    elif char in ".,:;?!":
        group = "punct"
    elif char == "'":
        group = "letter"
    elif char in '-() _]}+/=&\\>"…”–—™\u00ad®' or (not asian and raw in ("\x9d", "\xa0")):
        group = "eow_dlmtr"
    elif lang == "zh" and char in "#*@$%^":
        group = "symbol"
    elif lower == "þ":
        if asian or lang in ("en", "fi"):
            case = "upper" if char.isupper() else "lower"
    elif "a" <= base <= "z" or lower in "æœøðß":
        case = "upper" if char.isupper() else "lower"
        group = "letter"
        if lower == "y" and lang != "fi":
            letter = "glid"
        elif lang == "pt" and lower in "ùü":
            letter = "con"
        elif base in VOWELS or base == "y" or lower in "æœø":
            letter = "vow"
        elif lower != "ß" or not (asian or lang == "fi"):
            letter = "con"
        if lang == "ko" and char.isascii():
            if lower in VOWELS:
                jamo = "nucleus"
            elif char in "wy":
                jamo = "glide"
            else:
                jamo = "coda" if char.isupper() else "onset"

    # A phone symbol is case sensitive. Japanese also accepts uppercase
    # vowel letters for its five vowel phones. Punctuation never spells a phone.
    phone = lower if lang == "ja" and lower in VOWELS else char
    return {"letcase": case, "character_type": group, "letter_type": letter,
            "accent": accent(lang, char, base, mark), "jamo_type": jamo,
            "phon_form": phone if group == "letter" else "GAP"}


def records(tag, entry):
    fields = {f["name"]: f for f in entry["field"]}
    width = fields["name"]["read"]
    columns = sorted((f for f in entry["field"] if f["read"] < width),
                     key=lambda f: f["read"])
    if [f["read"] for f in columns] != list(range(width)):
        raise ValueError(f"{tag}: invalid input feature layout")
    for raw in fields["name"]["values"]:
        features = classify(LANGUAGES[tag], raw)
        row = bytearray()
        for field in columns:
            name, values = field["name"], field["values"]
            value = features[name]
            if name == "phon_form" and value not in values:
                value = "GAP"
            row.append(values.index(value))
        yield bytes(row)


def classes(tag, entry):
    """One index per spelling. Each distinct feature record occurs once."""
    ids = {}
    indices = bytes(ids.setdefault(row, len(ids)) for row in records(tag, entry))
    return indices, b"".join(ids)
