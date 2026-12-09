#!/usr/bin/env python3
"""Exercise the experimental native Japanese lexicon, including corruption."""
import argparse
import csv
import ctypes
import random
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_independent_japanese_lexicon import compile_rows, HEADER, INDEX, RECORD
from generate_japanese_loanwords import NAIST_SHA256, checked


class Lexicon(ctypes.Structure):
    _fields_ = [('bytes', ctypes.POINTER(ctypes.c_ubyte)), ('size', ctypes.c_size_t),
                ('keys', ctypes.c_uint32), ('records', ctypes.c_uint32),
                ('index_offset', ctypes.c_uint32), ('record_offset', ctypes.c_uint32),
                ('pool_offset', ctypes.c_uint32)]


class Range(ctypes.Structure):
    _fields_ = [('first', ctypes.c_uint32), ('count', ctypes.c_uint32)]


class Row(ctypes.Structure):
    _fields_ = [('field', ctypes.c_char_p * 14)]


def build_library(folder, provided=None):
    target = provided.resolve() if provided else folder / 'independent-japanese-lexicon.so'
    if provided is None:
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-pedantic', '-shared', '-fPIC',
                        str(ROOT / 'experiments/independent_japanese_lexicon.c'),
                        '-o', str(target)], check=True)
    lib = ctypes.CDLL(str(target))
    lib.reloq_jp_lexicon_init.argtypes = [ctypes.POINTER(Lexicon), ctypes.c_void_p, ctypes.c_size_t]
    lib.reloq_jp_lexicon_init.restype = ctypes.c_int
    lib.reloq_jp_lexicon_find.argtypes = [ctypes.POINTER(Lexicon), ctypes.c_char_p,
                                          ctypes.c_size_t, ctypes.POINTER(Range)]
    lib.reloq_jp_lexicon_find.restype = ctypes.c_int
    lib.reloq_jp_lexicon_row.argtypes = [ctypes.POINTER(Lexicon), Range,
                                         ctypes.c_uint32, ctypes.POINTER(Row)]
    lib.reloq_jp_lexicon_row.restype = ctypes.c_int
    return lib


def init(lib, data, expected=True):
    buffer = ctypes.create_string_buffer(bytes(data))
    lexicon = Lexicon()
    answer = bool(lib.reloq_jp_lexicon_init(ctypes.byref(lexicon), buffer, len(data)))
    assert answer == expected, ('init', expected, answer)
    return lexicon, buffer


def lookup(lib, lexicon, key):
    raw = key.encode('utf8')
    found = Range()
    if not lib.reloq_jp_lexicon_find(ctypes.byref(lexicon), raw, len(raw), ctypes.byref(found)):
        return []
    result = []
    for i in range(found.count):
        row = Row()
        assert lib.reloq_jp_lexicon_row(ctypes.byref(lexicon), found, i, ctypes.byref(row))
        result.append(tuple(field.decode('utf8') for field in row.field))
    invalid = Row()
    assert not lib.reloq_jp_lexicon_row(ctypes.byref(lexicon), found, found.count,
                                       ctypes.byref(invalid))
    return result


