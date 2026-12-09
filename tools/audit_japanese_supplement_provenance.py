#!/usr/bin/env python3
"""Count the remaining Japanese supplement's independently sourced coverage.

This diagnostic reads the old source only to obtain aggregate coverage and
to simulate its lookup. It never writes old entries or uses them to generate
replacement data. Matches in public dictionaries do not imply matching audio.
"""
import argparse
import collections
import csv
import hashlib
import json
import lzma
from pathlib import Path
import re
import unicodedata

from generate_japanese_loanwords import NEOLOGD_SHA256, CMUDICT_SHA256, NAIST_SHA256, checked
from generate_japanese_romaji import custom_words

LEGACY_SHA256 = 'f863bece658eef727fefeb09d7785e52bea88dcafc3451f6cfa11816acf1e369'


def get_array(source, name, size):
    match = re.search(r'static const uint8_t ' + name + r'\[' + str(size) +
                      r'\]\s*=\s*\{(.*?)\};', source, re.S)
    if not match:
        raise ValueError(f'Legacy diagnostic source missing {name}')
    out = bytes(map(int, re.findall(r'\b\d+\b', match.group(1))))
    if len(out) != size:
        raise ValueError('Legacy source length mismatch')
    return out


def simulated_lookup(data, index, text):
    text += b'\0\0'
    first = int.from_bytes(text[:2], 'big')
    found = False
    block = i = 0
    while True:
        here = int.from_bytes(index[i*2:i*2+2], 'big')
        if not found and here >= first:
            block, found = i, True
        i += 1
        if not (first >= here and i < 0x78):
            break
    if i == 0x78:
        block = i - 1
    matches = 0
    for b in range(block, i):
        at = b * 1000
        while at < len(data) and data[at]:
            length, chars = data[at], data[at + 1]
            record = data[at + 4: at + 4 + chars * 2]
            first_record = int.from_bytes(record[:2], 'big')
            if first != first_record:
                if first <= first_record:
                    return matches
            elif text[:chars * 2] == record:
                matches += 1
            elif text[:chars * 2] < record:
                return matches
            at += length
    return matches


def normalized(data):
    return unicodedata.normalize('NFKC', data.decode('cp932', errors='replace')).casefold()


def audit(legacy, neologd, cmudict, naist):
    raw = legacy.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LEGACY_SHA256:
        raise ValueError('Legacy snapshot hash mismatch')
    for path, digest in ((neologd, NEOLOGD_SHA256), (cmudict, CMUDICT_SHA256),
                         (naist, NAIST_SHA256)):
        checked(path, digest)
    source = raw.decode('utf8')
    data = get_array(source, 'jajp_s_szSuppD0', 10000)
    index = get_array(source, 'jajp_s_szSuppI0', 240)
    records = []
    for block in range(10):
        at, end = block * 1000, (block + 1) * 1000
        while at < end and data[at]:
            length, chars, kana = data[at:at+3]
            if length < 7 + chars*2 + kana or at+length > end:
                raise ValueError('Malformed source record')
            key = data[at+4:at+4+chars*2]
            name = normalized(key)
            if re.match(r'[a-z]', name):
                records.append((name, simulated_lookup(data, index, key) > 0))
            at += length
    distinct = {name for name, _ in records}
    reachable = {name for name, active in records if active}

    cmu = set()
    with cmudict.open(encoding='utf8') as stream:
        for line in stream:
            key = line.split(' ', 1)[0].split('(', 1)[0].casefold()
            if key in distinct:
                cmu.add(key)
    neo = collections.defaultdict(set)
    with lzma.open(neologd, 'rt', encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) == 13:
                key = unicodedata.normalize('NFKC', row[0]).casefold()
                if key in distinct and row[11] and row[11] != '*':
                    neo[key].add(row[11])
    naist_readings = collections.defaultdict(set)
    with naist.open(encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) == 15:
                key = unicodedata.normalize('NFKC', row[0]).casefold()
                if key in distinct and row[12] and row[12] != '*':
                    naist_readings[key].add(row[12])
    custom = set(custom_words())
    sources = {'cmudict': cmu, 'neologd': set(neo),
               'naist_jdic': set(naist_readings), 'nvdajp_custom': custom}
    return {
        'legacy_sha256': LEGACY_SHA256,
        'records_starting_with_latin': len(records),
        'distinct_casefolded_forms': len(distinct),
        'forms_found_by_lookup_simulation': len(reachable),
        'source_matches': {name: len(reachable & keys)
                           for name, keys in sources.items()},
        'neologd_one_distinct_reading': sum(len(v) == 1 for v in neo.values()),
        'neologd_multiple_distinct_readings': sum(len(v) > 1 for v in neo.values()),
        'no_source_match': len(reachable - set().union(*sources.values())),
        'limitations': 'Lookup is simulated, not a runtime coverage or pronunciation test.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neologd', type=Path)
    parser.add_argument('cmudict', type=Path)
    parser.add_argument('naist', type=Path)
    parser.add_argument('--legacy-source', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.legacy_source, args.neologd, args.cmudict, args.naist),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
