#!/usr/bin/env python3
"""Compile the pinned independent CMUdict-based letter-context model.

The upstream model is from PartiiGames/text-to-phonemes under MIT; see
data/japanese_latin_g2p/README.md and the root NOTICE. This generator reads no
OpenEVV code, language tables, or reference-synthesizer output.
"""
import argparse
import hashlib
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'data/japanese_latin_g2p/text-to-phonemes-oov.model'
MODEL_SHA256 = '82701aaef2128d1b25de90ca3bb78edad491a08eb65e07f135a50d854b8ff64b'
LEVELS = ((4, 4), (3, 4), (3, 3), (2, 3), (2, 2),
          (1, 2), (1, 1), (0, 1), (0, 0))
MAGIC = b'RJPOOV01'
VERSION = 1
HEADER = struct.Struct('<8sIIIIIIII32s')
RULE = struct.Struct('<QB')


def window_key(level, text):
    if not 0 <= level < len(LEVELS) or len(text) != sum(LEVELS[level]) + 1:
        raise ValueError('Unexpected letter-context length')
    key = level
    for c in text:
        if 'a' <= c <= 'z':
            value = ord(c) - ord('a') + 1
        elif c == "'":
            value = 27
        elif c == '#':
            value = 28
        else:
            raise ValueError('Unexpected letter-context character')
        key = (key << 5) | value
    return key | (level << 60)


def compile_model(model=MODEL):
    raw = model.read_bytes()
    digest = hashlib.sha256(raw).digest()
    if digest.hex() != MODEL_SHA256:
        raise ValueError('Independent upstream model hash does not match the pinned source')
    parsed = []
    phone_set = set()
    seen = set()
    for line in raw.decode('ascii').splitlines():
        if not line or line.startswith('#'):
            continue
        level_text, text, label = line.split('\t')
        key = window_key(int(level_text), text)
        if key in seen:
            raise ValueError('Duplicate letter-context key')
        seen.add(key)
        phones = () if label == '-' else tuple(label.split('+'))
        if len(phones) > 2 or any(not re.fullmatch(r'[A-Z]{1,2}[012]?', p) for p in phones):
            raise ValueError('Invalid ARPAbet phone label')
        phone_set.update(phones)
        parsed.append((key, phones))
    phones = sorted(phone_set)
    if len(phones) > 255 or any(len(p) > 3 for p in phones):
        raise ValueError('Phone alphabet does not fit the portable format')
    codes = {phone: i + 1 for i, phone in enumerate(phones)}
    labels = sorted({tuple(codes[p] for p in value) for _, value in parsed})
    if not labels or len(labels) > 256 or () not in labels:
        raise ValueError('Unexpected output-label alphabet')
    label_ids = {label: i for i, label in enumerate(labels)}
    records = sorted((key, label_ids[tuple(codes[p] for p in value)]) for key, value in parsed)
    if len(records) != 39055:
        raise ValueError('Unexpected number of pinned model rules')
    rule_at = HEADER.size
    label_at = rule_at + len(records) * RULE.size
    phone_at = label_at + len(labels) * 2
    total = phone_at + len(phones) * 4
    output = bytearray(HEADER.pack(MAGIC, VERSION, len(records), len(labels), len(phones),
                                   rule_at, label_at, phone_at, total, digest))
    for key, label in records:
        output.extend(RULE.pack(key, label))
    for label in labels:
        output.extend(bytes(label + (0,) * (2 - len(label))))
    for phone in phones:
        output.extend(phone.encode('ascii').ljust(4, b'\0'))
    if len(output) != total:
        raise ValueError('Compiled model size is inconsistent')
    return bytes(output), {'rules': len(records), 'labels': len(labels),
                           'phones': len(phones), 'bytes': total}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--model', type=Path, default=MODEL)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    data, stats = compile_model(args.model)
    if args.check:
        if args.output.read_bytes() != data:
            raise SystemExit('Compiled independent model differs from its pinned source')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_name(args.output.name + '.tmp')
        temporary.write_bytes(data)
        temporary.replace(args.output)
    print('Independent letter-context model:', stats,
          'sha256=' + hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    main()
