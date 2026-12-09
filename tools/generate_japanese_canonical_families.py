#!/usr/bin/env python3
"""Generate conservative Latin name families from independent sources.

Only NAIST proper names whose one NEologd reading differs solely in long-o
notation are considered. For a terminal English s, both CMUdict headwords
must have an identical phoneme sequence apart from that final S/Z. The stem
and inflected form then share the independently supplied lexical stress.
No reference engine, synthesized output, or legacy word bank is an input.
Unsupported or ambiguous readings are omitted.
"""
import argparse
import csv
from collections import defaultdict
from functools import lru_cache
import json
import lzma
from pathlib import Path
import re
import unicodedata

from generate_japanese_loanwords import (
    ROOT, NEOLOGD_SHA256, CMUDICT_SHA256, NAIST_SHA256,
    LONG_O, adapt_kana, checked,
)

DESTINATION = ROOT / 'src/reloq_japanese_canonical_families.inc'
VOWELS = {'AA': 'ao', 'AE': 'a', 'AH': 'auo', 'AO': 'o', 'AW': 'au',
          'AY': 'ai', 'EH': 'e', 'ER': 'aue', 'EY': 'ei', 'IH': 'i',
          'IY': 'i', 'OW': 'o', 'OY': 'oi', 'UH': 'u', 'UW': 'u'}

# Independent basic katakana-to-mora descriptions. Ambiguous small kana,
# gemination and other unsupported combinations are intentionally omitted.
# Long vowels and moraic n are handled separately in morae().
ROWS = {
    '':  ('アイウエオ', ('a', 'i', 'u', 'e', 'o')),
    'k': ('カキクケコ', ('ka', 'ki', 'ku', 'ke', 'ko')),
    'g': ('ガギグゲゴ', ('ga', 'gi', 'gu', 'ge', 'go')),
    's': ('サシスセソ', ('sa', 'Si', 'su', 'se', 'so')),
    'z': ('ザジズゼゾ', ('za', None, 'zu', 'ze', 'zo')),
    't': ('タチツテト', ('ta', None, None, 'te', 'to')),
    'd': ('ダヂヅデド', ('da', None, None, 'de', 'do')),
    'n': ('ナニヌネノ', ('na', 'ni', 'nu', 'ne', 'no')),
    'h': ('ハヒフヘホ', ('ha', 'hi', 'fu', 'he', 'ho')),
    'b': ('バビブベボ', ('ba', 'bi', 'bu', 'be', 'bo')),
    'p': ('パピプペポ', ('pa', 'pi', 'pu', 'pe', 'po')),
    'm': ('マミムメモ', ('ma', 'mi', 'mu', 'me', 'mo')),
    'r': ('ラリルレロ', ('ra', 'ri', 'ru', 're', 'ro')),
    'y': ('ヤユヨ', ('ya', 'yu', 'yo')),
    'w': ('ワヲ', ('wa', 'o')),
}
KANA = {ch: phone for chars, phones in ROWS.values()
        for ch, phone in zip(chars, phones) if phone is not None}


def morae(reading):
    result = []
    for ch in reading:
        if ch == 'ン':
            if not result or result[-1][-1].lower() not in 'aeiou':
                return None
            result[-1] += 'N'
        elif ch == 'ー':
            if not result or result[-1][-1] not in 'aeiou':
                return None
            result[-1] = result[-1][:-1] + result[-1][-1].upper()
        elif ch in KANA:
            result.append(KANA[ch])
        else:
            return None
    return result or None