def fixture_tests(lib, folder):
    rows = [
        ['橋','1','2','100','名詞','一般','*','*','*','*','橋','ハシ','ハシ','2/2','C1'],
        ['橋','2','3','200','名詞','固有名詞','*','*','*','*','橋','ハシ','ハシ','1/2','C2'],
        ['箸','3','4','300','名詞','一般','*','*','*','*','箸','ハシ','ハシ','1/2','C1'],
        ['はし','4','5','400','名詞','一般','*','*','*','*','はし','ハシ','ハシ','0/2','*'],
        ['hello','5','6','500','名詞','一般','*','*','*','*','hello','ハロー','ハロー','1/3',''],
    ]
    first, second = folder / 'a.bin', folder / 'b.bin'
    info = compile_rows(iter(rows), first, b'\x11' * 32)
    compile_rows(iter(rows), second, b'\x11' * 32)
    assert first.read_bytes() == second.read_bytes(), 'generation is not deterministic'
    assert info['distinct_surfaces'] == 4 and info['records'] == 5
    data = first.read_bytes()
    for bad_rows in ([['short']], [['x\0y'] + ['*'] * 14]):
        try:
            compile_rows(iter(bad_rows), first, b'\x11' * 32)
        except ValueError:
            pass
        else:
            raise AssertionError('Malformed source row was accepted')
        assert first.read_bytes() == data, 'A failed generation overwrote the prior index'
    lexicon, buffer = init(lib, data)
    assert lexicon.keys == 4 and lexicon.records == 5
    assert lookup(lib, lexicon, '橋') == [tuple(row[1:]) for row in rows[:2]]
    assert lookup(lib, lexicon, '箸') == [tuple(rows[2][1:])]
    assert lookup(lib, lexicon, 'はし') == [tuple(rows[3][1:])]
    assert lookup(lib, lexicon, 'hello') == [tuple(rows[4][1:])]
    assert lookup(lib, lexicon, 'Hello') == []
    assert lookup(lib, lexicon, '橋x') == []
    assert lookup(lib, lexicon, '') == []
    bad_range = Range(0xffffffff, 2)
    assert not lib.reloq_jp_lexicon_row(ctypes.byref(lexicon), bad_range, 0, ctypes.byref(Row()))
    # Keep the borrowed input buffer alive throughout every lookup above.
    assert buffer is not None

    mutations = []
    mutations.append(data[:HEADER.size - 1])
    bad = bytearray(data); bad[0] ^= 0xff; mutations.append(bad)
    bad = bytearray(data); struct.pack_into('<I', bad, 8, 999); mutations.append(bad)
    bad = bytearray(data); struct.pack_into('<I', bad, 20, 0); mutations.append(bad)
    bad = bytearray(data); struct.pack_into('<I', bad, HEADER.size, 0xffffffff); mutations.append(bad)
    bad = bytearray(data); struct.pack_into('<I', bad, HEADER.size + 8, 0xffffffff); mutations.append(bad)
    bad = bytearray(data)
    p = HEADER.size
    q = p + (info['distinct_surfaces'] - 1) * INDEX.size
    a, b = struct.unpack_from('<I', bad, p)[0], struct.unpack_from('<I', bad, q)[0]
    struct.pack_into('<I', bad, p, b); struct.pack_into('<I', bad, q, a); mutations.append(bad)
    bad = bytearray(data)
    records_start = HEADER.size + info['distinct_surfaces'] * INDEX.size
    struct.pack_into('<I', bad, records_start, 0xffffffff); mutations.append(bad)
    bad = bytearray(data); bad[-1] = 0xff; mutations.append(bad)
    for bad in mutations:
        init(lib, bad, expected=False)
    print(f'Independent Japanese lexicon: fixture variants, exact lookup and {len(mutations)} corruptions passed')


def full_tests(lib, source, index, all_rows=False):
    checked(source, NAIST_SHA256)
    data = index.read_bytes()
    start = time.perf_counter()
    lexicon, buffer = init(lib, data)
    validation_seconds = time.perf_counter() - start
    assert lexicon.keys == 400185 and lexicon.records == 486757
    start = time.perf_counter()
    checked_rows = 0
    with source.open(encoding='utf8', newline='') as stream:
        if all_rows:
            for row in csv.reader(stream):
                assert tuple(row[1:]) in lookup(lib, lexicon, row[0]), row[0]
                checked_rows += 1
        else:
            sample = []
            rng = random.Random(81061209)
            for i, row in enumerate(csv.reader(stream)):
                if i < 2048:
                    sample.append(row)
                else:
                    j = rng.randrange(i + 1)
                    if j < len(sample):
                        sample[j] = row
            for row in sample:
                assert tuple(row[1:]) in lookup(lib, lexicon, row[0]), row[0]
                checked_rows += 1
    query_seconds = time.perf_counter() - start
    assert buffer is not None
    print(f'Pinned NAIST source: {checked_rows} {"source" if all_rows else "sampled"} rows preserved; '
          f'validation {validation_seconds:.3f}s, query {query_seconds:.3f}s on this host')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--compiled', type=Path)
    parser.add_argument('--library', type=Path, help='Prebuilt experimental shared library')
    parser.add_argument('--all-rows', action='store_true')
    args = parser.parse_args()
    if (args.source is None) != (args.compiled is None):
        parser.error('--source and --compiled must be provided together')
    if args.all_rows and args.source is None:
        parser.error('--all-rows requires --source and --compiled')
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        lib = build_library(folder, args.library)
        fixture_tests(lib, folder)
        if args.source:
            full_tests(lib, args.source, args.compiled, args.all_rows)


if __name__ == '__main__':
    main()
