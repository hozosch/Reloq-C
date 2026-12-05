"""Check the original German diphthong onset before a following /f/."""
import argparse
from pathlib import Path

from _reloq_eci_direct import (
    DirectEciEngine, EciIndex, GENDER, NATIVE_INFLECTION, NATIVE_PITCH,
    NATIVE_SPEED, ORIGINAL_ACOUSTIC_CLOCK, SAMPLE_RATE, SAMPLE_RATES,
)
from test_eci_german_clock_native import render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--baseline", type=Path,
                        help="Previous release, for checking retained /s/ to /f/ timing")
    args = parser.parse_args()
    checks = 0
    # In the 32-bit original the beginning of "eins" is identical in these
    # phrases at 8 and 11.025 kHz for both genders and the three speeds below.
    # Check that property at every ReLoq rate and for both acoustic clocks.
    for code, hz in SAMPLE_RATES.items():
        for clock in (0, 1):
            for gender in (0, 1):
                for speed in (75, 98, 150):
                    engine = DirectEciEngine(args.library.resolve(), dialect=0x40000,
                                             encoding="utf-8", native_voice=True)
                    try:
                        for param, value in ((SAMPLE_RATE, code), (GENDER, gender),
                                             (NATIVE_SPEED, speed), (NATIVE_PITCH, 65),
                                             (NATIVE_INFLECTION, 30),
                                             (ORIGINAL_ACOUSTIC_CLOCK, clock)):
                            engine.set_parameter(param, value)
                        reference = render(engine, ["eins zwei"])[0]
                        prefix = reference[:round(hz * .020) * 2]
                        for phrase in ("1 von 2", "eins von zwei", "eins vor zwei", "eins für zwei"):
                            audio = render(engine, [phrase])[0]
                            assert audio[:len(prefix)] == prefix, (code, clock, gender, speed, phrase)
                            checks += 1
                        # Digits and NVDA's text/index boundaries must keep
                        # the same whole utterance while preserving the marks.
                        plain = render(engine, ["1 von 2"])[0]
                        assert plain == render(engine, ["eins von zwei"])[0]
                        split = render(engine, ["1 ", EciIndex(31), "von ", EciIndex(32), "2"])
                        assert plain == split[0] and [i for i, _ in split[1]] == [31, 32]
                        checks += 2
                    finally:
                        engine.close()
    if args.baseline:
        # These /n s f/ combinations intentionally keep the accepted ReLoq
        # timing, including a compound and an ordinary word boundary.
        for code in (0, 1, 3, 6):
            for clock in (0, 1):
                for gender in (0, 1):
                    for speed in (75, 98, 150):
                        engines = [DirectEciEngine(path.resolve(), dialect=0x40000,
                                   encoding="utf-8", native_voice=True)
                                   for path in (args.baseline, args.library)]
                        try:
                            for engine in engines:
                                for param, value in ((SAMPLE_RATE, code), (GENDER, gender),
                                                     (NATIVE_SPEED, speed), (NATIVE_PITCH, 65),
                                                     (NATIVE_INFLECTION, 30),
                                                     (ORIGINAL_ACOUSTIC_CLOCK, clock)):
                                    engine.set_parameter(param, value)
                            for phrase in ("Kombinationsfeld", "Das Kombinationsfeld ist neu",
                                           "Stationsfeld", "Hans fährt fort"):
                                expected = render(engines[0], [phrase, EciIndex(7)])
                                actual = render(engines[1], [phrase, EciIndex(7)])
                                assert actual == expected, (code, clock, gender, speed, phrase)
                                checks += 1
                        finally:
                            for engine in engines:
                                engine.close()
    print(f"German eins onset: {checks} original-guided, digit and index checks")


if __name__ == "__main__":
    main()
