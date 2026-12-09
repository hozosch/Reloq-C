#!/usr/bin/env python3
"""Generate compact JIS X 0208 mappings from the Unicode source snapshot.

No legacy synthesizer table is used as input. The public Unicode mapping is
kept verbatim under data/unicode and is distributed under Unicode License v3.
Compatibility choices made by the converter are separate from this data.
"""
import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/unicode/JIS0208.TXT'
DESTINATION = ROOT / 'vendor/openevv61/rom/jajp/reloq_jis0208.inc'
SHA256 = '1c571870457f19c97720631fa83ee491549a96ba1436da1296786a67d8632e87'
TRAILS = 188
LEADS = 42  # 0x81..0x9f and 0xe0..0xea


def load():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError('Unicode JIS0208 snapshot hash changed')
    pairs = []
    for line in raw.decode('utf-8-sig').splitlines():
        fields = line.split('#', 1)[0].split()
        if not fields:
            continue
        if len(fields) != 3:
            raise ValueError(f'Unexpected mapping row: {line}')
        encoded, _jis, codepoint = (int(field, 16) for field in fields)
        lead, trail = divmod(encoded, 256)
        if not ((0x81 <= lead <= 0x9f or 0xe0 <= lead <= 0xea) and
                0x40 <= trail <= 0xfc and trail != 0x7f and 0 < codepoint <= 0xffff):
            raise ValueError(f'Unexpected Shift-JIS mapping: {line}')
        pairs.append((encoded, codepoint))
    if len(pairs) != 6879 or len({a for a, _ in pairs}) != len(pairs) or len({b for _, b in pairs}) != len(pairs):
        raise ValueError('Unexpected mapping count or duplicate entries')
    return pairs


def generate():
    pairs = load()
    decode = [0] * (LEADS * TRAILS)
    for encoded, codepoint in pairs:
        lead, trail = divmod(encoded, 256)
        lead_index = lead - 0x81 if lead <= 0x9f else 31 + lead - 0xe0
        trail_index = trail - 0x40 - (trail > 0x7f)
        decode[lead_index * TRAILS + trail_index] = codepoint
    encode = sorted((codepoint << 16) | encoded for encoded, codepoint in pairs)
    lines = [
        '/* Generated from Unicode JIS0208.TXT; Unicode License v3.',
        ' * See data/unicode/README.md and tools/generate_japanese_encoding.py. */',
        'static const uint16_t reloq_jis0208_decode[] = {'
    ]
    for i in range(0, len(decode), 12):
        lines.append('    ' + ','.join(f'0x{x:04x}' for x in decode[i:i + 12]) + ',')
    lines += ['};', 'static const uint32_t reloq_jis0208_encode[] = {']
    for i in range(0, len(encode), 8):
        lines.append('    ' + ','.join(f'0x{x:08x}u' for x in encode[i:i + 8]) + ',')
    return '\n'.join(lines + ['};', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    output = generate()
    if args.check:
        if DESTINATION.read_text(encoding='utf-8') != output:
            raise SystemExit('Generated Japanese encoding tables are stale')
        print('Japanese encoding data matches the verified Unicode source')
    else:
        DESTINATION.write_text(output, encoding='utf-8')
        print(f'Generated {DESTINATION.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
