#!/usr/bin/env python3
"""Exercise the experimental Kana bridge with real independent analyzer tokens."""
import argparse
import ctypes as C
from pathlib import Path
import re

import test_independent_japanese_analyzer as jp
from test_independent_japanese_kana import Model as KanaModel
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model as OovModel

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_independent_source_kana import KanaCandidate, Word


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--model-origin', choices=('neologd', 'voicevox', 'curated'), default='neologd')
    p.add_argument('--secondary-model', type=Path)
    p.add_argument('--cmu-index', type=Path, required=True)
    p.add_argument('--oov-model', type=Path, required=True)
    p.add_argument('--lexicon', type=Path, required=True)
    p.add_argument('--matrix', type=Path, required=True)
    args = p.parse_args()
    candidate = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                              model_origin=args.model_origin)
    secondary = (KanaCandidate(args.library, args.secondary_model, args.cmu_index, args.oov_model,
                               model_origin='voicevox') if args.secondary_model else None)
    lib = candidate.lib
    jp.configure(lib)
    functions = (lib.rjp_kana_candidate_for_token, lib.rjp_english_kana_candidate_for_token,
                 lib.rjp_kana_final_vowels_candidate_for_token)
    for function in functions:
        function.argtypes = [C.POINTER(KanaModel), C.POINTER(Index), C.POINTER(OovModel),
            C.c_void_p, C.c_size_t, C.POINTER(jp.Token), C.c_void_p, C.c_size_t,
            C.POINTER(C.c_size_t), C.POINTER(Word)]
        function.restype = C.c_int
    consensus = lib.rjp_kana_stop_consensus_candidate_for_token
    consensus.argtypes = [C.POINTER(KanaModel), C.POINTER(KanaModel), C.POINTER(Index),
        C.POINTER(OovModel), C.c_void_p, C.c_size_t, C.POINTER(jp.Token), C.c_void_p,
        C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(Word)]
    consensus.restype = C.c_int
    lex_bytes = args.lexicon.read_bytes()
    mat_bytes = args.matrix.read_bytes()
    lex_buf, mat_buf = C.create_string_buffer(lex_bytes), C.create_string_buffer(mat_bytes)
    lexicon, matrix, analyzer = jp.Lexicon(), jp.Matrix(), jp.Analyzer()
    assert lib.reloq_jp_lexicon_init(C.byref(lexicon), lex_buf, len(lex_bytes))
    assert lib.reloq_jp_matrix_init(C.byref(matrix), mat_buf, len(mat_bytes))
    max_key = lib.reloq_jp_lexicon_max_key_bytes(C.byref(lexicon))
    assert max_key
    canonical = {}
    tested = consensus_tested = 0
    words = ('Windows', 'windows', 'Window', 'window', 'he', 'HE', 'computer', 'nVDA',
             'bromiscar', 'barrier', 'carrier')
    if secondary:
        words += ('check',)
    try:
        for word in words:
            for sentence in ('これは' + word + 'の音を聞きます。', ' ' + word + ' を使います。'):
                original = sentence.encode('utf8')
                data = C.create_string_buffer(original)
                tokens = (jp.Token * (len(original) + 1))()
                needed, total, trailing = C.c_size_t(), C.c_int64(), C.c_size_t()
                assert lib.rjp_analyze(C.byref(analyzer), C.byref(lexicon), C.byref(matrix), max_key,
                    data, len(original), tokens, len(tokens), C.byref(needed), C.byref(total), C.byref(trailing)) == 0
                surfaces = [original[t.surface_start:t.end].decode('utf8') for t in tokens[:needed.value]]
                assert word in surfaces and 'を' in surfaces
                if 'の' in sentence:
                    assert 'の' in surfaces
                for tok, surface in zip(tokens[:needed.value], surfaces):
                    for function in functions:
                        output, written, result = C.create_string_buffer(b'unchanged', 1024), C.c_size_t(), Word()
                        status = function(C.byref(candidate.model), C.byref(candidate.cmu),
                            C.byref(candidate.oov), data, len(original), C.byref(tok), output,
                            len(output), C.byref(written), C.byref(result))
                        if surface == word:
                            assert status == 1 and written.value and result.input_start == tok.surface_start
                            assert result.input_end == tok.end
                            reading = output.value.decode('utf8')
                            if word.lower() == 'he':
                                assert reading == 'ヒー' and result.stress_mora == 1
                            if (args.model_origin == 'voicevox' and word in ('barrier', 'carrier') and
                                    function is functions[2]):
                                assert reading.endswith('ー')
                            if word.lower() in ('windows', 'window'):
                                assert result.kind == 2
                                canonical.setdefault(word.lower(), reading)
                                assert canonical[word.lower()] == reading
                            tested += 1
                        else:
                            assert not re.fullmatch('[A-Za-z]+', surface), surface
                            assert status == 0 and output.value == b'unchanged'
                    if secondary:
                        output, written, result = C.create_string_buffer(b'unchanged', 1024), C.c_size_t(), Word()
                        status = consensus(C.byref(candidate.model), C.byref(secondary.model),
                            C.byref(candidate.cmu), C.byref(candidate.oov), data, len(original),
                            C.byref(tok), output, len(output), C.byref(written), C.byref(result))
                        if surface == word:
                            assert status == 1 and written.value and result.input_start == tok.surface_start
                            assert result.input_end == tok.end
                            if word == 'check':
                                assert output.value.decode('utf8') == 'チェック'
                            consensus_tested += 1
                        else:
                            assert status == 0 and output.value == b'unchanged'
                    if surface in ('の', 'を'):
                        assert not tok.is_unknown
                        row = jp.Row()
                        assert lib.reloq_jp_lexicon_row(C.byref(lexicon), jp.Range(tok.record, 1), 0, C.byref(row))
                        assert row.field[11].decode('utf8') == ('ノ' if surface == 'の' else 'ヲ')
                assert data.raw[:len(original)] == original
    finally:
        lib.rjp_analyzer_dispose(C.byref(analyzer))
    assert tested == len(words) * 2 * len(functions)
    assert consensus_tested == (len(words) * 2 if secondary else 0)
    print(f'{tested} selected analyzer candidates and {consensus_tested} consensus candidates '
          'preserved Japanese particles, offsets and input text')


if __name__ == '__main__':
    main()
