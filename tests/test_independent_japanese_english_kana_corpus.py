#!/usr/bin/env python3
"""Exercise the English-phone Kana candidate across the pinned CMU source."""
import argparse
import hashlib
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_independent_source_kana import KanaCandidate
from compare_japanese_openevv import CMUDICT_SHA256


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--cmu-index', type=Path, required=True)
    p.add_argument('--oov-model', type=Path, required=True)
    args = p.parse_args()
    data = args.cmudict.read_bytes()
    if hashlib.sha256(data).hexdigest() != CMUDICT_SHA256:
        raise ValueError('CMUdict snapshot hash changed')
    candidate = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model, 'english')
    seen, counts = set(), {'english': 0, 'canonical': 0}
    for line in data.decode('utf8').splitlines():
        m = re.fullmatch(r'([a-z]+) +[A-Z0-9 ]+', line)
        if not m or m[1] in seen:
            continue
        word = m[1]
        seen.add(word)
        reading, source, kind, stress = candidate.word(word)
        if source == 3:
            assert kind == 2 and reading and stress == 0, word
            counts['canonical'] += 1
        else:
            assert source == 4 and kind == 1 and stress > 0, (word, source, kind, stress)
            assert reading and re.fullmatch('[ァ-ヺー]+', reading), word
            assert reading[0] not in 'ーンッ' and reading[-1] != 'ッ', word
            counts['english'] += 1
    assert counts == {'english': 117476, 'canonical': 2}, counts
    print(f"CMU source coverage: {counts['english']} English-phone Kana words and "
          f"{counts['canonical']} canonical forms; no unintended fallback")


if __name__ == '__main__':
    main()
