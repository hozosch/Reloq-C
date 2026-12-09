#!/usr/bin/env python3
"""Study Latin-to-kana and accent transport without modifying the engine.

This compares a deliberately simple generated CV sample against a separately
supplied ReLoq 2.4.1 core. It does not derive replacement words or tables from
that reference. It is an experiment, not a Japanese accent predictor.
"""
import argparse
import ctypes
import json
from collections import Counter
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from compare_japanese_openevv import test_words
from test_eci_german_clock_native import render


def load_romaji(path):
    lib = ctypes.CDLL(str(path.resolve()))
    f = lib.reloq_japanese_romaji
    f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p,
                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    f.restype = ctypes.c_int
    return lib, f


def load_accent(path):
    lib = ctypes.CDLL(str(path.resolve()))
    f = lib.reloq_japanese_latin_accent
    f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t,
                  ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    f.restype = ctypes.c_int
    return lib, f


def invoke(f, value, accent=None):
    source = value.encode('utf8')
    output = ctypes.create_string_buffer(4096)
    written = ctypes.c_size_t()
    arguments = [source, len(source)]
    if accent is not None:
        arguments.append(accent)
    arguments.extend([output, len(output), ctypes.byref(written)])
    if f(*arguments) != 1:
        return None
    return output.value.decode('utf8')


def phones(engine, text):
    return ' '.join(re.findall(r'`\[[^]]+\]', engine._phonemes_for_probe(text)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True, type=Path)
    p.add_argument('--candidate', required=True, type=Path)
    p.add_argument('--cmudict', required=True, type=Path)
    p.add_argument('--romaji-library', required=True, type=Path)
    p.add_argument('--accent-library', required=True, type=Path)
    p.add_argument('--samples', type=int, default=1200)
    p.add_argument('--pcm-cases', type=int, default=15)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if not 0 <= args.pcm_cases <= args.samples:
        p.error('invalid PCM case count')
    words = test_words(args.cmudict, args.samples)['synthetic']
    romaji_lib, romaji = load_romaji(args.romaji_library)
    accent_lib, accent = load_accent(args.accent_library)
    baseline = DirectEciEngine(args.baseline.resolve(), dialect=0x80000,
                               encoding='utf8', native_voice=True)
    candidate = DirectEciEngine(args.candidate.resolve(), dialect=0x80000,
                                encoding='utf8', native_voice=True)
    counts = Counter()
    try:
        for engine in (baseline, candidate):
            engine.set_parameter(PROCESS_TAGS, 1)
        for word in words:
            kana = invoke(romaji, word)
            if not kana:
                counts['unsupported_kana'] += 1
                continue
            groups = re.findall(r'`\[[^]]+\]', phones(candidate, kana))
            annotated = invoke(accent, groups[0], 0) if len(groups) == 1 else None
            if not annotated:
                counts['unsupported_annotation'] += 1
                continue
            for name, prefix, suffix in (('alone', '', ''), ('no', '', 'の音'),
                                         ('wo', 'これは', 'を使う')):
                reference = phones(baseline, prefix + word + suffix)
                current = phones(candidate, prefix + word + suffix)
                simulated = phones(candidate, prefix + annotated + suffix)
                counts[name + '_total'] += 1
                counts[name + '_current_equal'] += reference == current
                counts[name + '_simulated_equal'] += reference == simulated
                if (name == 'no' and reference == simulated and
                    current != simulated and counts['pcm_tested'] < args.pcm_cases):
                    pcm1, _ = render(baseline, [word + suffix])
                    pcm2, _ = render(candidate, [annotated + suffix])
                    counts['pcm_tested'] += 1
                    counts['pcm_equal'] += pcm1 == pcm2
    finally:
        baseline.close()
        candidate.close()
        # Keep the CDLLs alive until the functions have finished.
        del romaji_lib, accent_lib
    report = dict(counts)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
