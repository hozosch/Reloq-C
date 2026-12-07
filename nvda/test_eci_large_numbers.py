"""Large cardinal ranges through the actual shared ECI speech frontend."""
import argparse
from pathlib import Path
import tempfile

from _reloq_eci_direct import DirectEciEngine, EciIndex, PROCESS_TAGS
from test_eci_german_clock_native import render


CASES = {
    0x10000: [('1000000000000000000', '1 quintillion'),
              ('2000000000000000001', '2 quintillion 1'),
              ('1,000,000,000,000,000,000', '1 quintillion')],
    0x10001: [('1000000000000000000', '1 quintillion')],
    0x20000: [('1000000000000', 'un billón'), ('21000000000000', 'veintiún billones'),
              ('121000000000000', 'ciento veintiún billones'),
              ('1000000000000000', 'mil billones'), ('1000000000000000000', 'un trillón')],
    0x20001: [('2000000000000', 'dos billones')],
    0x30000: [('1000000000000', 'un billion'), ('2000000000000000', '2 billiards')],
    0x30001: [('1000000000000', 'un billion')],
    0x40000: [('1000000000000', 'eine Billion'), ('1 000 000 000 000', 'eine Billion'),
              ('1\u00a0000\u00a0000\u00a0000\u00a0000', 'eine Billion'),
              ('2.000.000.000.000', '2 Billionen'),
              ('1000000000000000', 'eine Billiarde'), ('1000000000000000000', 'eine Trillion'),
              ('1001001001001001001', 'eine Trillion eine Billiarde eine Billion 1001001001')],
    0x50000: [('1000000000000', 'un bilione'), ('2000000000000000', '2 biliardi')],
    0x60000: [('1000000000000', '一万亿'), ('1010000000010', '一万亿零一百亿零一十'),
              ('10001000000000000', '一京零一万亿')],
    0x70000: [('1000000000000000', 'um quatrilhão'), ('2000000000000000', '2 quatrilhões')],
    0x80000: [('10000000000000000', '1京'), ('10001000000000000', '1京1兆')],
    0x90000: [('1000000000000000', 'yksi biljardi'), ('2000000000000000', '2 biljardia')],
    0xa0000: [('1000000000000', '일조'), ('1,000,000,000,000', '일조'),
              ('1000000000000000000', '백경'), ('1 000 000 000 000 000 000', '백경')],
    0x120000: [('1000000000000', 'ένα τρισεκατομμύριο'),
               ('1.000.000.000.000', 'ένα τρισεκατομμύριο'),
               ('1000000000000000000', 'ένα πεντάκις εκατομμύριο')],
    0x130000: [('1000000000000', 'un billón'), ('2000000000000', '2 billons')],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    checks = 0
    for dialect, cases in CASES.items():
        engine = DirectEciEngine(args.library.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
        baseline = (DirectEciEngine(args.baseline.resolve(), dialect=dialect,
                                    encoding='utf8', native_voice=True) if args.baseline else None)
        try:
            for digits, words in cases:
                observed = engine._phonemes_for_probe(digits)
                expected = engine._phonemes_for_probe(words)
                assert observed == expected, (hex(dialect), digits, observed, expected)
                checks += 1
            # Korean and Greek already handle these magnitudes internally;
            # their native number/word prosody need not be sample-identical.
            if dialect not in (0xa0000, 0x120000):
                for digits, words in cases[:1]:
                    assert render(engine, [digits, EciIndex(7)]) == render(engine, [words, EciIndex(7)]), (
                        hex(dialect), digits)
                    checks += 1
            if baseline:
                for text in ('123', '1000000000', '12345678901234567890',
                             '0123456789012', 'version1.2345678901234'):
                    assert engine._phonemes_for_probe(text) == baseline._phonemes_for_probe(text), (
                        hex(dialect), text)
                    checks += 1
                engine.set_parameter(PROCESS_TAGS, 1)
                baseline.set_parameter(PROCESS_TAGS, 1)
                text = '`ts1 1000000000000000000 `ts0'
                assert engine._phonemes_for_probe(text) == baseline._phonemes_for_probe(text), hex(dialect)
                checks += 1
        finally:
            engine.close()
            if baseline:
                baseline.close()
    # Ordinal indicators are not cardinal-number suffixes. The old native
    # ordinal behavior must survive even when a neighboring cardinal expands.
    for dialect in (0x20000, 0x20001, 0x50000, 0x70000, 0x130000):
        engine = DirectEciEngine(args.library.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
        baseline = (DirectEciEngine(args.baseline.resolve(), dialect=dialect,
                                    encoding='utf8', native_voice=True) if args.baseline else None)
        try:
            for number in ('1234567890121', '1234567890122', '1.234.567.890.121'):
                for marker in ('ª', 'º'):
                    for separator in ('', ' '):
                        text = number + separator + marker
                        assert engine._phonemes_for_probe(text), (hex(dialect), text)
                        checks += 1
                        if baseline:
                            assert engine._phonemes_for_probe(text) == baseline._phonemes_for_probe(text), (
                                hex(dialect), text)
                            assert render(engine, [text, EciIndex(7)]) == render(baseline, [text, EciIndex(7)]), (
                                hex(dialect), text)
                            checks += 2
                if dialect in (0x20000, 0x20001, 0x130000) and '.' not in number:
                    assert engine._phonemes_for_probe(number + 'ª') == engine._phonemes_for_probe(number + ' ª'), (
                        hex(dialect), number)
                    checks += 1
            if dialect in (0x20000, 0x20001):
                sentence = '1000000000000 y 1234567890121ª'
                reference = 'un billón y 1234567890121ª'
                assert engine._phonemes_for_probe(sentence) == engine._phonemes_for_probe(reference), hex(dialect)
                assert render(engine, [sentence, EciIndex(7)]) == render(engine, [reference, EciIndex(7)]), hex(dialect)
                checks += 2
        finally:
            engine.close()
            if baseline:
                baseline.close()
    # An explicit dictionary entry for a large numeric token still wins.
    for dialect, name in ((0x40000, 'DEUmain.dic'), (0x10000, 'ENUmain.dic')):
        with tempfile.TemporaryDirectory() as temporary:
            (Path(temporary) / name).write_bytes(b'1000000000000000000\tbanana\n')
            engine = DirectEciEngine(args.library.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
            try:
                engine.set_dictionary_path(temporary)
                assert engine._phonemes_for_probe('1000000000000000000') == engine._phonemes_for_probe('banana')
                checks += 1
            finally:
                engine.close()
    print(f'Large numbers: {checks} speech, phoneme, grouping, dictionary and unchanged-context checks')


if __name__ == '__main__':
    main()
