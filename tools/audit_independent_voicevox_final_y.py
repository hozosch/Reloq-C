#!/usr/bin/env python3
"""Compare separate English final-y or final-ier Kana-length hypotheses.

Candidate selection uses independent CMUdict/model phones and spelling only.
The separately supplied synthesizers are comparison oracles, not inputs to
the candidate or its rules. Phone annotations do not exercise integration in
the native Japanese word graph or determine perceptual audio quality.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_general_latin import sample, metrics
from audit_independent_source_kana import KanaCandidate, project_for_probe
from audit_japanese_orthographic_patterns import CONTEXTS, english_words
from compare_japanese_openevv import extract, openevv_phonemes, without_marks
from generate_independent_japanese_kana_voicevox import source_pairs
from generate_independent_japanese_kana import split_for_validation
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS


def result(before, old, new):
    result = {'before': metrics(before, old), 'after': metrics(before, new)}
    counts = Counter()
    for ref, a, b in zip(before, old, new):
        exact_a, exact_b = ref == a, ref == b
        bare_a, bare_b = without_marks(ref) == without_marks(a), without_marks(ref) == without_marks(b)
        counts.update({'improved': not exact_a and exact_b, 'regressed': exact_a and not exact_b,
                       'improved_without_accent': not bare_a and bare_b,
                       'regressed_without_accent': bare_a and not bare_b})
    result.update(counts)
    return result


def project(values, raw):
    return [project_for_probe(value, kind, stress, phones)[0]
            for (value, _, kind, stress), phones in zip(values, raw)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'model', 'dataset', 'cmu-index', 'oov-model', 'cmudict'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--suffix', choices=('y', 'ier'), default='y')
    p.add_argument('--held-source-only', action='store_true',
                   help='Restrict known words to the source model validation partition')
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separate reference')
    old_method = 'source' if args.suffix == 'y' else 'source_final_y'
    new_method = 'source_final_y' if args.suffix == 'y' else 'source_final_vowels'
    old = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                        method=old_method, model_origin='voicevox')
    new = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                        method=new_method, model_origin='voicevox')
    english = english_words(args.cmudict)
    source_rows = list(source_pairs(args.dataset))
    eligible = {word for word, _ in source_rows if split_for_validation(word)}
    known = sorted(word for word in english if word.endswith(args.suffix) and
                   (not args.held_source_only or word in eligible))
    source_words = {word for word, _ in source_rows}
    with args.dataset.open('rt', encoding='utf8') as stream:
        source_words.update(record.get('word') for record in map(json.loads, stream)
                            if isinstance(record.get('word'), str))
    pool = sample(args.cmudict, 1024, 8121222)['unfamiliar']
    novel = sorted(word + args.suffix for word in pool if word + args.suffix not in english and
                   word + args.suffix not in source_words)[:256]
    if len(novel) != 256:
        raise ValueError('Not enough independently source-excluded novel spellings')
    groups = {}
    for name, words in (('known_' + args.suffix, known), ('novel_' + args.suffix, novel)):
        selected = []
        for word in words:
            a, b = old.word(word), new.word(word)
            if a[0] != b[0]:
                if a[2] != 1 or b[2] != 1:
                    raise ValueError('Length hypothesis changed a canonical phonetic form')
                selected.append((word, a, b))
        groups[name] = selected
    report = {'suffix': args.suffix, 'held_source_only': args.held_source_only,
              'inputs': {'known_' + args.suffix: len(known), 'novel_' + args.suffix: len(novel)},
              'changed': {name: len(words) for name, words in groups.items()},
              'limitations': 'Selected English words are not frequency-weighted; development comparisons informed the hypotheses. Source-held words were excluded from source-model training but may have informed hypothesis development. Novel spellings are absent from CMUdict and the complete VOICEVOX source. Injected annotations do not test native graph integration or listening quality.',
              'reference': {}, 'openevv': {}}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for name, items in groups.items():
            if not items:
                if engine:
                    report['reference'][name] = {'selected': 0}
                if args.openevv_probe:
                    report['openevv'][name] = {'selected': 0}
                continue
            if engine:
                words = [item[0] for item in items]
                old_values, new_values = [item[1] for item in items], [item[2] for item in items]
                old_raw = [extract(engine._phonemes_for_probe(value[0])) for value in old_values]
                new_raw = [extract(engine._phonemes_for_probe(value[0])) for value in new_values]
                old_ann, new_ann = project(old_values, old_raw), project(new_values, new_raw)
                before = [extract(engine._phonemes_for_probe(word)) for word in words]
                previous = [extract(engine._phonemes_for_probe(value)) for value in old_ann]
                revised = [extract(engine._phonemes_for_probe(value)) for value in new_ann]
                report['reference'][name] = result(before, previous, revised)
            if args.openevv_probe:
                count = min(len(items), 64 if name.startswith('known_') else 32)
                selected = sorted(random.Random(8121221).sample(items, count))
                words = [item[0] for item in selected]
                old_values, new_values = [item[1] for item in selected], [item[2] for item in selected]
                old_ann = project(old_values, openevv_phonemes(args.openevv_probe, [v[0] for v in old_values]))
                new_ann = project(new_values, openevv_phonemes(args.openevv_probe, [v[0] for v in new_values]))
                report['openevv'][name] = {}
                for context, prefix, suffix in CONTEXTS:
                    originals = [prefix + word + suffix for word in words]
                    before = openevv_phonemes(args.openevv_probe, originals)
                    if before != openevv_phonemes(args.openevv_probe, originals, 'pa'):
                        raise ValueError('Annotation mode changed ordinary OpenEVV input')
                    previous = openevv_phonemes(args.openevv_probe, [prefix + v + suffix for v in old_ann], 'pa')
                    revised = openevv_phonemes(args.openevv_probe, [prefix + v + suffix for v in new_ann], 'pa')
                    report['openevv'][name][context] = result(before, previous, revised)
    finally:
        if engine:
            engine.close()
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
