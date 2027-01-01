"""Generate the Han mappings and Korean syllable alphabet used before synthesis.

The ordinary build reads only the pinned Unicode projections, the alphabet
below and the reviewed choices. No 2.7.0 input or binary is needed.
"""
import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNICODE = ROOT / "data/unicode"
HANGUL = UNICODE / "kHangul-15.1.txt"
REPERTOIRES = UNICODE / "han-repertoires-15.1.txt"
SIMPLIFIED = UNICODE / "kSimplifiedVariant.txt"
OVERRIDES = ROOT / "data/mandarin/folding.tsv"
OUT = ROOT / "vendor/openevv61/rom/cjk/reloq_cjk_characters.inc"

UNIHAN_READINGS = "9e994009088c3d72e3f7bef8ffa9a0e59b3fb03683865671401d3706b97d339c"
UNIHAN_MAPPINGS = "8879f3a6eb008b2e90b6a48cae89a188ce9f635f4a3756527d917731e6d2f367"
DIGESTS = {
    HANGUL: "68fbd7c80e9466d9387c19e1387d5e8d8fee41f7f69701c5c45b36061425b728",
    REPERTOIRES: "cfa9d28c1bddf6f314aa85df0051e2f3440573d0edeba6a25e52dfd0027f6dab",
    UNICODE / "kTraditionalVariant.txt": "4eca6285d45070548e6e6c06e4b48c3ca6866d4380e8cb980c512f5d1fc71895",
    SIMPLIFIED: "a7f0c9dbbca85cffd90517fa6ea9be97d2e6f811328a59b6b303d58a418ac9be",
}


def pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected data in {path}")
    return data.decode("utf-8").splitlines()


def project(directory):
    readings = pinned(directory / "Unihan_Readings.txt", UNIHAN_READINGS)
    hangul = ["# Unicode 15.1.0, kHangul for U+4E00..U+9FFF. See LICENSE-Unicode.txt."]
    for row in readings:
        if "\tkHangul\t" in row:
            key, _, values = row.split("\t")
            if 0x4e00 <= int(key[2:], 16) <= 0x9fff:
                hangul.append(key + "\t" + values)
    yield HANGUL, "\n".join(hangul) + "\n"

    membership = {}
    properties = {"kBigFive": "B", "kGB0": "G"}
    for row in pinned(directory / "Unihan_OtherMappings.txt", UNIHAN_MAPPINGS):
        if not row.startswith("U+"):
            continue
        key, field, _ = row.split("\t")
        cp = int(key[2:], 16)
        if field in properties and (0x4e00 <= cp <= 0x9fff or 0xf900 <= cp <= 0xfaff):
            membership.setdefault(key, set()).add(properties[field])
    flags = ["# Unicode 15.1.0, B = kBigFive, G = kGB0. See LICENSE-Unicode.txt."]
    flags.extend(k + "\t" + "".join(sorted(v)) for k, v in sorted(membership.items()))
    yield REPERTOIRES, "\n".join(flags) + "\n"


def fields(path):
    for line in pinned(path, DIGESTS[path]):
        if line and not line.startswith("#"):
            key, values = line.split("\t")
            yield chr(int(key[2:], 16)), values


def variants(path):
    by_character = {}
    for row in pinned(path, DIGESTS[path]):
        interval, values = row.split("\t")
        limits = interval.split("..")
        forms = [chr(int(value[2:], 16)) for value in values.split()]
        for cp in range(int(limits[0], 16), int(limits[-1], 16) + 1):
            by_character[chr(cp)] = forms
    return by_character


def mandarin():
    # Keep characters that can already be looked up directly. For a
    # Big5-only form try its simplified spellings in Unihan order.
    # U+25A1 is the lexicon's unavailable-character marker.
    membership = dict(fields(REPERTOIRES))
    gb = {c for c, flags in membership.items() if "G" in flags}
    simplified = variants(SIMPLIFIED)
    result = {c: next((v for v in simplified.get(c, ()) if v in gb), "□")
              for c, flags in membership.items() if flags == "B"}
    seen = set()
    for row in OVERRIDES.read_text(encoding="utf-8").splitlines():
        if row.startswith("#"):
            continue
        c, old, target = row.split("\t")
        if (c in seen or c not in membership or result.get(c, c) != old or
                len(target) != 1 or ord(target) > 0xffff or old == target):
            raise ValueError(f"Invalid or stale exception {row!r}")
        seen.add(c)
        if c == target:
            del result[c]
        else:
            result[c] = target
    return result


