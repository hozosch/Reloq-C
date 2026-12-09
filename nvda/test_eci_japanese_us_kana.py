"""Exercise US-analyzed Latin words inside the Japanese ECI voice."""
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
        for item in (engine, reference):
            if item:
                item.set_parameter(PROCESS_TAGS, 1)
        for rate in (1, 3, 6):
            engine.set_parameter(SAMPLE_RATE, rate)
            for suffix in ('', 'のテストです。', 'を使います。'):
                text = 'Windows' + suffix
                audio = render(engine, [text])[0]
                for other in ('windows', 'WINDOWS'):
                    assert render(engine, [other + suffix])[0] == audio, (rate, text, other)
                    checks += 1
                for other in ('Ｗｉｎｄｏｗｓ', 'ウインドウズ'):
                    # The existing ECI path adds more trailing silence to an
                    # ASCII-only utterance. Compare its spoken phones, and the
                    # complete audio when a Japanese suffix follows.
                    assert engine._phonemes_for_probe(other + suffix) == \
                           engine._phonemes_for_probe(text), (rate, text, other)
                    if suffix:
                        assert render(engine, [other + suffix])[0] == audio, (rate, text, other)
                    checks += 1
            for word, reading in (('computer', 'コンピューター'), ('Google', 'グーグル'),
                                  ('zoom', 'ズーム'), ('GitHub', 'ギットハブ'),
                                  ('Linux', 'リナックス')):
                assert render(engine, [word + 'の話です。'])[0] == \
                       render(engine, [reading + 'の話です。'])[0], (rate, word)
                checks += 1
            # Unknown English-like names no longer fall into the old Japanese
            # English rules; plausible romaji retains a Japanese reading.
            for word, reading in (('screenreader', 'スクリーンリーダー'),
                                  ('niwatori', 'ニワトリ'),
                                  ('arigatou', 'アリガトウ'),
                                  ('konnichiwa', 'コンニチワ'),
                                  ('GPT', 'ジーピーティー')):
                for suffix in ('の話です。', 'を使います。'):
                    assert render(engine, [word + suffix])[0] == \
                           render(engine, [reading + suffix])[0], (rate, word, suffix)
                    checks += 1
            assert render(engine, ['これはWindowsとWindowsのテストです。'])[0] == \
                   render(engine, ['これはwindowsとWINDOWSのテストです。'])[0]
            checks += 1
            for text in ('windows', 'これはWindowsのテストです。',
                         'computerを使います。', 'NVDAを使う。',
                         'screenreaderとniwatoriの話です。', 'GPTを使います。'):
                parts = [EciIndex(100)]
                for i, character in enumerate(text):
                    parts.extend((character, EciIndex(101 + i)))
                audio, marks = render(engine, parts)
                assert audio == render(engine, [text])[0], (rate, text, 'indices altered speech')
                assert [m[0] for m in marks] == list(range(100, 101 + len(text)))
                assert all(0 <= p <= len(audio) for _, p in marks)
                assert all(marks[i][1] <= marks[i + 1][1] for i in range(len(marks)-1))
                checks += 1
            audio, marks = render(engine, [EciIndex(1), 'win', EciPitch(80),
                                            'dows', EciIndex(2), 'です。', EciIndex(3)])
            assert audio and [m[0] for m in marks] == [1, 2, 3]
            checks += 1
        for word in ('windows', 'computer', 'google', 'hello'):
            assert engine._phonemes_for_probe(word) != engine._phonemes_for_probe(
                '`ts2 ' + word + ' `ts0'), (word, 'ordinary word was spelled')
            checks += 1
        assert engine._phonemes_for_probe('nVDAのテストです。') == \
               engine._phonemes_for_probe('NVDAのテストです。')
        checks += 1
        if reference:
            for word in ('sushi', 'DropBox', 'NVDA',
                         '`ts2 windows `ts0', '`ts2 NVDA `ts0', '私の本を読みます。'):
                assert engine._phonemes_for_probe(word) == reference._phonemes_for_probe(word), word
                checks += 1
            with tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                # The Japanese voice's US analysis must not import unrelated
                # English user or community dictionary pronunciations.
                (folder / 'ENUmain.dic').write_text(
                    'windows\t`[.1tEst]\nscreenreader\t`[.1tEst]\n', encoding='ascii')
                plain = open_engine(args.library)
                try:
                    engine.set_dictionary_path(folder)
                    for word in ('windows', 'screenreader'):
                        assert engine._phonemes_for_probe(word) == plain._phonemes_for_probe(word), word
                        checks += 1
                finally:
                    plain.close()
                english = DirectEciEngine(args.library.resolve(), dialect=0x10000,
                                          encoding='utf8', native_voice=True)
                try:
                    english.set_dictionary_path(folder)
                    assert 'tEst' in english._phonemes_for_probe('windows')
                    checks += 1
                finally:
                    english.close()
                engine.set_dictionary_path(None)
                (folder / 'JPNmain.dic').write_text(
                    'sushi\tbanana\nwindows\tbanana\nscreenreader\tbanana\n'
                    'niwatori\tbanana\nCycleA\tCycleB\nCycleB\tCycleA\n', encoding='ascii')
                plain = open_engine(args.library)
                try:
                    plain.set_parameter(PROCESS_TAGS, 1)
                    engine.set_dictionary_path(folder)
                    for rate in (1, 3, 6):
                        for item in (engine, plain):item.set_parameter(SAMPLE_RATE, rate)
                        for word in ('sushi', 'windows', 'screenreader', 'niwatori'):
                            for suffix in ('', 'の話です。', 'を使います。'):
                                assert engine._phonemes_for_probe(word + suffix) == \
                                       plain._phonemes_for_probe('banana' + suffix), (rate, word, suffix)
                                assert render(engine, [word + suffix])[0] == \
                                       render(plain, ['banana' + suffix])[0], (rate, word, suffix)
                                checks += 1
                        assert render(engine, ['CycleAの話です。'])[0] == \
                               render(plain, ['CycleBの話です。'])[0], (rate, 'recursive alias')
                        assert engine._phonemes_for_probe('`ts2 sushi `ts0') == \
                               plain._phonemes_for_probe('`ts2 sushi `ts0'), (rate, 'spelling')
                        parts = ['これは', EciIndex(1), 'su', EciIndex(2), 'shi',
                                 EciIndex(3), 'の話です。', EciIndex(4)]
                        audio, marks = render(engine, parts)
                        assert audio == render(engine, ['これはsushiの話です。'])[0]
                        assert [i for i, _ in marks] == [1, 2, 3, 4]
                        assert all(marks[i][1] <= marks[i+1][1] for i in range(len(marks)-1))
                        checks += 3
                finally:
                    plain.close()
    finally:
        engine.close()
        if reference:
            reference.close()
    print(f'Japanese US kana: {checks} case, word, dictionary, spelling and index checks passed')


if __name__ == '__main__':
    main()
