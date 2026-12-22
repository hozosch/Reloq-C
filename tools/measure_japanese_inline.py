#!/usr/bin/env python3
"""Measure residual Japanese readings using isolated, non-shipping indexes."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from multiprocessing import Pool
from pathlib import Path

from audit_japanese_native_sources import records
from compare_japanese_native import EciIndex, render, voices
from generate_japanese_naist import ACCENT_PREFIX, JP, annotate, naist_parts, pool, selected_rows
from generate_japanese_native import COMPAT, INDEX, rebuild, source_orders
from japanese_native_index import pack
from migrate_japanese_words import REVISED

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
        return REVISED
    return sorted({word for word, link in records() if link is None})


def current_index(naist):
    tagged = annotate(naist, selected_rows(naist))
    indexes, _ = pool(tagged)
    orders = source_orders(naist, tagged)
    source = rebuild(tagged, indexes, COMPAT.read_text(encoding='ascii'), orders)
    if pack(source) != (JP / INDEX).read_text(encoding='ascii'):
        raise ValueError('Working index differs from the compatibility build')
    return source


def direct_candidates(naist, source):
    """Offer one unambiguous direct source without changing the profile.

    Exclude mixed entries and homographs before looking at pronunciation
    matches. Check written pronunciations even on rows the encoder
    would otherwise skip. Word class, accent and length must already agree.
    """
    single = {word for word, data in source.items()
              if 1 <= data[0] <= 15 and len(data) == 5 + data[0]}
    spellings = defaultdict(set)
    with naist.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            if row[0] in single:
                spellings[row[0]].add(row[12])
    unique = {w for w, values in spellings.items() if len(values) == 1}
    direct = {(key,): (part.surface, bytes([part.accent]) + part.morae)
              for key, part in naist_parts(naist, surfaces=unique).items() if key.isdigit()}
    profiles = defaultdict(set)
    for word, profile in annotate(naist, direct, strict=True).values():
        profiles[word].add(profile[2:])
    result = {}
    for word, options in sorted(profiles.items()):
        if len(options) != 1:
            continue
        profile, = options
        data = source[word]
        if (profile[:2] == bytes([data[4], data[1]]) and len(profile) == data[0]+2
                and profile[2:] != data[5:]):
            result[word] = profile[2:]
    return result


def trial(naist, mode, path):
    if path.resolve() == (JP / INDEX).resolve() or path.exists():
        raise ValueError('Specify a new trial file outside the active index')
    source = current_index(naist)
    if mode == 'direct':
        words = direct_candidates(naist, source)
        for word, sounds in words.items():
            source[word] = source[word][:5] + sounds
    else:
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


def compare(mode, libraries, jobs, naist):
    previous, candidate = libraries
    if previous.samefile(candidate) or jobs < 1:
        raise ValueError('Use distinct libraries and at least one worker')
    words = (list(direct_candidates(naist, current_index(naist)))
             if mode == 'direct' else targets(mode))
    if not words:
        raise ValueError('No matching Japanese trial candidates')
    with Pool(min(jobs, len(words))) as workers:
        results = workers.starmap(compare_chunk, [(previous, candidate, words[i::jobs])
                                                 for i in range(min(jobs, len(words)))])
    print(json.dumps(dict(sum(results, Counter())), sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('omit', 'katakana', 'direct'))
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--trial-index', type=Path)
    action.add_argument('--compare', type=Path, nargs=2)
    parser.add_argument('--naist', type=Path)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    if args.mode == 'direct' and not args.naist:
        parser.error('Supply --naist to select the direct comparison cohort')
    if args.compare:
        compare(args.mode, args.compare, args.jobs, args.naist)
    elif args.mode == 'katakana':
        parser.error('Katakana is now active. Compare against a pre-review build with --compare.')
    elif not args.naist:
        parser.error('Supply --naist for a trial index')
    else:
        trial(args.naist, args.mode, args.trial_index)
