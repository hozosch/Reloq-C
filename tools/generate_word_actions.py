"""Build the native word selectors from reviewable spellings.

The grammar still interprets the returned branch numbers. See
data/word-actions/README.md for the origins of the word choices.
"""
import argparse
from pathlib import Path
import re

from generate_cjk_characters import spell

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/word-actions"
OUTPUT = ROOT / "vendor/openevv61/src/reloq61_word_actions.inc"

# Keep request numbers stable for existing grammar callers. Empty names
# belong to spelling or to one of the families constructed below.
ENGLISH = (
    "noun_heads", "noun_tails", "grammar", "grammar_context", "homograph_roots",
    "homographs", "compounds", "prefixes", None, None, "suffixes", "names",
    "places", "roots_a", "roots_d", "roots_i", "roots_p", "roots_s",
    "roots_other", "abbreviations", None, "tokens", None, "words",
)
KOREAN = (
    None, None, None, "modals", "keep_l_before_y", "insert_l", "keep_n_before_y",
    "insert_n", "lateral", None, "keep_coda", None, "tense_consonant",
    None, None, "bound_nouns", "roots", "words", "names", "places",
)


def english_forms():
    for value, prefix in enumerate(("a", "be", "circum", "em", "en"), 1):
        yield 8, prefix, value
    for value, suffix in enumerate(("d", "ll", "re", "ve"), 1):
        yield 9, "'" + suffix, value
    # The full form continues unchanged. Short forms select expansion
    # branches in calendar order, skipping May, which is already complete.
    months = ("January February March April May June July August "
              "September October November December")
    branch = 1
    for month in months.split():
        yield 22, month, 1
        if len(month) > 3:
            branch += 1
            yield 22, month[:3], branch
            if month == "September":
                yield 22, month[:4], branch


def korean_forms():
    for form in ("다", "다가"):
        yield 1, form, 1
    for form in ("만", "선", "도", "야지만"):
        yield 1, form, 2
    for prefix in ("", "서"):
        for suffix in ("야", "야만", "야만이"):
            yield 1, prefix + suffix, 2
    for suffix in ("", "의", "거나", "만", "만이", "나", "는", "부터", "부터는",
                   "부터도", "라도", "도", "든", "든지", "든가"):
        yield 1, "서" + suffix, 2
    yield 1, "라", 3
    yield 1, "야지", 4
    for branch, form in enumerate(("겠", "었", "았", "시", "셨", "@SS", "오"), 1):
        yield 2, form, branch

    yield 9, "곧이", 1
    yield 9, "맏형", 2
    yield 11, "넓", 2
    yield 11, "밟", 1
    for base, branch in (("의", 1), ("관", 1), ("대", 1), ("위", 2), ("인", 3)):
        for ending in ("하", "해"):
            yield 13, base + ending, branch
    for form in ("따라", "따르"):
        yield 13, form, 1
    yield 13, "달리", 4
    yield 13, "함께", 5

    # Phrase boundaries depend on the kind of time expression.
    for day in "월화수목금토일":
        yield 14, day + "요일", 7
    for part in "전후":
        yield 14, "오" + part, 9
    groups = {
        1: "가운데 녘 등 무렵 뿐 양 채 척 체 한", 2: "년 월 일", 3: "시 분 초",
        4: "봄 여름 가을 겨울", 8: "새벽 아침 점심 저녁", 10: "이래 이후",
        11: "이상", 12: "자정 정오", 13: "주말", 14: "하루", 15: "뒤",
        16: "때", 17: "밤", 18: "전 중 후", 19: "경", 20: "말", 21: "동안",
        22: "대신", 23: "물론 반면 불구 한편", 24: "결과", 25: "경우", 26: "상 차",
    }
    for branch, forms in groups.items():
        for form in forms.split():
            yield 14, form, branch


