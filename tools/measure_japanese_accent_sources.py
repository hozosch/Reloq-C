#!/usr/bin/env python3
"""Measure spoken and written accent proposals on held-out NAIST spellings.

No reference release, recipe list or compatibility overrides are read.
Each unambiguous (spelling, encoded reading) gets one vote in the score.
All analyses of a spelling stay in the same one of five folds.
"""
import argparse
from collections import defaultdict
import hashlib
from pathlib import Path

from generate_japanese_naist import DIGEST
from japanese_naist_accent import (
    ending_votes, initial_mora, nucleus_key, onsets, rhythm_votes, samples,
    initial_rhythm, relative_ending_votes, spoken_samples, tail_votes, written_rhythm,
)


def evaluate(samples):
    labels = defaultdict(set)
    for word, sounds, accent in samples:
        labels[word, sounds].add(accent)
    # Retain conflicting rows for vote exclusion but not as scoring targets.
    rows = {key: (word, b'\xff' + sounds)
            for key, ((word, sounds), accents) in enumerate(labels.items())
            if len(accents) == 1}
    print(len(rows), 'unambiguous spelling/reading pairs')
    for method, predict in (
            ('rhythm', rhythm_votes),
            ('onset', lambda r, s: ending_votes(r, s, onsets)),
            ('nuclei', lambda r, s: rhythm_votes(r, s, nucleus_key)),
            ('written rhythm', lambda r, s: rhythm_votes(r, s, written_rhythm)),
            ('initial mora', lambda r, s: rhythm_votes(r, s, initial_mora)),
            ('initial rhythm', lambda r, s: rhythm_votes(r, s, initial_rhythm)),
            ('relative ending', relative_ending_votes)):
        predictions = predict(rows, samples)
        exact = flat = 0
        for key, prediction in predictions.items():
            word, value = rows[key]
            expected, = labels[word, value[1:]]
            exact += prediction == expected
            flat += expected == 0
        print(f'{method}: {len(predictions)} predictions, {exact} exact, '
              f'{flat} exact if always unaccented')


def evaluate_tails(path):
    # The written model has no phonetic input beyond the mora count.
    votes = list(samples(path))
    labels = defaultdict(set)
    for word, length, accent in votes:
        labels[word, length].add(accent)
    rows = {key: (word, bytes([next(iter(values))]) + bytes(length))
            for key, ((word, length), values) in enumerate(labels.items()) if len(values) == 1}
    predictions = tail_votes(rows, votes)
    exact = sum(rows[i][1][0] == value for i, value in predictions.items())
    flat = sum(rows[i][1][0] == 0 for i in predictions)
    print(f'{len(rows)} unambiguous spelling/length pairs')
    print(f'tails: {len(predictions)} predictions, {exact} exact, '
          f'{flat} exact if always unaccented')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--naist', type=Path, required=True)
    path = parser.parse_args().naist
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        parser.error('Unexpected NAIST-JDIC input')
    # The generator asks for samples only at target lengths. Here include
    # every supported length with at least one mora beyond the onset.
    lengths = {n: ('', bytes(n+1)) for n in range(3, 16)}
    evaluate(list(spoken_samples(path, lengths)))
    evaluate(list(spoken_samples(path, {2: ('', bytes(3))})))
    evaluate_tails(path)


if __name__ == '__main__':
    main()
