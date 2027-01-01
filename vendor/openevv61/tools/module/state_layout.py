"""ReLoq 6.1 adapter storage, relative to the end of delta_state.

The native rules still address fields by offset and by ordinal within a
type. Those are ABI requirements from the previous adapters. The layout
builder is shared across languages, with different record widths and
language-specific extensions. See docs/ISSUE81-PROVENANCE.md.
"""
import argparse
from collections import Counter
from pathlib import Path

PROVIDER = Path(__file__).resolve().parents[2]
HEADER = PROVIDER / "src/eci/bridge/reloq61_state_layout.h"
PROFILES = {
    "dede61": "german", "enus61": "american", "engb61": "british",
    "eses61": "spanish", "esmx61": "spanish", "ptbr": "portuguese",
    "frca61": "french", "frfr61": "french", "itit61": "italian",
    "fifi": "finnish", "jajp61": "japanese", "kokr61": "korean",
    "zhcn61": "mandarin", "zhtw61": "mandarin",
}


def words(n):
    return "word", n


def shorts(n):
    return "short", n


def fixed(n):
    return "fixed", n


def longs(n):
    return "long", n


def record(kind, width):
    return "compound", kind, width


def sections(tag):
    """One description for both the C constructor and offline rule offsets."""
    profile = PROFILES[tag]
    english = profile in ("american", "british")
    east = profile in ("japanese", "mandarin", "korean")
    frames = 45 if english or profile == "french" else 33
    width = {"portuguese": 6, "spanish": 6, "french": 6, "italian": 7,
             "korean": 6, "japanese": 6}.get(profile, 5)
    wide = 6 if profile in ("korean", "mandarin") else 2
    vector = record(5, 14 if profile == "korean" else 12 if east else 10)
    pair = record(2 if profile in ("spanish", "portuguese") else 4,
                  {"spanish": 18, "french": 18, "finnish": 12,
                   "italian": 14, "korean": 22}.get(profile, 16))
    block = record(6, 48)
    byte_field = record(1, width)
    yield "phrase", (
        words(19), shorts(1), words(5), shorts(12), words(10), shorts(26), fixed(6),
        shorts(1), words(3), shorts(2), words(1), shorts(3))
    yield "context", (words(frames), fixed(2))
    yield "buffers", (byte_field, byte_field, byte_field, record(7, wide),
                      record(8, 2), record(0, 6 if east else 2))
    yield "levels", (shorts(42), fixed(11), shorts(5), words(3), shorts(3))
    yield "parameters", (
        byte_field, shorts(18 if east else 16), words(4), shorts(1), words(1),
        shorts(138 if profile in ("german", "french") else 137))
    yield "vectors", (vector, vector, vector)
    yield "scalars", (shorts(40), words(1), shorts(3), fixed(2), shorts(43), longs(1))
    yield "records", (pair, block, pair, fixed(1), shorts(1), byte_field)
    yield "controls", (
        shorts(1), longs(1), shorts(3), words(1), shorts(5), longs(1), shorts(10),
        words(6), shorts(2), fixed(1), shorts(6), fixed(10), shorts(11), fixed(1),
        shorts(84), words(1), fixed(2), words(1), shorts(9), block, block, block,
        shorts(2), words(1), fixed(2), shorts(2), words(4), shorts(1), fixed(1),
        shorts(1), words(1), shorts(15), fixed(3), words(1), shorts(2))
    yield "outputs", (vector, pair, pair)
    yield "scale", (shorts(1), fixed(3), shorts(6), fixed(1))
    if english:
        extension = (shorts(101), words(4 if profile == "british" else 1),
                     shorts(1), fixed(11), shorts(2), words(1), shorts(10))
    elif profile == "german":
        extension = (shorts(81), fixed(12), shorts(11), words(3), shorts(2),
                     record(2, 20), words(1), shorts(9), words(2), record(2, 20), shorts(4))
    elif profile == "french":
        extension = (shorts(81), fixed(11), pair, shorts(2), words(5),
                     shorts(27), words(1), shorts(2))
    elif profile == "italian":
        extension = (shorts(81), fixed(11), shorts(4), words(1), shorts(3),
                     words(1), shorts(9), pair)
    elif profile == "portuguese":
        extension = (shorts(81), fixed(11), shorts(14), words(2), shorts(1))
    elif profile == "finnish":
        extension = (shorts(104), words(5), shorts(2), words(1), fixed(11),
                     shorts(2), words(1), shorts(13))
    elif profile == "mandarin":
        extension = (shorts(81), fixed(11), shorts(3), words(1), shorts(1), record(7, 6),
                     shorts(14), words(1), shorts(10), record(2, 18), byte_field)
    elif profile in ("korean", "japanese", "spanish"):
        start = {"korean": (shorts(82), words(5), shorts(16), record(2, 16),
                            record(2, 16), shorts(17)),
                 "japanese": (shorts(110), words(14)),
                 "spanish": (shorts(86), words(2))}
        extension = start[profile] + (fixed(11), shorts(2), words(1), shorts(9))
    else:
        raise ValueError(profile)
    yield profile, extension


def fields(tag):
    """Yield the declarations understood by the historical offline tools."""
    for _, group in sections(tag):
        for run in group:
            yield ' '.join(map(str, run))


def slots(tag):
    for _, section in sections(tag):
        for kind, size, *extra in section:
            if kind == 'compound':
                yield 'C', (size, extra[0])
            else:
                for _ in range(size):
                    yield kind[0].upper(), None


def dimensions(tag):
    counts = Counter()
    end = 0
    for kind, record_info in slots(tag):
        counts[kind] += 1
        if kind == "C":
            init, width = record_info
            align = 4 if init == 6 else 2
            size = 4 + width + width % 2
        else:
            align = 2 if kind == "S" else 4
            size = 2 * align
        end += -end % align + size
    result = (end, *(counts[k] for k in "WSLFC"))
    if not all(0 < n <= 65535 for n in result) or counts["W"] < 3:
        raise ValueError(f"{tag}: invalid state dimensions {result}")
    return result


def generate():
    lines = ["/* Generated by tools/module/state_layout.py. Offsets exclude the C state header. */"]
    profiles = {profile: tag for tag, profile in PROFILES.items()}
    constructors = {}
    for profile, tag in profiles.items():
        steps = []
        for label, group in sections(tag):
            if group not in constructors:
                name = f"bind_{label}_{len(constructors)}"
                constructors[group] = name
                lines += ["", f"static void {name}(struct reloq61_cursor *s)", "{"]
                for kind, *args in group:
                    values = ", ".join(map(str, args))
                    lines.append(f"    place_{kind}(s, {values});")
                lines.append("}")
            steps.append(f"    {constructors[group]}(s);")
        lines += ["", f"static void layout_{profile}(struct reloq61_cursor *s)", "{",
                  *steps, "}", "", f"const struct reloq61_layout reloq61_{profile}_layout = {{",
                  "    " + ", ".join(map(str, dimensions(tag))) + f", layout_{profile}", "};"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = generate().encode("ascii")
    if args.check:
        if HEADER.read_bytes() != expected:
            raise SystemExit(f"Regenerate {HEADER.name} with {Path(__file__).name}")
    else:
        HEADER.write_bytes(expected)
