#!/usr/bin/env python3
"""Compare source-trained Kana candidates with a separate OpenEVV probe.

OpenEVV output is used only for evaluation, never as model or rule data.
The fast, reused probe is checked against separate fresh-process captures on
representative words and mixed contexts. This measures phoneme annotations,
not an integrated frontend, Japanese lexical correctness or listening quality.
It does not measure F0 or adopt OpenEVV's phrase-wide pitch behaviour.
"""
import argparse
import json
from pathlib import Path
import sys

from audit_independent_curated_kana import JMDICT_SHA256, load_rows, source_pairs
from audit_independent_general_latin import metrics
from audit_independent_source_kana import KanaCandidate, StopConsensusCandidate, project_for_probe
from audit_independent_voicevox_kana import word_sets
from compare_japanese_openevv import openevv_phonemes, without_marks
from openevv_batch import openevv_batch_phonemes

CONTEXTS = {'alone': ('', ''), 'no': ('', 'の音'), 'wo': ('', 'を使う')}


def project(values, probe):
    raw = [(mode, value) for value, _, kind, _ in values if kind == 1 for mode in ('p',)]
    phones = iter(openevv_batch_phonemes(probe, raw))
    return [project_for_probe(value, kind, stress, next(phones) if kind == 1 else '')
            for value, _, kind, stress in values]


def paired_metrics(reference, previous, candidate):
    """Keep phoneme-sequence changes separate from accent-mark changes."""
    if len(reference) != len(previous) or len(reference) != len(candidate):
        raise ValueError('Unequal paired comparison lengths')
    exact = [(a == r, b == r) for r, a, b in zip(reference, previous, candidate)]
    segmental = [(without_marks(a) == without_marks(r), without_marks(b) == without_marks(r))
                 for r, a, b in zip(reference, previous, candidate)]
    return {'gained_exact': sum(not old and new for old, new in exact),
            'lost_exact': sum(old and not new for old, new in exact),
            'gained_without_accent': sum(not old and new for old, new in segmental),
            'lost_without_accent': sum(old and not new for old, new in segmental)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'voicevox-model', 'curated-model', 'cmu-index', 'oov-model',
                 'cmudict', 'dataset', 'jmdict', 'batch-probe', 'fresh-probe'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--count', type=int, default=128)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--progress', action='store_true')
    args = parser.parse_args()
    def progress(message):
        if args.progress:
            print(message, file=sys.stderr, flush=True)
    if not 2 <= args.count <= 1000:
        parser.error('Invalid held-source sample count')
    previous = KanaCandidate(args.library, args.voicevox_model, args.cmu_index, args.oov_model,
                             method='source_final_vowels', model_origin='voicevox')
    curated = KanaCandidate(args.library, args.curated_model, args.cmu_index, args.oov_model,
                            method='source_final_vowels', model_origin='curated')
    candidates = {'voicevox': previous, 'curated': curated,
                  'curated_stop_consensus': StopConsensusCandidate(curated, previous)}
    progress('Preparing source-excluded word samples')
    source = source_pairs(load_rows(args.jmdict, 'gairaigo_combined', JMDICT_SHA256), 'jmdict')
    sets = word_sets(args.cmudict, args.dataset, args.count)
    sets['novel_spellings'] = [word for word in sets['novel_spellings'] if word not in source]
    if not sets['novel_spellings']:
        raise ValueError('No fully source-excluded novel spellings remain')

    check_words = ['Windows', 'window', 'he', 'check', 'party', 'violin']
    checks = [prefix + word + suffix for word in check_words
              for prefix, suffix in CONTEXTS.values()]
    for mode in ('p', 'pa'):
        progress('Checking fresh probe mode ' + mode)
        batch = openevv_batch_phonemes(args.batch_probe, [(mode, text) for text in checks])
        fresh = openevv_phonemes(args.fresh_probe, checks, mode)
        if batch != fresh:
            raise ValueError('Reused OpenEVV probe disagrees with fresh-process checks')

    report = {'fresh_probe_checks': len(checks) * 2, 'groups': {},
              'limitations': 'Exact phone matches are not a Japanese accuracy score. '
              'Accent-mark matching is diagnostic only: F0, phrase-wide pitch decline and '
              'native Japanese accent are not measured or adopted. Candidates were injected '
              'as annotations rather than spoken by an integrated frontend.'}
    for group in ('held_source', 'novel_spellings', 'highlights'):
        progress('Comparing ' + group)
        words = sets[group]
        values = {name: [candidate.word(word) for word in words]
                  for name, candidate in candidates.items()}
        if any(not value for predictions in values.values() for value, _, _, _ in predictions):
            raise ValueError('A source candidate did not produce a word')
        projected = {name: project(predictions, args.batch_probe) for name, predictions in values.items()}
        group_result = {'words': len(words), 'projected': {name: sum(ok for _, ok in rows)
                                                          for name, rows in projected.items()},
                        'contexts': {}}
        for context, (prefix, suffix) in CONTEXTS.items():
            progress('  context ' + context)
            ref = openevv_batch_phonemes(args.batch_probe,
                                         [('p', prefix + word + suffix) for word in words])
            outputs = {name: openevv_batch_phonemes(args.batch_probe,
                       [('pa', prefix + value + suffix) for value, _ in rows])
                       for name, rows in projected.items()}
            result = {name: metrics(ref, phones) for name, phones in outputs.items()}
            a, b = outputs['voicevox'], outputs['curated_stop_consensus']
            result['paired_curated_consensus_vs_voicevox'] = paired_metrics(ref, a, b)
            group_result['contexts'][context] = result
        report['groups'][group] = group_result
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
