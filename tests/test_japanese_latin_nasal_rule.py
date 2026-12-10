#!/usr/bin/env python3
"""Check the native nasal candidate against its independently audited model.

This verifies the spelling-domain and buffer contract; it does not claim
that the candidate matches every speech reference or surrounding context.
"""
import argparse
import ctypes
import itertools
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_japanese_latin_nasal import CONSONANTS, VOWELS, annotation
from audit_japanese_latin_coverage import i_nasal_annotation, short_nasal_annotation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    args = parser.parse_args()
    lib = ctypes.CDLL(str(args.library.resolve()))
    rule = lib.reloq_japanese_simple_latin_nasal
    rule.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                     ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    rule.restype = ctypes.c_int
    output = ctypes.create_string_buffer(64)
    written = ctypes.c_size_t()
    units = tuple(c + v + n for c in CONSONANTS for v in VOWELS
                  if not (c in 'dtz' and v == 'i') for n in ('', 'n'))
    rng = random.Random(812611)
    count = accepted = refused = 0

    def check(word):
        nonlocal count, accepted, refused
        data = word.encode('ascii')
        output.value = b'untouched'
        written.value = 123
        status = rule(data, len(data), output, len(output), ctypes.byref(written))
        expected = annotation(word) or i_nasal_annotation(word) or short_nasal_annotation(word)
        if expected is not None:
            assert status == 1 and output.value.decode('ascii') == expected, word
            assert written.value == len(expected), word
            accepted += 1
        else:
            assert status == 0 and written.value == 0 and output.value == b'untouched', word
            refused += 1
        count += 1

    for size in (2, 3):
        for sequence in itertools.product(units, repeat=size):
            check(''.join(sequence))
    for c in ('', *'abcdefghijklmnopqrstuvwxyz'):
        for v in 'aeiou':
            check(c + v + 'n')
    for _ in range(50000):
        check(''.join(rng.choices(units, k=4)))
    for word in ('santa', 'binda', 'banna', 'koran', 'boron', 'PANDA', 'noanka',
                 'pan\x00da', '\x00an', 'a\x00n'):
        check(word)
    for word in ('in', 'man', 'can', 'sun', 'panda', 'binda', 'minkato'):
        data = word.encode('ascii')
        expected = annotation(word) or i_nasal_annotation(word) or short_nasal_annotation(word)
        assert expected
        for capacity in range(len(expected) + 1):
            output.value = b'untouched'
            written.value = 123
            status = rule(data, len(data), output, capacity, ctypes.byref(written))
            assert status == -1 and written.value == 0 and output.value == b'untouched', (word, capacity)
        status = rule(data, len(data), output, len(expected) + 1, ctypes.byref(written))
        assert status == 1 and output.value.decode('ascii') == expected, word
    print(f'Japanese nasal native/model: {count} spellings, {accepted} eligible, {refused} refused')


if __name__ == '__main__':
    main()
