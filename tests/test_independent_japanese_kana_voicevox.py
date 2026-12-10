#!/usr/bin/env python3
"""Verify the independently generated VOICEVOX-source model and C reader."""
import argparse
import ctypes as C
from pathlib import Path
import random
import string
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_independent_source_kana import KanaCandidate
from generate_independent_japanese_kana import encode, fit, predict, romanizations, split_for_validation
from generate_independent_japanese_kana_voicevox import SOURCE_SHA256, source_pairs
from test_independent_japanese_kana import Model


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'model', 'neologd-model', 'dataset', 'cmu-index', 'oov-model'):
        p.add_argument('--' + name, type=Path, required=True)
    args = p.parse_args()
    rows = list(source_pairs(args.dataset))
    table, stats = fit(rows, romanizations())
    data = args.model.read_bytes()
    expected, _ = encode(table, SOURCE_SHA256)
    assert data == expected
    assert stats['training_words'] == 99185 and stats['validation_words'] == 18434
    assert stats['rules'] == 472654
    lib = C.CDLL(str(args.library.resolve()))
    for function in (lib.rjp_kana_init, lib.rjp_kana_init_voicevox):
        function.argtypes = [C.POINTER(Model), C.c_void_p, C.c_size_t]
        function.restype = C.c_int
    lib.rjp_kana_predict.argtypes = [C.POINTER(Model), C.c_char_p, C.c_size_t,
                                     C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
    storage, model = C.create_string_buffer(data), Model()
    assert lib.rjp_kana_init_voicevox(C.byref(model), storage, len(data)) == 1
    assert model.rules == 472654 and model.labels == 265
    assert not lib.rjp_kana_init(C.byref(Model()), storage, len(data))
    other = args.neologd_model.read_bytes()
    other_storage = C.create_string_buffer(other)
    assert lib.rjp_kana_init(C.byref(Model()), other_storage, len(other))
    assert not lib.rjp_kana_init_voicevox(C.byref(Model()), other_storage, len(other))
    for length in (0, 1, 7, 99, 100, len(data)-1):
        assert not lib.rjp_kana_init_voicevox(C.byref(Model()), storage, length)
    for offset in (0, 8, 12, 16, 20, 24, 28, 32, 36, 68, model.string_at):
        corrupt = bytearray(data)
        corrupt[offset] ^= 0xff
        raw = C.create_string_buffer(bytes(corrupt))
        assert not lib.rjp_kana_init_voicevox(C.byref(Model()), raw, len(corrupt)), offset
    rng = random.Random(81261220)
    words = [word for word, _ in rows if split_for_validation(word)]
    words.extend(''.join(rng.choices(string.ascii_lowercase, k=rng.randrange(1, 33)))
                 for _ in range(10000))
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
        assert lib.rjp_kana_predict(C.byref(model), word.upper().encode(), len(raw),
                                    output, len(output), C.byref(written)) == 1
        assert output.value == wanted
    for raw in (b'', b"don't", b'bad-thing', b'abc\x00def', b'\xffa', 'abcの'.encode(), b'a'*4097):
        output.value = b'unchanged'
        assert not lib.rjp_kana_predict(C.byref(model), raw, len(raw), output, len(output), C.byref(written))
        assert written.value == 0 and output.value == b'unchanged'
    candidate = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model, model_origin='voicevox')
    assert candidate.word('he')[0] == candidate.word('HE')[0] == 'ヒー'
    assert candidate.word('windows')[0] == candidate.word('Windows')[0]
    assert candidate.word('window')[0] == candidate.word('Window')[0]
    print(f'VOICEVOX-source Kana model: {len(words)} C/source comparisons, {produced} nonempty; '
          'origin, malformed data, casing and bounds checks passed')


if __name__ == '__main__':
    main()
