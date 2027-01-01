"""Generate immutable word membership tests for ReLoq.

Source files name the grammar requests and spell out their allowed forms.
See data/word-groups/README.md for the origins and limits of these choices.
"""
import argparse
from pathlib import Path
import re

from generate_cjk_characters import spell
from generate_word_actions import numbers

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/word-groups"
OUTPUT = ROOT / "vendor/openevv61/src/reloq61_word_groups.inc"

# Modules with nonempty requests in these files. Mandarin and Japanese
# use separate word rules. Request numbers are local to each grammar.
COUNTS = {
    "dede61": 217, "engb61": 554, "enus61": 547, "eses61": 106,
    "esmx61": 106, "fifi": 109, "frca61": 196, "frfr61": 175,
    "itit61": 153, "kokr61": 52, "ptbr": 91,
}


def english_units(plural):
    # Metric names with UK and US spellings. The two requests accept
    # different prefixes and abbreviations, even in the same dialect.
    for prefix in ("", "centi", "deci", "milli", "deka" if plural else "kilo"):
        for stem in ("met", "lit"):
            if (prefix, stem) in (("deka", "met"), ("kilo", "lit"), ("centi", "lit")):
                continue
            for ending in ("er", "re"):
                yield prefix + stem + ending + ("s" if plural else "")
    if not plural:
        yield "dekaliter"
        yield "dekalitre"
    for unit in ("gram", "dekagram", "second", "millisecond", "nanosecond",
                 "acre", "gallon", "hour", "mile", "minute", "ounce", "quart",
                 "tablespoon", "teaspoon", "week", "year"):
        yield unit + ("s" if plural else "")
    yield from "L Tbs Tbsp cm dkg dkl dl dm doz dozen ft gm h l m mi ml mm ms oz qt s tbs tbsp tsp yr".split()
    if plural:
        yield from "billion days feet hrs hundred inches million min months mph thousand trillion tsps wks yards yds year yrs".split()
    else:
        yield from "hr inch kg kilogram km lb mg milligram msec nsec sec wk yd".split()


def alternatives(group):
    if group in ("domains", "extensions"):
        for word in (("com", "gov", "net", "org") if group == "domains" else ("doc", "syn")):
            yield word
            yield word.upper()
    elif group == "calendar":
        yield from "monday tuesday wednesday thursday friday saturday sunday".split()
        yield from "january february march april may june july august september october november december".split()
    elif group in ("per_unit", "measures"):
        yield from english_units(group == "measures")
    elif group == "italian_metric":
        for prefix, short, units in (("centi", "c", "glm"), ("chilo", "k", "glm"), ("milli", "m", "lm")):
            for unit in units:
                yield prefix + {"g": "grammi", "l": "litri", "m": "metri"}[unit]
                yield short + unit
                if short == "k":
                    yield "K" + unit
    else:
        raise ValueError(f"Unknown form group {group!r}")


def key(term, korean):
    if korean:
        if term.startswith("@"):
            term = term[1:]
        else:
            if not re.fullmatch(r"[가-힣]+(?: [가-힣]+)*", term):
                raise ValueError(f"Invalid Korean term {term!r}")
            term = " ".join(spell(part) for part in term.split(" "))
    value = term.encode("cp1252")
    if (not 0 < len(value) <= 23 or term != term.strip() or
            any(b < 32 or b == 127 for b in value)):
        raise ValueError(f"Invalid group term {term!r}")
    return value


def sections(path):
    header = None
    words = []
    for line, text in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not text or text.startswith("#"):
            continue
        if text.startswith("["):
            if header:
                yield header[0], header[1], words
            match = re.fullmatch(r"\[([a-z0-9. ]+)\]\t(\w+)", text)
            if not match:
                raise ValueError(f"{path}:{line}: invalid request header")
            requests = []
            for part in match[1].split():
                module, slot = part.split(".")
                if module not in COUNTS or not 0 <= int(slot) < COUNTS[module]:
                    raise ValueError(f"{path}:{line}: unexpected request {part}")
                requests.append((module, int(slot)))
            if not requests or (len(requests) > 1 and any(m == "kokr61" for m, _ in requests)):
                raise ValueError(f"{path}:{line}: invalid module list")
            header = requests, match[2]
            words = []
        elif not header:
            raise ValueError(f"{path}:{line}: missing request header")
        elif text.startswith("="):
            words.extend(alternatives(text[1:]))
        else:
            words.extend(text.split("\t"))
    if header:
        yield header[0], header[1], words


def groups():
    catalog = {}
    for path in sorted(DATA.glob("*.tsv")):
        for requests, label, words in sections(path):
            korean = requests[0][0] == "kokr61"
            terms = tuple(sorted(key(w, korean) for w in words))
            if not terms or len(terms) != len(set(terms)):
                raise ValueError(f"{path}: empty or repeated word in {label}")
            for request in requests:
                if request in catalog:
                    raise ValueError(f"{path}: duplicate request {request}")
                catalog[request] = label, terms
    if {m for m, _ in catalog} != set(COUNTS):
        raise ValueError("Incomplete word group coverage")
    return catalog


def spellings(words):
    # Reverse lexical order by suffix puts an extension before each of
    # its suffixes. A shorter word can start inside the stored longer word.
    pool = bytearray()
    offsets = {}
    previous = b""
    for word in sorted(words, key=lambda w: w[::-1], reverse=True):
        if previous.endswith(word):
            offsets[word] = len(pool) - len(word) - 1
        else:
            offsets[word] = len(pool)
            pool.extend(word + b"\0")
        previous = word
    return pool, offsets


def generate():
    data = groups()
    unique = sorted({terms for _, terms in data.values()})
    pool, offsets = spellings({term for terms in unique for term in terms})
    indices = []
    starts = [0, 0]  # zero identifies a request handled by another rule
    identifiers = {}
    for terms in unique:
        identifiers[terms] = len(starts) - 1
        indices.extend(offsets[t] for t in terms)
        starts.append(len(indices))
    if len(unique) > 65535 or max(len(pool), len(indices)) > 2147483647:
        raise ValueError("Word group storage overflow")
    lines = ["/* Generated by tools/generate_word_groups.py. See data/word-groups/README.md. */"]
    lines.extend(numbers("group_text", "uint8_t", pool))
    lines.extend(numbers("group_offsets", "int32_t", indices))
    lines.extend(numbers("group_starts", "int32_t", starts))
    for module, count in COUNTS.items():
        ids = [identifiers[data[module, i][1]] if (module, i) in data else 0 for i in range(count)]
        lines.extend(numbers("groups_" + module, "uint16_t", ids))
    print(f"Word groups: {len(data)} requests, {len(unique)} distinct lists, "
          f"{len(offsets)} spellings, {len(pool)} text bytes")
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

