#!/usr/bin/env python3
"""Compile an experimental Kana model from a pinned, independently sourced dataset.

VOICEVOX's machine-generated English/Kana readings may contain errors. The
default output excludes a deterministic word partition for validation. No
reference synthesizer output is used for model training or compilation.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

from generate_independent_japanese_kana import encode, fit, groups, romanizations
from generate_japanese_loanwords import checked

SOURCE_SHA256 = '554dcec40d62afa1a482174c62ba503b1c9b875278f307d91afa4c1a4770dbeb'


def source_pairs(path):
    checked(path, SOURCE_SHA256)
    entries = defaultdict(set)
    with path.open('rt', encoding='utf8') as stream:
        for line in stream:
            record = json.loads(line)
            word, readings = record.get('word'), record.get('kata')
            if not isinstance(word, str) or not re.fullmatch('[a-z]{2,30}', word):
                continue
            if not isinstance(readings, list) or len(readings) != 1 or not isinstance(readings[0], str):
                continue
            if re.fullmatch('[ァ-ヺー]{1,60}', readings[0]):
                entries[word].add(readings[0])
    for word, readings in sorted(entries.items()):
        if len(readings) != 1:
            continue
        morae = groups(next(iter(readings)))
        if morae and len(morae) <= len(word) * 2:
            yield word, morae


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--all-source-words', action='store_true',
                        help='Include the validation partition; unsuitable for a held-out source score')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--summary', type=Path)
    args = parser.parse_args()
    rows = list(source_pairs(args.dataset))
    table, stats = fit(rows, romanizations(), args.all_source_words)
    compiled, binary_stats = encode(table, SOURCE_SHA256)
    stats.update(binary_stats)
    stats['sha256'] = hashlib.sha256(compiled).hexdigest()
    if args.check:
        if args.output.read_bytes() != compiled:
            raise SystemExit('Compiled VOICEVOX-source Kana model differs from its pinned sources')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_name(args.output.name + '.tmp')
        temporary.write_bytes(compiled)
        temporary.replace(args.output)
    if args.summary:
        args.summary.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Independent VOICEVOX-source Kana model:', json.dumps(stats, sort_keys=True))


if __name__ == '__main__':
    main()
