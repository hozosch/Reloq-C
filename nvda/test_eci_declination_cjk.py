"""Chinese and Japanese keep their native melody at every decline setting."""
import argparse
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, EciIndex, EciPitch, GENDER,
                               PITCH_DECLINATION, PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import render


TEXTS = {
    0x60000: (
        '这是一个中文句子，里面有很多不同的字，接下来还有更多内容。',
        '今天这是包含 English 和数字 2027 的长句子，用来检查普通话的声调。',
    ),
    0x60001: (
        '這是一個中文句子，裡面有很多不同的字，接下來還有更多內容。',
        '今天天氣很好，我們一起測試中文、English 和數字 2027。',
    ),
    0x80000: (
        'これは日本語の文章です。たくさんの言葉が続きます。',
        '今日は NVDA 2027 と日本語の長い文章を聞きながら、アクセントを確認します。',
    ),
}
ENGLISH = 'A longer sentence with several different words should remain understandable throughout the passage.'
KOREAN = '이것은 한국어 문장입니다. 여러 가지 단어가 이어집니다.'


def open_engine(path, language):
    return DirectEciEngine(path.resolve(), dialect=language, encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference', type=Path, help='previous core at its native 100% setting')
    parser.add_argument('--allow-japanese-latin-change', action='store_true')
    args = parser.parse_args()
    checks = 0
    for language, texts in TEXTS.items():
        current = open_engine(args.library, language)
        previous = open_engine(args.reference, language) if args.reference else None
        try:
            for rate in (0, 3, 6):
                for gender in (0, 1):
                    for engine in (current, previous):
                        if engine:
                            engine.set_parameter(SAMPLE_RATE, rate)
                            engine.set_parameter(GENDER, gender)
                    for text in texts:
                        parts = [text, EciIndex(17)]
                        current.set_parameter(PITCH_DECLINATION, 100)
                        native = render(current, parts)
                        assert native[0] and native[1], (hex(language), text)
                        changed_japanese_latin = (args.allow_japanese_latin_change and
                            language == 0x80000 and any('a' <= c.lower() <= 'z' for c in text))
                        if previous and not changed_japanese_latin:
                            previous.set_parameter(PITCH_DECLINATION, 100)
                            assert native == render(previous, parts), (hex(language), rate, gender, 'reference')
                        for value in (0, 1, 4, 20, 50, 99):
                            current.set_parameter(PITCH_DECLINATION, value)
                            assert render(current, parts) == native, (hex(language), rate, gender, value, text)
                            assert current.get_parameter(PITCH_DECLINATION) == value
                            checks += 1
            # Explicit native pitch changes remain independent of the setting.
            parts = [texts[0], EciPitch(70), texts[1], EciIndex(19)]
            current.set_parameter(PITCH_DECLINATION, 100)
            native = render(current, parts)
            current.set_parameter(PITCH_DECLINATION, 4)
            assert render(current, parts) == native
            checks += 1
        finally:
            current.close()
            if previous:
                previous.close()

    # One saved value survives language changes on the same ECI handle. The
    # other language must really change so a no-op implementation cannot pass.
    engine = open_engine(args.library, 0x60000)
    try:
        engine.set_parameter(PITCH_DECLINATION, 0)
        for language, text in ((0x60000, TEXTS[0x60000][0]),
                               (0x80000, TEXTS[0x80000][0]),
                               (0x10000, ENGLISH), (0xa0000, KOREAN),
                               (0x60001, TEXTS[0x60001][0])):
            assert engine._dll.eciSetParam(engine._handle, 9, language) >= 0
            assert engine.get_parameter(PITCH_DECLINATION) == 0
            selected = render(engine, [text])
            engine.set_parameter(PITCH_DECLINATION, 100)
            native = render(engine, [text])
            assert (selected == native) == (language in TEXTS), hex(language)
            engine.set_parameter(PITCH_DECLINATION, 0)
            checks += 1
        # Inline language switches must also respect the actual spoken segment.
        engine.set_parameter(PROCESS_TAGS, 1)
        assert engine._dll.eciSetParam(engine._handle, 9, 0x60000) >= 0
        parts = [TEXTS[0x60000][0], EciIndex(1), ' `l1.0 ' + ENGLISH,
                 EciIndex(2), ' `l8.0 ' + TEXTS[0x80000][0], EciIndex(3)]
        engine.set_parameter(PITCH_DECLINATION, 100)
        original, marks = render(engine, parts)
        engine.set_parameter(PITCH_DECLINATION, 0)
        changed, marks_changed = render(engine, parts)
        assert marks == marks_changed and [n for n, _ in marks] == [1, 2, 3]
        first, second = marks[0][1], marks[1][1]
        assert original[:first] == changed[:first]
        assert original[first:second] != changed[first:second]
        assert original[second:] == changed[second:]
        assert engine.get_parameter(PITCH_DECLINATION) == 0
        checks += 4
    finally:
        engine.close()
    print(f'Chinese/Japanese pitch-decline exclusion and language switching: {checks} checks passed')


if __name__ == '__main__':
    main()
