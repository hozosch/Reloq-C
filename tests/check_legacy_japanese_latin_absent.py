#!/usr/bin/env python3
"""Check the known 105 legacy Latin word blocks in a native PE/ELF core.

The recorded hashes check exact blocks only; they do not prove that other
legacy data, transformed copies, or Japanese reading rules are absent.
"""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--expect-present', action='store_true')
    args = parser.parse_args()
    data = args.library.read_bytes()
    if not (data.startswith(b'MZ') or data.startswith(b'\x7fELF')):
        raise ValueError('Expected a PE or ELF native core')
    signatures = json.loads(Path(__file__).with_name('japanese_latin_legacy_signatures.json').read_text())
    if len(signatures) != 105:
        raise ValueError('Expected 105 distinct signatures')
    found = []
    for entry in signatures:
        prefix = bytes.fromhex(entry['prefix'])
        offset = data.find(prefix)
        while offset >= 0:
            if hashlib.sha256(data[offset:offset + 1000]).hexdigest() == entry['sha256']:
                found.append(entry['name'])
                break
            offset = data.find(prefix, offset + 1)
    expected = 105 if args.expect_present else 0
    if len(found) != expected:
        raise SystemExit(f'Expected {expected} old Latin blocks; found {len(found)}')
    print(f'Legacy Japanese Latin word blocks: {len(found)} found in {args.library}')


if __name__ == '__main__':
    main()
