"""Reproducible Unihan choices for lexical Mandarin readings."""
import hashlib
import re

from generate_cjk_characters import SIMPLIFIED, UNIHAN_READINGS, UNICODE, variants
from update_chinese_traditional import pinyin

SECONDARY = UNICODE / "mandarin-secondary-15.1.txt"
SUPPLEMENT = UNICODE / "mandarin-alternatives-15.1.txt"
TRADITIONAL = UNICODE / "kTraditionalVariant.txt"
ALTERNATIVE_SHA = "6edb05bc544a1f6dfe924608cb1b6014f192f453e2b9acea0a82654f3b6fa498"
SECONDARY_SHA = "ff2e262a8feddcd73956514251044fac538cffd77d32edf4ad9c9468e3ffd64c"


def project_alternatives(raw):
    """Normalize the reading properties in priority order, independent of any words."""
    if hashlib.sha256(raw).hexdigest() != UNIHAN_READINGS:
        raise ValueError("Expected the pinned Unicode 15.1 Unihan_Readings.txt")
    fields = ("kMandarin", "kHanyuPinlu", "kHanyuPinyin")
    secondary = ("kTGHZ2013", "kXHC1983")
    entries = {}
    for line in raw.decode("utf-8").splitlines():
        if not line.startswith("U+"):
            continue
        key, field, value = line.split("\t")
        if field not in fields + secondary or not 0x4e00 <= int(key[2:], 16) <= 0x9fff:
            continue
        if field == "kHanyuPinyin" or field in secondary:
            # Each location is followed by a comma-separated pronunciation list.
            values = [s for group in value.split() for s in group.split(":")[1].split(",")]
        elif field == "kHanyuPinlu":
            values = [s.split("(")[0] for s in value.split()]
        else:
            values = value.split()
        entries.setdefault(key, {})[field] = [pinyin(s) for s in values]
    lines = ["# Unicode 15.1.0, additional kMandarin, kHanyuPinlu and kHanyuPinyin "
             "readings in ReLoq spelling. See LICENSE-Unicode.txt."]
    extra = ["# Unicode 15.1.0, secondary Mandarin readings in ReLoq spelling. See LICENSE-Unicode.txt."]
    for key, row in sorted(entries.items()):
        if "kMandarin" not in row:
            continue
        readings = dict.fromkeys(s for field in fields for s in row.get(field, ()))
        # The first reading is already in kMandarin-15.1.txt.
        if len(readings) > 1:
            lines.append(key + "\t" + " ".join(list(readings)[1:]))
        for field in secondary:
            for syllable in row.get(field, ()):
                if syllable not in readings:
                    extra.append(f"{key}\t{field}\t{syllable}")
                    readings[syllable] = None
    return tuple(("\n".join(rows) + "\n").encode("utf-8") for rows in (lines, extra))


class Readings:
    def __init__(self, base):
        text = SUPPLEMENT.read_bytes()
        if hashlib.sha256(text).hexdigest() != ALTERNATIVE_SHA:
            raise ValueError("Unexpected alternative readings")
        self.options = {c: [s] for c, s in base.items()}
        for row in text.decode("utf-8").splitlines():
            if row.startswith("#"):
                continue
            key, values = row.split("\t")
            self.options[chr(int(key[2:], 16))].extend(values.split())

        # A lexical item normally has a citation tone. If the primary
        # reading is neutral, prefer the first attested full tone. Word
        # choices can restore the neutral form, including grammatical suffixes.
        self.default = {c: next((s for s in values if not s.endswith("0")), values[0])
                        for c, values in self.options.items()}
        # Supplementary dictionaries may support a contextual pronunciation
        # without replacing the default, especially for particles such as 们.
        extra = SECONDARY.read_bytes()
        if hashlib.sha256(extra).hexdigest() != SECONDARY_SHA:
            raise ValueError("Unexpected secondary Mandarin readings")
        for row in extra.decode("utf-8").splitlines():
            if row.startswith("#"):
                continue
            key, field, syllable = row.split("\t")
            options = self.options[chr(int(key[2:], 16))]
            if field not in ("kTGHZ2013", "kXHC1983") or syllable in options:
                raise ValueError(f"Invalid secondary reading {row}")
            options.append(syllable)
        # Permit a marked alternative only across a reversible pair.
        simplified = variants(SIMPLIFIED)
        traditional = variants(TRADITIONAL)
        self.pairs = {}
        for c, forms in traditional.items():
            others = set(forms) - {c}
            if len(others) == 1:
                other, = others
                if other in self.options and set(simplified.get(other, ())) - {other} == {c}:
                    self.pairs[c] = other

    def alphabet(self):
        full = {v for values in self.options.values() for v in values}
        return full | {v[:-1] + "0" for v in full}

    def marker(self, c, syllable):
        direct = self.options[c]
        if syllable in direct:
            return "="
        related = self.options.get(self.pairs.get(c), ())
        if syllable in related:
            return "^"
        if syllable.endswith("0") and any(v[:-1] == syllable[:-1] for v in [*direct, *related]):
            return "~"
        return None

    def selection(self, key, reading):
        """Describe only the departures from the default reading."""
        syllables = re.findall(r"[a-z]+[0-5]", reading)
        if (len(syllables) != len(key) or "".join(syllables) != reading or
                not all(c in self.options for c in key)):
            return "!" + reading
        changes = []
        for pos, (c, syllable) in enumerate(zip(key, syllables), 1):
            if self.default[c] == syllable:
                continue
            marker = self.marker(c, syllable)
            if marker is None:
                return "!" + reading
            changes.append(f"{pos}{marker}{syllable}")
        return " ".join(changes)

    def decode(self, key, field):
        """Reject unknown syllables, redundant overrides and stale source labels."""
        if field.startswith("!"):
            value = field[1:]
            if not re.fullmatch(r"[a-z0-5]{1,56}", value) or self.selection(key, value) != field:
                raise ValueError(f"Unnecessary or invalid literal for {key}")
            return value
        try:
            values = [self.default[c] for c in key]
        except KeyError as exc:
            raise ValueError(f"Missing literal for {key}") from exc
        if field:
            for item in field.split():
                match = re.fullmatch(r"([1-8])[=^~]([a-z]{1,6}[0-4])", item)
                if not match or int(match[1]) > len(values):
                    raise ValueError(f"Invalid selection {key} {item}")
                values[int(match[1])-1] = match[2]
            if self.selection(key, "".join(values)) != field:
                raise ValueError(f"Inconsistent source or pronunciation for {key}")
        return values
