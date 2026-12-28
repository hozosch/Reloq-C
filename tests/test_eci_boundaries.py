"""Preserve nonempty PCM and marker positions across input boundary edits."""
import argparse
from pathlib import Path
from contextlib import ExitStack
from itertools import product

from test_eci_decimal_ranges import (COMMON, COMPARISON_LANGUAGES, DirectEciEngine,
                                     EciIndex, NATIVE_SPEED, NUMBER_READING,
                                     PROCESS_TAGS, SAMPLE_RATE, render_limited)
from test_eci_german_clock_native import phonemes

CASES = (
    ('A ', ' B.'),
    ('A  ', '  B  C.'),
    ('one\t', 'two.'),
    ('File/', 'name 123.'),
    ('a/', '/b.'),
    ('3 / ', '4.'),
    ('No.   ', '28.'),
    ('A.', '   123.'),
    ('01/02/', '2024.'),
    ('a-b', '  abc123.'),
)


def texts():
    for pieces in product(('A', '0', '12', '12:05', 'ab cd', 'One'),
                          (' ', '  ', '   ', '\t', ' / ', '/', '//', '/  ',
                           '  /', ' - ', '_', ' 123 '),
                          ('d', '2', '25/01/2026', '5.', 'A B')):
        yield ''.join(pieces)


def reference_text(dialect, text):
    # German File now uses its community pronunciation without a
    # dictionary. Feil has the same length and the intended 2.7.0 audio.
    if dialect == 0x40000 and text == 'File/':
        return 'Feil/'
    # In 2.7.0, an underscore inside a token uses the Castilian name.
    # Ask the reference for explicit Catalan spelling of just that glyph.
    # The candidate must produce the same phones from the unmodified text.
    if dialect == 0x140000 and '_' in text:
        return text.replace('_', ' `ts2 _ `ts0 ')
    # The Korean 2.7.0 core can lose its numerator on a single space
    # before a date. The dev88 repair has a separate regression suite.
    # Test the original two-space reading for those ten cases.
    if dialect == 0xA0000 and text.endswith('25/01/2026'):
        prefix = text[:-10]
        if len(prefix) >= 2 and prefix[-1].isspace() and prefix[-2].isdigit():
            return prefix[:-1] + '  25/01/2026'
    return text


def check(release, candidate, extended):
    if release.samefile(candidate):
        raise ValueError('Supply two different ECI builds')
    audio_count = phone_count = 0
    for lang in COMPARISON_LANGUAGES:
        with ExitStack() as stack:
            engines = []
            for library in (release, candidate):
                core = DirectEciEngine(library.resolve(), dialect=lang.id,
                                       encoding='utf8', native_voice=True)
                stack.callback(core.close)
                engines.append(core)
                core.set_parameter(PROCESS_TAGS, 1)
                core.set_parameter(NATIVE_SPEED, 95)
                core.set_parameter(SAMPLE_RATE, 1)
                core.set_parameter(NUMBER_READING, 0)
            # In Aragonese the leading space before a clock can depend on
            # sync marks left by these preceding utterances.
            cases = COMMON[:5] + CASES if lang.id == 0x130000 else CASES
            if lang.id in (0x10000, 0x10001):
                cases += (('4 ', 'May 2026'), ('no.', '    7'), ('no ', 'room'))
            for left, right in cases:
                parts = [EciIndex(1), left, EciIndex(2), right, EciIndex(3)]
                reference = [*parts]
                reference[1] = reference_text(lang.id, left)
                a = render_limited(engines[0], reference, 1)
                b = render_limited(engines[1], parts, 1)
                pcm, marks = a
                if (a != b or not any(pcm) or [i for i, _ in marks] != [1, 2, 3]
                        or marks[0][1] or marks[-1][1] != len(pcm)):
                    raise AssertionError((lang.locale, left, right, len(pcm), marks,
                                          len(b[0]), b[1]))
                audio_count += 1
            if extended:
                for text in texts():
                    a = phonemes(engines[0], reference_text(lang.id, text))
                    b = phonemes(engines[1], text)
                    if not a or a != b:
                        raise AssertionError((lang.locale, text, a, b))
                    phone_count += 1
    print(f'{audio_count} indexed boundary checks and {phone_count} phone comparisons passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--extended', action='store_true')
    args = parser.parse_args()
    check(args.release, args.candidate, args.extended)
