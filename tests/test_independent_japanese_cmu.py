#!/usr/bin/env python3
"""Compare every compact native lookup with the pinned CMUdict source."""
import argparse
import ctypes as C
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
from generate_japanese_latin_cmu import ENTRY, compile_cmu
from test_independent_japanese_oov import Model


class Index(C.Structure):
    _fields_ = [('bytes', C.c_void_p), ('size', C.c_size_t),
                ('model', C.POINTER(Model)), ('words', C.c_uint32),
                ('blocks', C.c_uint32), ('directory_at', C.c_uint32), ('data_at', C.c_uint32)]


class Match(C.Structure):
    _fields_ = [('at', C.c_uint32), ('variants', C.c_uint)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--index', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    args = p.parse_args()
    model_data, index_data = args.model.read_bytes(), args.index.read_bytes()
    expected, _ = compile_cmu(args.cmudict)
    assert index_data == expected
    lib = C.CDLL(str(args.library.resolve()))
    lib.rjp_oov_init.argtypes = [C.POINTER(Model), C.c_void_p, C.c_size_t]
    lib.rjp_cmu_init.argtypes = [C.POINTER(Index), C.c_void_p, C.c_size_t, C.POINTER(Model)]
    lib.rjp_cmu_find.argtypes = [C.POINTER(Index), C.c_char_p, C.c_size_t, C.POINTER(Match)]
    lib.rjp_cmu_variant.argtypes = [C.POINTER(Index), Match, C.c_uint, C.c_void_p,
                                   C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_uint)]
    model_raw, index_raw = C.create_string_buffer(model_data), C.create_string_buffer(index_data)
    model, index = Model(), Index()
    assert lib.rjp_oov_init(C.byref(model), model_raw, len(model_data)) == 1
    assert lib.rjp_cmu_init(C.byref(index), index_raw, len(index_data), C.byref(model)) == 1
    assert index.words == 124101 and index.blocks == 3879
    for n in (0, 1, 67, 68, 100, len(index_data) - 1):
        assert lib.rjp_cmu_init(C.byref(Index()), index_raw, n, C.byref(model)) == 0
    for at in (0, 8, 12, 16, 20, 24, 28, 32, 36, 68,
               index.data_at - 4, index.data_at, index.data_at + 1):
        broken = bytearray(index_data)
        broken[at] ^= 0xff
        buf = C.create_string_buffer(bytes(broken))
        assert lib.rjp_cmu_init(C.byref(Index()), buf, len(broken), C.byref(model)) == 0, at
    words = {}
    for line in args.cmudict.read_text(encoding='utf8').splitlines():
        parsed = ENTRY.fullmatch(line)
        if parsed:
            word, number, phones = parsed.groups()
            words.setdefault(word, []).append((int(number or '1'), ' '.join(phones.split())))
    output, match, written, number = C.create_string_buffer(1024), Match(), C.c_size_t(), C.c_uint()
    total = 0
    for word, variants in words.items():
        raw = word.encode('ascii')
        assert lib.rjp_cmu_find(C.byref(index), raw, len(raw), C.byref(match)) == 1, word
        assert match.variants == len(variants), word
        for i, (expected_number, expected_phones) in enumerate(sorted(variants)):
            assert lib.rjp_cmu_variant(C.byref(index), match, i, output, len(output),
                                       C.byref(written), C.byref(number)) == 1, word
            assert (number.value, output.value.decode(), written.value) == (
                expected_number, expected_phones, len(expected_phones)), (word, i)
            total += 1
    for word in ('WINDOWS', 'WiNdOw', 'he', "O'CLOCK"):
        raw = word.encode('ascii')
        assert lib.rjp_cmu_find(C.byref(index), raw, len(raw), C.byref(match)) == 1
        assert lib.rjp_cmu_variant(C.byref(index), match, 0, output, len(output),
                                   C.byref(written), C.byref(number)) == 1
        expected_length = written.value
        for capacity in range(expected_length + 1):
            output.value = b'untouched'
            assert lib.rjp_cmu_variant(C.byref(index), match, 0, output, capacity,
                                       C.byref(written), C.byref(number)) == -1
            assert written.value == expected_length and output.value == b'untouched'
    rng = random.Random(81261212)
    missing = 0
    for i in range(10000):
        raw = ''.join(rng.choices('abcdefghijklmnopqrstuvwxyz', k=rng.randrange(1, 32))).encode()
        found = lib.rjp_cmu_find(C.byref(index), raw, len(raw), C.byref(match))
        assert bool(found) == (raw.decode() in words)
        missing += not found
    for raw in (b'', b"'word", b"word'", b'bad-thing', b'abc\x00def', b'\xffa', b'a' * 256):
        assert lib.rjp_cmu_find(C.byref(index), raw, len(raw), C.byref(match)) == 0
    print(f'Compact CMU index: {len(words)} words, {total} source variants, '
          f'{missing} unknown spellings, corrupted data and buffer checks passed')


if __name__ == '__main__':
    main()
