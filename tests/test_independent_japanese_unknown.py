#!/usr/bin/env python3
"""Verify public-source unknown-word data against a separate MeCab build."""
import argparse
import csv
import ctypes
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


class Info(ctypes.Structure):
    _fields_ = [('primary', ctypes.c_uint32), ('mask', ctypes.c_uint32),
                ('invoke', ctypes.c_uint8), ('group', ctypes.c_uint8),
                ('length', ctypes.c_uint8)]


class Category(ctypes.Structure):
    _fields_ = [('name', ctypes.c_char_p), ('invoke', ctypes.c_uint8),
                ('group', ctypes.c_uint8), ('length', ctypes.c_uint8)]


class Unknown(ctypes.Structure):
    _fields_ = [('category', ctypes.c_uint32), ('left', ctypes.c_uint32),
                ('right', ctypes.c_uint32), ('cost', ctypes.c_int32),
                ('features', ctypes.c_char_p)]


def open_library(folder, provided=None):
    target = provided.resolve() if provided else folder / 'independent-japanese-unknown.so'
    if provided is None:
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-pedantic', '-shared', '-fPIC',
                        str(ROOT / 'experiments/independent_japanese_unknown.c'),
                        '-o', str(target)], check=True)
    lib = ctypes.CDLL(str(target))
    lib.rjp_character_info.argtypes = [ctypes.c_uint32, ctypes.POINTER(Info)]
    lib.rjp_character_info.restype = ctypes.c_int
    lib.rjp_character_class.argtypes = [ctypes.c_uint32]
    lib.rjp_character_class.restype = ctypes.POINTER(Category)
    lib.rjp_unknown_count.argtypes = [ctypes.c_uint32]
    lib.rjp_unknown_count.restype = ctypes.c_size_t
    lib.rjp_unknown_row.argtypes = [ctypes.c_uint32, ctypes.c_size_t]
    lib.rjp_unknown_row.restype = ctypes.POINTER(Unknown)
    return lib


def run(lib, char_bin, unk_def):
    binary = char_bin.read_bytes()
    count = struct.unpack_from('<I', binary)[0]
    assert 0 < count < 18 and len(binary) == 4 + 32 * count + 0xffff * 4
    names = [binary[4 + 32*i:4 + 32*(i+1)].split(b'\0', 1)[0].decode('ascii')
             for i in range(count)]
    for i, name in enumerate(names):
        assert lib.rjp_character_class(i).contents.name.decode('ascii') == name
    assert not lib.rjp_character_class(count)
    offset = 4 + 32 * count
    checked = 0
    for cp in range(0xffff):
        info = Info()
        if 0xd800 <= cp <= 0xdfff:
            assert not lib.rjp_character_info(cp, ctypes.byref(info))
            continue
        assert lib.rjp_character_info(cp, ctypes.byref(info))
        flags = struct.unpack_from('<I', binary, offset + 4*cp)[0]
        expected = (flags & ((1 << 18) - 1), (flags >> 18) & 255,
                    (flags >> 26) & 15, (flags >> 30) & 1, (flags >> 31) & 1)
        assert (info.mask, info.primary, info.length, info.group, info.invoke) == expected, hex(cp)
        checked += 1
    assert not lib.rjp_character_info(0x110000, ctypes.byref(Info()))
    supplementary = Info()
    assert lib.rjp_character_info(0x1f600, ctypes.byref(supplementary))
    assert names[supplementary.primary] == 'DEFAULT'
    expected_rows = {i: [] for i in range(count)}
    with unk_def.open(encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            category = names.index(row[0])
            expected_rows[category].append((int(row[1]), int(row[2]), int(row[3]), ','.join(row[4:])))
    for category, expected in expected_rows.items():
        assert lib.rjp_unknown_count(category) == len(expected)
        for i, value in enumerate(expected):
            row = lib.rjp_unknown_row(category, i).contents
            assert (row.left, row.right, row.cost, row.features.decode('utf8')) == value
        assert not lib.rjp_unknown_row(category, len(expected))
    print(f'Independent Japanese unknowns: {checked} character classes and '
          f'{sum(map(len, expected_rows.values()))} source records match the separate oracle')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path)
    parser.add_argument('--oracle-char', type=Path, required=True)
    parser.add_argument('--unk-def', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        run(open_library(Path(directory), args.library), args.oracle_char, args.unk_def)


if __name__ == '__main__':
    main()