# Names correspond to grammar requests. Leave holes for dedicated character,
# numeral and generated cases. An accent or stem variant in a regional file
# must never leak to its counterpart.
SLOTS = {
    "english": ENGLISH, "korean": KOREAN,
    "american": (None,) * 24 + ("roots",),
    "british": (None,) * 24 + ("roots_a", "roots_b", "stress"),
    "german": ("grammar", "particles", "prefixes", "inflections", "suffixes",
               "compounds", "roots", "homograph_roots", None, None, "abbreviations",
               "compound_abbreviations", None, "tokens", "words"),
    "spanish": ("function_words", "abbreviations", None, "tokens", "words", "grammar"),
    "french": ("grammar", "grammar_context", "abbreviations", None, "tokens",
               "words", "roots", None, "homograph_roots"),
    "france": (None,) * 7 + ("homographs", None, "names"),
    "quebec": (None,) * 7 + ("homographs", None, "names", "regional_roots", "regional_words"),
    "finnish": ("grammar", "compounds", "roots", "abbreviations", None, "tokens"),
    "italian": ("function_words", "roots", "proclitics", "prefixes", None, None,
                "homograph_stress", "abbreviations", None, "tokens", "words",
                "homograph_e", "homograph_o"),
    "portuguese": ("grammar", "roots", "suffixes", None, "abbreviations", "tokens", "words"),
    "mandarin": ("abbreviations", None, "tokens", "words"),
}


