#!/usr/bin/env python3
"""Compile conservative Kana-accent context statistics from pinned NAIST-JDIC.

Only unique, explicitly accented Katakana noun pronunciations are used; each
reading contributes once. Rules require at least 20 distinct readings and
90% agreement, so they describe repeated suffix/mora patterns, not individual
word fixes. The held partition is determined solely by a reading hash. No
OpenEVV/ReLoq output, proprietary table or reference labels are training input.
The resulting accent is an optional hypothesis, not a pronunciation decision.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

from generate_japanese_loanwords import NAIST_SHA256, checked

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / 'experiments/independent_japanese_kana_accent_data.inc'
SMALL = frozenset('ァィゥェォャュョヮヵヶ')
SPECIAL = frozenset('ーンッ')
MINIMUM = 20
PERCENT = 90


def morae(reading):
    result = []
    for char in reading:
        if char in SMALL:
            if not result or result[-1][-1] in SPECIAL or len(result[-1]) != 1:
                return None
            result[-1] += char
        elif char in SPECIAL:
            if not result:
                return None
            result.append(char)
        elif '\u30a1' <= char <= '\u30fa':
            result.append(char)
        else:
            return None
    return result


def source_readings(path):
    checked(path, NAIST_SHA256)
    accents = defaultdict(set)
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) < 15 or row[4] != '名詞' or not re.fullmatch('[ァ-ヺー]{2,30}', row[0]):
                continue
            reading = row[12]
            match = re.fullmatch(r'(\d+)/(\d+)', row[13])
            parts = morae(reading)
            if not match or not parts or int(match[2]) != len(parts):
                continue
            accent = int(match[1])
            starts = [i for i, group in enumerate(parts) if group not in SPECIAL]
            if not 1 <= accent <= len(parts) or not starts:
                continue  # Heiban/unknown is not a stressed-nucleus label.
            preceding = [i for i, pos in enumerate(starts) if pos < accent]
            if preceding:
                accents[reading].add(preceding[-1])
    return sorted((reading, next(iter(values))) for reading, values in accents.items()
                  if len(values) == 1)


def held_out(reading):
    return hashlib.sha256(reading.encode('utf8')).digest()[0] < 32


def group_id(group):
    if not 1 <= len(group) <= 2:
        raise ValueError('Unexpected Kana nucleus')
    base = ord(group[0]) - 0x30a0
    little = ord(group[1]) - 0x30a0 if len(group) == 2 else 0
    if not 1 <= base <= 90 or not 0 <= little <= 90:
        raise ValueError('Kana nucleus out of range')
    return (base << 7) | little


def context_keys(reading):
    parts = morae(reading)
    if not parts:
        return ()
    nuclei = [group for group in parts if group not in SPECIAL]
    n, total = len(nuclei), len(parts)
    if not 1 <= n <= 255 or total > 255:
        return ()
    specifications = ((total, 3), (0, 3), (total, 2), (0, 2),
                      (total, 1), (0, 1), (total, 0), (0, 0))
    result = []
    for level, (mora_count, width) in enumerate(specifications):
        groups = [group_id(group) for group in nuclei[-width:]] if width else []
        packed = 0
        for value in groups:
            packed = (packed << 14) | value
        result.append((level << 61) | (n << 53) | (mora_count << 45) | packed)
    return tuple(result)


def fit(readings):
    counts = defaultdict(Counter)
    train = held = 0
    for reading, accent in readings:
        if held_out(reading):
            held += 1
            continue
        parts = morae(reading)
        n = sum(group not in SPECIAL for group in parts)
        offset = n - 1 - accent
        for key in context_keys(reading):
            counts[key][offset] += 1
        train += 1
    rules = {}
    for key, values in counts.items():
        best, votes = min(values.items(), key=lambda item: (-item[1], item[0]))
        observations = sum(values.values())
        if observations >= MINIMUM and votes * 100 >= PERCENT * observations:
            if observations > 65535 or votes > 65535 or not 0 <= best <= 255:
                raise ValueError('Accent context exceeds portable representation')
            rules[key] = (observations, votes, best)
    return rules, {'training_readings': train, 'held_readings': held,
                   'contexts': len(counts), 'rules': len(rules),
                   'minimum_distinct_readings': MINIMUM, 'minimum_agreement_percent': PERCENT}


def predict(reading, rules):
    parts = morae(reading)
    if not parts:
        return None
    starts = [i + 1 for i, group in enumerate(parts) if group not in SPECIAL]
    for key in context_keys(reading):
        if key in rules:
            observations, votes, offset = rules[key]
            if offset < len(starts):
                return starts[len(starts) - 1 - offset], observations, votes, key >> 61
    return None


def render(rules, stats):
    lines = ['/* Generated by tools/generate_independent_japanese_kana_accent.py',
             f' * NAIST-JDIC SHA-256: {NAIST_SHA256}',
             f' * {stats["training_readings"]} training readings; {stats["held_readings"]} held.',
             ' * See data/japanese_latin_neologd/NAIST-COPYING and NOTICE. */',
             'static const RjpKanaAccentRule source_accent_rules[] = {']
    for key, (observations, votes, offset) in sorted(rules.items()):
        lines.append(f'    {{UINT64_C(0x{key:016x}), {observations}, {votes}, {offset}}},')
    lines.append('};')
    return '\n'.join(lines) + '\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('naist', type=Path)
    p.add_argument('--output', type=Path, default=DESTINATION)
    p.add_argument('--check', action='store_true')
    p.add_argument('--summary', type=Path)
    args = p.parse_args()
    readings = source_readings(args.naist)
    rules, stats = fit(readings)
    text = render(rules, stats)
    stats['sha256'] = hashlib.sha256(text.encode('utf8')).hexdigest()
    if args.check:
        if args.output.read_text(encoding='utf8') != text:
            raise SystemExit('Compiled Kana-accent contexts differ from pinned source')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding='utf8')
    if args.summary:
        args.summary.write_text(json.dumps(stats, indent=2) + '\n', encoding='utf8')
    print('Independent Kana accent contexts:', json.dumps(stats, sort_keys=True))


if __name__ == '__main__':
    main()
