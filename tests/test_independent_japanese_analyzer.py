#!/usr/bin/env python3
"""Compare a research-only C analyzer with a separate same-source oracle.

The oracle checks morphology and cost, not equivalence to OpenEVV's speech.
No oracle output is used to generate the dictionary or pronunciation rules.
"""
import argparse
import csv
import ctypes as C
import hashlib
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]

class Lexicon(C.Structure):
    _fields_ = [('bytes', C.c_void_p), ('size', C.c_size_t)] + [(n, C.c_uint32) for n in ('keys','records','index_offset','record_offset','pool_offset')]

class Matrix(C.Structure):
    _fields_ = [('bytes', C.c_void_p), ('size', C.c_size_t)] + [(n, C.c_uint32) for n in ('right_count','left_count','data_offset')]

class Lattice(C.Structure):
    _fields_ = [(n, C.c_void_p) for n in ('by_start','by_end','next_start','next_end','previous','score')] + [(n, C.c_size_t) for n in ('positions_capacity','candidates_capacity')]

class Analyzer(C.Structure):
    _fields_ = [('characters', C.c_void_p), ('character_capacity', C.c_size_t),
                ('candidates', C.c_void_p), ('metadata', C.c_void_p),
                ('candidate_capacity', C.c_size_t), ('candidate_count', C.c_size_t),
                ('path', C.c_void_p), ('path_capacity', C.c_size_t), ('lattice', Lattice)]

class Token(C.Structure):
    _fields_ = [(n, C.c_uint32) for n in ('covered_start','surface_start','end','record','category','unknown_index')] + [('is_unknown', C.c_int)]

class Range(C.Structure):
    _fields_ = [('first', C.c_uint32), ('count', C.c_uint32)]

class Row(C.Structure):
    _fields_ = [('field', C.c_char_p * 14)]

class UnknownRow(C.Structure):
    _fields_ = [('category', C.c_uint32), ('left_id', C.c_uint32), ('right_id', C.c_uint32), ('word_cost', C.c_int32), ('features', C.c_char_p)]


def compile_library(output):
    names = ('lexicon', 'lattice', 'matrix', 'unknown', 'analyzer')
    subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-fPIC', '-shared',
                    *[str(ROOT / 'experiments' / f'independent_japanese_{n}.c') for n in names],
                    '-o', str(output)], check=True)


def configure(lib):
    lib.reloq_jp_lexicon_init.argtypes = [C.POINTER(Lexicon), C.c_void_p, C.c_size_t]
    lib.reloq_jp_matrix_init.argtypes = [C.POINTER(Matrix), C.c_void_p, C.c_size_t]
    lib.reloq_jp_lexicon_max_key_bytes.argtypes = [C.POINTER(Lexicon)]
    lib.reloq_jp_lexicon_max_key_bytes.restype = C.c_size_t
    lib.reloq_jp_lexicon_row.argtypes = [C.POINTER(Lexicon), Range, C.c_uint32, C.POINTER(Row)]
    lib.rjp_unknown_row.argtypes = [C.c_uint32, C.c_size_t]
    lib.rjp_unknown_row.restype = C.POINTER(UnknownRow)
    lib.rjp_analyze.argtypes = [C.POINTER(Analyzer), C.POINTER(Lexicon), C.POINTER(Matrix), C.c_size_t,
                                C.c_void_p, C.c_size_t, C.POINTER(Token), C.c_size_t,
                                C.POINTER(C.c_size_t), C.POINTER(C.c_int64), C.POINTER(C.c_size_t)]
    lib.rjp_analyzer_dispose.argtypes = [C.POINTER(Analyzer)]


