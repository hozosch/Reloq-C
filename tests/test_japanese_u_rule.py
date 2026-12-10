#!/usr/bin/env python3
"""Check the native u rule against the separately audited candidate model.

This verifies the complete finite two-to-four-mora spelling space, not its
speech quality. The reference model is also tested against speech separately.
"""
import argparse
import ctypes
import itertools
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_japanese_orthographic_u import CONSONANTS, annotation, pattern


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    args = parser.parse_args()
    lib = ctypes.CDLL(str(args.library.resolve()))
    rule = lib.reloq_japanese_simple_latin_cv
    rule.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                     ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    rule.restype = ctypes.c_int
    output = ctypes.create_string_buffer(64)
    written = ctypes.c_size_t()
    units = tuple(c + v for c in CONSONANTS for v in 'aiou')
    count = accepted = refused = 0
    for size in (2, 3, 4):
        for sequence in itertools.product(units, repeat=size):
            word = ''.join(sequence)
            if 'u' not in word:
                continue
            native = rule(word.encode('ascii'), len(word), output, len(output), ctypes.byref(written))
            if pattern(word):
                assert native == 1 and output.value.decode('ascii') == annotation(word), word
                accepted += 1
            else:
                assert native == 0 and written.value == 0, word
                refused += 1
            count += 1
    for word in ('sumika', 'kamusu', 'turoma', 'zunako', 'KAMUPAKI'):
        native = rule(word.encode('ascii'), len(word), output, len(output), ctypes.byref(written))
        assert native == 0 and written.value == 0, word
        count += 1
    print(f'Japanese u native/model: {count} spellings, {accepted} eligible, {refused + 5} refused')


if __name__ == '__main__':
    main()
