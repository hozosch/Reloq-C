#!/usr/bin/env python3
"""Check independent connection costs, file bounds and a separate oracle."""
import argparse
import ctypes
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_independent_japanese_matrix import compile_matrix, HEADER, SOURCE_SHA256


class Matrix(ctypes.Structure):
    _fields_ = [('bytes', ctypes.POINTER(ctypes.c_ubyte)), ('size', ctypes.c_size_t),
                ('right_count', ctypes.c_uint32), ('left_count', ctypes.c_uint32),
                ('data_offset', ctypes.c_uint32)]


def open_library(folder, provided=None):
    target = provided.resolve() if provided else folder / 'independent-japanese-matrix.so'
    if provided is None:
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-pedantic', '-shared', '-fPIC',
                        str(ROOT / 'experiments/independent_japanese_matrix.c'),
                        '-o', str(target)], check=True)
    lib = ctypes.CDLL(str(target))
    lib.reloq_jp_matrix_init.argtypes = [ctypes.POINTER(Matrix), ctypes.c_void_p, ctypes.c_size_t]
    lib.reloq_jp_matrix_init.restype = ctypes.c_int
    lib.reloq_jp_matrix_connection.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                               ctypes.c_uint32, ctypes.POINTER(ctypes.c_int32)]
    lib.reloq_jp_matrix_connection.restype = ctypes.c_int
    return lib


def init(lib, data, expected=True):
    buffer = ctypes.create_string_buffer(bytes(data))
    matrix = Matrix()
    result = bool(lib.reloq_jp_matrix_init(ctypes.byref(matrix), buffer, len(data)))
    assert result == expected, ('init', expected, result)
    return matrix, buffer


def fixture_tests(lib, folder):
    source = ['2 3\n', '0 0 -32768\n', '1 0 32767\n', '0 1 11\n',
              '1 1 -12\n', '0 2 300\n', '1 2 -400\n']
    target = folder / 'matrix.bin'
    result = compile_matrix(source, target, b'\x11' * 32)
    assert result['entries'] == 6 and result['bytes'] == HEADER.size + 12
    original = target.read_bytes()
    matrix, buffer = init(lib, original)
    expected = [[-32768, 11, 300], [32767, -12, -400]]
    for right in range(2):
        for left in range(3):
            value = ctypes.c_int32()
            assert lib.reloq_jp_matrix_connection(ctypes.byref(matrix), right, left, ctypes.byref(value))
            assert value.value == expected[right][left]
    value = ctypes.c_int32()
    assert not lib.reloq_jp_matrix_connection(ctypes.byref(matrix), 2, 0, ctypes.byref(value))
    assert not lib.reloq_jp_matrix_connection(ctypes.byref(matrix), 0, 3, ctypes.byref(value))
    assert buffer is not None
    bad_sources = [source[:-1], source + ['0 0 1\n'], source[:-1] + ['2 2 0\n'],
                   source[:-1] + ['1 2 32768\n'], ['0 3\n']]
    for rows in bad_sources:
        try:
            compile_matrix(rows, target, b'\x11' * 32)
        except ValueError:
            pass
        else:
            raise AssertionError('Malformed matrix source accepted')
        assert target.read_bytes() == original
    mutations = [original[:HEADER.size - 1], original[:-1]]
    bad = bytearray(original); bad[0] ^= 0xff; mutations.append(bad)
    bad = bytearray(original); struct.pack_into('<I', bad, 8, 999); mutations.append(bad)
    bad = bytearray(original); struct.pack_into('<I', bad, 12, 0); mutations.append(bad)
    bad = bytearray(original); struct.pack_into('<I', bad, 20, 0); mutations.append(bad)
    bad = bytearray(original); struct.pack_into('<I', bad, 24, 0xffffffff); mutations.append(bad)
    for bad in mutations:
        init(lib, bad, expected=False)
    print('Independent Japanese matrix: orientation, signed costs, malformed sources and buffers passed')


def full_tests(lib, compiled, oracle):
    data = compiled.read_bytes()
    matrix, buffer = init(lib, data)
    assert matrix.right_count == matrix.left_count == 1377
    assert data[28:60].hex() == SOURCE_SHA256
    if oracle:
        other = oracle.read_bytes()
        right, left = struct.unpack_from('<HH', other)
        assert (right, left) == (matrix.right_count, matrix.left_count)
        assert data[HEADER.size:] == other[4:], 'The compiled connection costs differ'
        print(f'Independent Japanese matrix: all {right * left} costs match the separate MeCab matrix')
    for right, left in ((0, 0), (0, 2), (1, 0), (1376, 1376), (800, 900)):
        value = ctypes.c_int32()
        assert lib.reloq_jp_matrix_connection(ctypes.byref(matrix), right, left, ctypes.byref(value))
        expected = struct.unpack_from('<h', data, HEADER.size + 2 * (left * 1377 + right))[0]
        assert value.value == expected
    assert buffer is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path)
    parser.add_argument('--compiled', type=Path)
    parser.add_argument('--oracle-matrix', type=Path)
    args = parser.parse_args()
    if args.oracle_matrix and not args.compiled:
        parser.error('--oracle-matrix requires --compiled')
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        lib = open_library(folder, args.library)
        fixture_tests(lib, folder)
        if args.compiled:
            full_tests(lib, args.compiled, args.oracle_matrix)


if __name__ == '__main__':
    main()
