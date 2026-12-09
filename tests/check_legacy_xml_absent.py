"""Check that the legacy SSML scanner's known tables are not in a core.

This detects exact table bytes, not every possible transformation or other
original-derived data. The separate source-list exclusion and link checks
are needed as well. --expect-present is for a known old Windows core.
"""
import argparse
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'vendor/openevv61/src/eci/ssml/eci_xmltok_tables.c'
SIZES = {'yy_acclist': 104, 'yy_accept': 168, 'yy_ec': 256, 'yy_meta': 26,
         'yy_base': 180, 'yy_def': 180, 'yy_nxt': 272, 'yy_chk': 271}
EXCLUDED = {'eci_ssmlfilter.o', 'eci_parserxml.o', 'eci_xmltok.o',
            'eci_xmltok_tables.o'}


def signatures():
    text = SOURCE.read_text(encoding='utf-8')
    pattern = re.compile(r'const (int16_t|int32_t) (\w+)\[(\d+)\] = \{(.*?)\};', re.S)
    tables = {}
    for kind, name, length, body in pattern.findall(text):
        if name not in SIZES:
            continue
        values = [int(value) for value in re.findall(r'-?\d+', body)]
        if len(values) != int(length) or len(values) != SIZES[name]:
            raise ValueError(f'Unexpected source layout for {name}')
        code = {'int16_t': 'h', 'int32_t': 'i'}[kind]
        tables[name] = struct.pack(f'<{len(values)}{code}', *values)
    if set(tables) != set(SIZES):
        raise ValueError('The eight legacy scanner tables were not identified')
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--expect-present', action='store_true')
    parser.add_argument('--archive', type=Path, help='also inspect the provider archive')
    args = parser.parse_args()
    binary = args.library.read_bytes()
    if not (binary.startswith(b'MZ') or binary.startswith(b'\x7fELF')):
        raise ValueError('Expected a PE or ELF native library')
    matches = {name for name, signature in signatures().items() if signature in binary}
    expected = set(SIZES) if args.expect_present else set()
    if matches != expected:
        raise SystemExit(f'Unexpected legacy XML tables: {sorted(matches)}; expected {sorted(expected)}')
    if args.archive:
        members = subprocess.check_output(['ar', 't', str(args.archive)], text=True).splitlines()
        found = EXCLUDED.intersection(Path(member).name for member in members)
        if found:
            raise SystemExit(f'Legacy XML scanner objects still in provider archive: {sorted(found)}')
    print(f'Legacy XML tables: {len(matches)} of {len(SIZES)} found in {args.library}')


if __name__ == '__main__':
    main()
