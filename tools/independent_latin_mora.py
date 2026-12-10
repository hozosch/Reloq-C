#!/usr/bin/env python3
"""Produce research-only Japanese phone candidates from independent inputs.

The mappings and stress alignment come from the already source-based
canonical-family experiment. No reference synthesis or legacy table is read.
Results are alternatives, not selected pronunciations or Japanese pitch truth.
"""
import re
from generate_japanese_canonical_families import morae, aligned_stress, annotation
from generate_japanese_loanwords import adapt_kana


def candidates(entries):
    """Return distinct (annotation, original kana, original ARPAbet) triples.

    Entries have the 14 string fields of the experimental Latin index. Refuse
    overly ambiguous sets instead of truncating them or choosing by order.
    """
    readings = {e[3] for e in entries if e[0] == 'neologd' and e[2] == 'KANA'
                and re.fullmatch('[ァ-ヺー]{1,80}', e[3])}
    english = {e[3] for e in entries if e[0] == 'cmudict' and e[2] == 'ARPABET'
               and re.fullmatch(r'[A-Z0-9 ]{1,400}', e[3])}
    if len(readings) > 12 or len(english) > 12: return []
    output = set()
    for reading in sorted(readings):
        groups = morae(adapt_kana(reading))
        if not groups: continue
        for pronunciation in sorted(english):
            tokens = pronunciation.split()
            if not tokens or any(not re.fullmatch('[A-Z]{1,3}[012]?', t) for t in tokens): continue
            stress = aligned_stress(tokens, groups)
            if stress is not None:
                output.add((annotation(groups, stress), reading, pronunciation))
    return sorted(output)
