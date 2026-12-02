"""Check 2.1.3 English syllabification with old and edited dictionaries."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from _reloq_eci_direct import (DirectEciEngine, EciIndex, GENDER, HEAD_SIZE,
                               NATIVE_INFLECTION, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import phonemes, render

# Different positions of a marker must use the original English assignment,
# including consonants and vowels in older dictionaries.
PAIRS = (
    ('`[.0tx.1kI.0mX.0tri]', '`[.0tx.1kI.0mXt.0ri]'),
    ('`[.1trAns.2krYb]', '`[.1trAn.2skrYb]'),
    ('`[.1mas.2ka]', '`[.1ma.2ska]'),
    ('`[.1ab.2ra]', '`[.1a.2bra]'),
    ('`[.0rX.1sIli.0o]', '`[.0rX.1sI.0li.0o]'),
)
OLD_ENTRIES = {
    'eukaryote': '`[.2yu.1kAri.0ot]',
    'eucaryote': '`[.2yu.1keri.0ot]',
    'resilio': PAIRS[4][0],
    'moviefone': '`[.1muvi.2fon]',
    'ramyeon': '`[.1rami.0Xn]',
}
WORDS = ('transcribe', 'subscribe', 'transport', 'transcription', 'retranscribe',
         'space', 'scout', 'misprint')


def engine(path, dialect):
    result = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
    for key, value in ((PROCESS_TAGS, 1), (NATIVE_INFLECTION, 0), (HEAD_SIZE, 50)):
        result.set_parameter(key, value)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference-213', type=Path, required=True)
    parser.add_argument('--reference-221', type=Path)
    parser.add_argument('--prior-core', type=Path,
                        help='2.2.2 dev4 for checking unaffected languages')
    args = parser.parse_args()
    count = 0
    for dialect, prefix in ((0x10000, 'ENU'), (0x10001, 'ENG')):
        current, original = (engine(path, dialect) for path in (args.library, args.reference_213))
        try:
            for speed, rate in ((30, 0), (50, 1), (60, 3), (80, 6)):
                for gender in (0, 1):
                    for e in (current, original):
                        for key, value in ((NATIVE_SPEED, speed), (SAMPLE_RATE, rate), (GENDER, gender)):
                            e.set_parameter(key, value)
                    for text in WORDS:
                        parts = [text, EciIndex(9)]
                        assert phonemes(current, text) == phonemes(original, text), (hex(dialect), text)
                        assert render(current, parts) == render(original, parts), (hex(dialect), speed, rate, gender, text)
                        count += 1
                    for first, second in PAIRS:
                        for text in (first, second):
                            assert phonemes(current, text) == phonemes(original, text), (hex(dialect), text)
                            assert render(current, [text]) == render(original, [text]), (hex(dialect), speed, rate, gender, text)
                            count += 1
                        assert render(current, [first]) == render(current, [second]), (hex(dialect), first, second)
                        count += 1
            for e in (current, original):
                e.set_parameter(NATIVE_SPEED, 50); e.set_parameter(SAMPLE_RATE, 3); e.set_parameter(GENDER, 0)
            with TemporaryDirectory() as td:
                directory = Path(td)
                for volume in ('main', 'Root'):
                    for path in directory.glob('*.dic'):
                        path.unlink()
                    spelling = directory / (prefix + volume + '.dic')
                    for variant in PAIRS[0]:
                        data = dict(OLD_ENTRIES, tachymetry=variant)
                        spelling.write_bytes(''.join(f'{word}\t{text}\n' for word, text in data.items()).encode('ascii'))
                        for e in (current, original):
                            e.set_dictionary_path(directory)
                        for tags in (0, 1):
                            for e in (current, original):
                                e.set_parameter(PROCESS_TAGS, tags)
                            for word in (*OLD_ENTRIES, 'tachymetry'):
                                for parts in ([word, EciIndex(9)], ['The ', word, EciIndex(9), ' test.']):
                                    assert render(current, parts) == render(original, parts), (hex(dialect), volume, variant, tags, word, parts)
                                    count += 1
            for e in (current, original):e.set_dictionary_path(None)
        finally:
            current.close(); original.close()
    if args.prior_core:
        for dialect, text in ((0x40000, 'Eine Lohnausgleichskasse und ihr wächst.'),
                              (0x70000, '`[.1mas.2ka]'),
                              (0x90000, '`[.1mas.2ka]'),
                              (0x60000, '你好 this is a test 然后继续。')):
            current, prior = (engine(path, dialect) for path in (args.library, args.prior_core))
            try:
                assert render(current, [text]) == render(prior, [text]), (hex(dialect), text)
                count += 1
            finally:current.close(); prior.close()
    print(f'English 2.1.3 syllabification: {count} words, markers, old dictionaries and language checks passed')


if __name__ == '__main__':
    main()
