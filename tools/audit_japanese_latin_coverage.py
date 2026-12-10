#!/usr/bin/env python3
"""Audit independent spelling hypotheses against separately supplied engines.

Word selection comes from pinned public dictionaries and a seeded generator;
reference outputs are compared after selection and never produce runtime data.
The short nasal and CV hypotheses adapt source romaji and English loanword
phonotactics.  These finite comparisons do not prove general equivalence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'nvda')]
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from audit_japanese_latin_nasal import CONSONANTS, VOWELS, source_keys, guarded_infix
from audit_japanese_orthographic_patterns import CONTEXTS, guarded_prefix, evaluate
from compare_japanese_openevv import extract, openevv_phonemes

SEED = 9260213


def known_cv_annotation(word):
    if (len(word) not in (4, 6, 8) or word.startswith('no') or
            'u' in word or any(part in word for part in ('or', 'ato', 'oda'))):
        return None
    groups = []
    for i in range(0, len(word), 2):
        c, v = word[i:i + 2]
        if c not in 'bkmnprsdtz' or v not in 'aio' or (c in 'dtz' and v == 'i'):
            return None
        groups.append(('S' if c == 's' and v == 'i' else c) + v)
    return annotation(groups)


def annotation(groups):
    return '`[' + ''.join('.' + ('1' if i == 0 else '0') + group
                          for i, group in enumerate(groups)) + ']'


def i_nasal_annotation(word):
    if not 4 <= len(word) <= 12 or word.startswith('no') or 'nn' in word or 'or' in word:
        return None
    at = syllables = 0
    groups = []
    any_i = False
    while at < len(word):
        if at + 1 >= len(word):
            return None
        c, v = word[at:at + 2]
        if c not in CONSONANTS or v not in VOWELS or (c in 'dtz' and v == 'i'):
            return None
        at += 2
        syllables += 1
        nasal = False
        if at < len(word) and word[at] == 'n' and (at + 1 == len(word) or word[at + 1] not in VOWELS):
            nasal = True
            at += 1
        if nasal and v == 'i':
            any_i = True
            # A common English spelling pattern: i before nd can represent /aɪ/.
            if at < len(word) and word[at] == 'd':
                groups.extend((c + 'a', 'iN'))
                continue
        groups.append(c + v + ('N' if nasal else ''))
    return annotation(groups) if any_i and 2 <= syllables <= 4 else None


def short_nasal_annotation(word):
    if len(word) not in (2, 3) or word[-1:] != 'n' or word.startswith('no'):
        return None
    c, v = ('', word[0]) if len(word) == 2 else tuple(word[:2])
    # Short o+n includes ambiguous words and abbreviations. Keep the whole
    # class on the previous path until contextual selection is available.
    if v == 'o':
        return None
    if not c:
        phone = 'a' if v == 'u' else v if v in 'aeio' else None
    elif c == 'c':
        phone = {'a': 'kya', 'e': 'se', 'i': 'Si', 'o': 'ko', 'u': 'ka'}.get(v)
    elif c == 'g':
        phone = {'a': 'gya', 'o': 'go', 'u': 'ga'}.get(v)
    elif c in 'bkmnprshlvdtz':
        if v not in 'aiou' or (c in 'dtz' and v == 'i'):
            return None
        c = {'l': 'r', 'v': 'b'}.get(c, c)
        if c == 's' and v == 'i':
            c = 'S'
        phone = c + ('a' if v == 'u' else v)
    else:
        return None
    return annotation([phone + 'N']) if phone else None


def cohorts(cmu, neologd, naist, count):
    english, custom, extra = source_keys(cmu, neologd, naist)
    def safe(word):
        return (word not in custom and not guarded_prefix(word, english, custom)
                and not guarded_infix(word, english, custom))
    known_cv = [(w, known_cv_annotation(w)) for w in sorted(english)
                if known_cv_annotation(w) and safe(w)]
    known_nasal = [(w, i_nasal_annotation(w)) for w in sorted(english | extra)
                   if i_nasal_annotation(w) and safe(w)]
    short = []
    for c in ('', *'bkmnprshlvdtzcg'):
        for v in 'aeiou':
            word = c + v + 'n'
            candidate = short_nasal_annotation(word)
            if candidate and safe(word):
                short.append((word, candidate))
    rng, generated = random.Random(SEED), set()
    while len(generated) < count:
        units = []
        n = rng.choice((2, 3, 4))
        selected = rng.randrange(n)
        for i in range(n):
            c, v = rng.choice(CONSONANTS), rng.choice(VOWELS)
            if c in 'dtz' and v == 'i':
                v = rng.choice('ao')
            if i == selected:
                c, v = rng.choice('bkmnpr'), 'i'
            units.append(c + v + ('n' if i == selected or rng.random() < .30 else ''))
        word = ''.join(units)
        if (word not in english and word not in extra and i_nasal_annotation(word)
                and safe(word)):
            generated.add(word)
    synthetic = [(w, i_nasal_annotation(w)) for w in sorted(generated)]
    return {'known_cv': known_cv, 'known_i_nasal': known_nasal,
            'short_nasal': sorted(short), 'synthetic_i_nasal': synthetic}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--neologd', type=Path, required=True)
    p.add_argument('--naist', type=Path, required=True)
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--count', type=int, default=128)
    p.add_argument('--report', type=Path)
    p.add_argument('--require-exact', action='store_true')
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separately built reference')
    if not 1 <= args.count <= 20000:
        p.error('Invalid sample count')
    sets = cohorts(args.cmudict, args.neologd, args.naist, args.count)
    report = {'seed': SEED, 'inputs': {name: len(words) for name, words in sets.items()},
              'reference': {}, 'openevv': {},
              'limitations': 'Source-defined cohorts are not frequency-weighted; phonemes do not establish audible or legal equivalence.'}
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
                proposed = [prefix + value + suffix for _, value in pairs]
                if engine:
                    before = [extract(engine._phonemes_for_probe(text)) for text in originals]
                    after = [extract(engine._phonemes_for_probe(text)) for text in proposed]
                    report['reference'][cohort][name] = evaluate(list(zip(before, after)))
                    differences.extend(('reference', cohort, name, pairs[i][0], a, b)
                                       for i, (a, b) in enumerate(zip(before, after)) if a != b)
                if args.openevv_probe:
                    before = openevv_phonemes(args.openevv_probe, originals)
                    ordinary = openevv_phonemes(args.openevv_probe, originals, 'pa')
                    if before != ordinary:
                        raise ValueError('Annotation mode changed ordinary OpenEVV input')
                    after = openevv_phonemes(args.openevv_probe, proposed, 'pa')
                    report['openevv'][cohort][name] = evaluate(list(zip(before, after)))
                    differences.extend(('openevv', cohort, name, pairs[i][0], a, b)
                                       for i, (a, b) in enumerate(zip(before, after)) if a != b)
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
    if differences:
        print('Examples of comparison differences:', differences[:8])
        print('Total comparison differences:', len(differences))
        if args.require_exact:
            raise SystemExit('A guarded spelling cohort differed from the reference')


if __name__ == '__main__':
    main()
