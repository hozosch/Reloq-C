"""Verify native branch selection and letter positions through both ECI APIs."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nvda"))
from _reloq_eci_direct import DirectEciEngine, EciIndex, NATIVE_SPEED, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render

# A vertical bar places a source index between two input fragments.
# Include distinct dialects, homographs, repeated keys and bound morphemes.
CASES = (
    ((0x10000, 0x10001), ("in|board", "reaction|ary", "advertisement", "auto|mobile", "Edinburgh")),
    ((0x20000, 0x20001), ("estar|ían", "habremos", "seréis", "cualquiera", "México")),
    ((0x30000, 0x30001), ("août", "exprès", "Charles", "Georges", "Aix", "Lourdes", "cinq amis")),
    ((0x40000,), ("Auto|wrack", "Ei|weiß", "Einmal|eins", "Ehr|geiz", "Ant|arktis",
                  "Nach|barn", "und|einhalb", "XIV", "Frankfurt/Main")),
    ((0x50000,), ("dagli", "glie|ne", "melo", "te|li", "mondano", "ancora", "un'amica")),
    ((0x60000, 0x60001), ("Conn", "CT", "MS", "RMB", "email", "internet")),
    ((0x70000,), ("Ex.ma", "Ex.mos", "nº", "SP", "Recife")),
    ((0x90000,), ("aamu|neljä", "auto|näyttely", "eteen|päin", "ikkuna|näkymä", "dg")),
    ((0xa0000,), ("한국어", "금요일", "입니다", "Canada")),
    # Group membership, multi-word runs, units and inflected forms.
    ((0x10000, 0x10001), ("accent |pattern", "an access road", "two centimeters",
                           "three litres", "next Tuesday", "www.example.org")),
    ((0x20000, 0x20001), ("trabajamos", "a veces", "2 kg", "en casa")),
    ((0x30000, 0x30001), ("nous abandonnons", "je sais", "une semaine",
                          "centi|mètre", "deux heures")),
    ((0x40000,), ("Abends", "zum |Beispiel", "das heißt", "Abend|essen",
                  "inzwischen jedoch", "pro Stunde")),
    ((0x50000,), ("buona sera", "due chilo|metri", "va bene", "garantisce")),
    ((0x70000,), ("por exemplo", "por favor", "aula", "dois meses")),
    ((0x90000,), ("aallokko", "aamu|lehti", "näyttely", "näyttää")),
    ((0xa0000,), ("가끔", "가급적", "가까이", "안녕하세요")),
    ((0x120000,), ("Αθήνα", "Ελλάδα")),
    ((0x130000, 0x140000), ("España", "Barcelona", "abril")),
)


def check(release, candidate):
    total = indexed = 0
    for languages, examples in CASES:
        for language in languages:
            with ExitStack() as stack:
                engines = []
                for path in (release, candidate):
                    engine = DirectEciEngine(path.resolve(), dialect=language,
                                             encoding="utf8", native_voice=True)
                    stack.callback(engine.close)
                    engine.set_parameter(SAMPLE_RATE, 3)
                    engine.set_parameter(NATIVE_SPEED, 82)
                    engines.append(engine)
                for example in examples:
                    first, cut, last = example.partition("|")
                    plans = [phonemes(e, first + last) for e in engines]
                    if not plans[0] or plans[0] != plans[1]:
                        raise AssertionError((hex(language), example, "phonemes", plans))
                    parts = [first, EciIndex(1), last] if cut else [first]
                    reference, actual = [render(e, parts + [EciIndex(2)]) for e in engines]
                    marks = [n for n, offset in actual[1]]
                    if (not any(actual[0]) or reference != actual or marks != ([1, 2] if cut else [2])):
                        raise AssertionError((hex(language), example, "audio or indices",
                                              len(reference[0]), len(actual[0]), reference[1], actual[1]))
                    total += 1
                    indexed += bool(cut)
    print(f"Native words: {total} phoneme, audio and position comparisons, {indexed} internal indices")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    args = parser.parse_args()
    check(args.release, args.candidate)

