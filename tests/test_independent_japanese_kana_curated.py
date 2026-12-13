#!/usr/bin/env python3
"""Exercise the curated model's independent reader and word-scoped bridge."""
import argparse
import ctypes as C
from pathlib import Path
import random
import string
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools')]
from audit_independent_source_kana import KanaCandidate, StopConsensusCandidate, Word
from audit_japanese_orthographic_patterns import english_words
from test_independent_japanese_kana import Model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'model', 'voicevox-model', 'cmu-index', 'oov-model', 'cmudict'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    lib = C.CDLL(str(args.library.resolve()))
    for name in ('rjp_kana_init', 'rjp_kana_init_voicevox', 'rjp_kana_init_curated'):
        fn = getattr(lib, name)
        fn.argtypes = [C.POINTER(Model), C.c_void_p, C.c_size_t]
        fn.restype = C.c_int
    raw, other = args.model.read_bytes(), args.voicevox_model.read_bytes()
    data, other_data = C.create_string_buffer(raw), C.create_string_buffer(other)
    model = Model()
    assert lib.rjp_kana_init_curated(C.byref(model), data, len(raw)) == 1
    assert not lib.rjp_kana_init(C.byref(model), data, len(raw))
    assert not lib.rjp_kana_init_voicevox(C.byref(model), data, len(raw))
    assert not lib.rjp_kana_init_curated(C.byref(model), other_data, len(other))
    assert not lib.rjp_kana_init_curated(C.byref(model), data, len(raw) - 1)
    corrupted = bytearray(raw)
    corrupted[36] ^= 1
    bad = C.create_string_buffer(bytes(corrupted))
    assert not lib.rjp_kana_init_curated(C.byref(model), bad, len(corrupted))

    baseline = KanaCandidate(args.library, args.voicevox_model, args.cmu_index, args.oov_model,
                             method='source_final_vowels', model_origin='voicevox')
    current = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                            method='source_final_vowels', model_origin='curated')
    consensus = StopConsensusCandidate(current, baseline)
    for word in ('windows', 'window', 'he'):
        assert consensus.word(word) == current.word(word) == current.word(word.upper()) == baseline.word(word)
    assert current.word('Windows') == current.word('windows')
    assert current.word('Window') == current.word('window')
    assert current.word('windows')[2] == current.word('window')[2] == 2
    assert current.word('he')[0] == 'ヒー'
    assert current.word('check')[0] == 'チェク'
    assert consensus.word('check')[0] == 'チェック'
    assert consensus.word('CHECK') == consensus.word('check')
    unchanged, written, result = C.create_string_buffer(b'untouched', 32), C.c_size_t(), Word()
    status = consensus.function(C.byref(current.model), C.byref(baseline.model),
        C.byref(current.cmu), C.byref(current.oov), b'check', 5, 5, 10,
        unchanged, 0, C.byref(written), C.byref(result))
    assert status == -1 and written.value == len('チェック'.encode('utf8'))
    assert unchanged.value == b'untouched' and (result.input_start, result.input_end) == (5, 10)
    status = consensus.function(C.byref(current.model), C.byref(baseline.model),
        C.byref(current.cmu), C.byref(current.oov), b'bad!', 4, 5, 9,
        unchanged, len(unchanged), C.byref(written), C.byref(result))
    assert not status and unchanged.value == b'untouched'

    english = english_words(args.cmudict)
    rng = random.Random(81216213)
    unknown = set()
    while len(unknown) < 10000:
        word = ''.join(rng.choices(string.ascii_lowercase, k=rng.randrange(1, 33)))
        if word not in english:
            unknown.add(word)
    for word in unknown:
        reading, _, kind, _ = current.word(word)
        assert reading and kind == 1 and not reading.isascii(), word
        improved, _, improved_kind, _ = consensus.word(word)
        assert improved and improved_kind == 1 and not improved.isascii(), word
        if improved != reading:
            assert reading[-1] in 'クプト' and improved == reading[:-1] + 'ッ' + reading[-1], word
    print('Curated research model: source validation, protected cases and '
          '10,000 unfamiliar spellings passed')


if __name__ == '__main__':
    main()
