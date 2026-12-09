#!/usr/bin/env python3
"""Explore an independent Japanese Latin-word source against the current core.

This compares word coverage and, optionally, reference phoneme outputs. It
does not generate replacement data from the legacy tables. Reading the
candidate's kana through the old engine does not exercise its accent metadata
or constitute a test of a replacement frontend.
"""
import argparse
import csv
import hashlib
from pathlib import Path
import random
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
NVDAJP_CSV_SHA256 = 'a682925ce564934495c125a9d9de0901cf9afa8e10985dace889e3322cbc942b'
ARRAY = re.compile(r'static const uint8_t jajp_s_szEng(\d+)\[(\d+)\] = \{(.*?)\};', re.S)


def normalized(text):
    return unicodedata.normalize('NFKC', text).casefold()


def legacy_words(source):
    entries = ARRAY.findall(source.read_text(encoding='utf-8'))
    if sorted(int(name) for name, _, _ in entries) != list(range(105)):
        raise ValueError('Legacy Latin word-bank layout is different')
    keys, skipped, records = set(), 0, 0
    for name, size, body in entries:
        block = bytes(map(int, re.findall(r'\d+', body)))
        if len(block) != int(size):
            raise ValueError(f'Legacy Latin word bank {name} has an unexpected length')
        position = 0
        while position < len(block) and block[position]:
            length, characters = block[position], block[position + 1]
            if length < 4 + 2 * characters or position + length > len(block):
                raise ValueError(f'Malformed legacy word record at {name}:{position}')
            written = block[position + 4:position + 4 + 2 * characters]
            records += 1
            try:
                key = normalized(written.decode('shift_jis'))
            except UnicodeDecodeError:
                skipped += 1
            else:
                if re.fullmatch('[a-z]+', key):
                    keys.add(key)
                else:
                    skipped += 1
            position += length
    return keys, records, skipped


def candidate_words(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != NVDAJP_CSV_SHA256:
        raise ValueError('Expected the pinned nvdajp-eng-dic.csv snapshot')
    result = {}
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) < 15:
                raise ValueError('Unexpected nvdajp CSV record')
            result.setdefault(normalized(row[0]), row[11])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-csv', type=Path, required=True)
    parser.add_argument('--legacy-source', type=Path, required=True,
                        help='previous romanizer dictionary source, used only for evaluation')
    parser.add_argument('--library', type=Path, help='optional current Linux ECI library')
    parser.add_argument('--samples', type=int, default=200)
    args = parser.parse_args()
    if args.samples < 0:
        parser.error('--samples must be nonnegative')
    legacy, records, skipped = legacy_words(args.legacy_source)
    candidate = candidate_words(args.candidate_csv)
    shared = sorted(legacy.intersection(candidate))
    print(f'Legacy: {records} records; {len(legacy)} unique alphabetic words; '
          f'{skipped} nonalphabetic or undecodable records excluded')
    print(f'Candidate: {len(candidate)} normalized keys; {len(shared)} shared words '
          f'({100 * len(shared) / len(legacy):.1f}% of the selected legacy words)')
    if not args.library or not args.samples:
        return
    if args.samples > len(shared):
        parser.error('--samples exceeds the number of shared words')
    sys.path.insert(0, str(ROOT / 'nvda'))
    from _reloq_eci_direct import DirectEciEngine, NATIVE_SPEED, SAMPLE_RATE
    engine = DirectEciEngine(args.library.resolve(), dialect=0x80000,
                             encoding='utf8', native_voice=True)
    identical = 0
    try:
        engine.set_parameter(NATIVE_SPEED, 98)
        engine.set_parameter(SAMPLE_RATE, 6)
        for word in random.Random(81).sample(shared, args.samples):
            old_output = engine._phonemes_for_probe(word)
            kana_output = engine._phonemes_for_probe(candidate[word])
            identical += old_output == kana_output
    finally:
        engine.close()
    print(f'Plain-kana probe: {identical}/{args.samples} phoneme strings identical; '
          'candidate accent metadata and sentence context not applied')


if __name__ == '__main__':
    main()
