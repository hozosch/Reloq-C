"""Check the Japanese reference-compatible Latin experiment via public ECI.

The named family has independent source data. Other Latin input temporarily
uses the native fallback, which is not yet a complete issue-81 replacement.
These tests establish behavior for the selected cases, not universal parity.
"""
import argparse
from array import array
from pathlib import Path
import re
import tempfile

from _reloq_eci_direct import (DirectEciEngine, EciIndex, EciPitch,
                                PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import render


def open_engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x80000,
                           encoding='utf8', native_voice=True)


def groups(engine, text):
    return ' '.join(re.findall(r'`\[[^]]+\]', engine._phonemes_for_probe(text)))


def audible_part(pcm):
    samples = array('h', pcm)
    first, last = 0, len(samples)
    while first < last and abs(samples[first]) <= 16:
        first += 1
    while last > first and abs(samples[last - 1]) <= 16:
        last -= 1
    return pcm[first * 2:last * 2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--previous', type=Path,
                        help='previous all-word kana experiment')
    parser.add_argument('--fallback', type=Path,
                        help='optional same-code native fallback for comparison')
    args = parser.parse_args()
    engine = open_engine(args.library)
    previous = open_engine(args.previous) if args.previous else None
    fallback = open_engine(args.fallback) if args.fallback else None
    checks = 0
    plural = '`[.0u.1iN.0dO.0zu]'
    singular = '`[.0u.1iN.0dO]'
    try:
        for item in (engine, previous, fallback):
            if item:
                item.set_parameter(PROCESS_TAGS, 1)
        for rate in (1, 3, 6):
            for item in (engine, previous, fallback):
                if item:
                    item.set_parameter(SAMPLE_RATE, rate)
            for word, forms, expected in (
                ('windows', ('windows', 'Windows', 'WINDOWS', 'Ｗｉｎｄｏｗｓ'), plural),
                ('window', ('window', 'Window', 'WINDOW', 'Ｗｉｎｄｏｗ'), singular),
            ):
                for suffix in ('', ' ', '\n', 'の音', 'を使います。', '。'):
                    # Literal annotations do not get ordinary implicit final
                    # punctuation; the replacement restores it for a final word.
                    annotated = expected + ('.' if not suffix else '') + suffix
                    reference = render(engine, [annotated])[0]
                    for form in forms:
                        assert groups(engine, form + suffix) == groups(engine, annotated), (form, suffix)
                        assert render(engine, [form + suffix])[0] == reference, (form, suffix, rate)
                        checks += 1
                    if fallback and word == 'windows':
                        assert render(engine, [word + suffix])[0] == \
                               render(fallback, ['Windows' + suffix])[0], (word, suffix, rate)
                        checks += 1
                # The actual earlier test build differed in stress even though
                # the long vowel was present. A real audible comparison must
                # therefore differ from that previous candidate.
                if previous and word == 'windows':
                    assert groups(engine, word) != groups(previous, word)
                    current_audio = render(engine, [word + 'の音'])[0]
                    previous_audio = render(previous, [word + 'の音'])[0]
                    assert audible_part(current_audio) != audible_part(previous_audio)
                    checks += 1
            for prefix in ('これは', '日本語と'):
                for suffix in ('の音', 'を使います。'):
                    for form in ('Windows', 'windows', 'WINDOWS'):
                        expected = prefix + plural + suffix
                        assert groups(engine, prefix + form + suffix) == groups(engine, expected)
                        assert render(engine, [prefix + form + suffix])[0] == \
                               render(engine, [expected])[0]
                        if fallback:
                            assert render(engine, [prefix + form + suffix])[0] == \
                                   render(fallback, [prefix + 'Windows' + suffix])[0]
                        checks += 1
            for word in ('kanakana', 'momoka', 'karakara', 'pikarina', 'bababa'):
                units = [word[i:i + 2] for i in range(0, len(word), 2)]
                group = '`[' + ''.join('.' + str(int(i == 0)) + unit
                                       for i, unit in enumerate(units)) + ']'
                for prefix, suffix in (('', ''), ('', 'の音'), ('これは', 'を使います。')):
                    text = prefix + word + suffix
                    annotated = prefix + group + ('.' if not suffix else '') + suffix
                    assert groups(engine, text) == groups(engine, annotated), text
                    assert render(engine, [text])[0] == render(engine, [annotated])[0], text
                    if fallback:
                        assert render(engine, [text])[0] == render(fallback, [text])[0], text
                    checks += 1
            for text in ('windows', 'window', 'これはWindowsの音です。',
                         'Windowを開き、windowsを使います。',
                         'NVDAとscreenreaderの話です。', 'これはkanakanaの音です。'):
                parts = [EciIndex(100)]
                for i, character in enumerate(text):
                    parts.extend((character, EciIndex(101 + i)))
                audio, marks = render(engine, parts)
                assert audio == render(engine, [text])[0], (text, rate, 'index changed audio')
                assert [item[0] for item in marks] == list(range(100, 101 + len(text)))
                assert all(0 <= position <= len(audio) for _, position in marks)
                assert all(marks[i][1] <= marks[i + 1][1] for i in range(len(marks) - 1))
                checks += 1
            audio, marks = render(engine, [EciIndex(1), 'win', EciPitch(80),
                                            'dows', EciIndex(2), 'です。', EciIndex(3)])
            assert audio and [item[0] for item in marks] == [1, 2, 3]
            checks += 1

        # A caller's explicit spelling and the old case-sensitive handling
        # of unrelated acronyms are not flattened into a dictionary word.
        assert groups(engine, '`ts2 windows `ts0') != groups(engine, 'windows')
        assert groups(engine, 'NVDA') != groups(engine, 'nvda')
        if previous:
            assert groups(engine, '`ts2 windows `ts0') == groups(previous, '`ts2 windows `ts0')
        checks += 3

        if fallback:
            for text in ('hello', 'screenreader', 'NVDA', 'nvda', 'computer', 'banana',
                         'nomaka', 'KARAKARA',
                         'ありがとう', '私の本を読みます。',
                         'hello kanakana', 'kanakana hello', 'hello kanakana world',
                         'kanakana karakara', 'kanakana, momoka',
                         '日本語 kanakana text', 'text kanakana の音',
                         'hello 「kanakana」 world', 'hello\u3000kanakana',
                         'bababa pikarina momoka', 'www.kanakana.com'):
                assert groups(engine, text) == groups(fallback, text), text
                assert render(engine, [text])[0] == render(fallback, [text])[0], text
                checks += 1

        # The internal annotation must work even when caller-supplied tags are
        # disabled. A literal annotation remains ordinary sanitized input then.
        plain = open_engine(args.library)
        try:
            plain.set_parameter(PROCESS_TAGS, 0)
            plain.set_parameter(SAMPLE_RATE, 6)
            for text in ('Windows', 'window', 'windowsの音', 'kanakanaの音'):
                assert render(plain, [text])[0] == render(engine, [text])[0], text
                checks += 1
        finally:
            plain.close()

        # Exact caller entries take priority, and aliases expand once. An
        # internally supplied final stop must not split an alias from a suffix.
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'JPNmain.dic').write_text(
                'windows\tbanana\nfoo\twindows\nkanakana\tbanana\n'
                'cvshort\tkarakara\n', encoding='ascii')
            plain = open_engine(args.library)
            try:
                plain.set_parameter(PROCESS_TAGS, 1)
                plain.set_parameter(SAMPLE_RATE, 6)
                engine.set_dictionary_path(folder)
                for suffix in ('', 'の音', 'を使います。'):
                    assert groups(engine, 'windows' + suffix) == groups(plain, 'banana' + suffix)
                    assert render(engine, ['windows' + suffix])[0] == \
                           render(plain, ['banana' + suffix])[0]
                    assert groups(engine, 'foo' + suffix) == groups(plain, 'windows' + suffix)
                    assert render(engine, ['foo' + suffix])[0] == \
                           render(plain, ['windows' + suffix])[0]
                    assert render(engine, ['kanakana' + suffix])[0] == \
                           render(plain, ['banana' + suffix])[0]
                    checks += 3
                for text, expected in (('hello cvshort', 'hello karakara'),
                                       ('cvshortの音', 'karakaraの音')):
                    assert render(engine, [text])[0] == render(plain, [expected])[0]
                    checks += 1
            finally:
                plain.close()
    finally:
        engine.close()
        if previous:
            previous.close()
        if fallback:
            fallback.close()
    print(f'Japanese reference compatibility: {checks} case, word, context, '
          'dictionary, pitch and source-index checks passed')


if __name__ == '__main__':
    main()
