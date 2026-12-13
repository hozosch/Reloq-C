#!/usr/bin/env python3
"""Evaluate the independently trained word-scoped Kana candidate.

Evaluation injects the produced candidate into a separately supplied existing
Japanese frontend. It does not activate the new word API or verify native
word-graph integration, user dictionaries, acoustic parity or issue 81.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_general_latin import sample, metrics, INDEX_SHA256, OOV_SHA256
from audit_japanese_orthographic_patterns import CONTEXTS
from compare_japanese_openevv import extract, openevv_phonemes
from test_independent_japanese_kana import Model
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model as OovModel
from generate_japanese_canonical_families import annotation
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS

MODEL_SHA256 = 'f6223ce6ecda21332898cf4620b03b9b56427565bd6989a7ceab8ab97d380379'
VOICEVOX_MODEL_SHA256 = 'dc8270013f677d8771b42439b40f37cabeb8268b44085579b2906e0b92f1a3ff'
CURATED_MODEL_SHA256 = '3fad1e6b9f555771e1b99bf385268307393708d43a0063aa4a5507d8632c70e7'


class Word(C.Structure):
    _fields_ = [('input_start', C.c_size_t), ('input_end', C.c_size_t),
                ('source', C.c_int), ('kind', C.c_int), ('stress_mora', C.c_size_t)]


class AccentHint(C.Structure):
    _fields_ = [('stress_mora', C.c_size_t), ('observations', C.c_uint),
                ('votes', C.c_uint), ('level', C.c_uint)]


class KanaCandidate:
    def __init__(self, library, model, cmu=None, oov=None, method='source', source_accent=False,
                 model_origin='neologd'):
        if method not in ('source', 'english', 'source_final_y', 'source_final_vowels') or (method != 'source' and not (cmu and oov)):
            raise ValueError('English-phone Kana refinements require both independent English sources')
        if model_origin not in ('neologd', 'voicevox', 'curated'):
            raise ValueError('Unrecognized pinned Kana model origin')
        self.method = method
        self.source_accent = source_accent
        self.lib = C.CDLL(str(library.resolve()))
        if source_accent:
            self.lib.rjp_kana_source_accent.argtypes = [C.c_char_p, C.c_size_t, C.POINTER(AccentHint)]
            self.lib.rjp_kana_source_accent.restype = C.c_int
        self.lib.rjp_kana_init.argtypes = [C.POINTER(Model), C.c_void_p, C.c_size_t]
        if model_origin != 'neologd':
            getattr(self.lib, 'rjp_kana_init_' + model_origin).argtypes = self.lib.rjp_kana_init.argtypes
        self.lib.rjp_independent_kana_word.argtypes = [C.POINTER(Model), C.c_char_p, C.c_size_t,
            C.c_size_t, C.c_size_t, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(Word)]
        self.lib.rjp_independent_kana_word.restype = C.c_int
        raw = model.read_bytes()
        expected = {'neologd': MODEL_SHA256, 'voicevox': VOICEVOX_MODEL_SHA256,
                    'curated': CURATED_MODEL_SHA256}[model_origin]
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Independent source Kana model changed')
        self.data = C.create_string_buffer(raw)
        self.model = Model()
        initializer = (self.lib.rjp_kana_init if model_origin == 'neologd'
                       else getattr(self.lib, 'rjp_kana_init_' + model_origin))
        if initializer(C.byref(self.model), self.data, len(raw)) != 1:
            raise ValueError('Independent source Kana model failed validation')
        self.cmu, self.oov = None, None
        if cmu and oov:
            self.lib.rjp_oov_init.argtypes = [C.POINTER(OovModel), C.c_void_p, C.c_size_t]
            self.lib.rjp_cmu_init.argtypes = [C.POINTER(Index), C.c_void_p, C.c_size_t, C.POINTER(OovModel)]
            self.lib.rjp_independent_kana_word_with_stress.argtypes = [C.POINTER(Model),
                C.POINTER(Index), C.POINTER(OovModel), C.c_char_p, C.c_size_t, C.c_size_t,
                C.c_size_t, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(Word)]
            self.lib.rjp_independent_kana_word_with_stress.restype = C.c_int
            if method == 'english':
                self.lib.rjp_independent_english_kana_word.argtypes = self.lib.rjp_independent_kana_word_with_stress.argtypes
                self.lib.rjp_independent_english_kana_word.restype = C.c_int
            if method == 'source_final_y':
                self.lib.rjp_independent_kana_word_with_final_y.argtypes = self.lib.rjp_independent_kana_word_with_stress.argtypes
                self.lib.rjp_independent_kana_word_with_final_y.restype = C.c_int
            if method == 'source_final_vowels':
                self.lib.rjp_independent_kana_word_with_final_vowels.argtypes = self.lib.rjp_independent_kana_word_with_stress.argtypes
                self.lib.rjp_independent_kana_word_with_final_vowels.restype = C.c_int
            self.cmu_bytes, self.oov_bytes = cmu.read_bytes(), oov.read_bytes()
            if hashlib.sha256(self.cmu_bytes).hexdigest() != INDEX_SHA256 or hashlib.sha256(self.oov_bytes).hexdigest() != OOV_SHA256:
                raise ValueError('English source data changed')
            self.cmu_data, self.oov_data = C.create_string_buffer(self.cmu_bytes), C.create_string_buffer(self.oov_bytes)
            self.cmu, self.oov = Index(), OovModel()
            if self.lib.rjp_oov_init(C.byref(self.oov), self.oov_data, len(self.oov_bytes)) != 1:
                raise ValueError('English fallback model failed validation')
            if self.lib.rjp_cmu_init(C.byref(self.cmu), self.cmu_data, len(self.cmu_bytes), C.byref(self.oov)) != 1:
                raise ValueError('English source index failed validation')

    def word(self, text):
        raw = text.encode('ascii')
        output = C.create_string_buffer(max(8192, len(raw) * 64 + 1))
        written, meta = C.c_size_t(), Word()
        if self.cmu is not None:
            if self.method == 'english':
                function = self.lib.rjp_independent_english_kana_word
            elif self.method == 'source_final_y':
                function = self.lib.rjp_independent_kana_word_with_final_y
            elif self.method == 'source_final_vowels':
                function = self.lib.rjp_independent_kana_word_with_final_vowels
            else:
                function = self.lib.rjp_independent_kana_word_with_stress
            status = function(C.byref(self.model),
                C.byref(self.cmu), C.byref(self.oov), raw, len(raw), 5, 5 + len(raw),
                output, len(output), C.byref(written), C.byref(meta))
        else:
            status = self.lib.rjp_independent_kana_word(C.byref(self.model), raw, len(raw),
                5, 5 + len(raw), output, len(output), C.byref(written), C.byref(meta))
        if status != 1:
            return None, meta.source, meta.kind, meta.stress_mora
        if meta.input_start != 5 or meta.input_end != 5 + len(raw):
            raise ValueError('Original source word boundaries changed')
        value = output.value.decode('utf8')
        if self.source_accent and meta.kind == 1:
            hint = self.hint(value)
            if hint:
                meta.stress_mora = hint.stress_mora
        return value, meta.source, meta.kind, meta.stress_mora

    def hint(self, value):
        if not self.source_accent or not value:
            return None
        raw, result = value.encode('utf8'), AccentHint()
        return result if self.lib.rjp_kana_source_accent(raw, len(raw), C.byref(result)) else None


class StopConsensusCandidate:
    """Use a second independent source model only for a matching final ッ."""
    def __init__(self, primary, secondary):
        if primary.cmu is None or primary.oov is None:
            raise ValueError('The primary candidate requires English source data')
        self.primary, self.secondary, self.lib = primary, secondary, primary.lib
        self.function = self.lib.rjp_independent_kana_word_with_stop_consensus
        self.function.argtypes = [C.POINTER(Model), C.POINTER(Model), C.POINTER(Index),
            C.POINTER(OovModel), C.c_char_p, C.c_size_t, C.c_size_t, C.c_size_t,
            C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(Word)]
        self.function.restype = C.c_int

    def word(self, text):
        raw = text.encode('ascii')
        output = C.create_string_buffer(max(8192, len(raw) * 64 + 1))
        written, meta = C.c_size_t(), Word()
        status = self.function(C.byref(self.primary.model), C.byref(self.secondary.model),
            C.byref(self.primary.cmu), C.byref(self.primary.oov), raw, len(raw),
            5, 5 + len(raw), output, len(output), C.byref(written), C.byref(meta))
        if status != 1:
            return None, meta.source, meta.kind, meta.stress_mora
        if meta.input_start != 5 or meta.input_end != 5 + len(raw):
            raise ValueError('Original source word boundaries changed')
        return output.value.decode('utf8'), meta.source, meta.kind, meta.stress_mora


def project_for_probe(value, kind, stress_mora, kana_phonemes):
    """Use recorded kana phones only to assess stress placement, not to train."""
    if kind == 2:
        return value, True
    if not value or not stress_mora:
        return value, False
    small = frozenset('ァィゥェォャュョヮヵヶ')
    specials = frozenset('ーンッ')
    starts, mora = [], 0
    for char in value:
        if char in small:
            continue
        mora += 1
        if char not in specials:
            starts.append(mora)
    groups = re.findall(r'\.[012]([^\.\]`]+)', kana_phonemes)
    if len(groups) != len(starts) or stress_mora not in starts:
        return value, False
    return annotation(groups, starts.index(stress_mora)), True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--cmu-index', type=Path)
    p.add_argument('--oov-model', type=Path)
    p.add_argument('--method', choices=('source', 'english'), default='source',
                   help='select the independent letter-to-Kana or English-phone-to-Kana candidate')
    p.add_argument('--source-accent', action='store_true',
                   help='evaluate the optional independently sourced Kana accent hint')
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--count', type=int, default=128)
    p.add_argument('--seed', type=int, default=81161212)
    p.add_argument('--exclude-seed', type=int, default=81161210)
    p.add_argument('--exclude-count', type=int, default=512)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separate reference')
    if bool(args.cmu_index) != bool(args.oov_model):
        p.error('Supply both --cmu-index and --oov-model for stress projection')
    if args.method == 'english' and not args.cmu_index:
        p.error('The English-phone candidate requires --cmu-index and --oov-model')
    if not 1 <= args.count <= 10000 or not 1 <= args.exclude_count <= 10000:
        p.error('Invalid sample count')
    candidate = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                              args.method, args.source_accent)
    excluded = sample(args.cmudict, args.exclude_count, args.exclude_seed)
    groups = sample(args.cmudict, args.count, args.seed, excluded)
    report = {'model_sha256': MODEL_SHA256, 'method': args.method,
              'source_accent': args.source_accent, 'seed': args.seed,
              'excluded_seed': args.exclude_seed, 'excluded_count': args.exclude_count,
              'inputs': {k: len(v) for k, v in groups.items()},
              'limitations': 'Candidate text is injected into the existing frontend; this does not exercise a native word-graph integration. Samples are not frequency-weighted; exact matching includes accent.',
              'coverage': {}, 'reference': {}, 'reference_stress': {},
              'openevv': {}, 'openevv_stress': {}, 'highlights': {}}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for group, words in groups.items():
            values = [candidate.word(w) for w in words]
            report['coverage'][group] = {'produced': sum(value is not None for value, _, _, _ in values),
                'source_model': sum(v is not None and s == 1 for v, s, _, _ in values),
                'source_romaji': sum(v is not None and s == 2 for v, s, _, _ in values),
                'source_canonical': sum(v is not None and s == 3 for v, s, _, _ in values),
                'source_english_cmu': sum(v is not None and s == 4 for v, s, _, _ in values),
                'source_english_oov': sum(v is not None and s == 5 for v, s, _, _ in values),
                'stress_hypothesis': sum(v is not None and accent > 0 for v, _, _, accent in values)}
            if args.source_accent:
                report['coverage'][group]['source_accent_hint'] = sum(
                    bool(candidate.hint(v)) for v, _, kind, _ in values if v and kind == 1)
            for key in ('reference', 'reference_stress', 'openevv', 'openevv_stress'):
                report[key][group] = {}
            projected_ref = projected_open = None
            if candidate.cmu is not None and engine:
                projections = []
                for value, _, kind, stress in values:
                    raw = extract(engine._phonemes_for_probe(value)) if value and kind == 1 else ''
                    projections.append(project_for_probe(value, kind, stress, raw))
                projected_ref = [value for value, _ in projections]
                report['coverage'][group]['reference_projectable'] = sum(ok for _, ok in projections)
            if candidate.cmu is not None and args.openevv_probe:
                kana_values = [value for value, _, kind, _ in values if value and kind == 1]
                kana_phones = iter(openevv_phonemes(args.openevv_probe, kana_values))
                projections = []
                for value, _, kind, stress in values:
                    raw = next(kana_phones) if value and kind == 1 else ''
                    projections.append(project_for_probe(value, kind, stress, raw))
                projected_open = [value for value, _ in projections]
                report['coverage'][group]['openevv_projectable'] = sum(ok for _, ok in projections)
            for name, prefix, suffix in CONTEXTS:
                originals = [prefix + word + suffix for word in words]
                candidates = [prefix + value + suffix if value else '' for value, _, _, _ in values]
                if engine:
                    before = [extract(engine._phonemes_for_probe(text)) for text in originals]
                    after = [extract(engine._phonemes_for_probe(text)) if text else '' for text in candidates]
                    report['reference'][group][name] = metrics(before, after)
                    if projected_ref is not None:
                        projected = [extract(engine._phonemes_for_probe(prefix + v + suffix)) if v else '' for v in projected_ref]
                        report['reference_stress'][group][name] = metrics(before, projected)
                    if group == 'highlights':
                        for word, v, a, b in zip(words, values, before, after):
                            report['highlights'].setdefault(word, {'source': v[1], 'kind': v[2], 'stress_mora': v[3], 'reference': {}, 'reference_stress': {}, 'openevv': {}, 'openevv_stress': {}})['reference'][name] = bool(a and a == b)
                        if projected_ref is not None:
                            for word, a, b in zip(words, before, projected):
                                report['highlights'][word]['reference_stress'][name] = bool(a and a == b)
                if args.openevv_probe:
                    if any(not value for value in candidates):
                        raise ValueError('Kana candidate produced no word')
                    before = openevv_phonemes(args.openevv_probe, originals)
                    if before != openevv_phonemes(args.openevv_probe, originals, 'pa'):
                        raise ValueError('Annotation mode changed ordinary OpenEVV input')
                    after = openevv_phonemes(args.openevv_probe, candidates, 'pa')
                    report['openevv'][group][name] = metrics(before, after)
                    if projected_open is not None:
                        projected = openevv_phonemes(args.openevv_probe,
                            [prefix + v + suffix for v in projected_open], 'pa')
                        report['openevv_stress'][group][name] = metrics(before, projected)
                    if group == 'highlights':
                        for word, v, a, b in zip(words, values, before, after):
                            report['highlights'].setdefault(word, {'source': v[1], 'kind': v[2], 'stress_mora': v[3], 'reference': {}, 'reference_stress': {}, 'openevv': {}, 'openevv_stress': {}})['openevv'][name] = bool(a and a == b)
                        if projected_open is not None:
                            for word, a, b in zip(words, before, projected):
                                report['highlights'][word]['openevv_stress'][name] = bool(a and a == b)
    finally:
        if engine:
            engine.close()
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
