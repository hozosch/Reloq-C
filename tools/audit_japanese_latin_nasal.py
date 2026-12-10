#!/usr/bin/env python3
"""Study a general Japanese Latin nasal pattern against separate references.

Spelling keys and input selection come only from the pinned CMUdict,
NEologd, NAIST-JDIC and BSD nvdajp sources. The rule is a conservative
romaji-style hypothesis. Reference behavior can inform general restrictions;
its output does not directly generate word lists or replacement data. This
does not establish full audio equivalence or rights clearance.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'nvda')]
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from audit_japanese_orthographic_patterns import CONTEXTS, english_words, guarded_prefix, evaluate
from compare_japanese_openevv import extract, openevv_phonemes
from generate_japanese_loanwords import NAIST_SHA256, NEOLOGD_SHA256, checked
from generate_japanese_romaji import custom_words

CONSONANTS = 'bkmnprdtz'
VOWELS = 'aio'
SEED = 92182327


def annotation(word, *, allow_or=False):
    """Return a conservative candidate; allow_or is for comparison only."""
    if not 4 <= len(word) <= 12 or word.startswith('no') or 'nn' in word or ('or' in word and not allow_or):
        return None
    at = 0
    groups = []
    nasal = False
    while at < len(word):
        if at + 1 >= len(word):
            return None
        consonant, vowel = word[at:at + 2]
        if consonant not in CONSONANTS or vowel not in VOWELS:
            return None
        if consonant in 'dtz' and vowel == 'i':
            return None
        at += 2
        group = consonant + vowel
        if at < len(word) and word[at] == 'n' and (at + 1 == len(word) or word[at + 1] not in VOWELS):
            if vowel == 'i':
                return None
            group += 'N'
            at += 1
            nasal = True
        groups.append(group)
    if not nasal or not 2 <= len(groups) <= 4:
        return None
    return '`[' + ''.join('.' + ('1' if i == 0 else '0') + group
                          for i, group in enumerate(groups)) + ']'


def source_keys(cmufile, neologd, naist):
    english, custom = english_words(cmufile), set(custom_words())
    checked(neologd, NEOLOGD_SHA256)
    checked(naist, NAIST_SHA256)
    extra = set()
    for path, compressed, width in ((neologd, True, 13), (naist, False, 15)):
        opener = lzma.open if compressed else open
        with opener(path, 'rt', encoding='utf8', newline='') as stream:
            for row in csv.reader(stream):
                if len(row) == width:
                    key = row[0].lower()
                    if re.fullmatch('[a-z]{4,12}', key):
                        extra.add(key)
    return english, custom, extra


def guarded_infix(word, english, custom):
    return any(word[begin:end] in english or word[begin:end] in custom
               for begin in range(2, len(word) - 3)
               for end in range(begin + 4, len(word) + 1))


def samples(count, english, custom, extra):
    rng, words = random.Random(SEED), set()
    while len(words) < count:
        units = []
        for _ in range(rng.choice((2, 3, 4))):
            while True:
                c, v = rng.choice(CONSONANTS), rng.choice(VOWELS)
                if not (c in 'dtz' and v == 'i'):
                    break
            units.append(c + v + ('n' if rng.random() < .30 else ''))
        word = ''.join(units)
        if (annotation(word) and word not in english and word not in custom and word not in extra and
                not guarded_prefix(word, english, custom) and not guarded_infix(word, english, custom)):
            words.add(word)
    return sorted(words)


def known_sample(english, custom, extra):
    return sorted(word for word in english | extra
                  if annotation(word) and word not in custom and
                  not guarded_prefix(word, english, custom) and not guarded_infix(word, english, custom))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cmudict', type=Path, required=True)
    parser.add_argument('--neologd', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--openevv-probe', type=Path)
    parser.add_argument('--count', type=int, default=128)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if not args.reference and not args.openevv_probe:
        parser.error('Supply at least one separately built reference')
    if not 1 <= args.count <= 20000:
        parser.error('Invalid sample count')
    english, custom, extra = source_keys(args.cmudict, args.neologd, args.naist)
    cohorts = {'synthetic': samples(args.count, english, custom, extra),
               'known': known_sample(english, custom, extra)}
    report = {'seed': SEED, 'inputs': {name: len(words) for name, words in cohorts.items()},
              'reference': {}, 'openevv': {},
              'note': 'Source-defined spelling cohorts; phonetic hypotheses are not an audible or legal guarantee.'}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for cohort, words in cohorts.items():
            report['reference'][cohort] = {}
            report['openevv'][cohort] = {}
            for name, prefix, suffix in CONTEXTS:
                originals = [prefix + word + suffix for word in words]
                proposed = [prefix + annotation(word) + suffix for word in words]
                if engine:
                    before = [extract(engine._phonemes_for_probe(text)) for text in originals]
                    after = [extract(engine._phonemes_for_probe(text)) for text in proposed]
                    report['reference'][cohort][name] = evaluate(list(zip(before, after)))
                if args.openevv_probe:
                    before = openevv_phonemes(args.openevv_probe, originals)
                    ordinary = openevv_phonemes(args.openevv_probe, originals, 'pa')
                    if before != ordinary:
                        raise ValueError('Annotation mode changed ordinary OpenEVV input')
                    after = openevv_phonemes(args.openevv_probe, proposed, 'pa')
                    report['openevv'][cohort][name] = evaluate(list(zip(before, after)))
    finally:
        if engine:
            engine.close()
    for key in ('reference', 'openevv_probe'):
        path = getattr(args, key)
        if path:
            with path.open('rb') as stream:
                report[key + '_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
