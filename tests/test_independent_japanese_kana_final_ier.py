#!/usr/bin/env python3
"""Check the experimental final-ier candidate across a pinned source corpus."""
import argparse
import ctypes as C
from pathlib import Path
import random
import string
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools')]
from audit_independent_source_kana import KanaCandidate
from audit_japanese_orthographic_patterns import english_words
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'model', 'cmu-index', 'oov-model', 'cmudict'):
        p.add_argument('--' + name, type=Path, required=True)
    args = p.parse_args()
    previous = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                             method='source_final_y', model_origin='voicevox')
    revised = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model,
                            method='source_final_vowels', model_origin='voicevox')
    phones = previous.lib.rjp_english_word_arpabet
    phones.argtypes = [C.POINTER(Index), C.POINTER(Model), C.c_char_p, C.c_size_t,
                       C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_int)]
    words = english_words(args.cmudict)
    changed = 0
    for word in sorted(words):
        old, new = previous.word(word), revised.word(word)
        if old == new:
            continue
        assert word.endswith('ier') and old[2] == new[2] == 1, word
        assert new[0] == old[0] + 'ー' and old[1] == new[1] and old[3] == new[3], word
        raw, out, written, source = word.encode('ascii'), C.create_string_buffer(8192), C.c_size_t(), C.c_int()
        assert phones(C.byref(previous.cmu), C.byref(previous.oov), raw, len(raw),
                      out, len(out), C.byref(written), C.byref(source)) == 1
        assert source.value == 1 and out.value.split()[-1] in (b'ER0', b'ER1', b'ER2'), word
        changed += 1
    assert changed == 94
    rng = random.Random(81216213)
    novel = set()
    while len(novel) < 10000:
        word = ''.join(rng.choices(string.ascii_lowercase, k=rng.randrange(1, 33)))
        if word not in words:
            novel.add(word)
    for word in novel:
        assert previous.word(word) == revised.word(word), word
    for word in ('barrier', 'carrier', 'Windows', 'window', 'he', 'ability', 'freer', 'figure'):
        assert revised.word(word) == revised.word(word.upper()), word
    print(f'Final-ier candidate: {changed} affected of {len(words)} source words; '
          '10,000 unknown spellings and casing checks passed')


if __name__ == '__main__':
    main()
