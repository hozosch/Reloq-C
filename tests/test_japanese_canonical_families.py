#!/usr/bin/env python3
"""Check independent mora and stress handling for canonical name families."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from generate_japanese_canonical_families import morae, aligned_stress, annotation


def main():
    groups = morae('ウインドー')
    assert groups == ['u', 'iN', 'dO']
    pronunciation = ('W', 'IH1', 'N', 'D', 'OW0')
    position = aligned_stress(pronunciation, groups)
    assert position == 1
    assert annotation(groups, position) == '`[.0u.1iN.0dO]'
    assert annotation(groups + morae('ズ'), position) == '`[.0u.1iN.0dO.0zu]'
    assert morae('ッ') is None  # unsupported rather than guessed
    assert morae('ー') is None
    assert aligned_stress(('W', 'IH0', 'N'), groups) is None
    print('Japanese canonical families: mora alignment, stress and bounds passed')


if __name__ == '__main__':
    main()
