#!/usr/bin/env python3
"""Study independent loanword vowels for regular Latin spelling candidates.

Selection uses the project's source-generated NEologd/CMUdict/NAIST loanwords,
not reference-engine output. The reference is used only for evaluation. This
is an experiment and does not select or generate production pronunciation.
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'nvda')]
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from audit_japanese_latin_coverage import annotation
from audit_japanese_latin_nasal import source_keys, guarded_infix
from audit_japanese_orthographic_patterns import CONTEXTS, guarded_prefix, evaluate
from compare_japanese_openevv import extract, openevv_phonemes
from generate_japanese_canonical_families import morae

LOANWORDS = ROOT / 'src' / 'reloq_japanese_loanwords.inc'


def load_loanwords():
    entries = {}
    for line in LOANWORDS.read_text(encoding='utf8').splitlines():
        match = re.fullmatch(r'\s*\{"([a-z]+)", "([^"\\]+)"\},', line)
        if match:
            entries[match[1]] = match[2]
    if not entries:
        raise ValueError('No source-generated loanwords were found')
    return entries


def cohorts(cmu, neologd, naist):
    english, custom, _ = source_keys(cmu, neologd, naist)
    loans = load_loanwords()
    output = {'same': [], 'length_only': [], 'quality_changed': []}
    for word in sorted(english):
        if (len(word) not in (4, 6, 8) or word.startswith('no') or 'or' in word or
                word in custom or guarded_prefix(word, english, custom) or
                guarded_infix(word, english, custom)):
            continue
        orthographic = []
        for i in range(0, len(word), 2):
            c, v = word[i:i + 2]
            if c not in 'bkmnprsdtz' or v not in 'aeiou' or (c in 'dtz' and v == 'i'):
                break
            orthographic.append(('S' if c == 's' and v == 'i' else c) + v)
        else:
            reading = morae(loans[word]) if word in loans else None
            if not reading or len(reading) != len(orthographic):
                continue
            if any(not a or not b or a[:-1] != b[:-1] for a, b in zip(orthographic, reading)):
                continue
            basic, source = annotation(orthographic), annotation(reading)
            kind = ('same' if basic == source else 'length_only' if basic.lower() == source.lower()
                    else 'quality_changed')
            output[kind].append((word, source))
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--neologd', type=Path, required=True)
    p.add_argument('--naist', type=Path, required=True)
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separately built reference')
    sets = cohorts(args.cmudict, args.neologd, args.naist)
    report = {'inputs': {name: len(words) for name, words in sets.items()},
              'reference': {}, 'openevv': {},
              'limitations': 'Selected source spellings are not frequency-weighted; this is not an audible or legal comparison.'}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    differences = []
    try:
        for cohort, pairs in sets.items():
            report['reference'][cohort] = {}
            report['openevv'][cohort] = {}
            for name, prefix, suffix in CONTEXTS:
                originals = [prefix + word + suffix for word, _ in pairs]
                candidates = [prefix + value + suffix for _, value in pairs]
                if engine:
                    before = [extract(engine._phonemes_for_probe(text)) for text in originals]
                    after = [extract(engine._phonemes_for_probe(text)) for text in candidates]
                    report['reference'][cohort][name] = evaluate(list(zip(before, after)))
                    differences.extend(('reference', cohort, name, pairs[i][0], a, b)
                                       for i, (a, b) in enumerate(zip(before, after)) if a != b)
                if args.openevv_probe:
                    before = openevv_phonemes(args.openevv_probe, originals)
                    if before != openevv_phonemes(args.openevv_probe, originals, 'pa'):
                        raise ValueError('Annotation mode changed ordinary OpenEVV input')
                    after = openevv_phonemes(args.openevv_probe, candidates, 'pa')
                    report['openevv'][cohort][name] = evaluate(list(zip(before, after)))
                    differences.extend(('openevv', cohort, name, pairs[i][0], a, b)
                                       for i, (a, b) in enumerate(zip(before, after)) if a != b)
    finally:
        if engine:
            engine.close()
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')
    if differences:
        print('Examples of comparison differences:', differences[:8])
        print('Total comparison differences:', len(differences))


if __name__ == '__main__':
    main()
