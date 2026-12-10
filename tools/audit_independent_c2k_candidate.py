#!/usr/bin/env python3
"""Compare a separately supplied spelling-to-kana model in research only.

The e2k code/model are NOT included or used by ReLoq. This evaluates a pinned
external C2K model alongside this branch's independent English-phone path.
Its upstream training inputs include CC-BY-SA dictionaries; the model's
redistribution terms and full training provenance need separate review.

Kana are converted by a separately supplied accepted ReLoq Japanese frontend
for comparison. This temporary step uses existing Japanese analysis and does
not implement an independent language frontend or a production word pipeline.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_general_latin import Candidate, metrics, sample
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model
from generate_japanese_canonical_families import aligned_stress, annotation
from compare_japanese_openevv import extract
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS

E2K_REVISION = '2d4aabf8000e69f9c70378e41f0cd17abe8be9f1'
E2K_FILES = {
    'src/e2k/inference.py': '26b06bf15444487c5a989924744814f136f5165d75920009af133fca0edc3815',
    'src/e2k/__init__.py': 'eb88a052bb0e5c8d647f3ab5091d300fd72fd959d8b24695ec14d43ac96c739a',
    'src/e2k/models/model-c2k-turbo.safetensors': 'fea9de9ac0de35f313fb5652967ae3d750a68a46a2ce2d28879a73532729be08',
}
GROUPS = re.compile(r'\.[012]([^\.\]`]+)')


def antepenultimate(groups):
    # Count long vowels and moraic nasal as separate morae, retaining the
    # frontend's current grouping of their phone symbols.
    weights = []
    for group in groups:
        weight = 1
        if group.endswith('N'):
            weight += 1
            group = group[:-1]
        if group and group[-1] in 'AEIOU':
            weight += 1
        weights.append(weight)
    target, current = max(0, sum(weights) - 3), 0
    for i, weight in enumerate(weights):
        if current + weight > target:
            return i
        current += weight
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--e2k-root', type=Path, required=True)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--index', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--count', type=int, default=512)
    p.add_argument('--seed', type=int, default=81161211)
    p.add_argument('--exclude-seed', type=int, default=81161210)
    p.add_argument('--exclude-count', type=int, default=512)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not 1 <= args.count <= 10000 or not 1 <= args.exclude_count <= 10000:
        p.error('Invalid sample count')
    for relative, digest in E2K_FILES.items():
        if hashlib.sha256((args.e2k_root / relative).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unpinned external model component: {relative}')
    sys.path.insert(0, str((args.e2k_root / 'src').resolve()))
    from e2k import C2K
    c2k = C2K(model='turbo', max_len=64)
    phonetic = Candidate(args.library, args.index, args.model)
    phonetic.lib.rjp_english_word_arpabet.argtypes = [C.POINTER(Index), C.POINTER(Model),
        C.c_char_p, C.c_size_t, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_int)]
    phonetic.lib.rjp_english_word_arpabet.restype = C.c_int
    eci = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
    eci.set_parameter(PROCESS_TAGS, 1)
    excluded = sample(args.cmudict, args.exclude_count, args.exclude_seed)
    groups = sample(args.cmudict, args.count, args.seed, excluded)
    report = {'source': 'https://github.com/Patchethium/e2k', 'revision': E2K_REVISION,
              'components_sha256': E2K_FILES, 'seed': args.seed, 'excluded_seed': args.exclude_seed,
              'excluded_count': args.exclude_count, 'inputs': {k: len(v) for k, v in groups.items()},
              'limitations': 'Kana are rendered by the existing Japanese frontend; accent alignment uses source English phones. This is not integrated and not an OpenEVV or licensing determination. Python timings are not NVDA, C, or device latency measurements.',
              'results': {}}
    try:
        for group, words in groups.items():
            before, readings = [], {key: [] for key in ('english_phones', 'kana', 'kana_first',
                                                        'kana_antepenultimate', 'kana_english_stress')}
            stats = {'empty_kana': 0, 'unmapped_stress': 0, 'inference_ms': 0.0}
            for word in words:
                before.append(extract(eci._phonemes_for_probe(word)))
                value, _, _ = phonetic.word(word, 85)
                readings['english_phones'].append(extract(eci._phonemes_for_probe(value)) if value else '')
                start = time.perf_counter()
                kana = c2k(word)
                stats['inference_ms'] += 1000 * (time.perf_counter() - start)
                raw = extract(eci._phonemes_for_probe(kana)) if kana else ''
                readings['kana'].append(raw)
                morae = GROUPS.findall(raw)
                if not morae:
                    stats['empty_kana'] += 1
                    for mode in ('kana_first', 'kana_antepenultimate', 'kana_english_stress'):
                        readings[mode].append('')
                    continue
                word_data = word.encode('ascii')
                output, written, source = C.create_string_buffer(8192), C.c_size_t(), C.c_int()
                status = phonetic.lib.rjp_english_word_arpabet(C.byref(phonetic.index),
                    C.byref(phonetic.model), word_data, len(word_data), output, len(output),
                    C.byref(written), C.byref(source))
                tokens = output.value.decode('ascii').split() if status == 1 else []
                try:
                    stress = aligned_stress(tokens, morae)
                except (StopIteration, IndexError):
                    stress = None
                if stress is None:
                    stats['unmapped_stress'] += 1
                    stress = 0
                modes = (('kana_first', 0), ('kana_antepenultimate', antepenultimate(morae)),
                         ('kana_english_stress', stress))
                for mode, index in modes:
                    readings[mode].append(extract(eci._phonemes_for_probe(annotation(morae, index))))
            report['results'][group] = {'coverage': stats,
                'modes': {mode: metrics(before, values) for mode, values in readings.items()}}
    finally:
        eci.close()
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
