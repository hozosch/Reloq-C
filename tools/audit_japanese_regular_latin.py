#!/usr/bin/env python3
"""Measure the regular Latin candidate rule against pinned CMUdict.

A supported spelling may still have a higher-priority dictionary reading.
Counts here measure eligibility, not speech frequency or selection.
"""
import argparse
import ctypes
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from generate_japanese_ow import DIGEST
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS


def covered(path, jp):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError('Unexpected CMUdict source')
    keys = sorted(set(re.findall(rb'^([a-z]{3,17}) ', raw, re.MULTILINE)))
    with tempfile.TemporaryDirectory() as work:
        lib = Path(work)/'regular.so'
        subprocess.run(['cc', '-shared', '-fPIC', '-std=c11', '-O2', '-I'+str(jp),
                        '-o', str(lib), '-x', 'c', '-'], check=True, text=True, input="""
#include "reloq_japanese_latin.h"
int check_regular(const uint8_t *word, int len)
{
    uint8_t kana[8];
    int16_t accent;
    return jp_latin_morae(word, len, kana, &accent);
}
""")
        regular = ctypes.CDLL(str(lib)).check_regular
        regular.argtypes = [ctypes.c_char_p, ctypes.c_int]
        words = [w.decode('ascii') for w in keys if regular(w, len(w))]
    print(f'{len(words)} eligible spellings among {len(keys)} CMUdict keys')
    if not words:
        raise SystemExit('No supported spellings')
    return words


def compare(words, release, candidate):
    engines = [DirectEciEngine(p.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
               for p in (release, candidate)]
    failures = 0
    checks = 0
    try:
        for engine in engines:
            engine.set_parameter(PROCESS_TAGS, 1)
        for word in words:
            for suffix in ('', 'の音です。', 'を使います。'):
                text = word + suffix
                a, b = [re.findall(r"`\[[^]]+\]", e._phonemes_for_probe(text)) for e in engines]
                checks += 1
                if not a or a != b:
                    print(text, a, b)
                    failures += 1
    finally:
        for engine in engines:
            engine.close()
    print(f'{checks} release comparisons, {failures} differences or empty readings')
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cmudict', type=Path)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    args = parser.parse_args()
    words = covered(args.cmudict, ROOT/'vendor/openevv61/rom/jajp')
    compare(words, args.release, args.candidate)
