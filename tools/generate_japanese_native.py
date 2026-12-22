"""Rebuild the Japanese native tables without a historical release checkout.

The selection of recipes is still compatibility-driven. Keep the remaining
original-derived information in a separate, auditable file (see NOTICE).
"""
import argparse
from collections import defaultdict
import csv
import hashlib
from pathlib import Path
import re

from generate_japanese_naist import ACCENT_PREFIX, JP, POOL, ROOT, annotate, pool, save, selected_rows
from generate_japanese_extensions import OUTPUT, generate
from japanese_native_index import pack

COMPAT = ROOT / 'tools/japanese_native_compat.txt'
INDEX = 'japanese_words.inc'


def source_orders(path, tagged):
    """Rank direct analyses by their NAIST word costs.

    Deciding which readings belong to a spelling is a separate step.
    Compound and derived forms have no comparable single-row cost.
    Never resolve a tie by the order of the input or recipe identifiers.
    """
    by_word = defaultdict(list)
    for i, seq in enumerate(sorted(tagged), 1):
        word, _ = tagged[seq]
        by_word[word].append((str(i), seq))
    eligible = {word: items for word, items in by_word.items()
                if len(items) > 1 and all(len(seq) == 1 and seq[0].isdigit()
                                          for _, seq in items)}
    wanted = {int(seq[0]): (word, key) for word, items in eligible.items()
              for key, seq in items}
    costs = {}
    if wanted:
        with path.open(encoding='utf-8', newline='') as stream:
            for n, row in enumerate(csv.reader(stream), 1):
                if n in wanted:
                    word, key = wanted[n]
                    if row[0] != word:
                        raise ValueError(f'Unexpected NAIST spelling at row {n}')
                    costs[key] = int(row[3])
    if len(costs) != len(wanted):
        raise ValueError('Missing NAIST row for Japanese alternative order')
    orders = {}
    for word, items in eligible.items():
        keys = [key for key, _ in items]
        if len({costs[key] for key in keys}) == len(keys):
            orders[word] = tuple(sorted(keys, key=costs.__getitem__))
    return orders


def fingerprint(tagged, body, orders=None):
    """Bind the one-based recipe numbers to both identities and generated data."""
    digest = hashlib.sha256()
    for seq, (word, profile) in sorted(tagged.items()):
        digest.update(f'{" ".join(seq)}\t{word}\t{profile.hex()}\n'.encode())
    for word, keys in sorted((orders or {}).items()):
        digest.update(f'{word}\t{" ".join(keys)}\n'.encode())
    return 'jp-compat-2 ' + digest.hexdigest() + ' ' + hashlib.sha256(body.encode('ascii')).hexdigest()


def linked(profile, fields, indexes):
    """Encode a generated candidate, retaining only differing bytes."""
    if not re.fullmatch('(?:--|[0-9a-f]{2}){4}', fields):
        raise ValueError('Malformed Japanese field overrides')
    n = len(profile) - 4
    header = n << 4 if n <= 15 else ((n-15) << 4) | 8
    extra = bytearray()
    for i in range(4):
        pair = fields[2*i:2*i+2]
        if pair == '--':
            if profile[i] == 255:
                raise ValueError('Missing field in Japanese source profile')
            if i < 3:
                header |= 1 << i
        else:
            value = int(pair, 16)
            if value == profile[i] or value == 255 or (i == 3 and value > 15):
                raise ValueError('Invalid or redundant Japanese field override')
            extra.append(value if i < 3 else ACCENT_PREFIX + value)
    return bytes([header]) + extra + indexes[profile]


def rebuild(tagged, indexes, text, orders=None):
    header, _, body = text.partition('\n')
    if header != fingerprint(tagged, body, orders):
        raise ValueError('Japanese compatibility data and recipes disagree')
    rows = {str(i): tagged[seq] for i, seq in enumerate(sorted(tagged), 1)}
    pending = defaultdict(set)
    for key, (word, _) in rows.items():
        pending[word].add(key)
    records = {}

    def add(tokens):
        word = None
        used = set()
        record = bytearray()
        for token in tokens:
            if token.startswith('='):
                if word is not None or record:
                    raise ValueError('Misplaced inline spelling')
                word = bytes.fromhex(token[1:]).decode()
                if not word or word in pending:
                    raise ValueError('Redundant or missing inline spelling')
            elif token.startswith('!'):
                data = bytes.fromhex(token[1:])
                if not 5 <= len(data) <= 19 or 255 in data or data[3] > 15:
                    raise ValueError('Invalid inline reading')
                record.extend(bytes([len(data)-4, data[3]]) + data[:3] + data[4:])
            else:
                key, sep, fields = token.partition('/')
                if key not in rows:
                    raise ValueError(f'Invalid Japanese recipe {key}')
                spelling, profile = rows[key]
                if word is not None and spelling != word:
                    raise ValueError('Mismatched Japanese alternatives')
                word = spelling
                used.add(key)
                record.extend(linked(profile, fields if sep else '--------', indexes))
        if not record or not word or word in records or used != pending.pop(word, set()):
            raise ValueError(f'Duplicate or incomplete Japanese group for {word}')
        records[word] = record

    # Grouped overrides carry individual fields only. Their physical
    # order never decides which reading the planner will consider first.
    overrides = {}
    for line in body.splitlines():
        items = line.split()
        if line.startswith('@') and len(items) > 1:
            for key in items[1:]:
                if key not in rows or key in overrides:
                    raise ValueError(f'Invalid grouped Japanese recipe {key}')
                overrides[key] = items[0][1:]
        else:
            add(items)
    for word, keys in list(pending.items()):
        if len(keys) == 1:
            order = tuple(keys)
        else:
            order = (orders or {}).get(word)
            if not order or len(order) != len(keys) or set(order) != keys:
                raise ValueError('Missing Japanese alternatives')
        add([key + '/' + overrides.pop(key) if key in overrides else key for key in order])
    if overrides:
        raise ValueError('Conflicting grouped and explicit Japanese recipes')
    return records


def build(path, output, check):
    tagged = annotate(path, selected_rows(path))
    indexes, body = pool(tagged)
    orders = source_orders(path, tagged)
    records = rebuild(tagged, indexes, COMPAT.read_text(encoding='ascii'), orders)
    index = pack(records)
    extensions = generate({c for word in records for c in word})
    if not check:
        output.mkdir(parents=True, exist_ok=True)
    save(output / POOL.name, body, check)
    save(output / INDEX, index, check)
    save(output / OUTPUT.name, extensions, check)
    print(f'{len(records)} spellings from {len(tagged)} recipes and the compatibility file')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output-dir', type=Path, default=JP)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    build(args.csv, args.output_dir, args.check)
