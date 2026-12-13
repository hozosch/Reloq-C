#!/usr/bin/env python3
"""Check reused-instance OpenEVV captures against fresh per-text probes."""
import argparse
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_independent_general_latin import sample
from compare_japanese_openevv import openevv_phonemes
from openevv_batch import openevv_batch_phonemes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--batch-probe', type=Path, required=True)
    p.add_argument('--single-probe', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    args = p.parse_args()
    groups = sample(args.cmudict, 64, 81216201)
    words = groups['known'][:40] + groups['unfamiliar'][:20] + groups['highlights']
    requests = []
    for i, word in enumerate(words):
        texts = (word, word + 'の音', word + 'を使う') if i < 20 else (word,)
        for text in texts:
            requests.extend((('p', text), ('pa', text)))
    requests.extend((('pa', '`[.0a.1bi.0ri.0tI]'), ('pa', '`[.0u.1iN.0dO]'),
                     ('p', 'こんにちは'), ('p', '音を聞きます。')))
    requests += requests[:12]
    random.Random(81216202).shuffle(requests)
    actual = openevv_batch_phonemes(args.batch_probe, requests)
    for mode in ('p', 'pa'):
        indices = [i for i, row in enumerate(requests) if row[0] == mode]
        expected = openevv_phonemes(args.single_probe, [requests[i][1] for i in indices], mode)
        for i, want in zip(indices, expected):
            assert actual[i] == want, (i, requests[i])
    assert openevv_batch_phonemes(args.batch_probe, []) == []
    for bad in ('', 'a\nb', 'a\tb', 'a\x00b', 'a' * 16383):
        try:
            openevv_batch_phonemes(args.batch_probe, [('p', bad)])
        except ValueError:
            pass
        else:
            raise AssertionError('Batch accepted invalid input')
    print(f'OpenEVV batch capture: {len(requests)} mixed-mode, fresh-probe comparisons passed')


if __name__ == '__main__':
    main()
