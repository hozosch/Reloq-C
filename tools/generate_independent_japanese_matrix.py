#!/usr/bin/env python3
"""Compile the matching NAIST-JDIC connection costs for the experiment.

Only the pinned, BSD-licensed matrix source is used; legacy synthesizer data
and reference output are not inputs. The result is not linked into ReLoq.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile

MAGIC = b'RJPMAT01'
VERSION = 1
HEADER = struct.Struct('<8s5I32s')
SOURCE_SHA256 = 'b8ff0c65c1024680ebf81b820d789435c64b039d077666e67b34093f041eb36a'


def compile_matrix(lines, target, source_digest):
    if len(source_digest) != 32:
        raise ValueError('Expected a 32-byte source digest')
    lines = iter(lines)
    try:
        dimensions = next(lines).split()
    except StopIteration as exc:
        raise ValueError('Missing matrix dimensions') from exc
    if len(dimensions) != 2:
        raise ValueError('Invalid matrix dimensions')
    right_count, left_count = map(int, dimensions)
    if not (1 <= right_count <= 65536 and 1 <= left_count <= 65536):
        raise ValueError('Matrix dimensions out of range')
    count = right_count * left_count
    size = HEADER.size + count * 2
    if size > 0xffffffff:
        raise ValueError('Matrix exceeds the 32-bit file format')
    values, seen = bytearray(count * 2), bytearray(count)
    low, high, found = 32767, -32768, 0
    for line in lines:
        fields = line.split()
        if len(fields) != 3:
            raise ValueError('Malformed matrix row')
        right, left, cost = map(int, fields)
        if not (0 <= right < right_count and 0 <= left < left_count and -32768 <= cost <= 32767):
            raise ValueError('Matrix entry out of range')
        index = left * right_count + right
        if seen[index]:
            raise ValueError('Duplicate matrix entry')
        seen[index] = 1
        struct.pack_into('<h', values, index * 2, cost)
        low, high = min(low, cost), max(high, cost)
        found += 1
    if found != count:
        raise ValueError(f'Incomplete matrix: {found} of {count} entries')
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', dir=target.parent,
                                         prefix='.reloq-jp-matrix-', delete=False) as out:
            temporary = Path(out.name)
            out.write(HEADER.pack(MAGIC, VERSION, right_count, left_count,
                                  HEADER.size, size, source_digest))
            out.write(values)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {'right_contexts': right_count, 'left_contexts': left_count,
            'entries': count, 'minimum_cost': low, 'maximum_cost': high,
            'bytes': size, 'source_sha256': source_digest.hex()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--summary', type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        raise ValueError('Source and output must be different files')
    if args.summary and args.summary.resolve() in (args.source.resolve(), args.output.resolve()):
        raise ValueError('Summary must not overwrite the source or compiled matrix')
    with args.source.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError('Matrix source is not the documented snapshot')
    with args.source.open(encoding='ascii') as stream:
        result = compile_matrix(stream, args.output, bytes.fromhex(SOURCE_SHA256))
    with args.output.open('rb') as stream:
        result['compiled_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
    text = json.dumps(result, indent=2) + '\n'
    if args.summary:
        args.summary.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
