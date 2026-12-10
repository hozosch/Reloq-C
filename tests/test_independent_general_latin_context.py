#!/usr/bin/env python3
"""Protect selected accepted spellings and particles in the experiment.

This injects experimental annotations into a separate accepted core; it does
not claim that the real analyzer has been replaced or that other words match.
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_general_latin import Candidate
from audit_japanese_orthographic_patterns import CONTEXTS
from compare_japanese_openevv import extract
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--index', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    args = p.parse_args()
    candidate = Candidate(args.library, args.index, args.model)
    engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000,
                             encoding='utf8', native_voice=True)
    engine.set_parameter(PROCESS_TAGS, 1)
    try:
        count = 0
        for word in ('windows', 'Windows', 'window', 'Window', 'he'):
            for flags in (21, 85):
                value, source, kind = candidate.word(word, flags)
                assert value and source and kind
                for name, prefix, suffix in CONTEXTS:
                    before = extract(engine._phonemes_for_probe(prefix + word + suffix))
                    after = extract(engine._phonemes_for_probe(prefix + value + suffix))
                    assert before and before == after, (word, flags, name, before, after)
                    count += 1
    finally:
        engine.close()
    print(f'Accepted Windows/window and he checks: {count} context comparisons passed')


if __name__ == '__main__':
    main()
