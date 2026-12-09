#!/usr/bin/env python3
"""Verify the independent sources for the narrow Japanese 'he' reading.

NEologd records this spelling as a proper name; CMUdict corroborates the
English vowel and lexical stress. Neither reference-synthesizer output nor
the removed proprietary word bank is an input.
"""
import argparse
import csv
import lzma
from pathlib import Path

from generate_japanese_loanwords import NEOLOGD_SHA256, CMUDICT_SHA256, checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neologd', type=Path)
    parser.add_argument('cmudict', type=Path)
    args = parser.parse_args()
    checked(args.neologd, NEOLOGD_SHA256)
    checked(args.cmudict, CMUDICT_SHA256)
    with lzma.open(args.neologd, 'rt', encoding='utf8', newline='') as stream:
        readings = {row[11] for row in csv.reader(stream)
                    if len(row) == 13 and row[0] == 'he'}
    pronunciations = {tuple(line.split()[1:]) for line in
                      args.cmudict.read_text(encoding='utf8').splitlines()
                      if line.startswith('he ')}
    if readings != {'ヒー'} or pronunciations != {('HH', 'IY1')}:
        raise ValueError(f'Unexpected independent source readings: {readings}, {pronunciations}')
    print('Japanese he reading: independent NEologd and CMUdict sources verified')


if __name__ == '__main__':
    main()
