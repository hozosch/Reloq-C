#!/usr/bin/env python3
"""Compare a separately supplied spelling-to-kana model with OpenEVV.

The external model is tested, not redistributed or loaded by ReLoq. OpenEVV
is a separately built reference. Kana-to-phone conversion uses its existing
Japanese frontend, which does not make that frontend issue-81 independent.
No reference Latin pronunciation is used to compile or select candidates.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_general_latin import Candidate, metrics, sample
from audit_independent_c2k_candidate import E2K_FILES, E2K_REVISION, GROUPS, antepenultimate
from audit_japanese_orthographic_patterns import CONTEXTS
from compare_japanese_openevv import openevv_phonemes
from generate_japanese_canonical_families import aligned_stress, annotation
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--e2k-root', type=Path, required=True)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--index', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--openevv-probe', type=Path, required=True)
    p.add_argument('--count', type=int, default=64)
    p.add_argument('--seed', type=int, default=81161212)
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
    candidate = Candidate(args.library, args.index, args.model)
    candidate.lib.rjp_english_word_arpabet.argtypes = [C.POINTER(Index), C.POINTER(Model),
        C.c_char_p, C.c_size_t, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_int)]
    candidate.lib.rjp_english_word_arpabet.restype = C.c_int
    excluded = sample(args.cmudict, args.exclude_count, args.exclude_seed)
    inputs = sample(args.cmudict, args.count, args.seed, excluded)
    report = {'source': 'https://github.com/Patchethium/e2k', 'revision': E2K_REVISION,
              'components_sha256': E2K_FILES, 'seed': args.seed, 'excluded_seed': args.exclude_seed,
              'excluded_count': args.exclude_count, 'inputs': {k: len(v) for k, v in inputs.items()},
              'limitations': 'The model is external and its redistribution terms need review. The temporary OpenEVV Japanese frontend supplies kana phones. English stress transfer is exploratory; this does not establish integration, legal status, accent or acoustic equivalence.',
              'results': {}}
    for group, words in inputs.items():
        kana = [c2k(w) for w in words]
        if any(not v for v in kana):
            raise ValueError('The kana model produced an empty word')
        kana_speech = openevv_phonemes(args.openevv_probe, kana)
        variants = {'phones': [], 'kana': kana, 'kana_first': [],
                    'kana_antepenultimate': [], 'kana_english_stress': []}
        unmapped = 0
        for word, raw in zip(words, kana_speech):
            phone, _, _ = candidate.word(word, 85)
            if not phone:
                raise ValueError('The English-phone candidate produced no word')
            variants['phones'].append(phone)
            morae = GROUPS.findall(raw)
            if not morae:
                raise ValueError('The Japanese frontend returned no kana phones')
            word_data = word.encode('ascii')
            output, written, source = C.create_string_buffer(8192), C.c_size_t(), C.c_int()
            status = candidate.lib.rjp_english_word_arpabet(C.byref(candidate.index),
                C.byref(candidate.model), word_data, len(word_data), output, len(output),
                C.byref(written), C.byref(source))
            tokens = output.value.decode('ascii').split() if status == 1 else []
            try:
                stress = aligned_stress(tokens, morae)
            except (StopIteration, IndexError):
                stress = None
            if stress is None:
                unmapped += 1
                stress = 0
            variants['kana_first'].append(annotation(morae, 0))
            variants['kana_antepenultimate'].append(annotation(morae, antepenultimate(morae)))
            variants['kana_english_stress'].append(annotation(morae, stress))
        report['results'][group] = {'unmapped_stress': unmapped, 'contexts': {}}
        for name, prefix, suffix in CONTEXTS:
            originals = [prefix + word + suffix for word in words]
            expected = openevv_phonemes(args.openevv_probe, originals)
            if expected != openevv_phonemes(args.openevv_probe, originals, 'pa'):
                raise ValueError('Annotation mode changed ordinary OpenEVV input')
            result = {}
            for mode, values in variants.items():
                actual = openevv_phonemes(args.openevv_probe,
                                          [prefix + value + suffix for value in values], 'pa')
                result[mode] = metrics(expected, actual)
            report['results'][group]['contexts'][name] = result
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
