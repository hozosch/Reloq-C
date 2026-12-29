"""Measure initial voice controls through the public phoneme interface.

Run this on either build independently. No private settings or provider
headers are inputs. --observe sweeps the control range instead of checking
only the expected point, its neighbors and the public default.
"""
import argparse
from pathlib import Path
import re

from test_eci_voice_controls import (COMPARISON_LANGUAGES, DirectEciEngine, NATIVE_PITCH,
                                     NATIVE_INFLECTION, NATIVE_VOLUME, PROCESS_TAGS, SENTENCES)
from test_eci_german_clock_native import phonemes


def measure(core, language, observe):
    text = SENTENCES[language.id].split('.')[0][:6]
    core.set_parameter(PROCESS_TAGS, 1)
    pitch = {'ja_JP': 74, 'fr_FR': 69, 'zh_CN': 69, 'zh_TW': 69}.get(language.locale, 65)
    spread = 35 if language.locale == 'ja_JP' else 30
    checks = 0
    controls = ((NATIVE_PITCH, 'b', pitch, 65), (NATIVE_INFLECTION, 'f', spread, 30),
                (NATIVE_VOLUME, 'v', 92, 100))
    for key, letter, expected, default in controls:
        pattern = re.compile(r'\x60v' + letter + r'(\d+)')
        silent = []
        values = (range(0 if letter == 'f' else 1, 101) if observe else
                  sorted({expected - 1, expected, expected + 1, default}))
        for value in values:
            core.set_parameter(key, value)
            output = phonemes(core, text)
            tags = pattern.findall(output)
            if not output.strip() or (tags and tags != [str(value)]):
                raise AssertionError((language.locale, letter, value, output))
            if not tags:
                silent.append(value)
            checks += 1
        core.set_parameter(key, default)
        if silent != [expected]:
            raise AssertionError((language.locale, letter, silent, expected))
        if observe:
            print(language.locale, 'v' + letter, silent[0])
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--observe', action='store_true')
    args = parser.parse_args()
    checks = 0
    for language in COMPARISON_LANGUAGES:
        core = DirectEciEngine(args.library.resolve(), dialect=language.id, encoding='utf8',
                               native_voice=True)
        try:
            checks += measure(core, language, args.observe)
        finally:
            core.close()
    print(f'Initial controls: {checks} ECI phoneme checks in {len(COMPARISON_LANGUAGES)} dialects')


if __name__ == '__main__':
    main()
