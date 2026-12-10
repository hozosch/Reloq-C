#!/usr/bin/env python3
"""Check native Kana stress projection against the independent source algorithm."""
import argparse
import ctypes as C
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_canonical_families import aligned_stress

VOWELS = ('AA', 'AE', 'AH', 'AO', 'AW', 'AY', 'EH', 'ER', 'EY', 'IH', 'IY', 'OW', 'OY', 'UH', 'UW')
CONSONANTS = ('B', 'CH', 'D', 'DH', 'F', 'G', 'HH', 'JH', 'K', 'L', 'M', 'N', 'NG',
              'P', 'R', 'S', 'SH', 'T', 'TH', 'V', 'W', 'Y', 'Z', 'ZH')
MORAE = (('ア', 'a'), ('イ', 'i'), ('ウ', 'u'), ('エ', 'e'), ('オ', 'o'),
         ('カ', 'a'), ('キ', 'i'), ('ク', 'u'), ('ケ', 'e'), ('コ', 'o'),
         ('シャ', 'a'), ('シュ', 'u'), ('ショ', 'o'), ('キャ', 'a'), ('キュ', 'u'),
         ('チョ', 'o'), ('ディ', 'i'), ('ファ', 'a'), ('ヴェ', 'e'), ('ニョ', 'o'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    args = p.parse_args()
    lib = C.CDLL(str(args.library.resolve()))
    lib.rjp_kana_project_stress.argtypes = [C.c_char_p, C.c_size_t, C.c_char_p, C.c_size_t, C.POINTER(C.c_size_t)]
    lib.rjp_kana_project_stress.restype = C.c_int
    rng = random.Random(81261221)
    for trial in range(10000):
        en_count, jp_count = rng.randrange(1, 9), rng.randrange(1, 9)
        primary = rng.randrange(en_count)
        phones = []
        for i in range(en_count):
            if rng.randrange(2):
                phones.append(rng.choice(CONSONANTS))
            phones.append(rng.choice(VOWELS) + ('1' if i == primary else rng.choice('002')))
        kana, groups, positions, mora = '', [], [], 0
        for i in range(jp_count):
            text, vowel = rng.choice(MORAE)
            kana += text
            mora += 1
            positions.append(mora)
            groups.append(vowel)
            if rng.randrange(4) == 0:
                kana += 'ー'
                mora += 1
            if rng.randrange(5) == 0:
                kana += 'ン'
                mora += 1
            if i + 1 < jp_count and rng.randrange(7) == 0:
                kana += 'ッ'
                mora += 1
        expected = aligned_stress(phones, groups)
        arpa, reading = ' '.join(phones).encode('ascii'), kana.encode('utf8')
        result = C.c_size_t(123)
        status = lib.rjp_kana_project_stress(arpa, len(arpa), reading, len(reading), C.byref(result))
        if expected is None:
            assert status == 0 and result.value == 0, (trial, phones, kana)
        else:
            assert status == 1 and result.value == positions[expected], (trial, phones, kana, expected, result.value)
    print('Kana stress projection: 10000 source-algorithm and mora-index comparisons passed')


if __name__ == '__main__':
    main()
