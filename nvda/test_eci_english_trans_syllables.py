"""Native trans- syllable boundaries and dictionary precedence through ECI."""
import argparse
from pathlib import Path
import tempfile
from _reloq_eci_direct import (DirectEciEngine, EciIndex, NATIVE_INFLECTION, NATIVE_SPEED,
                               PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import phonemes, render

CHANGED = {
    'transcribe': ('trAn.1skrYb', 'trAns.1krYb'),
    'retranscribe': ('trAn.1skrYb', 'trAns.1krYb'),
    'transcription': ('trAn.1skrIp', 'trAns.1krIp'),
    'transport': ('trAn.1sp', 'trAns.1p'),
    'posttranscriptional': ('trAn.1skrIp', 'trAns.1krIp'),
}
UNCHANGED = ('space', 'still', 'spill', 'discredit', 'misprint', 'transplant', 'transcend',
             'transcendence', 'transvestite', 'transfer', 'transceiver', 'transistor')


def engine(path, dialect):
    result = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
    result.set_parameter(PROCESS_TAGS, 1)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path)
    args = parser.parse_args()
    count = 0
    for dialect in (0x10000, 0x10001):
        current, original = engine(args.library, dialect), engine(args.baseline, dialect)
        try:
            # Compare pronunciations without conflating them with the newer
            # global declination limit for natural sentence intonation.
            for e in (current, original):e.set_parameter(NATIVE_INFLECTION, 0)
            # Explicit phonetic spellings retain the boundary the caller gave,
            # including the one that older English engines used to move.
            for text in ('`[.2trAn.1skrYb]', '`[.2trAns.1krYb]'):
                assert text in phonemes(current, text), (hex(dialect), text, phonemes(current, text))
                count += 1
            for text, (old_fragment, new_fragment) in CHANGED.items():
                old, new = phonemes(original, text), phonemes(current, text)
                assert old_fragment in old and new_fragment in new, (hex(dialect), text, old, new)
                assert old != new
                count += 2
            for rate in (1, 3, 6):
                for speed in (30, 50, 80):
                    for e in (current, original):
                        e.set_parameter(SAMPLE_RATE, rate); e.set_parameter(NATIVE_SPEED, speed)
                    for text in UNCHANGED:
                        assert render(current, [text]) == render(original, [text]), (hex(dialect), rate, speed, text)
                        count += 1
                    for text in CHANGED:
                        a, _ = render(original, [text]); b, marks = render(current, [text, EciIndex(4)])
                        assert a and b and a != b and marks == [(4, len(b))], (hex(dialect), rate, speed, text)
                        count += 1
            for text in ('transcribe', 'retranscribe', 'transport', 'posttranscriptional'):
                data, marks = render(current, [EciIndex(1), 'We ', EciIndex(2), text,
                                               EciIndex(3), ' again.', EciIndex(4)])
                assert data and [v for v, _ in marks] == [1, 2, 3, 4]
                assert marks[0][1] == 0 and marks[-1][1] == len(data)
                assert all(a[1] <= b[1] for a, b in zip(marks, marks[1:]))
                count += 1
            prefix = 'ENU' if dialect == 0x10000 else 'ENG'
            for volume in ('main', 'Root'):
                with tempfile.TemporaryDirectory() as td:
                    folder = Path(td)
                    (folder / (prefix + volume + '.dic')).write_bytes(b'transcribe\t`[.2trAn.1skrYb]\n')
                    for e in (current, original):e.set_dictionary_path(folder)
                    explicit = phonemes(original, 'transcribe')
                    assert 'trAn.1skrYb' in explicit
                    assert phonemes(current, 'transcribe') == explicit, (hex(dialect), volume)
                    a, am = render(current, ['transcribe', EciIndex(9)])
                    b, bm = render(original, ['transcribe', EciIndex(9)])
                    assert a and len(a) == len(b) and am == bm, (hex(dialect), volume, 'timing')
                    count += 1
            if args.dictionary:
                for e in (current, original):e.set_dictionary_path(args.dictionary.resolve())
                # US community entries include explicit /h/. British has its
                # own dictionary volume and need not share those entries.
                if dialect == 0x10000:
                    for word in ('transcript', 'transcontinental'):
                        assert render(current, [word]) == render(original, [word]), word
                        count += 1
        finally:
            current.close(); original.close()
    for dialect, text in ((0x40000, 'Du wachst, wenn ihr wachst.'), (0x120000, 'Καλημέρα σας!')):
        current, original = engine(args.library, dialect), engine(args.baseline, dialect)
        try:
            for e in (current, original):e.set_parameter(NATIVE_INFLECTION, 0)
            assert render(current, [text]) == render(original, [text]), hex(dialect)
            count += 1
        finally:
            current.close(); original.close()
    print('English trans- syllables:', count, 'phone, dictionary, speed, rate, index and isolation checks passed')


if __name__ == '__main__':
    main()
