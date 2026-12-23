"""French numeral agreement and source indices in both ECI dialects."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nvda"))
from _reloq_eci_direct import DirectEciEngine, EciIndex, NUMBER_READING, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render

# In the second group the final consonant is linked to the following vowel.
BEFORE_CONSONANT = ("1 minute", "1 seconde", "21 minutes", "31 secondes", "½ heure")
BEFORE_VOWEL = ("1 h", "1 heure", "1 année", "21 heures", "21h15", "21:15", "1 h 01")
UNCHANGED = ("1", "un", "une", "1 euro", "1 an", "1 avion", "21", "½",
             "une minute", "une heure", "2 heures", "20:15", "01:05", "1h01")


def check(release, candidate):
    repaired = preserved = 0
    for dialect, vowel, nasal in ((0x30000, "y", "'E~'"), (0x30001, "Y", "'oe~'")):
        with ExitStack() as stack:
            engines = []
            for library in (release, candidate):
                core = DirectEciEngine(library.resolve(), dialect=dialect,
                                       encoding="utf8", native_voice=True)
                stack.callback(core.close)
                engines.append(core)
            baseline, current = engines
            for text in BEFORE_CONSONANT + BEFORE_VOWEL:
                sounds = phonemes(current, text)
                expected = vowel + ("n]" if text in BEFORE_CONSONANT else ".n]")
                if expected not in sounds:
                    raise AssertionError((hex(dialect), text, expected, sounds))
            for text in ("1", "1 euro", "1 an", "½"):
                sounds = phonemes(current, text)
                if nasal not in sounds:
                    raise AssertionError((hex(dialect), text, sounds))
            for rate in (1, 6):
                for mode in range(3):
                    for core in engines:
                        core.set_parameter(SAMPLE_RATE, rate)
                        core.set_parameter(NUMBER_READING, mode)
                    for text in BEFORE_CONSONANT + BEFORE_VOWEL + UNCHANGED:
                        parts = [EciIndex(1), text, EciIndex(2)]
                        audio, marks = render(current, parts)
                        if not any(audio) or marks != [(1, 0), (2, len(audio))]:
                            raise AssertionError((hex(dialect), rate, mode, text, len(audio), marks))
                        if text in UNCHANGED:
                            if render(baseline, parts) != (audio, marks):
                                raise AssertionError(("Changed", hex(dialect), rate, mode, text))
                            preserved += 1
                        else:
                            repaired += 1
    print(f"French agreement passed in two dialects: {repaired} indexed speech checks, "
          f"{preserved} byte-identical controls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    args = parser.parse_args()
    check(args.release, args.candidate)
