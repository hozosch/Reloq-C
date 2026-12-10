#!/usr/bin/env python3
"""Compare a separate English final-y Kana-length hypothesis.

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
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separate reference')
    old = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model, model_origin='voicevox')
    new = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                        method='source_final_y', model_origin='voicevox')
    english = english_words(args.cmudict)
    known = sorted(word for word in english if word.endswith('y'))
    source_words = {word for word, _ in source_pairs(args.dataset)}
    with args.dataset.open('rt', encoding='utf8') as stream:
        source_words.update(record.get('word') for record in map(json.loads, stream)
                            if isinstance(record.get('word'), str))
    pool = sample(args.cmudict, 1024, 8121222)['unfamiliar']
    novel = sorted(word + 'y' for word in pool if word + 'y' not in english and word + 'y' not in source_words)[:256]
    if len(novel) != 256:
        raise ValueError('Not enough independently source-excluded novel spellings')
    groups = {}
    for name, words in (('known_y', known), ('novel_y', novel)):
        selected = []
        for word in words:
            a, b = old.word(word), new.word(word)
            if a[0] != b[0]:
                if a[2] != 1 or b[2] != 1:
                    raise ValueError('Length hypothesis changed a canonical phonetic form')
                selected.append((word, a, b))
        groups[name] = selected
    report = {'inputs': {'known_y': len(known), 'novel_y': len(novel)},
              'changed': {name: len(words) for name, words in groups.items()},
              'limitations': 'Selected y-final English words are not frequency-weighted; the corpus informed evaluation of the hypothesis. Novel spellings are absent from CMUdict and the complete VOICEVOX source. Injected annotations do not test native graph integration or listening quality.',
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
                count = min(len(items), 64 if name == 'known_y' else 32)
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
