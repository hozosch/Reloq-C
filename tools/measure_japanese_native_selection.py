#!/usr/bin/env python3
"""Measure a direct NAIST inventory without using the selected source list.

This is an offline diagnostic. The proposal is complete before the reference
is read. A CP932 round trip here only tests representability, not whether
the Japanese front end would visit an individual spelling at runtime.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path

from generate_japanese_naist import DIGEST, UNSPECIFIED, annotate, naist_parts
from migrate_japanese_words import original


def proposal(path):
    raw = {}
    for key, part in naist_parts(path).items():
        word = part.surface
        if not key.isdigit() or not 1 <= len(word) <= 10:
            continue
        try:
            if word.encode('cp932').decode('cp932') != word:
                continue
        except UnicodeError:
            continue
        raw[key,] = word, bytes([part.accent]) + part.morae

    # Collapse identical analyses, but never choose a reading by reference
    # to an existing index or resolve a homograph by taking the first row.
    analyses = defaultdict(set)
    for seq, (word, packed) in annotate(path, raw, strict=True).items():
        pos = packed[2] if packed[2] != UNSPECIFIED else None
        analyses[word].add((pos, raw[seq][1]))
    proposed = {}
    for word, choices in analyses.items():
        if len(choices) == 1:
            (pos, value), = choices
            if pos is not None:
                proposed[word] = (pos, value)
    return proposed, len(raw), len(analyses)


def difference(choices, pos, value):
    """Classify by the first incompatibility, in a fixed order."""
    if not choices:
        return 'additional_spelling'
    if len(choices) != 1:
        return 'multiple_reference_readings'
    (attributes, old), = choices
    if value[1:] != old[1:]:
        return 'morae'
    if value[0] != old[0]:
        return 'accent'
    if pos != attributes[2]:
        return 'word_class'
    if attributes[:2] != bytes(2):
        return 'non_neutral_flags'
    return 'identical_single_candidate'


def evaluate(naist, reference):
    proposed, rows, surfaces = proposal(naist)
    _, words = original(reference)
    counts = Counter(difference(words.get(word), pos, value)
                     for word, (pos, value) in proposed.items())
    return {
        'direct_rows': rows,
        'distinct_spellings': surfaces,
        'unambiguous_with_class': len(proposed),
        'reference_spellings_without_proposal': len(words.keys() - proposed.keys()),
        'first_difference': dict(counts),
    }


def spelling_parts(word, lexicon):
    """Count shortest written segmentations. No pitch, sounds or grammar."""
    best = {0: (0, 1)}
    for end in range(1, len(word)+1):
        for start in range(end):
            if start not in best or word[start:end] not in lexicon:
                continue
            cost, ways = best[start]
            cost += 1
            if end not in best or cost < best[end][0]:
                best[end] = cost, ways
            elif cost == best[end][0]:
                best[end] = cost, ways + best[end][1]
    return best.get(len(word))


def inventory(naist):
    """Measure written coverage before conditioning on an accepted reading."""
    from audit_japanese_native_sources import records
    if hashlib.sha256(naist.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected NAIST-JDIC input')
    with naist.open(encoding='utf-8', newline='') as stream:
        lexicon = {row[0] for row in csv.reader(stream) if row[0]}
    linked = defaultdict(bool)
    for word, link in records():
        linked[word] |= link is not None
    groups = {'all': Counter(), 'no_linked_reading': Counter()}
    for word, has_link in linked.items():
        cuts = spelling_parts(word, lexicon)
        if cuts is None:
            kind = 'uncovered'
        elif cuts[0] == 1:
            kind = 'direct'
        elif cuts[1] > 1:
            kind = 'ambiguous_shortest'
        else:
            kind = 'unique_shortest'
        groups['all'][kind] += 1
        if not has_link:
            groups['no_linked_reading'][kind] += 1
    return groups


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--reference-source', type=Path)
    mode.add_argument('--spelling-coverage', action='store_true',
                      help='Count NAIST spellings covering the current index, without a release')
    parser.add_argument('--naist', type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.naist) if args.spelling_coverage else evaluate(args.naist, args.reference_source)
    print(json.dumps(result, indent=2))
