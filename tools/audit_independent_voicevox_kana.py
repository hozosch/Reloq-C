#!/usr/bin/env python3
"""Compare independent Kana candidates on held and novel word samples.

The OpenEVV and/or ReLoq frontend is only a comparison oracle. Its output is
not used for training or for choosing the sample. Candidate annotations are
injected for measurement, not integrated into the active Japanese frontend.
"""
import argparse
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_general_latin import sample, metrics
from audit_independent_source_kana import KanaCandidate, project_for_probe, VOICEVOX_MODEL_SHA256
from audit_japanese_orthographic_patterns import CONTEXTS, english_words
from compare_japanese_openevv import extract, openevv_phonemes
from generate_independent_japanese_kana import split_for_validation
from generate_independent_japanese_kana_voicevox import source_pairs
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS


def word_sets(cmudict, dataset, count):
    rows = list(source_pairs(dataset))
    source_words = {word for word, _ in rows}
    # Also exclude dataset entries rejected by the training parser from the
    # novel-spelling population; those were nevertheless in the source file.
    with dataset.open('rt', encoding='utf8') as stream:
        source_words.update(record.get('word') for record in map(json.loads, stream)
                            if isinstance(record.get('word'), str))
    english = english_words(cmudict)
    first = sample(cmudict, 512, 81161210)
    second = sample(cmudict, 512, 81161211, first)
    third = sample(cmudict, 64, 81161212, first)
    excluded_known = set(first['known']) | set(second['known']) | set(third['known'])
    excluded_novel = set(first['unfamiliar']) | set(second['unfamiliar']) | set(third['unfamiliar'])
    population = sorted(word for word, _ in rows if split_for_validation(word)
                        and word in english and 3 <= len(word) <= 16 and word not in excluded_known)
    if len(population) < count:
        raise ValueError('Held-out source population too small')
    held = sorted(random.Random(8121217).sample(population, count))
    novel_pool = sample(cmudict, count * 2, 8121218, {'unfamiliar': excluded_novel})['unfamiliar']
    novel = sorted(word for word in novel_pool if word not in source_words)[:max(1, count // 2)]
    if len(novel) < max(1, count // 2):
        raise ValueError('Novel source-excluded population too small')
    highlights = list(first['highlights'])
    return {'held_source': held, 'novel_spellings': novel, 'highlights': highlights}


def projected(values, phones):
    result = []
    iterator = iter(phones)
    for value, _, kind, stress in values:
        raw = next(iterator) if value and kind == 1 else ''
        result.append(project_for_probe(value, kind, stress, raw))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'model', 'voicevox-model', 'dataset', 'cmu-index', 'oov-model', 'cmudict'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--count', type=int, default=128)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separate reference')
    if not 2 <= args.count <= 1000:
        p.error('Invalid held-source sample count')
    candidates = {
        'neologd': KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model),
        'english': KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model, method='english'),
        'english_source_accent': KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                                               method='english', source_accent=True),
        'voicevox': KanaCandidate(args.library, args.voicevox_model, args.cmu_index, args.oov_model,
                                  model_origin='voicevox'),
        'voicevox_final_y': KanaCandidate(args.library, args.voicevox_model, args.cmu_index,
                                         args.oov_model, method='source_final_y', model_origin='voicevox'),
        'voicevox_final_vowels': KanaCandidate(args.library, args.voicevox_model, args.cmu_index,
                                              args.oov_model, method='source_final_vowels', model_origin='voicevox'),
        'voicevox_source_accent': KanaCandidate(args.library, args.voicevox_model, args.cmu_index,
                                                args.oov_model, source_accent=True, model_origin='voicevox'),
    }
    sets = word_sets(args.cmudict, args.dataset, args.count)
    report = {'voicevox_model_sha256': VOICEVOX_MODEL_SHA256,
              'inputs': {name: len(words) for name, words in sets.items()},
              'limitations': 'The held words were excluded from the Kana model training, but originate from machine-generated source data. The novel spellings were absent from both source datasets. Samples are not frequency-weighted; projected phone annotations are not native graph integration or listening tests.',
              'reference': {}, 'openevv': {}, 'coverage': {}}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for group, words in sets.items():
            values = {name: [candidate.word(word) for word in words]
                      for name, candidate in candidates.items()}
            if any(not value for predictions in values.values() for value, _, _, _ in predictions):
                raise ValueError('Candidate failed to produce a word')
            report['coverage'][group] = {}
            reference_projections, open_projections = {}, {}
            for name, predictions in values.items():
                kana = [value for value, _, kind, _ in predictions if kind == 1]
                report['coverage'][group][name] = {'produced': len(predictions)}
                if engine:
                    result = projected(predictions, [extract(engine._phonemes_for_probe(k)) for k in kana])
                    reference_projections[name] = [value for value, _ in result]
                    report['coverage'][group][name]['reference_projectable'] = sum(ok for _, ok in result)
                if args.openevv_probe:
                    result = projected(predictions, openevv_phonemes(args.openevv_probe, kana))
                    open_projections[name] = [value for value, _ in result]
                    report['coverage'][group][name]['openevv_projectable'] = sum(ok for _, ok in result)
            for key in ('reference', 'openevv'):
                report[key][group] = {}
            for context, prefix, suffix in CONTEXTS:
                originals = [prefix + word + suffix for word in words]
                if engine:
                    before = [extract(engine._phonemes_for_probe(text)) for text in originals]
                    report['reference'][group][context] = {}
                    for name, readings in reference_projections.items():
                        after = [extract(engine._phonemes_for_probe(prefix + value + suffix)) for value in readings]
                        report['reference'][group][context][name] = metrics(before, after)
                if args.openevv_probe:
                    before = openevv_phonemes(args.openevv_probe, originals)
                    if before != openevv_phonemes(args.openevv_probe, originals, 'pa'):
                        raise ValueError('Annotation mode changed ordinary OpenEVV input')
                    report['openevv'][group][context] = {}
                    for name, readings in open_projections.items():
                        after = openevv_phonemes(args.openevv_probe,
                                                [prefix + value + suffix for value in readings], 'pa')
                        report['openevv'][group][context][name] = metrics(before, after)
    finally:
        if engine:
            engine.close()
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
