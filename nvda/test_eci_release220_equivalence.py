"""Compare the release core with the accepted 2.2-dev2 listening build."""
import argparse
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, EciIndex, GENDER, HEAD_SIZE,
    NATIVE_INFLECTION, NATIVE_PITCH, NATIVE_SPEED, NATIVE_VOLUME, PROCESS_TAGS,
    SAMPLE_RATE, SAMPLE_RATES)
from test_eci_german_clock_native import render

TEXTS = {
    0x40000: ('`vf0 `[.1a]', '`vf0 `[.1sA]', '`vf0 `[.1tA]',
              'Der Task wird mit Administratorberechtigungen erstellt.',
              'Die Sprecherin liest eine längere Geschichte vor.'),
    0x10000: ('`vf0 `[.1c.1ri]', '`vf0 `[.1pcrt]',
              'The law reads statutes. The law reform is complete.'),
    0x10001: ('`vf0 `[.1sA]', 'The law reads statutes.'),
    0x90000: ('`vf0 `[.1sA]', 'Siiri seisoo sisällä.'),
}


def engine(path, dialect):
    e = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
    for key, value in ((PROCESS_TAGS, 1), (NATIVE_SPEED, 50), (NATIVE_VOLUME, 30),
                       (NATIVE_PITCH, 65), (NATIVE_INFLECTION, 0)):
        e.set_parameter(key, value)
    return e


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    for language, texts in TEXTS.items():
        current, accepted = (engine(path, language) for path in (args.library, args.reference))
        try:
            for rate in (0, 1, 3, 6):
                for gender in (0, 1):
                    for head in (30, 31, 40, 41, 50):
                        for e in (current, accepted):
                            for key, value in ((SAMPLE_RATE, rate), (GENDER, gender),
                                               (HEAD_SIZE, head)):
                                e.set_parameter(key, value)
                        for text in texts:
                            assert render(current, [text, EciIndex(7)]) == render(accepted, [text, EciIndex(7)]), (
                                hex(language), SAMPLE_RATES[rate], gender, head, text)
                            checks += 1
            if language in (0x40000, 0x10000):
                for e in (current, accepted):
                    for key, value in ((SAMPLE_RATE, 3), (GENDER, 0), (HEAD_SIZE, 50),
                                       (NATIVE_INFLECTION, 30)):
                        e.set_parameter(key, value)
                text = (texts[-1] + ' ') * 8
                assert render(current, [text, EciIndex(8)]) == render(accepted, [text, EciIndex(8)]), hex(language)
                checks += 1
        finally:
            current.close()
            accepted.close()
    print(f'Release 2.2: {checks} speech, head-size, pitch and source-index comparisons with accepted dev2')


if __name__ == '__main__':
    main()