def sentences(source=None):
    fixed = [
        '', ' ', '  私は日本語を話します。  ', 'これはWindowsの音です。', 'これはwindowsの音です。',
        'Windowの音を聞きます。', 'windowを開きます。', 'NVDAの声を聞きます。',
        'he says hello', 'heの音', '猫の声を聞きます。', '東京に行きます。',
        '橋を渡る。', '箸を使う。', '雨の日に駅まで歩きました。',
        '今日の天気はいいですね。', '日本語とEnglishを混ぜる。',
        '日本語の文章を読み上げます。', '明日は学校へ行きます。',
        '彼は彼女に本を渡した。', '私の名前は山田です。',
        '一月一日に新しい本を買いました。', 'これはテストです！',
        'これは、正しい読み方でしょうか？', 'パソコンの音量を上げます。',
        '東京大学で日本語を勉強しています。', 'こんにちは、世界。',
        'あいうえお', 'カタカナ', '漢字', '0123456789',
        'abcdefghijklmnopqrstuvwxyz', '💻の音を聞く。',
        'ABC DEF', '日本語  Windows  の音', 'の', 'を', 'は',
        '生きる生命の人生', '昨日は友達と映画を見た。',
        '重い荷物を持って駅へ行きました。', 'この文章を読んでください。',
        'ABC\tDEF', '\t日本語\tを\t読む  ', 'x' * 24, 'x' * 25, 'x' * 26,
        'x' * 27, 'x' * 60, '漢' * 8, 'あ' * 12, '💻🌸', 'abc💻日本語',
    ]
    # Seeded combinations test ambiguous transitions as well as unknown runs;
    # these strings are authored here, not harvested from any legacy engine.
    pieces = ['私', '猫', '日本語', 'Windows', 'windows', 'Window', 'NVDA', 'he',
              'の', 'を', 'は', 'が', 'に', 'へ', 'です', '話す', '音',
              '読み', '文字', '学校', '今日', '雨', '。', '、', ' ', '2026']
    rng = random.Random(812026)
    generated = [''.join(rng.choices(pieces, k=rng.randint(2, 8))) for _ in range(500)]
    result = fixed + generated
    if source:
        # Broad morphological coverage from the public dictionary itself,
        # not from a legacy synthesizer or its output.
        with source.open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == 'ab4463fb4aa953986b4e4be13d332e5ca4bb0451615f34fdefc46c971ec8016e'
        words = set()
        with source.open(encoding='utf-8', newline='') as stream:
            for row in csv.reader(stream):
                word = row[0]
                if 1 <= len(word) <= 12 and re.fullmatch(r'[\u3041-\u3096\u30a1-\u30fa\u30fc\u4e00-\u9fff\u3005]+', word):
                    words.add(word)
        assert len(words) > 300000
        words = sorted(words)
        rng = random.Random(818181)
        result += [f'{rng.choice(words)}の{rng.choice(words)}を{rng.choice(words)}。' for _ in range(5000)]
    return result


def smoke(lib, lexicon, matrix, max_key):
    analyzer = Analyzer()
    try:
        # Latin spelling and Japanese particle readings remain available to
        # the caller. No Latin or particle sounds are synthesized here.
        for spelling in ('Windows', 'windows', 'Window', 'window', 'NVDA', 'he'):
            data = (spelling + 'の音を聞きます。').encode('utf-8')
            buf = C.create_string_buffer(data); output = (Token * (len(data) + 1))()
            needed = C.c_size_t(); total = C.c_int64(); trailing = C.c_size_t()
            rc = lib.rjp_analyze(C.byref(analyzer), C.byref(lexicon), C.byref(matrix), max_key,
                                 buf, len(data), output, len(output), C.byref(needed), C.byref(total), C.byref(trailing))
            assert rc == 0 and not trailing.value
            terms = [data[t.surface_start:t.end].decode('utf-8') for t in output[:needed.value]]
            assert terms == [spelling, 'の', '音', 'を', '聞き', 'ます', '。'], terms
            assert output[0].is_unknown
            for idx, reading in ((1, 'ノ'), (3, 'ヲ')):
                tok = output[idx]; row = Row()
                assert not tok.is_unknown and lib.reloq_jp_lexicon_row(C.byref(lexicon), Range(tok.record, 1), 0, C.byref(row))
                assert row.field[11].decode('utf-8') == reading
        print('Mixed Japanese/Latin tokens and particle data preserved')
    finally:
        lib.rjp_analyzer_dispose(C.byref(analyzer))


