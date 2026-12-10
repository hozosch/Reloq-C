#!/usr/bin/env python3
"""Compile independent Latin reading candidates for Japanese analysis.

This research input keeps competing source readings. It does not choose a
pronunciation, read legacy word banks, or use reference-synthesizer output.
"""
import argparse
import csv
import hashlib
import json
import lzma
from pathlib import Path
import re
import unicodedata
from collections import Counter, defaultdict

from generate_independent_japanese_lexicon import compile_rows
from generate_japanese_canonical_families import generate as canonical_families
from generate_japanese_loanwords import CMUDICT_SHA256, NEOLOGD_SHA256, NAIST_SHA256, checked
from generate_japanese_romaji import CUSTOM_SHA256
from independent_latin_mora import candidates as projected_morae

ROOT = Path(__file__).resolve().parents[1]
CUSTOM = ROOT / 'data/japanese_romaji/nvdajp-custom-dic.csv'
MANIFEST = ('RJP-LATIN-V1\n' + CMUDICT_SHA256 + '\n' + NEOLOGD_SHA256 + '\n' +
            NAIST_SHA256 + '\n' + CUSTOM_SHA256 + '\n').encode('ascii')
MANIFEST_SHA256 = hashlib.sha256(MANIFEST).hexdigest()
assert MANIFEST_SHA256 == 'f846b0904ae3bb01e7d451cd243c793929739cb70db4d0ba055f535f2c755252'


def key_for_surface(surface):
    # Fullwidth ASCII source spellings may be indexed by their ASCII form.
    # Other compatibility or accented characters are not silently folded.
    if not surface or any(not ('A' <= c <= 'Z' or 'a' <= c <= 'z' or
                                '\uff21' <= c <= '\uff3a' or '\uff41' <= c <= '\uff5a')
                          for c in surface):
        return None
    key = unicodedata.normalize('NFKC', surface).lower()
    return key if re.fullmatch('[a-z]{1,64}', key) else None


def make_row(key, origin, surface, kind, pronunciation, reading='', accent='',
             connection='', pos='', left='', right='', cost='', variant='', raw=None):
    fields = [origin, surface, kind, pronunciation, reading, accent, connection,
              pos, left, right, cost, variant, '',
              json.dumps(raw, ensure_ascii=False, separators=(',', ':'))]
    assert len(fields) == 14
    return [key, *fields]


def source_rows(neologd, cmudict, naist, custom, counts):
    english, readings = defaultdict(set), defaultdict(set)
    with cmudict.open(encoding='utf8') as stream:
        for line in stream:
            match = re.fullmatch(r'([a-z]{1,64})(?:\((\d+)\))? +([A-Z0-9 ]+)\s*', line)
            if not match:
                continue
            key, variant, phones = match.groups()
            english[key].add(phones)
            counts['cmudict'] += 1
            yield make_row(key, 'cmudict', key, 'ARPABET', phones,
                           variant=variant or '1', raw=[key, variant or '1', phones])
    with lzma.open(neologd, 'rt', encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) != 13: continue
            key = key_for_surface(row[0])
            if not key: continue
            if key in english and re.fullmatch('[ァ-ヺー]{1,80}', row[12]):
                readings[key].add(row[12])
            counts['neologd'] += 1
            yield make_row(key, 'neologd', row[0], 'KANA', row[12], row[11],
                           pos=','.join(row[4:8]), left=row[1], right=row[2], cost=row[3], raw=row)
    for origin, source in [('naist', naist), ('nvdajp', custom)]:
        with source.open(encoding='utf-8-sig', newline='') as stream:
            for row in csv.reader(stream):
                if len(row) != 15: continue
                key = key_for_surface(row[0])
                if not key: continue
                counts[origin] += 1
                yield make_row(key, origin, row[0], 'KANA', row[12], row[11], row[13], row[14],
                               ','.join(row[4:8]), row[1], row[2], row[3], raw=row)
    # This pre-existing rule is generated solely from the three pinned public
    # sources; keep its structured phone candidate in addition to raw rows.
    generated, expected = canonical_families(neologd, cmudict, naist)
    found = 0
    pattern = re.compile(r'^\s*\{("(?:\\.|[^"])*"),\s*("(?:\\.|[^"])*")\},$')
    for line in generated.splitlines():
        match = pattern.fullmatch(line)
        if not match: continue
        key, phones = map(json.loads, match.groups())
        if key_for_surface(key) != key: raise ValueError('Invalid generated canonical family key')
        found += 1; counts['canonical_family'] += 1
        yield make_row(key, 'canonical_family', key, 'RELOQ_PHONES', phones,
                       raw=['NAIST-JDIC', 'NEologd', 'CMUdict'])
    if found != expected: raise ValueError('Canonical family data could not be decoded')
    # Keep every supported English-stress/Japanese-reading combination as
    # another candidate. None is promoted to the active synthesizer or chosen
    # using the reference. Source entries remain available in full above.
    for key in sorted(readings):
        pairs = ([('cmudict', '', 'ARPABET', value) for value in english[key]] +
                 [('neologd', '', 'KANA', value) for value in readings[key]])
        for value, reading, pronunciation in projected_morae(pairs):
            counts['aligned_cmu_neologd'] += 1
            yield make_row(key, 'aligned_cmu_neologd', key, 'RELOQ_PHONES', value,
                           reading=reading, raw=['NEologd', reading, 'CMUdict', pronunciation])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('neologd', type=Path); p.add_argument('cmudict', type=Path)
    p.add_argument('naist', type=Path); p.add_argument('output', type=Path)
    p.add_argument('--summary', type=Path)
    args = p.parse_args()
    for path, digest in ((args.neologd, NEOLOGD_SHA256), (args.cmudict, CMUDICT_SHA256),
                         (args.naist, NAIST_SHA256), (CUSTOM, CUSTOM_SHA256)):
        checked(path, digest)
    paths = [args.neologd.resolve(), args.cmudict.resolve(), args.naist.resolve(), CUSTOM.resolve()]
    if args.output.resolve() in paths: raise ValueError('Output must not overwrite an input')
    if args.summary and args.summary.resolve() in paths + [args.output.resolve()]:
        raise ValueError('Summary must not overwrite input or output')
    counts = Counter()
    result = compile_rows(source_rows(args.neologd, args.cmudict, args.naist, CUSTOM, counts),
                          args.output, bytes.fromhex(MANIFEST_SHA256))
    result['source_rows'] = dict(sorted(counts.items()))
    result['inputs_sha256'] = {'cmudict': CMUDICT_SHA256, 'neologd': NEOLOGD_SHA256,
                               'naist': NAIST_SHA256, 'nvdajp': CUSTOM_SHA256}
    with args.output.open('rb') as stream: result['compiled_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
    summary = json.dumps(result, indent=2, ensure_ascii=True) + '\n'
    if args.summary: args.summary.write_text(summary, encoding='utf8')
    print(summary, end='')


if __name__ == '__main__': main()