# KS X 1001 readings selected to preserve ReLoq's established choices.
# The educational or first reading is ambiguous in these cases. Counters
# and names can also require the unmodified initial (e.g. 년 and 리).
PREFERRED = dict(pair for pair in (
    "不부 咽인 宅댁 年년 暈훈 更경 樂악 泌필 滑활 率솔 理리 瑩형 車차 里리 金김"
).split())


def initial_form(syllable):
    """Apply the South Korean initial-sound rule to an isolated Hanja."""
    offset = ord(syllable) - 0xac00
    if not 0 <= offset < 11172:
        raise ValueError(syllable)
    lead, final = divmod(offset, 588)
    vowel = final // 28
    if lead == 5:  # ㄹ before ya, yeo, ye, yo, yu, i becomes a null onset.
        lead = 11 if vowel in (2, 6, 7, 12, 17, 20) else 2
    elif lead == 2 and vowel in (6, 12, 17, 20):  # ㄴ
        lead = 11
    return chr(0xac00 + lead * 588 + final)


def hanja():
    result = {}
    for c, field in fields(HANGUL):
        choices = [item.split(":") for item in field.split()]
        ks = [(v, source) for v, source in choices if "0" in source]
        if not ks:
            continue
        default = initial_form(next((v for v, source in ks if "E" in source), ks[0][0]))
        if c in PREFERRED:
            value = PREFERRED[c]
            if value == default or not any(value in (v, initial_form(v)) for v, _ in ks):
                raise ValueError(f"Unsupported or redundant Hanja choice for {c}")
            default = value
        result[c] = default
    if not PREFERRED.keys() <= result.keys():
        raise ValueError("Missing Hanja")
    return result


# Tokens understood by the Korean grammar, in Unicode L, V and T order.
ONSETS = "k kk n t tt r m p pp s ss - c cc ch kh th ph h".split()
ONSETS[11] = ""
VOWELS = "a A ya yA E e yE ye o wa wA O yo u wE we wi yu U I i".split()
CODAS = [""] + "K KK KS N NC NH T L LK LM LP LS LTH LPH LH M P PS S SS NG C CH KH TH PH H".split()


def spell(s):
    out = []
    for c in s:
        lead, rest = divmod(ord(c) - 0xac00, 588)
        vowel, coda = divmod(rest, 28)
        out.extend((ONSETS[lead], VOWELS[vowel], CODAS[coda]))
    return "".join(out)


def jamo_names():
    # Modern compatibility consonants U+3131..314E. Derive clusters and
    # doubles from the names of their components. Vowels use the V tokens.
    names = dict(zip("ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ",
                     "기역 니은 디귿 리을 미음 비읍 시옷 이응 지읒 치읓 키읔 티읕 피읖 히읗".split()))
    for double, plain in zip("ㄲㄸㅃㅆㅉ", "ㄱㄷㅂㅅㅈ"):
        names[double] = "쌍" + names[plain]
    for cluster, pair in zip("ㄳㄵㄶㄺㄻㄼㄽㄾㄿㅀㅄ",
                             "ㄱㅅ ㄴㅈ ㄴㅎ ㄹㄱ ㄹㅁ ㄹㅂ ㄹㅅ ㄹㅌ ㄹㅍ ㄹㅎ ㅂㅅ".split()):
        names[cluster] = "".join(names[c] for c in pair)
    return [spell(names[chr(cp)]) for cp in range(0x3131, 0x314f)]


def generate():
    lines = ["/* Generated by tools/generate_cjk_characters.py from Unihan and",
             " * ReLoq compatibility choices. See data/unicode/LICENSE-Unicode.txt. */"]
    for name, entries in (("chinese_variants", mandarin()), ("korean_hanja", hanja())):
        lines.append("static const struct han_mapping " + name + "[]={")
        lines.extend(f"{{{ord(k)},{ord(v)}}}," for k, v in sorted(entries.items()))
        lines.append("};")
    for name, entries in (("onsets", ONSETS), ("vowels", VOWELS), ("codas", CODAS),
                          ("consonants", jamo_names())):
        lines.append("static const char *const korean_" + name + "[]={" +
                     ",".join('"' + s + '"' for s in entries) + "};")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unihan", type=Path, help="directory with the two uncompressed 15.1 files")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    def output(path, text):
        data = text.encode("utf-8")
        if args.check:
            if path.read_bytes() != data:
                raise ValueError(f"Regenerate {path}")
        else:
            path.write_bytes(data)

    if args.unihan:
        for path, text in project(args.unihan):
            output(path, text)
    output(OUT, generate())


if __name__ == "__main__":
    main()
