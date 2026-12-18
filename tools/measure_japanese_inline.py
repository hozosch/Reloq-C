#!/usr/bin/env python3
"""Measure residual Japanese readings using isolated, non-shipping indexes."""
import argparse
from collections import Counter
import json
from multiprocessing import Pool
from pathlib import Path

from audit_japanese_native_sources import records
from compare_japanese_native import EciIndex, render, voices
from generate_japanese_naist import ACCENT_PREFIX, JP, annotate, pool, selected_rows
from generate_japanese_native import COMPAT, INDEX, rebuild
from japanese_native_index import pack
from migrate_japanese_words import REVIEWED

CONTEXTS = ('', 'の音です。', 'を使います。')


def filtered(data):
    """Keep ordered profile references and every byte of their overrides."""
    kept = bytearray()
    i = 0
    while i < len(data):
        header = data[i]
        if 1 <= header <= 15:
            end = i + 5 + header
        elif header:
            pos = i + 4 - (header & 7).bit_count()
            if pos >= len(data):
                raise ValueError('Missing Japanese profile number')
            end = pos + 2 + (data[pos] >= ACCENT_PREFIX)
            kept.extend(data[i:end])
        else:
            raise ValueError('Empty Japanese candidate')
        if end > len(data):
            raise ValueError('Truncated Japanese candidate')
        i = end
    return bytes(kept)


def targets(mode):
    if mode == 'katakana':
        return REVIEWED
    return sorted({word for word, link in records() if link is None})


def trial(naist, path):
    if path.resolve() == (JP / INDEX).resolve() or path.exists():
        raise ValueError('Specify a new trial file outside the active index')
    tagged = annotate(naist, selected_rows(naist))
    indexes, _ = pool(tagged)
    source = rebuild(tagged, indexes, COMPAT.read_text(encoding='ascii'))
    if pack(source) != (JP / INDEX).read_text(encoding='ascii'):
        raise ValueError('Working index differs from the compatibility build')
    words = targets('omit')
    # Preserve CP932 paths, even when a node loses its last candidate.
    for word in words:
        source[word] = filtered(source[word])
    with path.open('x', encoding='ascii', newline='\n') as out:
        out.write(pack(source))
    print(f'{len(words)} trial spellings, keep all other tables unchanged')


def compare_chunk(previous, candidate, words):
    groups = Counter()
    with voices(previous, candidate) as pair:
        for word in words:
            pattern = ''
            for suffix in CONTEXTS:
                parts = [EciIndex(1), word + suffix, EciIndex(2)]
                results = [render(core, parts) for core in pair]
                for pcm, marks in results:
                    if marks != [(1, 0), (2, len(pcm))]:
                        raise AssertionError((word, suffix, marks))
                pattern += '=' if results[0] == results[1] else '*'
            groups[pattern] += 1
    return groups


def compare(mode, libraries, jobs):
    previous, candidate = libraries
    if previous.samefile(candidate) or jobs < 1:
        raise ValueError('Use distinct libraries and at least one worker')
    words = targets(mode)
    with Pool(min(jobs, len(words))) as workers:
        results = workers.starmap(compare_chunk, [(previous, candidate, words[i::jobs])
                                                 for i in range(min(jobs, len(words)))])
    print(json.dumps(dict(sum(results, Counter())), sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('omit', 'katakana'))
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--trial-index', type=Path)
    action.add_argument('--compare', type=Path, nargs=2)
    parser.add_argument('--naist', type=Path)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    if args.compare:
        compare(args.mode, args.compare, args.jobs)
    elif args.mode == 'katakana':
        parser.error('Katakana is now active. Compare against a pre-review build with --compare.')
    elif not args.naist:
        parser.error('Supply --naist for a trial index')
    else:
        trial(args.naist, args.trial_index)
