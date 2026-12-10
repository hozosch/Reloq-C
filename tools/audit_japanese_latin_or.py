#!/usr/bin/env python3
"""Study general o+r vowel-length hypotheses without generating runtime data.

Spelling inputs are selected from pinned independent sources or generated
with a fixed seed. Separate reference engines are used for comparisons only.
No old dictionary or rule table is read or written by this audit.
"""
import argparse
import collections
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'nvda')]
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from audit_japanese_latin_nasal import CONSONANTS, VOWELS, annotation, source_keys, guarded_infix
from audit_japanese_orthographic_patterns import guarded_prefix
from compare_japanese_openevv import extract, openevv_phonemes

SEED = 1012812


def long_annotation(word):
    short = annotation(word, allow_or=True)
    if not short or 'or' not in word:
        return None
    at = 0
    groups = []
    while at < len(word):
        c, v = word[at:at + 2]
        long_o = v == 'o' and at + 2 < len(word) and word[at + 2] == 'r'
        at += 2
        group = c + ('O' if long_o else v)
        if at < len(word) and word[at] == 'n' and (at + 1 == len(word) or word[at + 1] not in VOWELS):
            group += 'N'
            at += 1
        groups.append(group)
    return '`[' + ''.join('.' + ('1' if i == 0 else '0') + group
                          for i, group in enumerate(groups)) + ']'


def cohorts(cmu, neologd, naist, count):
    english, custom, extra = source_keys(cmu, neologd, naist)
    def safe(w):
        return (annotation(w, allow_or=True) is not None and 'or' in w and w not in custom
                and not guarded_prefix(w, english, custom) and not guarded_infix(w, english, custom))
    known = sorted(w for w in english | extra if safe(w))
    rng, generated = random.Random(SEED), set()
    while len(generated) < count:
        n = rng.choice((2, 3, 4))
        position = rng.randrange(n - 1)
        units = []
        for i in range(n):
            c, v = rng.choice(CONSONANTS), rng.choice(VOWELS)
            if c in 'dtz' and v == 'i':
                v = rng.choice('ao')
            if i == position:
                v = 'o'
            if i == position + 1:
                c = 'r'
            nasal = rng.random() < .35 and i != position
            units.append(c + v + ('n' if nasal else ''))
        w = ''.join(units)
        if w not in english and w not in extra and safe(w):
            generated.add(w)
    return {'known': known, 'synthetic': sorted(generated)}


def summarize(words, originals, short, long):
    total = collections.Counter()
    groups = collections.defaultdict(collections.Counter)
    examples = []
    for w, actual, s, l in zip(words, originals, short, long):
        if not actual or not s or not l:
            raise ValueError('A speech oracle returned no phoneme groups')
        category = ('both' if actual == s == l else 'short' if actual == s else
                    'long' if actual == l else 'neither')
        total[category] += 1
        i = w.index('or')
        groups['first_consonant:' + w[0]][category] += 1
        groups['or_position:' + ('initial' if i == 1 else 'later')][category] += 1
        groups['following_vowel:' + w[i + 2]][category] += 1
        if category != 'short' and len(examples) < 6:
            examples.append((w, category, actual, s, l))
    return {'total': len(words), 'classification': dict(total),
            'groups': {k: dict(v) for k, v in sorted(groups.items())}}, examples


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--neologd', type=Path, required=True)
    p.add_argument('--naist', type=Path, required=True)
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--count', type=int, default=128)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separately built reference')
    if not 1 <= args.count <= 20000:
        p.error('Invalid sample count')
    words = cohorts(args.cmudict, args.neologd, args.naist, args.count)
    report = {'seed': SEED, 'inputs': {k: len(v) for k, v in words.items()},
              'reference': {}, 'openevv': {},
              'limitations': 'Selected orthographic patterns only; not a frequency-weighted or audible comparison.'}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for cohort, selected in words.items():
            shorts = [annotation(w, allow_or=True) for w in selected]
            longs = [long_annotation(w) for w in selected]
            if engine:
                before = [extract(engine._phonemes_for_probe(w)) for w in selected]
                after_s = [extract(engine._phonemes_for_probe(w)) for w in shorts]
                after_l = [extract(engine._phonemes_for_probe(w)) for w in longs]
                report['reference'][cohort], examples = summarize(selected, before, after_s, after_l)
                print('Reference examples:', cohort, examples)
            if args.openevv_probe:
                before = openevv_phonemes(args.openevv_probe, selected)
                if before != openevv_phonemes(args.openevv_probe, selected, 'pa'):
                    raise ValueError('Annotation mode changed ordinary OpenEVV input')
                after_s = openevv_phonemes(args.openevv_probe, shorts, 'pa')
                after_l = openevv_phonemes(args.openevv_probe, longs, 'pa')
                report['openevv'][cohort], examples = summarize(selected, before, after_s, after_l)
                print('OpenEVV examples:', cohort, examples)
    finally:
        if engine:
            engine.close()
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