def german_forms():
    # Boundaries count letters. The grammar uses distinct branches even
    # when the head is the same.
    for branch, tail in enumerate(("arkt", "arktik", "arktika", "arktis"), 1):
        yield 8, "ant|" + tail, branch
    yield 8, "und|achtz", 5
    yield 8, "und|einhalb", 6
    yield 9, "nach|barn", 1

    # Short Roman numeral tokens with their own reading. Single letters
    # and combinations outside these ranges have other grammar rules.
    units = ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")
    tens = ("", "X", "XX", "XXX", "XL", "L", "LX", "LXX", "LXXX", "XC")
    numbers = [*range(2, 5), *range(6, 10), *range(11, 20), 20, 30, 40, 60, 70, 80, 90]
    for branch, n in enumerate(numbers, 32):
        numeral = tens[n // 10] + units[n % 10]
        yield 13, numeral, branch
        yield 13, numeral.lower(), branch


def spanish_forms():
    # Future and conditional endings select separate singular and plural
    # branches. The exceptional haber stem is also shared by the two tenses.
    for stem, future, conditional, plural in (
        ("ir", 15, 16, 18), ("ser", 24, 25, 27),
        ("estar", 33, 34, 36), ("habr", 43, 44, 45),
    ):
        for branch, endings in ((future, ("é", "ás", "á")), (plural, ("emos", "éis", "án")),
                                (conditional, ("ía", "ías")), (plural + 1, ("íamos", "íais", "ían"))):
            for ending in endings:
                yield 5, stem + ending, branch
    for stem, singular, plural in (("estuv", 35, 38), ("hub", 47, 48)):
        for ending in ("iera", "ieras"):
            yield 5, stem + ending, singular
        for ending in ("iéramos", "ierais", "ieran"):
            yield 5, stem + ending, plural


def italian_forms():
    # Single and paired unstressed object pronouns. Each group has its
    # own branch order in the existing pronunciation grammar.
    for branch, form in enumerate(("lo", "la", "li", "le", "ne"), 1):
        yield 4, form, branch
    for first, pronoun, prefix, endings in (
        (6, "mi", "me", "la lo le li ne"),
        (12, "ti", "te", "la lo li le ne"),
        (18, "si", "se", "la lo li le ne"),
        (24, "ci", "ce", "la lo le li ne"),
        (30, "vi", "ve", "lo la le li ne"),
        (36, "gli", "glie", "la lo le li ne"),
    ):
        yield 4, pronoun, first
        for branch, suffix in enumerate(endings.split(), first + 1):
            yield 4, prefix + suffix, branch


def portuguese_forms():
    for branch, ending in enumerate(("a", "as", "o", "os"), 12):
        yield 5, "Ex.m" + ending, branch
    for title in ("n", "N"):
        for symbol in ("º", "°"):
            yield 5, title + symbol, 22


FORMS = {
    "english": english_forms, "korean": korean_forms, "german": german_forms,
    "spanish": spanish_forms, "italian": italian_forms, "portuguese": portuguese_forms,
}


def parse(path, slots):
    seen = set()
    name = None
    for line_no, row in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not row or row.startswith("#"):
            continue
        if row.startswith("[") and row.endswith("]"):
            name = row[1:-1]
            if name in seen or name not in slots:
                raise ValueError(f"{path}:{line_no}: unknown or repeated section {name}")
            seen.add(name)
            slot = slots.index(name)
            continue
        if not name or row.count("\t") != 1:
            raise ValueError(f"{path}:{line_no}: expected a section and two fields")
        selector, field = row.split("\t")
        terms = field.split()
        if name == "compounds":
            if not selector.isalpha() or not terms:
                raise ValueError(f"Bad compound head: {row}")
            for tail in terms:
                if "|" in tail:
                    raise ValueError(f"Bad compound tail: {row}")
                yield slot, selector + "|" + tail, 1
            continue
        suffix = ""
        if slots is KOREAN and terms and terms[0].startswith("+"):
            suffix = terms.pop(0)[1:]
            if not re.fullmatch("[가-힣]+", suffix):
                raise ValueError(f"Bad suffix: {row}")
        if not terms or not selector.isdecimal():
            raise ValueError(f"Bad word group: {row}")
        for term in terms:
            yield slot, term + suffix, int(selector)
    if seen != set(slots) - {None}:
        raise ValueError(f"Missing sections in {path}")


def korean_key(word):
    if re.fullmatch("@[A-Za-z]+", word):
        return word[1:]  # incomplete root or a Latin borrowing
    if not re.fullmatch("ㄹ?[가-힣]+", word):
        raise ValueError(f"Expected Hangul: {word}")
    return "L" + spell(word[1:]) if word.startswith("ㄹ") else spell(word)


# A selector fits in one unsigned 16-bit value. The low ten bits are
# the grammar branch. The other six hold an optional left boundary.
def families(lang):
    slots = SLOTS[lang]
    groups = [{} for _ in slots]
    rule = FORMS.get(lang)
    for rows in (rule() if rule else (), parse(DATA / (lang + ".tsv"), slots)):
        for slot, term, branch in rows:
            left, mark, right = term.partition("|")
            split = len(left) if mark else 0
            if mark and (not left or not right or "|" in right):
                raise ValueError(f"Invalid boundary in {term}")
            text = korean_key(term) if lang == "korean" else left + right
            key = text.encode("cp1252")
            if (not 0 < len(key) <= 23 or any(c < 33 or 127 <= c < 160 for c in key)
                    or key in groups[slot] or not 1 <= branch < 1024):
                raise ValueError(f"Duplicate or invalid {lang} {slot}: {term}, {branch}")
            groups[slot][key] = branch | (split << 10)
    return groups


def numbers(name, kind, values):
    rows = [",".join(map(str, values[i:i+20])) + "," for i in range(0, len(values), 20)]
    return [f"static const {kind} {name}[] = {{", *rows, "};"]


def generate():
    lines = ["/* Generated by tools/generate_word_actions.py. See data/word-actions/README.md. */"]
    for lang in SLOTS:
        words, offsets, pairs, ranges = bytearray(), {}, [], [0]
        for group in families(lang):
            for key, branch in sorted(group.items()):
                if key not in offsets:
                    offsets[key] = len(words)
                    words.extend(key + b"\0")
                pairs.extend((offsets[key], branch))
            ranges.append(len(pairs) // 2)
        if len(words) > 65536 or ranges[-1] > 65535:
            raise ValueError(f"Too many {lang} words")
        lines.extend(numbers(lang + "_action_words", "uint8_t", words))
        lines.extend(numbers(lang + "_action_pairs", "uint16_t", pairs))
        lines.extend(numbers(lang + "_action_ranges", "uint16_t", ranges))
        print(f"{lang}: {ranges[-1]} choices, {len(offsets)} distinct keys")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = generate().encode("ascii")
    if args.check:
        if OUTPUT.read_bytes() != content:
            raise SystemExit(f"Regenerate {OUTPUT}")
    else:
        OUTPUT.write_bytes(content)