def compare(lib, lexicon, matrix, max_key, oracle_dir, oracle_exe, oracle_lib, source=None):
    analyzer = Analyzer()
    corpus = sentences(source)
    fmt = r'%m\t%H\t%ps\t%pe\t%pw\n'
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = str(oracle_lib)
    # MeCab line mode has no way to distinguish blank input from an empty
    # sentence; exercise empty/space separately below.
    nonempty = [s for s in corpus if s.strip()]
    result = subprocess.run([str(oracle_exe), '-r', '/dev/null', '-d', str(oracle_dir),
                             '-F', fmt, '-U', fmt, '-E', r'EOS\t%pc\n'],
                            input='\n'.join(nonempty) + '\n', text=True,
                            encoding='utf-8', stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, check=True)
    batches, current = [], []
    for line in result.stdout.splitlines():
        if line.startswith('EOS\t'):
            batches.append((current, int(line.split('\t')[1])))
            current = []
        else:
            surface, feature, start, end, cost = line.split('\t')
            current.append((surface, feature, int(start), int(end), int(cost)))
    assert len(batches) == len(nonempty), (len(batches), len(nonempty), result.stderr)
    mismatches = []
    starttime = time.monotonic()
    try:
        for text, (expected, expected_total) in zip(nonempty, batches):
            data = text.encode('utf-8')
            buf = C.create_string_buffer(data)
            output = (Token * (len(data) + 1))()
            needed = C.c_size_t(); total = C.c_int64(); trailing = C.c_size_t()
            rc = lib.rjp_analyze(C.byref(analyzer), C.byref(lexicon), C.byref(matrix), max_key,
                                 buf, len(data), output, len(output), C.byref(needed), C.byref(total), C.byref(trailing))
            assert rc == 0, (text, rc)
            got = []
            cursor = 0
            for tok in output[:needed.value]:
                assert tok.covered_start == cursor
                assert tok.covered_start <= tok.surface_start < tok.end <= len(data)
                surface = data[tok.surface_start:tok.end].decode('utf-8')
                if tok.is_unknown:
                    unknown = lib.rjp_unknown_row(tok.category, tok.unknown_index).contents
                    feature, cost = unknown.features.decode('utf-8'), unknown.word_cost
                else:
                    row = Row()
                    assert lib.reloq_jp_lexicon_row(C.byref(lexicon), Range(tok.record, 1), 0, C.byref(row))
                    feature = ','.join(v.decode('utf-8') for v in row.field[3:])
                    cost = int(row.field[2])
                got.append((surface, feature, tok.surface_start, tok.end, cost))
                cursor = tok.end
            assert cursor + trailing.value == len(data), text
            if got != expected or total.value != expected_total:
                mismatches.append((text, got, expected, total.value, expected_total))
        print(f'Compared {len(nonempty)} sentences in {time.monotonic()-starttime:.2f} s; differing paths: {len(mismatches)}')
        for text, got, exp, cost, expected_cost in mismatches[:8]:
            print('DIFFERENCE', repr(text), 'cost', cost, expected_cost)
            print(' ours:', got)
            print(' oracle:', exp)
        # Invalid UTF-8 must fail without modifying caller token storage.
        for data in [b'\x80', b'\xc0\x80', b'\xe0\x80\x80', b'\xed\xa0\x80', b'\xf4\x90\x80\x80', b'\xf0\x9f', b'abc\xff']:
            buf = C.create_string_buffer(data); output = (Token * 1)()
            output[0].end = 123456
            needed = C.c_size_t(); total = C.c_int64(); trailing = C.c_size_t()
            rc = lib.rjp_analyze(C.byref(analyzer), C.byref(lexicon), C.byref(matrix), max_key,
                                 buf, len(data), output, 1, C.byref(needed), C.byref(total), C.byref(trailing))
            assert rc == 3 and output[0].end == 123456, (data, rc)
        for data in [b'', b'   ']:
            buf = C.create_string_buffer(data)
            needed = C.c_size_t(); total = C.c_int64(); trailing = C.c_size_t()
            rc = lib.rjp_analyze(C.byref(analyzer), C.byref(lexicon), C.byref(matrix), max_key,
                                 buf, len(data), None, 0, C.byref(needed), C.byref(total), C.byref(trailing))
            assert rc == 0 and needed.value == 0 and trailing.value == len(data), (data, rc)
        data = '日本語の音'.encode(); buf = C.create_string_buffer(data); out = (Token * 1)()
        out[0].end = 987654
        needed = C.c_size_t(); total = C.c_int64(); trailing = C.c_size_t()
        rc = lib.rjp_analyze(C.byref(analyzer), C.byref(lexicon), C.byref(matrix), max_key,
                             buf, len(data), out, 1, C.byref(needed), C.byref(total), C.byref(trailing))
        assert rc == 1 and needed.value > 1 and out[0].end == 987654
    finally:
        lib.rjp_analyzer_dispose(C.byref(analyzer))
    return mismatches


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lexicon', type=Path, required=True)
    parser.add_argument('--matrix', type=Path, required=True)
    parser.add_argument('--oracle-dir', type=Path)
    parser.add_argument('--oracle-exe', type=Path)
    parser.add_argument('--oracle-lib', type=Path)
    parser.add_argument('--library', type=Path)
    parser.add_argument('--source', type=Path, help='Pinned source CSV for broader oracle comparison')
    parser.add_argument('--allow-differences', action='store_true')
    args = parser.parse_args()
    if any((args.oracle_dir, args.oracle_exe, args.oracle_lib)) and not all((args.oracle_dir, args.oracle_exe, args.oracle_lib)):
        parser.error('Supply all three oracle paths, or none')
    if args.source and not args.oracle_dir:
        parser.error('--source requires the oracle paths')
    with tempfile.TemporaryDirectory() as temp:
        library = args.library.resolve() if args.library else (Path(temp) / 'analyzer.so')
        if not args.library: compile_library(library)
        lib = C.CDLL(str(library)); configure(lib)
        lb = C.create_string_buffer(args.lexicon.read_bytes()); mb = C.create_string_buffer(args.matrix.read_bytes())
        lexicon = Lexicon(); matrix = Matrix()
        assert lib.reloq_jp_lexicon_init(C.byref(lexicon), lb, len(lb)-1)
        assert lib.reloq_jp_matrix_init(C.byref(matrix), mb, len(mb)-1)
        max_key = lib.reloq_jp_lexicon_max_key_bytes(C.byref(lexicon))
        assert max_key > 0
        print(f'Longest source key: {max_key} bytes')
        smoke(lib, lexicon, matrix, max_key)
        if args.oracle_dir:
            differences = compare(lib, lexicon, matrix, max_key, args.oracle_dir, args.oracle_exe, args.oracle_lib, args.source)
            if differences and not args.allow_differences: raise SystemExit(1)

if __name__ == '__main__': main()
