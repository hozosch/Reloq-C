#!/usr/bin/env python3
"""Compare all direct NAIST readings that originally needed accent overrides.

The default mode checks two builds with the same accent policy. Use
--experiment to measure a separately built source-accent trial. The trial
is for diagnostics only. See docs/JAPANESE-ISSUE81-ENCODING.md.
"""
import argparse
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
import re

from compare_japanese_native import EciIndex, extract, render, voices
from generate_japanese_naist import selected_rows
from migrate_japanese_words import original

CONTEXTS = ('', 'の音です。', 'を使います。')


def cohort(reference, naist):
    direct = defaultdict(set)
    for recipe, (word, value) in selected_rows(naist, raw=True).items():
        if len(recipe) == 1 and recipe[0].isdigit():
            direct[word, value[1:]].add(value[0])
    _, words = original(reference)
    spellings = set()
    count = 0
    for word, choices in words.items():
        for _, reading in choices:
            alternatives = direct.get((word, reading[1:]))
            if alternatives and reading[0] not in alternatives:
                count += 1
                spellings.add(word)
    if count != 15166 or len(spellings) != 14385:
        raise ValueError(f'Unexpected accent set of {count} readings for {len(spellings)} words')
    return sorted(spellings)


def compare(previous, candidate, spellings):
    groups = defaultdict(list)
    with voices(previous, candidate) as cores:
        for word in spellings:
            pattern = ''
            for suffix in CONTEXTS:
                text = word + suffix
                traces = [extract(core._phonemes_for_probe(text)) for core in cores]
                a, b = traces
                if not a or not b or 'bak.0ku.0ku.1O.0to' in a + b:
                    for core in cores:
                        pcm, marks = render(core, [EciIndex(1), text, EciIndex(2)])
                        if pcm or marks != [(1, 0), (2, 0)]:
                            raise AssertionError((text, traces, len(pcm), marks))
                    pattern += '-'
                elif a == b:
                    pattern += '='
                elif re.sub(r'\.[0-9]', '.', a) == re.sub(r'\.[0-9]', '.', b):
                    pattern += 'a'
                else:
                    pattern += '*'
            groups[pattern].append(word)
    return groups


def audio_controls(previous, candidate, samples):
    """Check up to eight words per observed trace pattern at the default rate."""
    total = changed = 0
    with voices(previous, candidate) as cores:
        for pattern, words in samples.items():
            for word in sorted(words)[:8]:
                for flag, suffix in zip(pattern, CONTEXTS):
                    if flag == '-':
                        continue
                    parts = [EciIndex(1), word + suffix, EciIndex(2)]
                    a, b = [render(core, parts) for core in cores]
                    for pcm, marks in (a, b):
                        if not pcm or [i for i, _ in marks] != [1, 2]:
                            raise AssertionError((word, suffix, marks))
                    if flag == '=' and a != b:
                        raise AssertionError(f'Identical trace but different PCM or markers for {word + suffix}')
                    total += 1
                    changed += a[0] != b[0]
    print(f'{total} indexed audio controls, {changed} changed PCM streams')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--experiment', action='store_true')
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    if args.jobs < 1 or args.previous.samefile(args.candidate):
        parser.error('Supply two different libraries and a positive worker count')
    words = cohort(args.reference_source, args.naist)
    with Pool(args.jobs) as pool:
        groups = pool.starmap(compare, [
            (args.previous, args.candidate, words[i::args.jobs]) for i in range(args.jobs)])
    samples = defaultdict(list)
    for group in groups:
        for pattern, items in group.items():
            samples[pattern].extend(items)
    counts = {key: len(items) for key, items in samples.items()}
    changed = sum(n for k, n in counts.items() if 'a' in k or '*' in k)
    after = sum(n for k, n in counts.items() if k[0] == '=' and ('a' in k or '*' in k))
    print('Patterns in isolation, before の and before を')
    print('= equal, a different accent marks, * other trace difference, - silent PCM')
    for key in sorted(counts):
        print(key, counts[key])
    print(f'{len(words)} spellings, {changed} changed, {after} changed only with a particle')
    audio_controls(args.previous, args.candidate, samples)
    if not args.experiment and (changed or samples.get('---') != ['架']
                                or counts.get('===') != len(words) - 1):
        raise SystemExit('Unexpected Japanese accent or silence change')


if __name__ == '__main__':
    main()
