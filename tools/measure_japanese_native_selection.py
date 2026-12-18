#!/usr/bin/env python3
"""Measure a direct NAIST inventory without using the selected source list.

This is an offline diagnostic. The proposal is complete before the reference
is read. A CP932 round trip here only tests representability, not whether
the Japanese front end would visit an individual spelling at runtime.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from generate_japanese_naist import PLANNER_POS, annotate, naist_parts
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
    for seq, (word, packed) in annotate(path, raw).items():
        category = packed[0] >> 4
        pos = PLANNER_POS[category] if category < len(PLANNER_POS) else None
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.naist, args.reference_source), indent=2))
