"""Check Japanese character names, romanized tokens and word boundaries."""
import argparse
from contextlib import ExitStack
from pathlib import Path

from test_japanese_width_integration import EciIndex, PROCESS_TAGS, SAMPLE_RATE, engine, extract
from _reloq_eci_direct import EciText
from test_eci_decimal_ranges import render_limited
from test_eci_german_clock_native import phonemes

NASALS = ('ん', 'ン', 'ﾝ')
TEXTS = NASALS + ('んん', 'ン ン', 'ん、ン', 'こんにちは', 'かん', 'えん', 'んあ',
                  'あ', 'ああ', 'アー', 'い', 'え', 'お', 'ゐ', 'ゑ', 'ブっっ',
                  'つっー', 'Aッー', 'Eッー', '音声そうー。', 'N', 'Q', 'NとQ。')


def check(reference, candidate):
    with ExitStack() as stack:
        cores = [engine(file) for file in (reference, candidate)]
        for core in cores:
            stack.callback(core.close)
            core.set_parameter(PROCESS_TAGS, 1)
        new = cores[1]
        for text in TEXTS:
            a, b = [core._phonemes_for_probe(text) for core in cores]
            if not extract(a) or a != b:
                raise AssertionError((text, a, b))
        one = extract(new._phonemes_for_probe('N'))
        if not one or any(extract(new._phonemes_for_probe(c)) != one for c in NASALS):
            raise AssertionError('The isolated nasal must have the spoken Japanese name of N')
        if extract(new._phonemes_for_probe('んん')) != one + ' ' + one:
            raise AssertionError('Consecutive names joined')
        comparisons = 0
        for rate in (1, 3):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
            for value in (*TEXTS, *(EciText(c, character_mode=True) for c in NASALS)):
                parts = [EciIndex(1), value, EciIndex(2)]
                (a, m), (b, n) = [render_limited(core, parts, rate) for core in cores]
                if not any(a) or a != b or m != n or [i for i, _ in n] != [1, 2]:
                    raise AssertionError((value, rate, len(a), len(b), m, n))
                comparisons += 1
        # The older phoneme-only path failed on an empty normalized command.
        # Compare the fixed path with ordinary character reading on this build.
        readings = []
        for tags in (0, 1):
            new.set_parameter(PROCESS_TAGS, tags)
            before = new._phonemes_for_probe('学校。')
            name = extract(new._phonemes_for_probe(chr(96)))
            automatic = render_limited(new, [chr(96)], 3)
            explicit = render_limited(new, [EciText(chr(96), character_mode=True)], 3)
            if not name or not any(automatic[0]) or automatic != explicit:
                raise AssertionError(('Isolated backquote', tags, name))
            # Inside an utterance there is no automatic character request.
            # An unfinished command can leave the normalizer with zero bytes.
            if extract(phonemes(new, chr(96), mode=4)):
                raise AssertionError('An in-context command introducer was spoken')
            if new._phonemes_for_probe('学校。') != before:
                raise AssertionError('Next utterance changed')
            readings.append(name)
        if readings[0] != readings[1]:
            raise AssertionError(readings)
    print(f'Japanese character names: {len(TEXTS)} phoneme and {comparisons} audio comparisons, '
          'including repeated names, plus literal backquote and recovery')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    args = parser.parse_args()
    check(args.release, args.candidate)
