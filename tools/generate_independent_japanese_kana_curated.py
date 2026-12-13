#!/usr/bin/env python3
"""Compile an experimental Kana model from two separately pinned sources.

VOICEVOX's readings are machine-generated. The reviewed JMdict-derived list
contains Japanese readings and English glosses, which are not guaranteed to
be etymologies. Both sources can be wrong or admit other correct variants.
This builds general letter-context rules; no reference-synthesizer outputs
are inputs. The result is research-only, not an active Japanese frontend.
"""
import argparse
import hashlib
from itertools import chain
import json
from pathlib import Path

from audit_independent_curated_kana import JMDICT_SHA256, load_rows, source_pairs
from generate_independent_japanese_kana import encode, fit_weighted, groups, romanizations
from generate_independent_japanese_kana_voicevox import SOURCE_SHA256, source_pairs as voicevox_pairs

MANIFEST_SHA256 = hashlib.sha256(b'rjp-curated-model-v1\0' + bytes.fromhex(SOURCE_SHA256)
                                 + bytes.fromhex(JMDICT_SHA256)).hexdigest()


def curated_pairs(path):
    entries = source_pairs(load_rows(path, 'gairaigo_combined', JMDICT_SHA256), 'jmdict')
    for word, readings in sorted(entries.items()):
        if len(readings) == 1:
            yield word, groups(next(iter(readings)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('voicevox', type=Path)
    parser.add_argument('jmdict', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--summary', type=Path)
    args = parser.parse_args()
    machine = [(word, kana, 1) for word, kana in voicevox_pairs(args.voicevox)]
    reviewed = [(word, kana, 3) for word, kana in curated_pairs(args.jmdict)]
    table, stats = fit_weighted(chain(machine, reviewed), romanizations())
    compiled, binary_stats = encode(table, MANIFEST_SHA256)
    stats.update(binary_stats)
    stats.update({'machine_source_words': len(machine), 'reviewed_source_words': len(reviewed),
                  'manifest_sha256': MANIFEST_SHA256,
                  'sha256': hashlib.sha256(compiled).hexdigest()})
    if args.check:
        if args.output.read_bytes() != compiled:
            raise SystemExit('Curated research model differs from its pinned sources')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_name(args.output.name + '.tmp')
        temporary.write_bytes(compiled)
        temporary.replace(args.output)
    if args.summary:
        args.summary.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Curated-source research Kana model:', json.dumps(stats, sort_keys=True))


if __name__ == '__main__':
    main()
