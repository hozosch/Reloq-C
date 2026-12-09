#!/usr/bin/env python3
"""Compare a candidate against an accepted Japanese core on public inputs.

Inputs are selected from pinned public dictionaries and synthetic syllables,
not extracted from the old Japanese word banks. This finite differential test
does not establish native-speaker correctness, licensing of a whole binary,
or equality for every possible input. The reference is supplied separately.
"""
import argparse
import csv
import hashlib
import json
import lzma
from pathlib import Path
import random
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import render
from compare_japanese_openevv import extract
from generate_japanese_loanwords import NEOLOGD_SHA256, CMUDICT_SHA256, NAIST_SHA256, checked
from generate_japanese_romaji import custom_words

SEED = 81061209
ASCII_WORD = re.compile(r'[a-z]{2,20}\Z')
JAPANESE_WORD = re.compile(r'[\u3041-\u3096\u30a1-\u30fa\u30fc\u4e00-\u9fff\u3005]{2,10}\Z')
SYLLABLES = tuple(c + v for c in 'bdgkmnprstvf' for v in 'aeiou')
FIXED = ('he', 'He', 'HE', 'hE', 'windows', 'Windows', 'WINDOWS',
         'window', 'Window', 'NVDA', 'nVDA', 'nvda', 'hello', 'world',
         'computer', 'screenreader', 'konnichiwa', 'niwatori',
         'kanakana', 'momoka', 'karakara')
CONTEXTS = (('', ''), ('', 'の音です。'), ('', 'を使います。'),
            ('これは', 'です。'), ('hello ', ' today'))


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stable_sample(values, count, seed):
    values = sorted(values)
    if len(values) < count:
        raise ValueError(f'Only {len(values)} independent input candidates for {count} requested')
    return sorted(random.Random(seed).sample(values, count))


def japanese_representable(word):
    if not JAPANESE_WORD.fullmatch(word):
        return False
    try:
        word.encode('shift_jis')
    except UnicodeEncodeError:
        return False
    return True


def corpus(cmudict, neologd, naist, size):
    for path, digest in ((cmudict, CMUDICT_SHA256), (neologd, NEOLOGD_SHA256),
                         (naist, NAIST_SHA256)):
        checked(path, digest)
    english = set()
    with cmudict.open(encoding='utf8') as stream:
        for line in stream:
            match = re.fullmatch(r'([a-z]{2,20})(?:\(\d+\))? +[A-Z0-9 ]+\n?', line)
            if match:
                english.add(match[1])
    neo = set()
    with lzma.open(neologd, 'rt', encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) == 13:
                word = unicodedata.normalize('NFKC', row[0]).casefold()
                if ASCII_WORD.fullmatch(word):
                    neo.add(word)
    japanese = set()
    with naist.open(encoding='utf8', newline='') as stream:
        for row in csv.reader(stream):
            if len(row) == 15 and japanese_representable(row[0]):
                japanese.add(row[0])
    rng = random.Random(SEED + 3)
    synthetic = set()
    custom = set(custom_words())
    while len(synthetic) < size:
        word = ''.join(rng.choice(SYLLABLES) for _ in range(rng.randrange(2, 6)))
        if word not in english and word not in neo and word not in custom:
            synthetic.add(word)
    return {
        'fixed': list(FIXED),
        'cmudict': stable_sample(english, size, SEED),
        'neologd': stable_sample(neo, size, SEED + 1),
        'japanese': stable_sample(japanese, size, SEED + 2),
        'synthetic': sorted(synthetic),
    }


def engine(path):
    result = DirectEciEngine(path.resolve(), dialect=0x80000,
                             encoding='utf8', native_voice=True)
    result.set_parameter(PROCESS_TAGS, 1)
    return result


def compare(reference, candidate, groups, pcm_per_group):
    result = {'phonemes': {}, 'pcm': {}, 'differences': []}
    a, b = engine(reference), engine(candidate)
    try:
        for name, words in groups.items():
            count = empty = changed = 0
            for prefix, suffix in CONTEXTS:
                for word in words:
                    text = prefix + word + suffix
                    old = extract(a._phonemes_for_probe(text))
                    new = extract(b._phonemes_for_probe(text))
                    count += 1
                    empty += not old and not new
                    if old != new:
                        changed += 1
                        if len(result['differences']) < 20:
                            result['differences'].append({'kind': 'phoneme', 'text': text,
                                                          'reference': old, 'candidate': new})
            result['phonemes'][name] = {'comparisons': count, 'different': changed,
                                       'both_empty': empty}
        for rate in (1, 3, 6):
            a.set_parameter(SAMPLE_RATE, rate)
            b.set_parameter(SAMPLE_RATE, rate)
            for name, words in groups.items():
                count = changed = 0
                for prefix, suffix in CONTEXTS:
                    for word in words[:pcm_per_group]:
                        text = prefix + word + suffix
                        old, new = render(a, [text])[0], render(b, [text])[0]
                        count += 1
                        if old != new:
                            changed += 1
                            if len(result['differences']) < 20:
                                result['differences'].append({'kind': 'pcm', 'rate': rate,
                                                              'text': text})
                result['pcm'][f'{name}:{rate}'] = {'comparisons': count, 'different': changed}
    finally:
        a.close()
        b.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--cmudict', required=True, type=Path)
    parser.add_argument('--neologd', required=True, type=Path)
    parser.add_argument('--naist', required=True, type=Path)
    parser.add_argument('--words-per-group', type=int, default=128)
    parser.add_argument('--pcm-per-group', type=int, default=6)
    parser.add_argument('--allow-differences', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if not 1 <= args.words_per_group <= 10000 or not 0 <= args.pcm_per_group <= args.words_per_group:
        parser.error('Invalid sample sizes')
    groups = corpus(args.cmudict, args.neologd, args.naist, args.words_per_group)
    result = {
        'baseline_sha256': sha(args.baseline), 'candidate_sha256': sha(args.candidate),
        'source_sha256': {'cmudict': CMUDICT_SHA256, 'neologd': NEOLOGD_SHA256,
                          'naist_jdic': NAIST_SHA256},
        'seed': SEED, 'group_word_counts': {k: len(v) for k, v in groups.items()},
        'sample_limitations': 'Public-source sample, not all Japanese speech or all settings.',
        'comparison': compare(args.baseline, args.candidate, groups, args.pcm_per_group),
    }
    # ASCII escapes also make failure diagnostics safe on Windows consoles
    # configured with a non-UTF-8 code page.
    output = json.dumps(result, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(output, encoding='utf8')
    print(output, end='')
    comparison = result['comparison']
    failures = sum(x['different'] for x in comparison['phonemes'].values())
    failures += sum(x['different'] for x in comparison['pcm'].values())
    if failures and not args.allow_differences:
        raise SystemExit(f'{failures} selected comparisons differ from the accepted baseline')


if __name__ == '__main__':
    main()
