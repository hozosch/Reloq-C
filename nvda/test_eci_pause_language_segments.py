"""Final-only pause shortening must span language changes in one utterance."""
import argparse
from pathlib import Path

from _reloq_eci_direct import EciIndex, EciLanguage, EciText, PAUSE_MODE, SAMPLE_RATE
from _reloq_languages import GERMAN, LanguageEngine
from test_eci_german_clock_native import render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    args = parser.parse_args()
    engine = LanguageEngine(args.library.resolve(), language=GERMAN.id)
    checks = 0
    try:
        parts = [EciText('Erster Satz.'), EciIndex(1), EciLanguage(0x10000, '1'),
                 EciText(' Second sentence.'), EciIndex(2), EciLanguage(GERMAN.id, '1'),
                 EciText(' Dritter Satz.'), EciIndex(3)]
        for rate in (0, 1, 3, 6):
            engine.set_parameter(SAMPLE_RATE, rate)
            values = []
            for mode in (0, 1, 2):
                engine.set_parameter(PAUSE_MODE, mode)
                values.append(render(engine, parts))
            original, final, always = values
            assert original[0].startswith(final[0]), (rate, 'internal pause shortened')
            assert original[1][:-1] == final[1][:-1], (rate, 'internal index moved')
            assert final[1][-1] == (3, len(final[0]))
            assert len(always[0]) < len(final[0]) < len(original[0])
            checks += 4
            # A language marker with no later speech must not prevent final
            # shortening of the text that actually ended the utterance.
            tail = [EciText('Letzter Satz.'), EciIndex(7),
                    EciLanguage(0x10000, '1'), EciIndex(8)]
            engine.set_parameter(PAUSE_MODE, 0)
            plain = render(engine, tail)
            engine.set_parameter(PAUSE_MODE, 1)
            shortened = render(engine, tail)
            assert plain[0].startswith(shortened[0]) and len(shortened[0]) < len(plain[0])
            assert [number for number, _ in shortened[1]] == [7, 8]
            checks += 2
            # The temporary language-run setting must not leak into the
            # next utterance or change the caller's persistent setting.
            again = render(engine, [EciText('Letzter Satz.'), EciIndex(7)])
            assert again[0] == shortened[0], (rate, 'setting not restored')
            checks += 1
    finally:
        engine.close()
    print(f'Language boundaries and final-only pauses: {checks} audio/index comparisons passed')


if __name__ == '__main__':
    main()
