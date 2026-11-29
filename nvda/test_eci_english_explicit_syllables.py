"""Keep syllable boundaries supplied in English ECI phonetic input."""
import argparse
from pathlib import Path
import tempfile

from _reloq_eci_direct import DirectEciEngine, EciIndex, NATIVE_INFLECTION, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render

# Each pair contains the same phones and stress, with a different explicit
# boundary. The final case has two vowel phones inside one marked syllable.
PAIRS = (
    ('`[.1trAns.2krYb]', '`[.1trAn.2skrYb]'),
    ('`[.1mas.2ka]', '`[.1ma.2ska]'),
    ('`[.1ask.2ra]', '`[.1a.2skra]'),
    ('`[.1ab.2ra]', '`[.1a.2bra]'),
    ('`[.1trAns.2kraIb]', '`[.1trAn.2skraIb]'),
    ('`[.1mas.2kat.0pa]', '`[.1ma.2skat.0pa]'),
)


def engine(path, lang):
    result = DirectEciEngine(path.resolve(), dialect=lang, encoding='utf8', native_voice=True)
    result.set_parameter(PROCESS_TAGS, 1)
    result.set_parameter(NATIVE_INFLECTION, 0)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    for lang, prefix in ((0x10000, 'ENU'), (0x10001, 'ENG')):
        current, previous = engine(args.library, lang), engine(args.baseline, lang)
        try:
            for first, second in PAIRS:
                for text in (first, second):
                    actual = phonemes(current, text)
                    assert text in actual, (hex(lang), text, actual)
                    checks += 1
                for speed, rate in ((30, 1), (50, 3), (80, 6)):
                    for e in (current, previous):
                        e.set_parameter(NATIVE_SPEED, speed)
                        e.set_parameter(SAMPLE_RATE, rate)
                    a, am = render(current, [first, EciIndex(1)])
                    b, bm = render(current, [second, EciIndex(2)])
                    assert a and b and a != b, (hex(lang), speed, rate, first, second)
                    assert am == [(1, len(a))] and bm == [(2, len(b))]
                    checks += 1
            for text in ('transcribe', 'retranscribe', 'transport', 'space', 'scout', 'misprint',
                         'The artist admired the beautiful little house in the woods. ' * 6,
                         '`[.1ma.2ska]', '`[.1trAn.2skrYb]', '`[not_valid]'):
                newer, older = (render(e, [text, EciIndex(9)]) for e in (current, previous))
                if lang == 0x10000 and text in ('transport', '`[not_valid]'):
                    # "transport" and the spoken "underscore" both contain
                    # US /aw/ before /r/. Its level may change, but the
                    # syllables, pronunciation and marker timing must not.
                    assert len(newer[0]) == len(older[0]) and newer[1] == older[1], (hex(lang), text)
                    assert phonemes(current, text) == phonemes(previous, text), (hex(lang), text)
                else:
                    assert newer == older, (hex(lang), text)
                checks += 1
            for volume in ('main', 'Root'):
                for pronunciation in ('`[.1trAns.2krYb]', '`[.1trAn.2skrYb]'):
                    with tempfile.TemporaryDirectory() as td:
                        folder = Path(td)
                        (folder / (prefix + volume + '.dic')).write_bytes(
                            ('transcribe\t' + pronunciation + '\n').encode('ascii'))
                        current.set_dictionary_path(folder)
                        spoken = phonemes(current, 'transcribe')
                        assert pronunciation in spoken, (hex(lang), volume, pronunciation, spoken)
                        audio, marks = render(current, ['transcribe', EciIndex(5)])
                        assert audio and marks == [(5, len(audio))]
                        if volume == 'Root':
                            extended = phonemes(current, 'retranscribe')
                            assert pronunciation[2:] in extended, (hex(lang), volume, pronunciation, extended)
                        checks += 1
            current.set_dictionary_path(None)
            before, marks = render(current, ['This ', EciIndex(1), PAIRS[1][0],
                                              ' and ', PAIRS[1][1], EciIndex(2), ' end.'])
            assert before and [item[0] for item in marks] == [1, 2]
            assert all(a[1] <= b[1] for a, b in zip(marks, marks[1:]))
            checks += 1
        finally:
            current.close()
            previous.close()

    for lang, text in ((0x40000, '`[.1mas.2ka]'),
                       (0x70000, '`[.1mas.2ka]'),
                       (0x90000, '`[.1mas.2ka]'),
                       (0x60000, '你好 this is a test 然后继续。')):
        current, previous = engine(args.library, lang), engine(args.baseline, lang)
        try:
            assert render(current, [text]) == render(previous, [text]), (hex(lang), text)
            checks += 1
        finally:
            current.close()
            previous.close()
    print('Explicit English syllables:', checks, 'phonetic, audio, dictionary, marker and language checks passed')


if __name__ == '__main__':
    main()
