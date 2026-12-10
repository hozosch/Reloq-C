#!/usr/bin/env python3
"""Check Kana-accent context hints against their independent source rules."""
import argparse
import ctypes as C
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_independent_japanese_kana_accent import (DESTINATION, held_out, morae,
    predict, source_readings, fit, render)


class Hint(C.Structure):
    _fields_ = [('stress_mora', C.c_size_t), ('observations', C.c_uint),
                ('votes', C.c_uint), ('level', C.c_uint)]


def compiled_rules():
    source = DESTINATION.read_text(encoding='utf8')
    entries = re.findall(r'\{UINT64_C\(0x([0-9a-f]{16})\), (\d+), (\d+), (\d+)\}', source)
    rules = {int(key, 16): (int(count), int(votes), int(offset))
             for key, count, votes, offset in entries}
    if len(rules) != len(entries) or len(rules) != 132:
        raise ValueError('Compiled accent rule count changed')
    return rules


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--naist', type=Path, help='also validate every unique pinned source reading')
    args = p.parse_args()
    lib = C.CDLL(str(args.library.resolve()))
    lib.rjp_kana_source_accent.argtypes = [C.c_char_p, C.c_size_t, C.POINTER(Hint)]
    lib.rjp_kana_source_accent.restype = C.c_int
    rules = compiled_rules()

    def check(reading):
        raw, result = reading.encode('utf8'), Hint()
        expected = predict(reading, rules)
        status = lib.rjp_kana_source_accent(raw, len(raw), C.byref(result))
        if expected is None:
            assert status == 0 and not result.stress_mora and not result.observations, reading
        else:
            assert status == 1, reading
            assert (result.stress_mora, result.observations, result.votes, result.level) == expected, reading
        return expected

    rng = random.Random(8121019)
    bases = ('ア', 'イ', 'カ', 'キ', 'ク', 'シ', 'ス', 'セ', 'チ', 'ツ', 'ニ', 'ヒ',
             'フ', 'ホ', 'ミ', 'ラ', 'リ', 'ル', 'レ', 'ロ', 'バ', 'パ', 'ピ', 'ゴ')
    for _ in range(10000):
        groups = []
        for i in range(rng.randint(1, 16)):
            groups.append(rng.choice(bases))
            if rng.randrange(5) == 0:
                groups.append(rng.choice(('ャ', 'ュ', 'ョ', 'ィ', 'ェ')))
            if rng.randrange(5) == 0:
                groups.append('ー')
            if rng.randrange(5) == 0:
                groups.append('ン')
            if i < 15 and rng.randrange(7) == 0:
                groups.append('ッ')
        if groups[-1] == 'ッ':
            groups.pop()
        check(''.join(groups))
    for raw in (b'', b'he', b'\xff', 'ャア'.encode(), 'アッ'.encode(), 'アーー'.encode(),
                'アンー'.encode(), 'カャャ'.encode()):
        result = Hint(123, 123, 123, 123)
        assert not lib.rjp_kana_source_accent(raw, len(raw), C.byref(result)), raw
        assert not result.stress_mora and not result.observations and not result.votes
    if args.naist:
        readings = source_readings(args.naist)
        rebuilt, stats = fit(readings)
        assert rules == rebuilt and DESTINATION.read_text(encoding='utf8') == render(rebuilt, stats)
        covered = correct = 0
        for reading, index in readings:
            expected = check(reading)
            if held_out(reading) and expected:
                starts = [i + 1 for i, group in enumerate(morae(reading)) if group not in 'ーンッ']
                covered += 1
                correct += expected[0] == starts[index]
        assert (len(readings), covered, correct) == (15141, 739, 679)
        print(f'Kana source accent: 10,000 synthetic readings and {len(readings)} source readings; '
              f'held coverage {covered}, agreement {correct}')
    else:
        print('Kana source accent: 10,000 synthetic readings and malformed inputs passed')


if __name__ == '__main__':
    main()
