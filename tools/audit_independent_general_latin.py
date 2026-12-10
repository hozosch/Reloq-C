#!/usr/bin/env python3
"""Evaluate a general, source-only Latin-to-Japanese word experiment.

Reference engines are comparison oracles only: neither their text nor their
phonemes are used to generate the model, select words, or create runtime data.
The experiment is not the active speech frontend. Scores are finite samples,
not guarantees of licensing, native fluency, audio identity or prevalence.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from audit_japanese_orthographic_patterns import CONTEXTS, english_words
from compare_japanese_openevv import extract, without_marks, openevv_phonemes

INDEX_SHA256 = 'de62dc2fefb391d36513a11880abfae9f938ba32d4b6bb3ae9d98197a53c1bad'
OOV_SHA256 = 'c6912b873387fcafafb6cbd6719461b55c9152b0ae4acb54a53f98e385d36c04'
SEED = 81161210
MODES = {'source': 0, 'spelling_schwa': 1, 'spelling_first': 3,
         'spelling_compact': 5, 'spelling_antepenultimate': 9,
         'spelling_compact_antepenultimate': 13,
         'orthographic_source': 17, 'orthographic_first': 19,
         'orthographic_compact': 21, 'orthographic_antepenultimate': 25,
         'orthographic_compact_antepenultimate': 29,
         'closed_stops': 53, 'closed_stops_first': 51,
         'closed_stops_antepenultimate': 61,
         'postvocalic_r': 85, 'postvocalic_r_and_closed_stops': 117}
HIGHLIGHTS = ('he', 'windows', 'window', 'NVDA', 'hello', 'computer', 'google',
              'english', 'screenreader', 'potato', 'soda', 'son', 'koran',
              'speech', 'apple', 'bromiscar', 'kodexique', 'platabonga')


class Candidate:
    def __init__(self, library, index, model):
        self.lib = C.CDLL(str(library.resolve()))
        self.lib.rjp_cmu_init.argtypes = [C.POINTER(Index), C.c_void_p, C.c_size_t, C.POINTER(Model)]
        self.lib.rjp_oov_init.argtypes = [C.POINTER(Model), C.c_void_p, C.c_size_t]
        self.lib.rjp_independent_latin_word.argtypes = [C.POINTER(Index), C.POINTER(Model),
            C.c_char_p, C.c_size_t, C.c_uint, C.c_void_p, C.c_size_t,
            C.POINTER(C.c_size_t), C.POINTER(C.c_int), C.POINTER(C.c_int)]
        self.index_bytes = index.read_bytes()
        self.model_bytes = model.read_bytes()
        if hashlib.sha256(self.index_bytes).hexdigest() != INDEX_SHA256:
            raise ValueError('Independent source index changed')
        if hashlib.sha256(self.model_bytes).hexdigest() != OOV_SHA256:
            raise ValueError('Independent letter-context model changed')
        self.index_data = C.create_string_buffer(self.index_bytes)
        self.model_data = C.create_string_buffer(self.model_bytes)
        self.index, self.model = Index(), Model()
        if not self.lib.rjp_oov_init(C.byref(self.model), self.model_data, len(self.model_bytes)):
            raise ValueError('Independent letter-context model failed validation')
        if not self.lib.rjp_cmu_init(C.byref(self.index), self.index_data,
                                     len(self.index_bytes), C.byref(self.model)):
            raise ValueError('Independent Latin index failed validation')

    def word(self, text, flags):
        raw = text.encode('ascii')
        output = C.create_string_buffer(max(8192, len(raw) * 32 + 1))
        written, source, kind = C.c_size_t(), C.c_int(), C.c_int()
        status = self.lib.rjp_independent_latin_word(C.byref(self.index), C.byref(self.model),
            raw, len(raw), flags, output, len(output), C.byref(written), C.byref(source), C.byref(kind))
        if status != 1:
            return None, source.value, kind.value
        return output.value.decode('utf8'), source.value, kind.value


def sample(cmu, count, seed=SEED, excluded=None):
    english = english_words(cmu)
    rng = random.Random(seed)
    excluded = excluded or {}
    excluded_known = set(excluded.get('known', ()))
    excluded_unfamiliar = set(excluded.get('unfamiliar', ()))
    population = sorted(w for w in english if 3 <= len(w) <= 16 and w not in excluded_known)
    if count > len(population):
        raise ValueError('Sample exceeds the independent source population')
    known = sorted(rng.sample(population, count))
    novel = set()
    onset = ('b', 'c', 'd', 'f', 'g', 'h', 'j', 'k', 'l', 'm', 'n', 'p',
             'r', 's', 't', 'v', 'z', 'br', 'cl', 'dr', 'fl', 'gr', 'pl',
             'pr', 'sc', 'sh', 'st', 'tr', 'ch', 'th')
    nuclei = ('a', 'e', 'i', 'o', 'u', 'ai', 'ee', 'oo', 'ou', 'ow')
    coda = ('', '', '', 'n', 'm', 's', 't', 'r', 'l', 'ck', 'nd')
    while len(novel) < max(1, count // 2):
        word = ''.join(rng.choice(onset) + rng.choice(nuclei) + rng.choice(coda)
                       for _ in range(rng.choice((2, 3, 4))))
        if word not in english and word not in excluded_unfamiliar and 3 <= len(word) <= 32:
            novel.add(word)
    return {'known': known, 'unfamiliar': sorted(novel), 'highlights': list(HIGHLIGHTS)}


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def metrics(before, after):
    if len(before) != len(after):
        raise ValueError('Unequal comparison lengths')
    total = exact = accentless = errors = units = empty = 0
    for a, b in zip(before, after):
        total += 1
        if not a or not b:
            empty += 1
            continue
        exact += a == b
        accentless += without_marks(a) == without_marks(b)
        x = re.findall(r'\.[012]([^\.\]`]+)', a)
        y = re.findall(r'\.[012]([^\.\]`]+)', b)
        errors += distance(x, y)
        units += len(x)
    return {'total': total, 'exact': exact, 'without_accent': accentless,
            'empty': empty, 'mora_edit_errors': errors, 'reference_morae': units}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--index', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--count', type=int, default=128)
    p.add_argument('--seed', type=int, default=SEED)
    p.add_argument('--exclude-seed', type=int,
                   help='Exclude known and unfamiliar words from this earlier sample seed')
    p.add_argument('--exclude-count', type=int, default=512,
                   help='Size of the earlier known-word sample to exclude')
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separate reference')
    if not 1 <= args.count <= 10000 or not 1 <= args.exclude_count <= 10000:
        p.error('Invalid sample count')
    predictor = Candidate(args.library, args.index, args.model)
    excluded = sample(args.cmudict, args.exclude_count, args.exclude_seed) if args.exclude_seed is not None else None
    sets = sample(args.cmudict, args.count, args.seed, excluded)
    report = {'seed': args.seed, 'excluded_seed': args.exclude_seed,
              'excluded_count': args.exclude_count if excluded else None,
              'inputs': {k: len(v) for k, v in sets.items()},
              'index_sha256': INDEX_SHA256, 'model_sha256': OOV_SHA256,
              'candidate_coverage': {}, 'reference': {}, 'openevv': {},
              'limitations': 'Source-defined samples are not frequency-weighted; annotations do not exercise sentence-planning integration.'}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for group, words in sets.items():
            predictions = {name: [predictor.word(w, flags) for w in words] for name, flags in MODES.items()}
            report['candidate_coverage'][group] = {}
            for name, values in predictions.items():
                counts = {'produced': sum(value is not None for value, _, _ in values)}
                for source in (1, 2, 3, 4):
                    counts['source_' + str(source)] = sum(value is not None and s == source for value, s, _ in values)
                report['candidate_coverage'][group][name] = counts
            report['reference'][group] = {}
            report['openevv'][group] = {}
            for context, prefix, suffix in CONTEXTS:
                originals = [prefix + word + suffix for word in words]
                if engine:
                    before = [extract(engine._phonemes_for_probe(text)) for text in originals]
                    report['reference'][group][context] = {}
                    for name, values in predictions.items():
                        after = [extract(engine._phonemes_for_probe(prefix + value + suffix)) if value else ''
                                 for value, _, _ in values]
                        report['reference'][group][context][name] = metrics(before, after)
                if args.openevv_probe:
                    before = openevv_phonemes(args.openevv_probe, originals)
                    if before != openevv_phonemes(args.openevv_probe, originals, 'pa'):
                        raise ValueError('Annotation mode changed ordinary OpenEVV input')
                    report['openevv'][group][context] = {}
                    for name, values in predictions.items():
                        if any(value is None for value, _, _ in values):
                            raise ValueError('Candidate failed to produce a word')
                        after = openevv_phonemes(args.openevv_probe,
                                                [prefix + value + suffix for value, _, _ in values], 'pa')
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
