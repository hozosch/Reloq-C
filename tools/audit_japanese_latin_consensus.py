#!/usr/bin/env python3
"""Evaluate broad Latin reading candidates compiled from independent sources.

Candidate selection uses only the pinned CMUdict, NEologd, NAIST-JDIC and
nvdajp data in the independent index. Reference speech is evaluated after
selection and does not generate production rules, word lists or readings.
This is a research audit, not a practical selection algorithm or an audible
test. Neither candidate is connected to the active Japanese frontend.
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
from audit_japanese_orthographic_patterns import CONTEXTS, evaluate
from compare_japanese_openevv import extract, openevv_phonemes
from generate_independent_japanese_lexicon import HEADER, INDEX, MAGIC, RECORD, VERSION
from independent_latin_mora import arpabet_candidate

INDEX_SHA256 = '5792d4e18c9ac49866109dd04e98e37415d339a4d74158f996f76846dfb4b528'
SEED = 632523


def load_cohorts(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != INDEX_SHA256:
        raise ValueError('Independent source index hash does not match the pinned build')
    magic, version, keys, records, index_at, records_at, pool_at, size, _ = HEADER.unpack_from(raw)
    if (magic != MAGIC or version != VERSION or size != len(raw) or
            index_at != HEADER.size or records_at != index_at + keys * INDEX.size or
            pool_at != records_at + records * RECORD.size):
        raise ValueError('Invalid independent source index')

    def field(offset):
        at = pool_at + offset
        if at >= len(raw):
            raise ValueError('Source field outside string pool')
        end = raw.find(b'\0', at)
        if end < 0:
            raise ValueError('Unterminated source field')
        return raw[at:end].decode('utf8')

    cohorts = {'single_projected': [], 'supported_source_agreement': []}
    aligned_keys = 0
    for i in range(keys):
        key_at, first, count = INDEX.unpack_from(raw, index_at + i * INDEX.size)
        if first + count > records:
            raise ValueError('Source record range is invalid')
        projected = set()
        english = set()
        for j in range(count):
            columns = RECORD.unpack_from(raw, records_at + (first + j) * RECORD.size)
            origin = field(columns[0])
            if origin == 'aligned_cmu_neologd':
                projected.add(field(columns[3]))
            elif origin == 'cmudict':
                candidate = arpabet_candidate(field(columns[3]))
                if candidate:
                    english.add(candidate)
        if not projected:
            continue
        aligned_keys += 1
        if len(projected) == 1:
            word, candidate = field(key_at), next(iter(projected))
            pair = (word, candidate)
            cohorts['single_projected'].append(pair)
            if len(english) == 1 and candidate in english:
                cohorts['supported_source_agreement'].append(pair)
    return cohorts, aligned_keys


def sample(cohort, split, limit):
    pool = [pair for pair in cohort if
            (hashlib.sha256(pair[0].encode('ascii')).digest()[0] < 128) == (split == 'discovery')]
    if len(pool) > limit:
        pool = random.Random(SEED).sample(pool, limit)
    return sorted(pool)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--latin', type=Path, required=True)
    p.add_argument('--reference', type=Path)
    p.add_argument('--openevv-probe', type=Path)
    p.add_argument('--count', type=int, default=128)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not args.reference and not args.openevv_probe:
        p.error('Supply at least one separately built reference')
    if not 1 <= args.count <= 10000:
        p.error('Invalid sample count')
    cohorts, aligned_keys = load_cohorts(args.latin)
    report = {'source_index_sha256': INDEX_SHA256, 'seed': SEED,
              'aligned_source_keys': aligned_keys,
              'source_cohort_sizes': {name: len(words) for name, words in cohorts.items()},
              'limitations': 'Agreement ignores unsupported alternatives; samples are not frequency-weighted and do not establish audible or legal equivalence.',
              'reference': {}, 'openevv': {}}
    engine = None
    if args.reference:
        engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
        engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for cohort, pool in cohorts.items():
            report['reference'][cohort] = {}
            report['openevv'][cohort] = {}
            for split in ('discovery', 'holdout'):
                selected = sample(pool, split, args.count)
                if not selected:
                    raise ValueError('Empty independent source cohort')
                report['reference'][cohort][split] = {}
                report['openevv'][cohort][split] = {}
                for context, prefix, suffix in CONTEXTS:
                    words = [prefix + word + suffix for word, _ in selected]
                    candidates = [prefix + candidate + suffix for _, candidate in selected]
                    if engine:
                        before = [extract(engine._phonemes_for_probe(text)) for text in words]
                        after = [extract(engine._phonemes_for_probe(text)) for text in candidates]
                        report['reference'][cohort][split][context] = evaluate(list(zip(before, after)))
                    if args.openevv_probe:
                        before = openevv_phonemes(args.openevv_probe, words)
                        ordinary = openevv_phonemes(args.openevv_probe, words, 'pa')
                        if before != ordinary:
                            raise ValueError('Annotation mode changed ordinary OpenEVV input')
                        after = openevv_phonemes(args.openevv_probe, candidates, 'pa')
                        report['openevv'][cohort][split][context] = evaluate(list(zip(before, after)))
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


if __name__ == '__main__':
    main()
