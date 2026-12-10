#!/usr/bin/env python3
"""Compare wider Latin paths with a separately built accepted Japanese core."""
import argparse
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, EciIndex, EciPitch, PROCESS_TAGS, SAMPLE_RATE
from audit_japanese_latin_coverage import cohorts
from audit_japanese_orthographic_patterns import CONTEXTS
from compare_japanese_openevv import extract
from test_eci_german_clock_native import render
from test_japanese_orthographic_integration import JAPANESE

FIXED = ('potato', 'Potato', 'POTATO', 'bikini', 'man', 'Man', 'MAN',
         'an', 'in', 'on', 'un', 'can', 'sun', 'pin', 'binda', 'kinto',
         'fan', 'win', 'santa', 'manu', 'koran', 'boron', 'panda', 'he',
         'NVDA', 'Windows', 'windows', 'Window', 'window',
         'これはpotatoの音です。', 'これはmanを使います。',
         'hello potato', 'potato hello', 'man man', '`ts2 man `ts0',
         '私の本を読みます。')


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
    data = cohorts(args.cmudict, args.neologd, args.naist, args.count)
    if any(not values for values in data.values()):
        raise ValueError('A source-defined cohort is empty')
    a, b = open_engine(args.reference), open_engine(args.candidate)
    counts = {'cohort_phones': 0, 'fixed_phones': 0, 'japanese_phones': 0,
              'pcm': 0, 'indices_and_pitch': 0, 'dictionary': 0}
    try:
        for item in (a, b):
            item.set_parameter(PROCESS_TAGS, 1)
        for _, prefix, suffix in CONTEXTS:
            for pairs in data.values():
                for word, _ in pairs:
                    text = prefix + word + suffix
                    assert phones(a, text) == phones(b, text), repr(text)
                    counts['cohort_phones'] += 1
        for tags in (0, 1):
            for item in (a, b):
                item.set_parameter(PROCESS_TAGS, tags)
            for text in JAPANESE:
                assert phones(a, text) == phones(b, text), (tags, text)
                counts['japanese_phones'] += 1
            extras = FIXED + tuple(prefix + word + suffix for pairs in data.values()
                                   for word, _ in pairs[:5] for _, prefix, suffix in CONTEXTS)
            for text in extras:
                assert phones(a, text) == phones(b, text), (tags, text)
                counts['fixed_phones'] += 1
        for item in (a, b):
            item.set_parameter(PROCESS_TAGS, 1)
        for rate in (1, 3, 6):
            for item in (a, b):
                item.set_parameter(SAMPLE_RATE, rate)
            examples = JAPANESE + FIXED + tuple(
                prefix + word + suffix for pairs in data.values() for word, _ in pairs[:4]
                for _, prefix, suffix in CONTEXTS)
            for text in examples:
                assert render(a, [text]) == render(b, [text]), (rate, text)
                counts['pcm'] += 1
            for text in ('man', 'bikini', 'binda', 'これはbikiniの音です。',
                         'これはmanを使います。', '私の本を読みます。'):
                parts = [EciIndex(100)]
                for i, character in enumerate(text):
                    parts.extend((character, EciIndex(101 + i)))
                assert render(a, parts) == render(b, parts), (rate, text, 'indices')
                counts['indices_and_pitch'] += 1
            parts = [EciIndex(1), 'これはbi', EciPitch(80), 'kiniの音です。', EciIndex(2)]
            assert render(a, parts) == render(b, parts), (rate, 'pitch')
            counts['indices_and_pitch'] += 1
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            dictionary_words = ('man', 'bikini', 'binda', data['synthetic_i_nasal'][0][0])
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
    print('Japanese Latin coverage integration:', ', '.join(f'{k}={v}' for k, v in counts.items()))


if __name__ == '__main__':
    main()
