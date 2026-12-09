#!/usr/bin/env python3
"""Generate experimental character classes from pinned NAIST-JDIC inputs.

The character definitions and unknown-word records come from the documented
BSD-licensed Open JTalk dictionary snapshot; no legacy synthesizer data is
used. Output supports the research analyzer and is not active in speech.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'experiments/independent_japanese_unknown_data.inc'
CHAR_SHA256 = 'e40bf63c2c0a792a03188355f11679fe75e982b6e0950462c5a339fb130804cd'
UNK_SHA256 = 'd923a2574107eb771f95c00fa9815c794654440337cbdbbd1984400eff4254e5'


def checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f'Unexpected source digest: {path.name}')
    return raw.decode('utf8')


def generate(char_text, unk_text):
    classes, ranges = [], []
    class_ids = {}
    for line in char_text.splitlines():
        fields = line.partition('#')[0].split()
        if not fields:
            continue
        if fields[0].startswith('0x'):
            bounds = fields[0].split('..')
            if len(bounds) not in (1, 2) or len(fields) < 2:
                raise ValueError('Malformed character range')
            low, high = int(bounds[0], 16), int(bounds[-1], 16)
            if low > high or high >= 0xffff:
                raise ValueError('Character range outside source bounds')
            ids = [class_ids[name] for name in fields[1:]]
            if len(set(ids)) != len(ids):
                raise ValueError('Duplicate character category in range')
            mask = sum(1 << item for item in ids)
            ranges.append((low, high, ids[0], mask))
        else:
            if len(fields) != 4 or fields[0] in class_ids or len(classes) >= 18:
                raise ValueError('Malformed character category')
            invoke, group, length = map(int, fields[1:])
            if invoke not in (0, 1) or group not in (0, 1) or not 0 <= length <= 15:
                raise ValueError('Invalid character category behavior')
            class_ids[fields[0]] = len(classes)
            classes.append((fields[0], invoke, group, length))
    if not classes or classes[0][0] != 'DEFAULT' or 'SPACE' not in class_ids:
        raise ValueError('Required categories missing')
    rows = []
    for row in csv.reader(unk_text.splitlines()):
        if len(row) < 5 or row[0] not in class_ids:
            raise ValueError('Malformed unknown-word record')
        left, right, cost = map(int, row[1:4])
        if not (0 <= left <= 65535 and 0 <= right <= 65535 and -32768 <= cost <= 32767):
            raise ValueError('Unknown-word numeric field out of range')
        rows.append((class_ids[row[0]], left, right, cost, ','.join(row[4:])))
    if any(not any(row[0] == i for row in rows) for i in range(len(classes))):
        raise ValueError('A category has no unknown-word entry')
    result = ['/* Generated from pinned NAIST-JDIC char.def and unk.def; BSD 3-Clause.',
              ' * See tools/generate_independent_japanese_unknown.py and NOTICE. */',
              'static const RjpCharacterClass rjp_classes[] = {']
    for name, invoke, group, length in classes:
        result.append(f'    {{{json.dumps(name)}, {invoke}, {group}, {length}}},')
    result += ['};', 'static const RjpCharacterRange rjp_ranges[] = {']
    for low, high, primary, mask in ranges:
        result.append(f'    {{0x{low:x}, 0x{high:x}, {primary}, 0x{mask:x}}},')
    result += ['};', 'static const RjpUnknownRow rjp_unknowns[] = {']
    for category, left, right, cost, feature in rows:
        result.append('    {' + f'{category}, {left}, {right}, {cost}, ' +
                      json.dumps(feature, ensure_ascii=False) + '},')
    return '\n'.join(result + ['};', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('char_def', type=Path)
    parser.add_argument('unk_def', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    content = generate(checked(args.char_def, CHAR_SHA256), checked(args.unk_def, UNK_SHA256))
    if args.check:
        if OUTPUT.read_text(encoding='utf8') != content:
            raise SystemExit('Independent Japanese character data needs regeneration')
        print('Independent Japanese character and unknown-word data matches its sources')
    else:
        OUTPUT.write_text(content, encoding='utf8')
        print(f'Generated {OUTPUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
