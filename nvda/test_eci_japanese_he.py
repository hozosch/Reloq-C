"""Check the narrowly scoped, independently sourced Japanese Latin reading.

The OpenEVV comparisons are selected examples, not general pronunciation
parity. The optional baseline is the previously heard reference bridge.
"""
import argparse
from pathlib import Path
import re
import tempfile

from _reloq_eci_direct import DirectEciEngine, EciIndex, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import render


def open_engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x80000,
                           encoding='utf8', native_voice=True)


def groups(engine, text):
    return ' '.join(re.findall(r'`\[[^]]+\]', engine._phonemes_for_probe(text)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    engine = open_engine(args.library)
    baseline = open_engine(args.baseline) if args.baseline else None
    checks = 0
    try:
        for item in (engine, baseline):
            if item:
                item.set_parameter(PROCESS_TAGS, 1)

        # Symbolic reference groups were checked independently with the
        # separately built OpenEVV probe. They are test expectations, not a
        # source of production pronunciation data.
        expected = {
            'he': '`[.0hI]',
            'He': '`[.0hI]',
            'HE': '`[.0hI]',
            'Ｈｅ': '`[.0hI]',
            'hE': "`[.0e.0i.0'tS'i.0I]",
            'heの音': '`[.1hI.0no] `[.0o.0to]',
            'heを使う': "`[.1hI.0o] `[.0'ts'u.0ka.0u]",
            'これはheです。': '`[.0ko.0re.0wa] `[.1hI.0de.0su]',
            'say he': '`[.0se.0i.0hI]',
            'heへ行く': '`[.1hI.0e] `[.0i.0ku]',
        }
        for text, wanted in expected.items():
            actual = groups(engine, text)
            assert actual == wanted, (text, wanted, actual)
            checks += 1

        # An English word after a space must not disable the lookup; its own
        # phonemes should remain in the output as before.
        for text in ('he says hello', 'he is here', 'hello he'):
            actual = groups(engine, text)
            assert re.search(r'\.\dhI', actual), (text, actual)
            assert '.0fu' not in actual, (text, actual)
            checks += 1

        for rate in (1, 3, 6):
            for item in (engine, baseline):
                if item:
                    item.set_parameter(SAMPLE_RATE, rate)
            for text in ('he', 'heの音', 'say he', 'he says hello',
                         'これはheを使います。'):
                parts = [EciIndex(100)]
                for i, character in enumerate(text):
                    parts.extend((character, EciIndex(101 + i)))
                audio, marks = render(engine, parts)
                assert audio == render(engine, [text])[0], (text, rate)
                assert [item[0] for item in marks] == list(range(100, 101 + len(text)))
                assert all(0 <= position <= len(audio) for _, position in marks)
                assert all(marks[i][1] <= marks[i + 1][1] for i in range(len(marks) - 1))
                checks += 1

            if baseline:
                for text in ('hello', 'the', 'there', 'shell', 'hehe', 'hey',
                             'heLLo', 'Windows', 'windows', 'Window',
                             'NVDA', 'screenreader', 'これは日本語です。',
                             '部屋へ行きます。', '私の本を読みます。'):
                    assert groups(engine, text) == groups(baseline, text), text
                    assert render(engine, [text])[0] == render(baseline, [text])[0], (text, rate)
                    checks += 1

        spelling = '`ts2 he `ts0'
        assert groups(engine, spelling) != groups(engine, 'he')
        if baseline:
            assert groups(engine, spelling) == groups(baseline, spelling)
        checks += 1

        plain = open_engine(args.library)
        try:
            plain.set_parameter(PROCESS_TAGS, 0)
            plain.set_parameter(SAMPLE_RATE, 6)
            for text in ('he', 'heの音', 'say he'):
                assert render(plain, [text])[0] == render(engine, [text])[0], text
                checks += 1
        finally:
            plain.close()

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'JPNmain.dic').write_text('he\tbanana\n', encoding='ascii')
            plain = open_engine(args.library)
            try:
                plain.set_parameter(PROCESS_TAGS, 1)
                plain.set_parameter(SAMPLE_RATE, 6)
                engine.set_dictionary_path(folder)
                for suffix in ('', 'の音', 'を使います。'):
                    assert groups(engine, 'he' + suffix) == groups(plain, 'banana' + suffix)
                    assert render(engine, ['he' + suffix])[0] == render(plain, ['banana' + suffix])[0]
                    checks += 1
            finally:
                plain.close()
    finally:
        engine.close()
        if baseline:
            baseline.close()
    print(f'Japanese he: {checks} case, phrase, dictionary, spelling, index and PCM checks passed')


if __name__ == '__main__':
    main()