def aligned_stress(pronunciation, groups):
    nuclei = []
    for token in pronunciation:
        match = re.fullmatch(r'([A-Z]+)([012])', token)
        if match and match[1] in VOWELS:
            nuclei.append((VOWELS[match[1]], int(match[2])))
    if sum(stress == 1 for _, stress in nuclei) != 1:
        return None
    vowels = [(i, next(c.lower() for c in reversed(phone)
                       if c.lower() in 'aeiou'))
              for i, phone in enumerate(groups)]

    @lru_cache(None)
    def best(i, j):
        if i == len(nuclei):
            return ((len(vowels) - j) * 2, ())
        if j == len(vowels):
            return ((len(nuclei) - i) * 3, (None,) * (len(nuclei) - i))
        cost, tail = best(i + 1, j + 1)
        match = (cost + (0 if vowels[j][1] in nuclei[i][0] else 4),
                 (vowels[j][0],) + tail)
        cost, tail = best(i, j + 1)
        gap = (cost + 2, tail)
        cost, tail = best(i + 1, j)
        deleted = (cost + 3, (None,) + tail)
        return min((match, gap, deleted), key=lambda option: option[0])

    _, alignment = best(0, 0)
    return next(alignment[i] for i, (_, stress) in enumerate(nuclei) if stress == 1)


def annotation(groups, stress):
    return '`[' + ''.join(f'.{int(i == stress)}{phone}'
                         for i, phone in enumerate(groups)) + ']'


def generate(neologd, cmudict, naist):
    for path, digest in ((neologd, NEOLOGD_SHA256),
                         (cmudict, CMUDICT_SHA256), (naist, NAIST_SHA256)):
        checked(path, digest)
    pronunciations = defaultdict(set)
    for line in cmudict.read_text(encoding='utf8').splitlines():
        match = re.fullmatch(r'([a-z]{3,40})(?:\(\d+\))? +([A-Z0-9 ]+)', line)
        if match:
            pronunciations[match[1]].add(tuple(match[2].split()))
    proper = defaultdict(set)
    with naist.open(encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) < 14 or row[4:6] != ['名詞', '固有名詞']:
                continue
            word = unicodedata.normalize('NFKC', row[0]).lower()
            if word in pronunciations and re.fullmatch('[ァ-ヺー]{1,80}', row[12]):
                proper[word].add(adapt_kana(row[12]))
    readings = defaultdict(set)
    with lzma.open(neologd, 'rt', encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) != 13 or not re.fullmatch('[A-Za-z]{3,40}', row[0]):
                continue
            word = row[0].lower()
            if word in proper and re.fullmatch('[ァ-ヺー]{1,80}', row[11]):
                readings[word].add(adapt_kana(row[11]))
    entries = {}
    for word, names in proper.items():
        if len(names) != 1 or len(readings[word]) != 1 or not word.endswith('s'):
            continue
        before = next(iter(readings[word]))
        name = next(iter(names))
        if before == name or LONG_O.sub(r'\1ー', before) != name:
            continue
        if not name or name[-1] not in 'スズ' or word[:-1] not in pronunciations:
            continue
        suffix = 'S' if name[-1] == 'ス' else 'Z'
        stem = word[:-1]
        matches = {(base, full) for base in pronunciations[stem]
                   for full in pronunciations[word] if full == base + (suffix,)}
        if len(matches) != 1:
            continue
        base_pronunciation, _ = next(iter(matches))
        groups = morae(name[:-1])
        ending = morae(name[-1:])
        if not groups or not ending:
            continue
        stress = aligned_stress(base_pronunciation, groups)
        if stress is None:
            continue
        entries[stem] = annotation(groups, stress)
        entries[word] = annotation(groups + ending, stress)
    lines = [
        '/* Derived from NEologd, NAIST-JDIC and CMUdict; see NOTICE.',
        ' * Generated by tools/generate_japanese_canonical_families.py. */',
        'static const struct romaji_entry canonical_family_entries[] = {'
    ]
    for word, value in sorted(entries.items()):
        lines.append('    {' + json.dumps(word) + ', ' + json.dumps(value) + '},')
    return '\n'.join(lines + ['};', '']), len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neologd', type=Path)
    parser.add_argument('cmudict', type=Path)
    parser.add_argument('naist', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result, count = generate(args.neologd, args.cmudict, args.naist)
    if args.check:
        if DESTINATION.read_text(encoding='utf8') != result:
            raise SystemExit('Japanese canonical family data needs regeneration')
    else:
        DESTINATION.write_text(result, encoding='utf8')
    print(f'Japanese canonical families: {count} independently sourced forms')


if __name__ == '__main__':
    main()
