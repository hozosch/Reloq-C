#!/usr/bin/env python3
"""Compile an experimental Japanese word index from the pinned NAIST-JDIC.

Every source row and field is retained, including competing pronunciations,
accent descriptions and morphological connection identifiers. No legacy
ReLoq data or reference-engine output is read. The result is a research input
for a future native analyzer; it is not enabled in the synthesizer.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile

from generate_japanese_loanwords import NAIST_SHA256, checked

MAGIC = b'RJPDICT1'
VERSION = 1
HEADER = struct.Struct('<8s7I32s')
INDEX = struct.Struct('<3I')
RECORD = struct.Struct('<14I')
MAX_U32 = 0xffffffff


def compile_rows(rows, target, source_digest):
    if len(source_digest) != 32:
        raise ValueError('Expected a 32-byte source digest')
    pool = bytearray(b'\0')
    strings = {'': 0}
    groups = {}
    count = 0

    def intern(text):
        if '\0' in text:
            raise ValueError('Dictionary fields must not contain NUL')
        if text not in strings:
            value = text.encode('utf8')
            if len(pool) + len(value) + 1 > MAX_U32:
                raise ValueError('Dictionary string pool is too large')
            strings[text] = len(pool)
            pool.extend(value)
            pool.append(0)
        return strings[text]

    for row in rows:
        if len(row) != 15 or not row[0]:
            raise ValueError(f'Unexpected dictionary row {count + 1}')
        key = row[0]
        intern(key)
        fields = tuple(intern(value) for value in row[1:])
        groups.setdefault(key, []).append(fields)
        count += 1
        if count > MAX_U32:
            raise ValueError('Too many dictionary entries')

    keys = sorted(groups, key=lambda key: key.encode('utf8'))
    index_offset = HEADER.size
    record_offset = index_offset + len(keys) * INDEX.size
    pool_offset = record_offset + count * RECORD.size
    size = pool_offset + len(pool)
    if len(keys) > MAX_U32 or size > MAX_U32:
        raise ValueError('Compiled dictionary exceeds the 32-bit file format')

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', dir=target.parent,
                                         prefix='.reloq-jp-', delete=False) as out:
            temporary = Path(out.name)
            out.write(HEADER.pack(MAGIC, VERSION, len(keys), count, index_offset,
                                  record_offset, pool_offset, size, source_digest))
            first = 0
            for key in keys:
                entries = groups[key]
                out.write(INDEX.pack(strings[key], first, len(entries)))
                first += len(entries)
            for key in keys:
                for fields in groups[key]:
                    out.write(RECORD.pack(*fields))
            out.write(pool)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {'distinct_surfaces': len(keys), 'records': count,
            'surfaces_with_multiple_entries': sum(len(v) > 1 for v in groups.values()),
            'largest_candidate_set': max((len(v) for v in groups.values()), default=0),
            'string_pool_bytes': len(pool), 'bytes': size,
            'source_sha256': source_digest.hex()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Pinned NAIST-JDIC CSV')
    parser.add_argument('output', type=Path, help='Experimental compiled index')
    parser.add_argument('--summary', type=Path)
    args = parser.parse_args()
    checked(args.source, NAIST_SHA256)
    # Do not overwrite the source when called with the same path.
    if args.source.resolve() == args.output.resolve():
        raise ValueError('Source and output must be different files')
    if args.summary and args.summary.resolve() in (args.source.resolve(), args.output.resolve()):
        raise ValueError('Summary must not overwrite the source or compiled index')
    with args.source.open(encoding='utf8', newline='') as stream:
        result = compile_rows(csv.reader(stream), args.output, bytes.fromhex(NAIST_SHA256))
    with args.output.open('rb') as stream:
        result['compiled_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
    text = json.dumps(result, ensure_ascii=True, indent=2) + '\n'
    if args.summary:
        args.summary.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
