#!/usr/bin/env python3
"""Measure spelling-reader coverage of the original Japanese English lexicon.

This test compares raw morae and accent before phrase selection. It emits
aggregate counts only. No pronunciation data are used to build the reader.
"""
import argparse
from collections import Counter, defaultdict
from itertools import product
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata

from audit_issue81_payloads import arrays
from japanese_loan_trial import ACCENTS, WEIGHTS, KEYS, candidates, loan_parts, pronunciations, selection
from measure_japanese_english import GROUPS, JP, probe


def english_readings(release):
    source = release / 'vendor/openevv61/rom/jajp/rom_dict_jajp.c'
    expected = '515b3ed4af44f6aebc5ccdd94bed46e1304e95f9813415bbdbc92f73b401b12a'
    if hashlib.sha256(source.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != expected:
        raise ValueError('Use the unmodified v2.4.2 dictionary source')
    records = defaultdict(list)
    for _, body in arrays(source, r'jajp_s_szEng\d+'):
        for start in range(0, len(body), 1000):
            pos = start
            while pos < start + 1000 and body[pos]:
                size, chars, count, accent = body[pos:pos+4]
                begin = pos + 4 + 2 * chars
                if begin + count + 3 != pos + size or pos + size > start + 1000:
                    raise ValueError('Unexpected English record size')
                key = body[pos+4:begin].decode('cp932')
                word = unicodedata.normalize('NFKC', key)
                records[word].append((body[begin:begin+count], accent))
                pos += size
    if len(records) != 3243 or sum(map(len, records.values())) != 3254:
        raise ValueError('Incomplete English dictionary')
    return records


def classify(result, alternatives):
    fields = result.split()
    if int(fields[0]):
        return 'no reading'
    morae = bytes.fromhex(fields[3].decode('ascii')) if len(fields) == 4 else b''
    if len(morae) != int(fields[1]):
        raise ValueError('Unexpected spelling probe output')
    if (morae, int(fields[2])) in alternatives:
        return 'morae and accent match'
    if any(morae == candidate for candidate, _ in alternatives):
        return 'same morae, different accent'
    return 'different morae'


def score(label, keys, results, records):
    if len(keys) != len(results):
        raise ValueError('Incomplete evaluation')
    counts = Counter(classify(row, records[key]) for key, row in zip(keys, results))
    print(label)
    for category in ('morae and accent match', 'same morae, different accent',
                     'different morae', 'no reading'):
        print(f'  {counts[category]} {category}')


def from_end(result):
    # Alternative hypothesis for loan accents. Count back three morae.
    # A length mark, closure or nasal cannot carry the accent alone.
    if not result.startswith(b'0 '):
        return result
    status, length, _, encoded = result.split()
    morae = bytes.fromhex(encoded.decode('ascii'))
    index = max(len(morae)-3, 0)
    while index and (morae[index] in (0xfd, 0xfe) or morae[index] >> 3 == 30):
        index -= 1
    return b' '.join((status, length, str(index+1).encode('ascii'), encoded))


def score_rules(folder, keys, records):
    """Measure the new reader on all spellings before applying the selection."""
    exe = folder / 'loan-rules'
    source = Path(__file__).with_name('japanese_loan_rules_probe.c')
    subprocess.run(['cc', '-std=c11', '-O2', '-I'+str(JP), source, '-o', exe], check=True)
    data = ('\n'.join(keys) + '\n').encode('ascii')
    entries = selection(KEYS)
    total = set()
    # Report the original six baseline variants, then verify every
    # additional policy used by the active spelling index as its own group.
    groups = defaultdict(set)
    for k, flags in entries.items():
        if 'rules' in flags:
            groups[tuple(f for f in flags if f in ('literal', 'joined', 'formation', *WEIGHTS, *ACCENTS))].add(k)
    baselines = [literal + accent for literal, accent in product(
        ((), ('literal',)), ((), ('adapted-accent',), ('stem-accent',)))]
    for policy in baselines + sorted(groups.keys() - set(baselines)):
        literal = 'literal' in policy
        command = [exe]
        command.extend('--' + flag.removesuffix('-accent') for flag in policy)
        results = subprocess.run(command, input=data, stdout=subprocess.PIPE,
                                 check=True).stdout.splitlines()
        label = 'Literal' if literal else 'English vowel shifts'
        if 'formation' in policy:
            label = 'Compound reader'
        options = ' '.join(f for f in policy if f not in ('literal', 'formation')) or 'default'
        score(f'{label}, {options}', keys, results, records)
        exact = {k for k, row in zip(keys, results)
                 if classify(row, records[k]) == 'morae and accent match'}
        active = groups[policy]
        compounds = sorted(k for k in active if len(loan_parts(k, entries[k])) == 2)
        if not active.difference(compounds) <= exact:
            raise ValueError('Selected spelling no longer matches release')
        marked = ''.join('+'.join(loan_parts(k, entries[k])) + '\n' for k in compounds)
        rows = subprocess.run(command, input=marked.encode('ascii'), stdout=subprocess.PIPE,
                              check=True).stdout.splitlines()
        if len(rows) != len(compounds) or any(
                classify(row, records[k]) != 'morae and accent match'
                for k, row in zip(compounds, rows)):
            raise ValueError('Compound spelling no longer matches release')
        print(f'{len(active)} active rule spellings including {len(compounds)} compounds')
        total.update(exact)
    print(f'{len(total)} unsegmented spellings match with at least one tested policy')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--cmudict', type=Path, required=True)
    args = parser.parse_args()
    records = english_readings(args.reference_source)
    lexicon = pronunciations(args.cmudict)
    keys = sorted(k for k in records if re.fullmatch('[a-z]{2,17}', k))
    print(f'{len(keys)} comparable keys, {len(records)-len(keys)} outside the spelling probe')
    print(f'{sum(len(records[k]) > 1 for k in keys)} keys have multiple records')
    common = [k for k in keys if k in lexicon]
    print(f'{len(common)} of these keys also in CMUdict')
    words = [k.encode('ascii') for k in keys]
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        score_rules(folder, keys, records)
        for file in ('dictsearch.c', 'reloq_japanese_english.h'):
            shutil.copyfile(JP / file, folder / file)
        for label, disabled in [('current', ()), ('without generated compounds', GROUPS)]:
            results = probe(folder, words, disabled)
            score(label, keys, results, records)
            subset = [row for key, row in zip(keys, results) if key in lexicon]
            score(label + ' on shared keys', common, subset, records)

        # Generate the complete trial from CMUdict before selecting test cases.
        english = sorted(lexicon)
        outputs = candidates(folder, lexicon, english)
        by_key = dict(zip(english, outputs, strict=True))
        # Keep the original letter-only baseline and measure internal
        # apostrophes separately so changes in either set stay visible.
        for label, marked, expected in (('letters', False, {0: 117431, 20: 1}),
                                        ('apostrophes', True, {0: 6586})):
            codes = Counter(int(row.split()[0]) for key, row in by_key.items()
                            if ("'" in key) == marked)
            print(f'CMUdict trial statuses ({label}) {dict(codes)}')
            if codes != expected:
                raise ValueError(f'Unexpected trial status or corpus size for {label}')
        # These are trial expectations only. The Windows policy is
        # deliberately different from the raw release dictionary.
        if classify(by_key['he'], records['he']) != 'morae and accent match':
            raise ValueError('Lost the long vowel or accent of he')
        if classify(by_key['hello'], records['hello']) in ('different morae', 'no reading'):
            raise ValueError('Lost the final long o of hello')
        for key in ('window', 'windows'):
            expected = bytes.fromhex('faf9fec4f4' + ('b2' if key.endswith('s') else ''))
            if classify(by_key[key], [(expected, 2)]) != 'morae and accent match':
                raise ValueError('Unexpected trial reading for ' + key)
        loans = [by_key[key] for key in common]
        score('CMUdict primary stress', common, loans, records)
        score('CMUdict third mora from the end', common, list(map(from_end, loans)), records)


if __name__ == '__main__':
    main()
