#!/usr/bin/env python3
"""Detect the exact old hiragana-to-katakana table in a PE/ELF core.

This detects one known 492-byte block only, not transformed copies or other
original-derived data. Use --expect-present with the accepted previous build.
"""
import argparse
import hashlib
from pathlib import Path

SIZE = 492
SHA256 = '0b1abdc3e2fe7d523ade8403b8c049b9eb36f9f65069e052e1c5b1c73ef2c547'
MARKER = b'\x82\xa0\x00\x83\x41\x00'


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
        raise SystemExit(f'Unexpected old kana conversion table positions: {positions}')
    print(f'Old hiragana-to-katakana table: {len(positions)} found in {args.library}')


if __name__ == '__main__':
    main()
