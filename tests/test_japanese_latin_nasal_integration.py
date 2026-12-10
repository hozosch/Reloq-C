#!/usr/bin/env python3
"""Compare the active nasal path with a separately built accepted ECI core.

Spelling inputs come from public sources or a seeded generator, never from
the reference engine. Japanese-only speech is compared with the accepted
ReLoq core; OpenEVV's Latin behavior is evaluated separately.
"""
import argparse
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, EciIndex, EciPitch, PROCESS_TAGS, SAMPLE_RATE
from audit_japanese_latin_nasal import source_keys, samples, known_sample
from audit_japanese_orthographic_patterns import CONTEXTS
from compare_japanese_openevv import extract
from test_eci_german_clock_native import render
from test_japanese_orthographic_integration import JAPANESE

FIXED = ('panda', 'Panda', 'PANDA', 'pandaの音です。', 'これはpandaを使います。',
         'panda panda', 'hello panda', 'panda hello', 'panda, world',
         'babimanta', 'santa', 'binda', 'banna', 'koran', 'boron', 'manu', 'he', 'NVDA',
         'Windows', 'windows', 'Window', 'window', '私の本を読みます。',
         '`ts2 panda `ts0', '`ts2 NVDA `ts0')


def open_engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)


def phones(engine, text):
    return extract(engine._phonemes_for_probe(text))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--neologd', type=Path, required=True)
    p.add_argument('--naist', type=Path, required=True)
    p.add_argument('--count', type=int, default=4000)
    args = p.parse_args()
    if not 1 <= args.count <= 20000:
        p.error('Invalid sample count')
    english, custom, extra = source_keys(args.cmudict, args.neologd, args.naist)
    synthetic = samples(args.count, english, custom, extra)
    known = known_sample(english, custom, extra)
    if not known:
        raise ValueError('No independent known-word inputs')
    a, b = open_engine(args.reference), open_engine(args.candidate)
    counts = {'synthetic_phones': 0, 'known_phones': 0, 'fixed_phones': 0,
              'japanese_phones': 0, 'pcm': 0, 'indices_and_pitch': 0, 'dictionary': 0}
    try:
        for item in (a, b):
            item.set_parameter(PROCESS_TAGS, 1)
        for _, prefix, suffix in CONTEXTS:
            for label, words in (('synthetic_phones', synthetic), ('known_phones', known)):
                for word in words:
                    text = prefix + word + suffix
                    assert phones(a, text) == phones(b, text), repr(text)
                    counts[label] += 1
        for tags in (0, 1):
            for item in (a, b):
                item.set_parameter(PROCESS_TAGS, tags)
            for text in JAPANESE:
                assert phones(a, text) == phones(b, text), (tags, text)
                counts['japanese_phones'] += 1
            extras = FIXED + tuple(prefix + word + suffix for _, prefix, suffix in CONTEXTS
                                   for word in synthetic[:12] + known[:12])
            for text in extras:
                assert phones(a, text) == phones(b, text), (tags, text)
                counts['fixed_phones'] += 1
        for item in (a, b):
            item.set_parameter(PROCESS_TAGS, 1)
        for rate in (1, 3, 6):
            for item in (a, b):
                item.set_parameter(SAMPLE_RATE, rate)
            examples = JAPANESE + FIXED + tuple(
                prefix + word + suffix for _, prefix, suffix in CONTEXTS
                for word in synthetic[:6] + known[:6])
            for text in examples:
                assert render(a, [text]) == render(b, [text]), (rate, text)
                counts['pcm'] += 1
            for text in (synthetic[0], known[0], 'これは' + synthetic[0] + 'の音です。',
                         'これは' + known[0] + 'を使います。', '私の本を読みます。'):
                parts = [EciIndex(100)]
                for i, character in enumerate(text):
                    parts.extend((character, EciIndex(101 + i)))
                assert render(a, parts) == render(b, parts), (rate, text, 'indices')
                counts['indices_and_pitch'] += 1
            parts = [EciIndex(1), 'これは', known[0][:2], EciPitch(80),
                     known[0][2:], 'の音です。', EciIndex(2)]
            assert render(a, parts) == render(b, parts), (rate, 'pitch')
            counts['indices_and_pitch'] += 1
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            dictionary_words = tuple(dict.fromkeys((synthetic[0], known[0], 'panda')))
            (folder / 'JPNmain.dic').write_text(
                ''.join(word + '\tbanana\n' for word in dictionary_words), encoding='ascii')
            plain = open_engine(args.candidate)
            try:
                for item in (a, b):
                    item.set_dictionary_path(folder)
                for _, prefix, suffix in CONTEXTS:
                    for word in dictionary_words:
                        text = prefix + word + suffix
                        assert phones(a, text) == phones(b, text), (text, 'dictionary')
                        assert phones(b, text) == phones(plain, prefix + 'banana' + suffix), text
                        counts['dictionary'] += 1
            finally:
                plain.close()
    finally:
        a.close()
        b.close()
    print('Japanese Latin nasal integration:', ', '.join(f'{k}={v}' for k, v in counts.items()))


if __name__ == '__main__':
    main()
