#!/usr/bin/env python3
"""Measure isolated Japanese word output after switching word banks."""
import argparse
from collections import Counter
import multiprocessing
from pathlib import Path

from audit_japanese_native_sources import records
from compare_japanese_native import EciIndex, render, voices
from test_japanese_incomplete_input import check_history


def compare(standard, trial, words):
    totals = Counter()
    with voices(standard, trial) as cores:
        for word, present in words:
            parts = [EciIndex(1), word, EciIndex(2)]
            results = [render(core, parts) for core in cores]
            for audio, marks in results:
                if marks != [(1, 0), (2, len(audio))]:
                    raise AssertionError((word, len(audio), marks))
            a, b = (audio for audio, _ in results)
            if a == b:
                result = 'identical' if a else 'empty in both'
            elif not a:
                result = 'new output'
            elif not b:
                result = 'lost output'
            else:
                result = 'different'
            totals[present, result] += 1
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('standard', type=Path)
    parser.add_argument('trial', type=Path)
    parser.add_argument('trial_index', type=Path, help='japanese_words.inc used in the trial')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--reverse', action='store_true', help='Visit spellings in reverse order')
    args = parser.parse_args()
    if args.jobs < 1 or args.standard.samefile(args.trial):
        parser.error('Supply two different libraries and a positive worker count')
    for library in (args.standard, args.trial):
        check_history(library)
    standard = {word for word, _ in records()}
    trial = {word for word, _ in records(args.trial_index)}
    words = [(word, word in trial) for word in sorted(standard, reverse=args.reverse)]
    jobs = min(args.jobs, len(words))
    with multiprocessing.Pool(jobs) as pool:
        counts = sum(pool.starmap(compare, [
            (args.standard, args.trial, words[i::jobs]) for i in range(jobs)
        ]), Counter())
    assert sum(counts.values()) == len(words)
    for present in (True, False):
        print('In both indices' if present else 'Only in standard index')
        for result in ('identical', 'different', 'lost output', 'new output', 'empty in both'):
            print('  ', result, counts[present, result])


if __name__ == '__main__':
    main()
