#!/usr/bin/env python3
"""Explore English lexical-stress projection into Japanese phoneme groups.

This is an offline experiment: CMUdict is the only pronunciation source; the
separate previous ReLoq core is an evaluation oracle, never training data.
It does not modify the runtime and does not establish Japanese pitch accent.
"""
import argparse
import ctypes
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from _reloq_eci_direct import DirectEciEngine
sys.path.insert(0, str(ROOT / 'tools'))
from compare_japanese_openevv import sha, CMUDICT_SHA256

VOWELS = {'AA': 'ao', 'AE': 'a', 'AH': 'auo', 'AO': 'o', 'AW': 'au',
          'AY': 'ai', 'EH': 'e', 'ER': 'aue', 'EY': 'ei', 'IH': 'i',
          'IY': 'i', 'OW': 'o', 'OY': 'oi', 'UH': 'u', 'UW': 'u'}
GROUP = re.compile(r'`\[[^]]+\]')
MORA = re.compile(r'\.([012])([^.\]]+)')


def load_words(path):
    if sha(path) != CMUDICT_SHA256:
        raise ValueError('CMUdict snapshot hash does not match')
    result = {}
    for line in path.read_text(encoding='utf8').splitlines():
        match = re.fullmatch(r'([a-z]{3,30})(?:\(\d+\))? +([A-Z0-9 ]+)', line)
        if not match or match[1] in result:
            continue
        nuclei = []
        for token in match[2].split():
            part = re.fullmatch(r'([A-Z]+)([012])', token)
            if part and part[1] in VOWELS:
                nuclei.append((VOWELS[part[1]], int(part[2])))
        if sum(stress == 1 for _, stress in nuclei) == 1:
            result[match[1]] = nuclei
    return result


def annotation(engine, word):
    groups = GROUP.findall(engine._phonemes_for_probe(word))
    return groups[0] if len(groups) == 1 else None


def japanese_vowels(group):
    positions = []
    for i, match in enumerate(MORA.finditer(group)):
        vowels = re.findall(r'[aeiouAEIOU]', match[2])
        if vowels:
            positions.append((i, vowels[-1].lower()))
    return positions


def project(nuclei, targets):
    """Align nuclei to Japanese vowel-bearing groups with epenthetic gaps."""
    if not nuclei or not targets:
        return None

    @lru_cache(None)
    def best(i, j):
        if i == len(nuclei):
            return ((len(targets) - j) * 2, ())
        if j == len(targets):
            return ((len(nuclei) - i) * 3, (None,) * (len(nuclei) - i))
        tail_cost, tail = best(i + 1, j + 1)
        match = (tail_cost + (0 if targets[j][1] in nuclei[i][0] else 4),
                 (targets[j][0],) + tail)
        gap_cost, gap = best(i, j + 1)
        gap = (gap_cost + 2, gap)
        del_cost, deleted = best(i + 1, j)
        deleted = (del_cost + 3, (None,) + deleted)
        return min((match, gap, deleted), key=lambda x: x[0])

    _, alignment = best(0, 0)
    for i, (_, stress) in enumerate(nuclei):
        if stress == 1:
            return alignment[i]
    return None


def set_accent(function, group, index):
    if index is None:
        return None
    source = group.encode('ascii')
    output = ctypes.create_string_buffer(4096)
    written = ctypes.c_size_t()
    if function(source, len(source), index, output, len(output), ctypes.byref(written)) != 1:
        return None
    return output.value.decode('ascii')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True, type=Path)
    p.add_argument('--candidate', required=True, type=Path)
    p.add_argument('--cmudict', required=True, type=Path)
    p.add_argument('--accent-library', required=True, type=Path)
    p.add_argument('--samples', type=int, default=1200)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    words = load_words(args.cmudict)
    if not 1 <= args.samples <= len(words):
        p.error('invalid sample count')
    sample = sorted(words)
    random.Random(81219).shuffle(sample)
    sample = sample[:args.samples]
    module = ctypes.CDLL(str(args.accent_library.resolve()))
    f = module.reloq_japanese_latin_accent
    f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t,
                  ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    f.restype = ctypes.c_int
    baseline = DirectEciEngine(args.baseline.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
    candidate = DirectEciEngine(args.candidate.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
    counts = Counter()
    strip = lambda s: re.sub(r'\.[012]', '.', s)
    try:
        for word in sample:
            old, new = annotation(baseline, word), annotation(candidate, word)
            counts['sample'] += 1
            if not old or not new or strip(old) != strip(new):
                continue
            primary = project(words[word], japanese_vowels(new))
            projected, first = set_accent(f, new, primary), set_accent(f, new, 0)
            if projected is None or first is None:
                continue
            counts['same_phones_evaluable'] += 1
            counts['current_equal'] += old == new
            counts['first_equal'] += old == first
            counts['projected_equal'] += old == projected
            counts['projected_improves'] += old != new and old == projected
            counts['projected_worsens'] += old == new and old != projected
            guarded = projected if '.1' not in new else new
            counts['guarded_equal'] += old == guarded
            counts['guarded_improves'] += old != new and old == guarded
            counts['guarded_worsens'] += old == new and old != guarded
    finally:
        baseline.close()
        candidate.close()
        del module
    report = dict(counts)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
