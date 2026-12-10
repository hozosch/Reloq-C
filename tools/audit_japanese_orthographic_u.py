#!/usr/bin/env python3
"""Study a conservative short-u candidate against speech references.

Generate synthetic Latin input from public romaji patterns and spelling
sources, and compare a candidate with separately supplied speech references.
No reference table or generated utterance becomes production data. This
diagnostic does not establish full language or acoustic equivalence. The
frontend contains a separately tested version with additional runtime guards.
"""
import argparse
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from audit_japanese_orthographic_patterns import CONTEXTS, english_words, guarded_prefix, evaluate
from compare_japanese_openevv import extract, openevv_phonemes
from generate_japanese_romaji import custom_words

SEED = 921823
CONSONANTS = 'bkmnpr'


def pattern(word):
    if not (4 <= len(word) <= 8) or len(word) % 2 or word.startswith('no'):
        return False
    units = [word[i:i+2] for i in range(0, len(word), 2)]
    if not all(s[0] in CONSONANTS and s[1] in 'aiou' for s in units):
        return False
    if not any(s[1] == 'u' for s in units):
        return False
    return not any(s[1] == 'u' and i + 1 < len(units) and units[i + 1][0] in 'bn'
                   for i, s in enumerate(units))


def sample(cmu, count):
    english, custom, rng, words = english_words(cmu), set(custom_words()), random.Random(SEED), set()
    while len(words) < count:
        word = ''.join(rng.choice(CONSONANTS) + rng.choice('aiou')
                       for _ in range(rng.choice((2, 3, 4))))
        if pattern(word) and word not in english and word not in custom and not guarded_prefix(word, english, custom):
            words.add(word)
    return sorted(words)


def known_sample(cmu, count):
    english, custom = english_words(cmu), set(custom_words())
    return sorted(word for word in english
                  if pattern(word) and word not in custom and
                  not guarded_prefix(word, english, custom))[:count]


def annotation(word):
    if not pattern(word):
        raise ValueError('Input outside candidate pattern')
    units = [word[i:i+2] for i in range(0, len(word), 2)]
    result = []
    for i, syllable in enumerate(units):
        # A proposed short-u sound before p. This is a behavioral hypothesis,
        # not a copy of reference pronunciation or substitution tables.
        if syllable[1] == 'u' and i + 1 < len(units) and units[i + 1][0] == 'p':
            syllable = syllable[0] + 'a'
        result.append('.' + ('1' if i == 0 else '0') + syllable)
    return '`[' + ''.join(result) + ']'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cmudict', type=Path, required=True)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--openevv-probe', type=Path)
    parser.add_argument('--count', type=int, default=128)
    parser.add_argument('--known', action='store_true',
                        help='Audit independently sourced CMU spelling keys instead of synthetic words')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if not args.reference and not args.openevv_probe:
        parser.error('Supply at least one separately built reference')
    if not 1 <= args.count <= 20000:
        parser.error('Invalid sample count')
    words = known_sample(args.cmudict, args.count) if args.known else sample(args.cmudict, args.count)
    if not words:
        raise ValueError('No inputs matched the requested independent spelling sample')
    report = {'seed': SEED, 'inputs': len(words), 'reference': {}, 'openevv': {},
              'note': ('CMU spelling keys' if args.known else 'Synthetic unknown inputs') +
                      '; phonetic candidate evaluated separately from the guarded frontend.'}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for name, prefix, suffix in CONTEXTS:
            original = [prefix + w + suffix for w in words]
            proposed = [prefix + annotation(w) + suffix for w in words]
            if engine:
                before = [extract(engine._phonemes_for_probe(s)) for s in original]
                after = [extract(engine._phonemes_for_probe(s)) for s in proposed]
                report['reference'][name] = evaluate(list(zip(before, after)))
            if args.openevv_probe:
                before = openevv_phonemes(args.openevv_probe, original)
                normal_in_annotation_mode = openevv_phonemes(args.openevv_probe, original, 'pa')
                if before != normal_in_annotation_mode:
                    raise ValueError('Annotation mode changed ordinary OpenEVV input')
                after = openevv_phonemes(args.openevv_probe, proposed, 'pa')
                report['openevv'][name] = evaluate(list(zip(before, after)))
    finally:
        if engine:
            engine.close()
    output = json.dumps(report, indent=2, ensure_ascii=True) + '\n'
    if args.report:
        args.report.write_text(output, encoding='utf8')
    print(output, end='')


if __name__ == '__main__':
    main()
