"""Exercise shared repeat counts with the real audio, index and phoneme paths."""
import argparse
from pathlib import Path

from _reloq_eci_direct import DirectEciEngine, EciIndex, EciText, READ_EMOJI, REPEAT_COUNTS
from _reloq_languages import LANGUAGES
from test_eci_german_clock_native import render


def check(engine, dialect):
    def sound(text, flags):
        engine.set_parameter(REPEAT_COUNTS, flags)
        return render(engine, [text] if isinstance(text, str) else text)

    assert engine.get_parameter(REPEAT_COUNTS) == 0
    checks = 0
    for text in ('Test, Test.', 'Test!!! Test?', 'Test...Test', 'Test ??Test',
                 'Test — — Test', 'Test,, Test', 'Test 12345', 'Test、、！！！ Test',
                 'Test\nTest'):
        original = sound(text, 0)
        for flag in (1, 2, 3):
            assert original == sound(text, flag), (hex(dialect), text, flag)
            checks += 1
    for text, inactive in [('Test 😀😀 Test', 1), ('Test ** Test', 2)]:
        assert sound(text, inactive) == sound(text, 0)
        checks += 1
    for symbol in (',', '!', '*', '😀'):
        spelled = [EciText(symbol * 2, character_mode=True)]
        assert sound(spelled, 0) == sound(spelled, 3)
        checks += 1
    for text in (',,', '!!!'):
        for guarded in (False, True):
            segment = [EciText(text, source_in_context=True, segmentation_guarded=guarded)]
            assert sound(segment, 3) == sound(segment, 0), (hex(dialect), text)
            checks += 1
    assert sound('😀😀', 3) == sound('2 😀', 0), (hex(dialect), 'emoji')
    checks += 1
    if dialect in (0x40000, 0x10000):
        name = '2 Komma' if dialect == 0x40000 else '2 comma'
        assert sound([',', ','], 1) == sound(name, 0)
        assert sound([EciIndex(9), ',,', EciIndex(10)], 1) == sound(
            [EciIndex(9), name, EciIndex(10)], 0)
        engine.set_parameter(REPEAT_COUNTS, 1)
        assert engine._phonemes_for_probe(',,') == engine._phonemes_for_probe(name)
        checks += 3
    if dialect == 0x10000:
        assert engine.get_parameter(READ_EMOJI) == 1
        ordinary = sound('©', 3)
        engine.set_parameter(READ_EMOJI, 0)
        for emoji in ('😀', '😀😀', '👩🏽‍💻', '🇺🇸', '1️⃣', '©️'):
            assert sound([emoji, EciIndex(7)], 3) == (b'', [(7, 0)]), emoji
            checks += 1
        assert sound('Hello😀world', 0) == sound('Hello world', 0)
        assert ordinary[0] and sound('©', 3) == ordinary
        engine.set_parameter(READ_EMOJI, 1)
        assert sound('😀', 0)[0]
        checks += 3
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    lib = parser.parse_args().library.resolve()
    dialects = {language.id for language in LANGUAGES.values()} | {0x60001}
    total = 0
    for dialect in sorted(dialects):
        engine = DirectEciEngine(lib, dialect=dialect, encoding='utf8', native_voice=True)
        try:
            total += check(engine, dialect)
        finally:
            engine.close()
    print(f'{total} repeat checks passed across {len(dialects)} dialects')


if __name__ == '__main__':
    main()
