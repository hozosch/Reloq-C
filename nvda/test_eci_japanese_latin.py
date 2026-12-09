"""Exercise Japanese Latin words through the public ECI speech interface.

This verifies behavior and source markers, not subjective pronunciation.
"""
import argparse
import tempfile
from pathlib import Path

from _reloq_eci_direct import DirectEciEngine, EciIndex, EciPitch, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import render


def open_engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference', type=Path)
    args = parser.parse_args()
    engine = open_engine(args.library)
    reference = open_engine(args.reference) if args.reference else None
    checks = 0
    try:
        # A source-supported name family keeps the same phonemes in all
        # cases, including full-width letters and adjacent Japanese text.
        for suffix in ('', 'の話です。', 'を使います。'):
            for other in ('windows', 'WINDOWS', 'Ｗｉｎｄｏｗｓ'):
                assert engine._phonemes_for_probe('Windows' + suffix) == \
                       engine._phonemes_for_probe(other + suffix), other
                checks += 1
        assert engine._phonemes_for_probe('Window') == engine._phonemes_for_probe('window')
        checks += 1
        engine.set_parameter(PROCESS_TAGS, 1)
        if reference:
            reference.set_parameter(PROCESS_TAGS, 1)
        for text in ('computer', 'Windows', 'hello', 'konnichiwa',
                     'supercalifragilisticexpialidocious'):
            assert engine._phonemes_for_probe(text) != engine._phonemes_for_probe(
                '`ts2 ' + text + ' `ts0'), (text, 'whole word was spelled')
            checks += 1
        if reference:
            for text in ('`ts2 sushi `ts0', '`ts2 NVDA `ts0',
                         'これは日本語です。', '東京に行きます。'):
                assert engine._phonemes_for_probe(text) == reference._phonemes_for_probe(text), text
                checks += 1

        # Index marks split every character; they must never alter the sound
        # or disappear, including words converted into a different script.
        for rate in (1, 3, 6):
            engine.set_parameter(SAMPLE_RATE, rate)
            for text in ('sushi', 'これはsushiとcomputerです。', 'NVDAを使う。',
                         'supercalifragilisticexpialidocious'):
                parts = [EciIndex(100)]
                for i, character in enumerate(text):
                    parts.extend((character, EciIndex(101 + i)))
                audio, marks = render(engine, parts)
                assert audio == render(engine, [text])[0], (text, rate, 'marks changed speech')
                assert [m[0] for m in marks] == list(range(100, 101 + len(text)))
                assert all(0 <= p <= len(audio) for _, p in marks)
                assert all(marks[i][1] <= marks[i + 1][1] for i in range(len(marks) - 1))
                checks += 1
            audio, marks = render(engine, [EciIndex(1), 'su', EciPitch(80),
                                            'shi', EciIndex(2), 'です。', EciIndex(3)])
            assert audio and [m[0] for m in marks] == [1, 2, 3]
            checks += 1

        # A configured exact main entry must actually replace the source,
        # not merely keep it out of the automatic Latin conversion.
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / 'JPNmain.dic').write_text('sushi\tbanana\n', encoding='ascii')
            plain = open_engine(args.library)
            try:
                engine.set_dictionary_path(folder)
                assert engine._phonemes_for_probe('sushi') == plain._phonemes_for_probe('banana')
                checks += 1
            finally:
                plain.close()
    finally:
        engine.close()
        if reference:
            reference.close()
    print(f'Japanese Latin: {checks} word, spelling, index, pitch and dictionary checks passed')


if __name__ == '__main__':
    main()
