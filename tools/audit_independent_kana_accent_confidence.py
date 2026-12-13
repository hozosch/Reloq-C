#!/usr/bin/env python3
"""Study source-accent confidence without training on reference output.

NAIST source accents provide the confidence study. A separately built OpenEVV
batch probe is only a comparison oracle. Its reused-instance results must be
checked against fresh probes for the relevant corpus and contexts; this does
not exercise the native Japanese word graph or determine audio quality.
"""
import argparse
from collections import Counter
import ctypes as C
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_source_kana import KanaCandidate, project_for_probe
from audit_independent_voicevox_kana import word_sets
from generate_independent_japanese_kana_accent import held_out, morae, predict, source_readings
from openevv_batch import openevv_batch_phonemes
from test_independent_japanese_cmu import Index
from test_independent_japanese_kana_pattern_accent import compiled_rules
from test_independent_japanese_oov import Model


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'model', 'dataset', 'naist', 'cmu-index', 'oov-model', 'cmudict', 'batch-probe'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--count', type=int, default=512)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not 2 <= args.count <= 1000:
        p.error('Invalid held-source sample count')
    readings = source_readings(args.naist)
    rules = compiled_rules()
    source_stats = {name: Counter() for name in ('all', 'unanimous20', 'unanimous50')}
    for reading, index in readings:
        if not held_out(reading):
            continue
        hint = predict(reading, rules)
        if not hint:
            continue
        stress, observations, votes, _ = hint
        starts = [i + 1 for i, group in enumerate(morae(reading)) if group not in 'ーンッ']
        for name, admitted in (('all', True), ('unanimous20', votes == observations and observations >= 20),
                               ('unanimous50', votes == observations and observations >= 50)):
            if admitted:
                source_stats[name].update({'n': 1, 'correct': stress == starts[index]})
    hinted = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                           method='source_final_vowels', model_origin='voicevox', source_accent=True)
    base = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                         method='source_final_vowels', model_origin='voicevox')
    english = base.lib.rjp_english_word_arpabet
    english.argtypes = [C.POINTER(Index), C.POINTER(Model), C.c_char_p, C.c_size_t,
                        C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_int)]

    def english_source(word):
        raw, out, written, source = word.encode('ascii'), C.create_string_buffer(8192), C.c_size_t(), C.c_int()
        status = english(C.byref(base.cmu), C.byref(base.oov), raw, len(raw),
                         out, len(out), C.byref(written), C.byref(source))
        return source.value if status == 1 else 0

    def probe(texts, mode):
        return openevv_batch_phonemes(args.batch_probe, [(mode, text) for text in texts])

    sets = word_sets(args.cmudict, args.dataset, args.count)
    report = {'source_held': {name: dict(counts) for name, counts in source_stats.items()},
              'target': {}, 'limitations': 'Source confidence does not establish OpenEVV equivalence. Samples are not frequency-weighted; the reference reuses an engine and injected annotations do not exercise native graph integration or listening quality.'}
    for name in ('held_source', 'novel_spellings'):
        words = sets[name]
        values = [base.word(word) for word in words]
        refs = probe(words, 'p')
        sources = [english_source(word) for word in words]
        kana = [value for value, _, kind, _ in values if kind == 1]
        raw = iter(probe(kana, 'p'))
        phones = [next(raw) if kind == 1 else '' for _, _, kind, _ in values]
        hints = [hinted.hint(value) if kind == 1 else None for value, _, kind, _ in values]
        results = {}
        for mode in ('english', 'all_source', 'unanimous20', 'unanimous50'):
            projected, selected = [], 0
            for (value, _, kind, stress), phone, source, hint in zip(values, phones, sources, hints):
                admitted = hint and (mode == 'all_source' or
                    (mode == 'unanimous20' and source == 1 and hint.votes == hint.observations and hint.observations >= 20) or
                    (mode == 'unanimous50' and source == 1 and hint.votes == hint.observations and hint.observations >= 50))
                if admitted:
                    stress = hint.stress_mora
                    selected += 1
                projected.append(project_for_probe(value, kind, stress, phone)[0])
            captures = probe(projected, 'pa')
            matches = [ref == value for ref, value in zip(refs, captures)]
            results[mode] = (matches, selected)
        baseline = results['english'][0]
        report['target'][name] = {mode: {'total': len(words), 'exact': sum(matches), 'selected': selected,
            'improved': sum(not before and after for before, after in zip(baseline, matches)),
            'regressed': sum(before and not after for before, after in zip(baseline, matches))}
            for mode, (matches, selected) in results.items()}
    result = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(result, encoding='utf8')
    print(result, end='')


if __name__ == '__main__':
    main()
