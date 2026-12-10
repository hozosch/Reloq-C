#!/usr/bin/env python3
"""Compare portable C Kana inference with independently generated rules."""
import argparse
import ctypes as C
from pathlib import Path
import random
import string
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_independent_japanese_kana import encode, fit, predict, romanizations, source_pairs, split_for_validation


class Model(C.Structure):
    _fields_ = [('bytes', C.c_void_p), ('size', C.c_size_t),
                ('rules', C.c_uint32), ('labels', C.c_uint32),
                ('rule_at', C.c_uint32), ('label_at', C.c_uint32), ('string_at', C.c_uint32)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--neologd', type=Path, required=True)
    args = p.parse_args()
    rows = list(source_pairs(args.neologd))
    table, stats = fit(rows, romanizations())
    expected, _ = encode(table)
    data = args.model.read_bytes()
    assert data == expected
    assert stats['training_words'] == 25716 and stats['validation_words'] == 4691
    lib = C.CDLL(str(args.library.resolve()))
    lib.rjp_kana_init.argtypes = [C.POINTER(Model), C.c_void_p, C.c_size_t]
    lib.rjp_kana_predict.argtypes = [C.POINTER(Model), C.c_char_p, C.c_size_t,
                                     C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
    storage, model = C.create_string_buffer(data), Model()
    assert lib.rjp_kana_init(C.byref(model), storage, len(data)) == 1
    assert model.rules == 99922 and model.labels == 244
    for length in (0, 1, 7, 99, 100, len(data)-1):
        assert lib.rjp_kana_init(C.byref(Model()), storage, length) == 0
    for offset in (0, 8, 12, 16, 20, 24, 28, 32, 36, 68, model.string_at):
        corrupted = bytearray(data)
        corrupted[offset] ^= 0xff
        raw = C.create_string_buffer(bytes(corrupted))
        assert lib.rjp_kana_init(C.byref(Model()), raw, len(corrupted)) == 0, offset
    # Force duplicate/sorted rule keys and an invalid label reference.
    for edit in ('duplicate-key', 'invalid-label', 'invalid-offset'):
        corrupted = bytearray(data)
        if edit == 'duplicate-key':
            corrupted[model.rule_at+10:model.rule_at+18] = corrupted[model.rule_at:model.rule_at+8]
        elif edit == 'invalid-label':
            corrupted[model.rule_at+8:model.rule_at+10] = b'\xff\xff'
        else:
            corrupted[model.label_at+4:model.label_at+8] = b'\xff\xff\xff\xff'
        raw = C.create_string_buffer(bytes(corrupted))
        assert lib.rjp_kana_init(C.byref(Model()), raw, len(corrupted)) == 0, edit
    rng = random.Random(81261220)
    words = [word for word, _ in rows if split_for_validation(word)]
    words.extend(''.join(rng.choices(string.ascii_lowercase, k=rng.randrange(1, 33)))
                 for _ in range(10000))
    words.extend(('he', 'windows', 'Window', 'NVDA', 'computer', 'bromiscar', 'platabonga'))
    output, written = C.create_string_buffer(8192), C.c_size_t()
    produced = 0
    for word in words:
        raw = word.encode('ascii')
        wanted = predict(word, table).encode('utf8')
        output.value = b'unchanged'
        status = lib.rjp_kana_predict(C.byref(model), raw, len(raw), output, len(output), C.byref(written))
        if wanted:
            assert status == 1 and output.value == wanted and written.value == len(wanted), word
            produced += 1
        else:
            assert status == 0 and written.value == 0 and output.value == b'unchanged', word
    for word in ('he', 'windows', 'computer', 'bromiscar'):
        raw, wanted = word.encode('ascii'), predict(word, table).encode('utf8')
        assert wanted
        for capacity in range(len(wanted) + 1):
            output.value = b'unchanged'
            status = lib.rjp_kana_predict(C.byref(model), raw, len(raw), output, capacity, C.byref(written))
            assert status == -1 and written.value == len(wanted) and output.value == b'unchanged'
        assert lib.rjp_kana_predict(C.byref(model), raw, len(raw), output, len(wanted)+1, C.byref(written)) == 1
        assert output.value == wanted
    for raw in (b'', b"don't", b'bad-thing', b'abc\x00def', b'\xffa', 'abcの'.encode(), b'a'*4097):
        output.value = b'unchanged'
        assert lib.rjp_kana_predict(C.byref(model), raw, len(raw), output, len(output), C.byref(written)) == 0
        assert written.value == 0 and output.value == b'unchanged'
    print(f'Independent Kana model: {len(words)} C/source comparisons, {produced} nonempty; '
          'malformed data, casing and bounds checks passed')


if __name__ == '__main__':
    main()
