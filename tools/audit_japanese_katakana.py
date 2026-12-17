#!/usr/bin/env python3
"""Measure isolated entries in two external dictionaries, without importing them.

Use englishToKanaConverter at d79080e263bbc97af148783fc0d67710d70ec9e3.
This is not an emulation of the converter's compound or case handling.
Only aggregate results are reported. No data are generated for ReLoq.
"""
import argparse
from collections import Counter
import hashlib
import json
import unicodedata
from pathlib import Path
import subprocess
import tempfile

from audit_issue81_payloads import english_records
from audit_japanese_english_lookup import english_readings
from japanese_loan_trial import JP, KEYS, selection


def dictionary(directory):
    # For exact matches give words.json precedence over phrases.json.
    table = {}
    for filename, digest in (
        ('phrases.json', '1c6644a0772266021dc5fcde3499cb4c1fb398ddf7fdb86e33d7256faa69f215'),
        ('words.json', '104f9ad6099358342bbca1b8dc1f8ef75eaed1a58ba4a802687b6257661a50a3'),
    ):
        data = (directory / filename).read_bytes().replace(b'\r\n', b'\n')
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f'Unexpected dictionary revision for {filename}')
        table.update(json.loads(data))
    return table


def ordinary_keys(reference, records):
    source = reference / 'vendor/openevv61/rom/jajp/rom_dict_jajp.c'
    candidates = set()
    for row in english_records(source):
        key = row[4:4+2*row[1]].decode('cp932')
        # The current loan interface accepts a single simple noun.
        key = unicodedata.normalize('NFKC', key)
        if (key.isascii() and key.isalpha() and key.islower() and 2 <= len(key) <= 13
                and len(records[key]) == 1
                and row[2] <= 9 and row[-3:] == bytes((0, 0x18, 0))):
            candidates.add(key)
    return candidates


def compare(records, table, retained, ordinary):
    keys = sorted(k for k in retained if k.upper() in table)
    readings = [table[k.upper()] for k in keys]
    payload = ''.join(f'{key} {len(value)} ' + ' '.join(f'{ord(c):x}' for c in value) + '\n'
                      for key, value in zip(keys, readings))
    with tempfile.TemporaryDirectory() as name:
        exe = Path(name) / 'kana'
        source = Path(__file__).with_name('japanese_katakana_probe.c')
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-I'+str(JP),
                        source, JP/'reloq_japanese_encoding.c', '-o', exe], check=True)
        lines = subprocess.run([exe], input=payload, text=True, stdout=subprocess.PIPE,
                               check=True).stdout.splitlines()
    if len(keys) != len(lines):
        raise ValueError('Incomplete Katakana probe')
    counts = Counter()
    for key, line in zip(keys, lines):
        native, adapted, encoded = line.split()
        morae = bytes.fromhex(encoded)
        accents = {a for m, a in records[key] if m == morae}
        counts['morae'] += bool(accents)
        counts['native'] += int(native) in accents
        counts['adapted'] += int(adapted) in accents
        if accents & {int(native), int(adapted)}:
            counts['either'] += 1
            counts['ordinary'] += key in ordinary
    print(f'{len(retained)} retained spellings, {len(keys)} exact dictionary hits')
    print(f"{counts['morae']} matching mora sequences")
    print(f"{counts['native']} native, {counts['adapted']} adapted, "
          f"{counts['either']} with either accent including matching morae")
    print(f"{counts['ordinary']} of these fit the single-reading noun interface")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--dictionaries', type=Path, required=True)
    parser.add_argument('--keys', type=Path, default=KEYS)
    parser.add_argument('--bep', type=Path, help='also score identical BEP entries separately')
    args = parser.parse_args()
    records = english_readings(args.reference_source)
    retained = records.keys() - selection(args.keys).keys()
    table = dictionary(args.dictionaries)
    ordinary = ordinary_keys(args.reference_source, records)
    compare(records, table, retained, ordinary)
    if args.bep:
        data = args.bep.read_bytes().replace(b'\r\n', b'\n')
        expected = '1ad8b3338bba28ae00727115dc6a0773eb2cb5e56466ed34b5a7cc393ecefe12'
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Use the BEP dictionary revision in JAPANESE-ISSUE81-ENCODING.md')
        shared = {}
        for line in data.decode('utf-8').splitlines():
            if line.strip() and not line.startswith('#'):
                key, value = line.split()
                if table.get(key) == value:
                    shared[key] = value
        print('Same spelling and reading in both external dictionaries')
        compare(records, shared, retained, ordinary)
