#!/usr/bin/env python3
"""Evaluate the conservative independent Japanese Latin CV rule.

Test stimuli are generated from the rule's admitted alphabet, independently
of either reference engine. Known CMUdict and separately supplied custom words
are excluded. The baseline and optional OpenEVV probe are scoring oracles,
never inputs to replacement data. Artificial examples do not represent the
frequency of real text, and symbolic phonemes do not prove subjective parity.
"""
import argparse
import itertools
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, SAMPLE_RATE
from compare_japanese_openevv import CMUDICT_SHA256, openevv_phonemes, scores, sha
from generate_japanese_romaji import custom_words
from test_eci_german_clock_native import render


def stimuli(cmufile, four_count):
    if sha(cmufile) != CMUDICT_SHA256:
        raise ValueError('CMUdict snapshot hash does not match')
    english = set()
    for line in cmufile.read_text(encoding='utf8').splitlines():
        match = re.match(r'^([a-z]+)(?:\(\d+\))? ', line)
        if match:
            english.add(match[1])
    custom = set(custom_words())
    units = tuple(c + v for c in 'bkmnpr' for v in 'aio')

    def eligible(word):
        return word not in english and word not in custom and not word.startswith('no')

    cases = {}
    for size in (2, 3):
        cases[str(size)] = [''.join(parts) for parts in itertools.product(units, repeat=size)
                            if eligible(''.join(parts))]
    if not 1 <= four_count <= 20000:
        raise ValueError('Invalid four-syllable sample size')
    rng = random.Random(2221001)
    four = set()
    while len(four) < four_count:
        word = ''.join(rng.choice(units) for _ in range(4))
        if eligible(word):
            four.add(word)
    cases['4'] = sorted(four)
    return cases


def groups(engine, text):
    return ' '.join(re.findall(r'`\[[^]]+\]', engine._phonemes_for_probe(text)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--fallback', type=Path,
                        help='reference-compatible bridge without the CV rule')
    parser.add_argument('--cmudict', required=True, type=Path)
    parser.add_argument('--openevv-probe', type=Path)
    parser.add_argument('--four-samples', type=int, default=1000)
    parser.add_argument('--openevv-samples', type=int, default=80)
    parser.add_argument('--pcm-samples', type=int, default=20)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if args.openevv_samples < 0 or args.pcm_samples < 0:
        parser.error('sample counts must be nonnegative')
    cases = stimuli(args.cmudict, args.four_samples)
    old = DirectEciEngine(args.baseline.resolve(), dialect=0x80000,
                          encoding='utf8', native_voice=True)
    candidate = DirectEciEngine(args.candidate.resolve(), dialect=0x80000,
                                encoding='utf8', native_voice=True)
    fallback = DirectEciEngine(args.fallback.resolve(), dialect=0x80000,
                               encoding='utf8', native_voice=True) if args.fallback else None
    result = {'source_sha256': {'cmudict': CMUDICT_SHA256,
                                'baseline': sha(args.baseline),
                                'candidate': sha(args.candidate)},
              'symbolic': {}, 'pcm': {'total': 0, 'exact': 0}}
    try:
        for size, words in cases.items():
            reference = [groups(old, word) for word in words]
            current = [groups(candidate, word) for word in words]
            result['symbolic'][size] = scores(reference, current)
        # Select a fixed sample without consulting either reference output.
        mixed = sorted(set(cases['2'][:40] + cases['3'][:40] + cases['4'][:40] +
                           ['kanakana', 'momoka', 'karakara', 'pikarina',
                            'bababa', 'makanani', 'kamakama']))
        if args.openevv_probe:
            result['openevv'] = {}
            for name, prefix, suffix in (('alone', '', ''), ('no', '', 'の音'),
                                         ('wo', 'これは', 'を使います。')):
                texts = [prefix + word + suffix for word in mixed[:args.openevv_samples]]
                if not texts:
                    continue
                oracle = openevv_phonemes(args.openevv_probe, texts)
                actual = [groups(candidate, text) for text in texts]
                result['openevv'][name] = scores(oracle, actual)
        for rate in (1, 3, 6):
            for engine in (old, candidate):
                engine.set_parameter(SAMPLE_RATE, rate)
            for word in mixed[:args.pcm_samples]:
                for prefix, suffix in (('', ''), ('', 'の音'),
                                       ('これは', 'を使います。')):
                    text = prefix + word + suffix
                    before, _ = render(old, [text])
                    after, _ = render(candidate, [text])
                    result['pcm']['total'] += 1
                    result['pcm']['exact'] += before == after
        if fallback:
            contexts = ('hello kanakana', 'kanakana hello', 'hello kanakana world',
                        'kanakana karakara', 'kanakana, momoka',
                        '日本語 kanakana text', 'text kanakana の音',
                        'hello 「kanakana」 world', 'hello\u3000kanakana',
                        'bababa pikarina momoka', 'www.kanakana.com')
            result['latin_neighbors'] = {'total': 0, 'pcm_exact': 0, 'groups_exact': 0}
            for rate in (1, 3, 6):
                for engine in (fallback, candidate):
                    engine.set_parameter(SAMPLE_RATE, rate)
                for text in contexts:
                    before, _ = render(fallback, [text])
                    after, _ = render(candidate, [text])
                    result['latin_neighbors']['total'] += 1
                    result['latin_neighbors']['pcm_exact'] += before == after
                    result['latin_neighbors']['groups_exact'] += \
                        groups(fallback, text) == groups(candidate, text)
    finally:
        old.close()
        candidate.close()
        if fallback:
            fallback.close()
    if args.report:
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
