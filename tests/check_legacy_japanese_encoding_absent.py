#!/usr/bin/env python3
"""Detect the exact old Japanese encoding block in a PE/ELF native core.

This detects the known original block, not all transformations or other
original-derived data. --expect-present checks an unmodified old core.
"""
import argparse
import hashlib
from pathlib import Path

SIZE = 129160
SHA256 = '5fa196bf3bbe18fd155870bbe9f964a660d7380ff83f861fc38797876c06bc29'
MARKER = b'`ui\0\0\0\0\0'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--expect-present', action='store_true')
    args = parser.parse_args()
    binary = args.library.read_bytes()
    if not (binary.startswith(b'MZ') or binary.startswith(b'\x7fELF')):
        raise ValueError('Expected a PE or ELF native library')
    positions = []
    offset = 0
    while True:
        offset = binary.find(MARKER, offset)
        if offset < 0:
            break
        if hashlib.sha256(binary[offset:offset + SIZE]).hexdigest() == SHA256:
            positions.append(offset)
        offset += 1
    if bool(positions) != args.expect_present:
        raise SystemExit(f'Unexpected legacy Japanese encoding block positions: {positions}')
    print(f'Legacy Japanese encoding block: {len(positions)} found in {args.library}')


if __name__ == '__main__':
    main()
