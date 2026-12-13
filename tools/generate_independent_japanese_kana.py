#!/usr/bin/env python3
"""Compile an experimental source-only Latin-to-katakana word model.

The training examples are ASCII spellings and unambiguous katakana readings
from the pinned Apache-licensed NEologd seed. The initial letter/kana
alignment uses the repository's BSD-licensed romaji descriptions. No OpenEVV
or other reference-synthesizer data or output is used to compile the model.

This compact letter-context baseline is not an active frontend and does not
claim OpenEVV pronunciation or accent. It does not choose acronyms, handle
Japanese sentence context or preserve per-character source indices.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import lzma
from pathlib import Path
import re
import struct

from generate_japanese_loanwords import NEOLOGD_SHA256, checked
from generate_japanese_latin_oov import LEVELS, window_key

ROOT = Path(__file__).resolve().parents[1]
ROMAJI = ROOT / 'src/reloq_japanese_romaji_data.inc'
ROMAJI_SHA256 = 'df9556b2ba0dddc9519cf4be4c934c535cc0c8e0998f78509ab73b54b04b7cfb'
MAGIC = b'RJPKANA1'
VERSION = 1
HEADER = struct.Struct('<8s7I64s')
RULE = struct.Struct('<QH')
OFFSET = struct.Struct('<I')
SMALL = frozenset('ァィゥェォャュョヮヵヶ')
VOWELS = frozenset('aeiouy')
SIMILAR = {'c': 'ks', 'k': 'cq', 'q': 'ck', 's': 'cz', 'z': 'sj', 'j': 'gz',
           'g': 'jk', 'v': 'bf', 'b': 'vp', 'f': 'hv', 'h': 'f', 'l': 'r',
           'r': 'l', 'y': 'ij', 'w': 'uv', 'x': 'ks', 'm': 'n', 'n': 'm',
           'd': 't', 't': 'd'}


def groups(reading):
    out = []
    for char in reading:
        if char in SMALL and out and out[-1] not in ('ッ', 'ー', 'ン'):
            out[-1] += char
        else:
            out.append(char)
    return tuple(out)


def source_pairs(path):
    checked(path, NEOLOGD_SHA256)
    entries = defaultdict(set)
    with lzma.open(path, 'rt', encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) != 13:
                continue
            word, reading = row[0], row[12]
            if not re.fullmatch('[A-Za-z]{2,30}', word):
                continue
            # Short all-capital names may be initialisms; their detection is
            # a caller decision and they are not modeled as ordinary words.
            if len(word) <= 5 and word.isupper():
                continue
            if re.fullmatch('[ァ-ヺー]{1,60}', reading):
                entries[word.lower()].add(reading)
    unique = {word: next(iter(readings)) for word, readings in entries.items() if len(readings) == 1}
    for word, reading in sorted(unique.items()):
        morae = groups(reading)
        if morae and len(morae) <= len(word) * 2:
            yield word, morae


def romanizations(path=ROMAJI):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ROMAJI_SHA256:
        raise ValueError('Unexpected independent romaji source hash')
    before_words = raw.decode('utf8').split('static const struct romaji_entry latin_word_entries')[0]
    result = defaultdict(set)
    for spelling, kana in re.findall(r'\{"([a-z]+)",\s*"([^"\n]+)"\}', before_words):
        if not kana.startswith('ッ'):
            result[kana].add(spelling)
    result['ン'].update(('n', 'm'))
    result['ー'].update(('a', 'i', 'u', 'e', 'o'))
    result['ッ'].update('ptkscfh')
    return result


def emission_cost(char, kana, roman):
    options = roman.get(kana, ())
    if kana == 'ッ':
        return 0.4 if char not in VOWELS else 1.6
    if kana == 'ー':
        return 0.3 if char in VOWELS else 1.4
    if kana == 'ン':
        return 0.15 if char in 'nm' else 1.6
    if not options:
        return 1.5
    if any(char in spelling for spelling in options):
        return 0.08
    if any(any(c in spelling for c in SIMILAR.get(char, '')) for spelling in options):
        return 0.4
    if char in VOWELS and any(any(c in spelling for c in VOWELS) for spelling in options):
        return 1.3
    if char not in VOWELS and any(any(c not in VOWELS for c in spelling) for spelling in options):
        return 1.55
    return 2.15


def align(word, kana, roman):
    """Align each source letter with zero, one or two source kana groups."""
    n, m = len(word), len(kana)
    infinity = 1e10
    dp = [[infinity] * (m + 1) for _ in range(n + 1)]
    back = [[0] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0
    for i, char in enumerate(word, 1):
        for j in range(m + 1):
            best = dp[i-1][j] + (0.60 if char in 'hewy' else 0.75 if char in VOWELS else 0.9)
            count = 0
            if j >= 1:
                score = dp[i-1][j-1] + emission_cost(char, kana[j-1], roman)
                if score < best:
                    best, count = score, 1
            if j >= 2:
                score = dp[i-1][j-2] + emission_cost(char, kana[j-2], roman) + emission_cost(char, kana[j-1], roman) + 0.35
                if score < best:
                    best, count = score, 2
            dp[i][j], back[i][j] = best, count
    if dp[n][m] >= infinity / 2:
        return None
    output, j = [''] * n, m
    for i in range(n, 0, -1):
        count = back[i][j]
        if count:
            output[i-1] = ''.join(kana[j-count:j])
            j -= count
    return output if not j else None


def split_for_validation(word):
    return hashlib.sha256(word.encode('ascii')).digest()[0] < 40


def fit(pairs, roman, include_validation=False):
    return fit_weighted(((word, kana, 1) for word, kana in pairs), roman, include_validation)


def fit_weighted(pairs, roman, include_validation=False):
    """Fit contexts with explicit integer source weights, never reference audio."""
    counts = defaultdict(Counter)
    train_count = held_count = 0
    for word, kana, weight in pairs:
        if not isinstance(weight, int) or weight <= 0:
            raise ValueError('Kana source weight must be a positive integer')
        if split_for_validation(word) and not include_validation:
            held_count += 1
            continue
        labels = align(word, kana, roman)
        if labels is None:
            continue
        train_count += 1
        padded = '####' + word + '####'
        for i, label in enumerate(labels, 4):
            for level, (left, right) in enumerate(LEVELS):
                context = padded[i-left:i+right+1]
                counts[(level, context)][label] += weight
    table = {}
    for key, values in counts.items():
        label, number = min(values.items(), key=lambda item: (-item[1], item[0]))
        # Require a repeated observation except for single-letter fallback.
        if number >= 2 or key[0] == len(LEVELS)-1:
            table[key] = label
    return table, {'training_words': train_count, 'validation_words': held_count,
                   'contexts': len(counts), 'rules': len(table)}


def predict(word, table):
    if not re.fullmatch('[A-Za-z]{1,4096}', word):
        return ''
    word = word.lower()
    padded = '####' + word + '####'
    output = []
    for i in range(4, 4 + len(word)):
        for level, (left, right) in enumerate(LEVELS):
            label = table.get((level, padded[i-left:i+right+1]))
            if label is not None:
                output.append(label)
                break
    return ''.join(output)


def encode(table, source_sha256=NEOLOGD_SHA256):
    if not re.fullmatch('[0-9a-f]{64}', source_sha256):
        raise ValueError('Invalid Kana source SHA-256')
    labels = sorted(set(table.values()))
    if not labels or len(labels) > 65535 or '' not in labels:
        raise ValueError('Unexpected Kana output-label set')
    ids = {label: i for i, label in enumerate(labels)}
    records = sorted((window_key(level, text), ids[label])
                     for (level, text), label in table.items())
    if len({key for key, _ in records}) != len(records):
        raise ValueError('Duplicate compiled context key')
    strings = bytearray()
    offsets = []
    for label in labels:
        offsets.append(len(strings))
        strings.extend(label.encode('utf8'))
        strings.append(0)
    offsets.append(len(strings))
    rule_at = HEADER.size
    label_at = rule_at + len(records) * RULE.size
    string_at = label_at + len(offsets) * OFFSET.size
    total = string_at + len(strings)
    if total > 0xffffffff:
        raise ValueError('Compiled Kana model is too large')
    digests = bytes.fromhex(source_sha256 + ROMAJI_SHA256)
    output = bytearray(HEADER.pack(MAGIC, VERSION, len(records), len(labels),
                                   rule_at, label_at, string_at, total, digests))
    output.extend(b''.join(RULE.pack(*row) for row in records))
    output.extend(b''.join(OFFSET.pack(offset) for offset in offsets))
    output.extend(strings)
    if len(output) != total:
        raise ValueError('Compiled Kana model size is inconsistent')
    return bytes(output), {'labels': len(labels), 'bytes': total}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('neologd', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--all-source-words', action='store_true',
                   help='Include the validation partition; unsuitable for a held-out source score')
    p.add_argument('--check', action='store_true')
    p.add_argument('--summary', type=Path)
    args = p.parse_args()
    rows = list(source_pairs(args.neologd))
    table, stats = fit(rows, romanizations(), args.all_source_words)
    compiled, binary_stats = encode(table)
    stats.update(binary_stats)
    stats['sha256'] = hashlib.sha256(compiled).hexdigest()
    if args.check:
        if args.output.read_bytes() != compiled:
            raise SystemExit('Compiled independent Kana model differs from its pinned sources')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_name(args.output.name + '.tmp')
        temporary.write_bytes(compiled)
        temporary.replace(args.output)
    if args.summary:
        args.summary.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Independent source-based Kana model:', json.dumps(stats, sort_keys=True))


if __name__ == '__main__':
    main()
