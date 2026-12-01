"""Keep every vowel in older English phonetic dictionary entries."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from _reloq_eci_direct import (DirectEciEngine, EciIndex, NATIVE_INFLECTION,
                               NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import phonemes, render


# Real entries from the pre-fix community dictionary; these contain a second
# vowel without a separate stress marker. The problem also affects personal
# dictionaries and callers passing the same notation directly.
ENTRIES = {
    'eukaryote': '`[.2yu.1kAri.0ot]',
    'eucaryote': '`[.2yu.1keri.0ot]',
    'resilio': '`[.0rX.1sIli.0o]',
    'moviefone': '`[.1muvi.2fon]',
    'polydeoxyribonucleotide': '`[.2pali.2di.0ak.0si.2rY.0bo.1nu.0kli.0x.2tYd]',
    'ramyeon': '`[.1rami.0Xn]',
}
EXTRA = ('`[.1lIli.0o]', '`[.0x.1lIli.0xs]')
CONSONANTS = (('`[.1trAns.2krYb]', '`[.1trAn.2skrYb]'),
              ('`[.1mas.2ka]', '`[.1ma.2ska]'),
              ('`[.1ab.2ra]', '`[.1a.2bra]'))
ADJACENT_VOWELS = ('`[.1trAns.2kraIb]', '`[.1trAn.2skraIb]')


def open_engine(path, dialect):
    engine = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
    engine.set_parameter(PROCESS_TAGS, 1)
    engine.set_parameter(NATIVE_INFLECTION, 0)
    return engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference-213', type=Path, required=True)
    parser.add_argument('--reference-221', type=Path, required=True)
    parser.add_argument('--prior-core', type=Path,
                        help='2.2.2 test core after the independent sk rollback')
    args = parser.parse_args()
    count = 0
    for dialect, prefix in ((0x10000, 'ENU'), (0x10001, 'ENG')):
        candidate = open_engine(args.library, dialect)
        original = open_engine(args.reference_213, dialect)
        previous = open_engine(args.prior_core or args.reference_221, dialect)
        try:
            for spelling in (*ENTRIES.values(), *EXTRA):
                expected = phonemes(original, spelling)
                assert phonemes(candidate, spelling) == expected, (hex(dialect), spelling, expected)
                count += 1
                for speed, rate in ((30, 1), (50, 3), (80, 6)):
                    for engine in (candidate, original):
                        engine.set_parameter(NATIVE_SPEED, speed)
                        engine.set_parameter(SAMPLE_RATE, rate)
                    parts = [spelling, EciIndex(4)]
                    assert render(candidate, parts) == render(original, parts), (hex(dialect), spelling, speed, rate)
                    count += 1
            # Distinct consonant boundaries remain intentional and must not
            # regress to the pre-2.2 behavior when fixing unmarked vowels.
            for engine in (candidate, original, previous):
                engine.set_parameter(NATIVE_SPEED, 50)
                engine.set_parameter(SAMPLE_RATE, 3)
            for before, after in CONSONANTS:
                assert render(candidate, [before])[0] != render(candidate, [after])[0], (hex(dialect), before)
                for spelling in (before, after):
                    assert phonemes(candidate, spelling) == phonemes(previous, spelling), (hex(dialect), spelling)
                    if args.prior_core:
                        assert render(candidate, [spelling]) == render(previous, [spelling]), (hex(dialect), spelling)
                    count += 1
            for spelling in ADJACENT_VOWELS:
                assert phonemes(candidate, spelling) == phonemes(previous, spelling), (hex(dialect), spelling)
                if args.prior_core:
                    assert render(candidate, [spelling]) == render(previous, [spelling]), (hex(dialect), spelling)
                count += 2
            # Exercise actual root dictionary lookups, both direct and in a
            # sentence, with and without caller tag processing.
            with TemporaryDirectory() as tmp:
                legacy, updated = Path(tmp) / 'legacy', Path(tmp) / 'updated'
                legacy.mkdir(); updated.mkdir()
                revised = dict(ENTRIES, resilio='`[.0rX.1sI.0li.0o]')
                for directory, values in ((legacy, ENTRIES), (updated, revised)):
                    (directory / (prefix + 'Root.dic')).write_bytes(''.join(
                        f'{word}\t{spelling}\n' for word, spelling in values.items()).encode('ascii'))
                for tags in (0, 1):
                    candidate.set_parameter(PROCESS_TAGS, tags)
                    original.set_parameter(PROCESS_TAGS, tags)
                    original.set_dictionary_path(legacy)
                    for word in ENTRIES:
                        for parts in ([word, EciIndex(9)], ['The ', word, EciIndex(9), ' test.']):
                            candidate.set_dictionary_path(legacy)
                            old = render(candidate, parts)
                            assert render(original, parts) == old, (hex(dialect), word, tags, parts)
                            if word == 'resilio':
                                candidate.set_dictionary_path(updated)
                                assert render(candidate, parts) == old, (hex(dialect), word, 'updated dictionary')
                            count += 1
        finally:
            candidate.close(); original.close(); previous.close()
    print(f'English legacy vowel syllables: {count} phoneme, PCM, consonant and dictionary checks passed')


if __name__ == '__main__':
    main()
