"""Detect the eight legacy XML and eight renderer tables in native cores.

The small Q14 powers used by ReLoq's independent fixed-point helper
are intentionally excluded. An exact match does not establish provenance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# Use only a search offset and a 32-bit integer to locate potential starts.
# The historical inventory supplies the full lengths and SHA-256 digests.
# This keeps the original tables out of the checkout and all normal tests.
ANCHORS = {
    'yy_acclist': (134, 0x402a0029),
    'yy_accept': (330, 0x00650065),
    'yy_ec': (466, 0x00180000),
    'yy_meta': (54, 0x00050000),
    'yy_base': (328, 0x00f600f6),
    'yy_def': (172, 0x00b200b1),
    'yy_nxt': (538, 0x00a500a5),
    'yy_chk': (340, 0x00b200b2),
    'klatt_tl_table': (2, 0x10fe0000),
    'klatt_tilt8': (10, 0xfc490a7e),
    'klatt_tilt11': (10, 0xfa891403),
    'klatt_flutter_sine': (96, 0x00060006),
    'klatt_EX8': (0, 0x7f737f80),
    'klatt_CO8': (3980, 0xffe60000),
    'klatt_EX11': (0, 0x7f997fa3),
    'klatt_CO11': (5492, 0xfff20005),
}
REMOVED = ('src/eci/ssml/eci_xmltok_tables.c', 'src/klatt/klatt_tables.c')
EXCLUDED = {'eci_ssmlfilter.o', 'eci_parserxml.o', 'eci_xmltok.o', 'eci_xmltok_tables.o',
            'klatt_rates.o', 'klatt_state.o', 'klatt_synth.o', 'klatt_tables.o', 'klatt_wide.o'}


def signatures():
    probes = json.loads((ROOT / 'docs/issue81-release-inventory.json').read_text())['probes']
    tables = {label.split('/')[1]: (record['bytes'], digest)
              for digest, record in probes.items() for label in record['labels']
              if label.startswith(('xml/', 'klatt/')) and label != 'klatt/klatt_fxl2'}
    if set(tables) != set(ANCHORS) or len(tables) != 16:
        raise ValueError('Incomplete legacy scanner or renderer inventory')
    return tables


def matches(binary):
    found = set()
    for name, (size, digest) in signatures().items():
        offset, value = ANCHORS[name]
        key = struct.pack('<I', value)
        pos = binary.find(key, offset)
        while pos >= 0:
            start = pos - offset
            if hashlib.sha256(binary[start:start + size]).hexdigest() == digest:
                found.add(name)
                break
            pos = binary.find(key, pos + 1)
    return found


def check_reference(root):
    sys.path.insert(0, str(ROOT / 'tools'))
    from audit_issue81_payloads import arrays
    for path in REMOVED:
        if (ROOT / 'vendor/openevv61' / path).exists():
            raise ValueError(f'Legacy source still present: {path}')
    blocks = {name: data for path in REMOVED
              for name, data in arrays(root / 'vendor/openevv61' / path, '.*')
              if name != 'klatt_fxl2'}
    if set(blocks) != set(ANCHORS):
        raise ValueError('Unexpected reference table names')
    for name, data in blocks.items():
        # Include a partial match first, then an unaligned whole table.
        bad = data[:-1] + bytes([data[-1] ^ 1])
        if matches(bad) or matches(bad + b'!' + data) != {name}:
            raise ValueError(f'Incorrect detector for {name}')
    print(f'Checked all {len(blocks)} table detectors against the historical source')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path, nargs='?')
    parser.add_argument('--expect-present', action='store_true', help='old Windows core with XML tables')
    parser.add_argument('--archive', type=Path, help='also inspect the provider archive')
    parser.add_argument('--reference-source', type=Path, help='test detections against the 2.7.0 source')
    args = parser.parse_args()
    if args.reference_source:
        check_reference(args.reference_source)
    if not args.library:
        if args.reference_source and not (args.archive or args.expect_present):
            return
        parser.error('Supply a library to check')
    binary = args.library.read_bytes()
    if not binary.startswith((b'MZ', b'\x7fELF')):
        raise ValueError('Expected a PE or ELF native library')
    found = matches(binary)
    expected = {name for name in ANCHORS if name.startswith('yy_')} if args.expect_present else set()
    if found != expected:
        raise SystemExit(f'Unexpected legacy tables: {sorted(found)}, expected {sorted(expected)}')
    if args.archive:
        members = subprocess.check_output(['ar', 't', str(args.archive)], text=True).splitlines()
        unexpected = EXCLUDED.intersection(Path(member).name for member in members)
        if unexpected:
            raise SystemExit(f'Legacy objects in provider archive: {sorted(unexpected)}')
    print(f'Legacy XML and renderer tables: {len(found)} of {len(ANCHORS)} found in {args.library}')


if __name__ == '__main__':
    main()
