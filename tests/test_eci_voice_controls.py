"""Compare native voice updates, silent intervals and marks against a second build."""
import argparse
from contextlib import ExitStack
from pathlib import Path

from test_eci_decimal_ranges import (DirectEciEngine, EciIndex, COMPARISON_LANGUAGES,
                                     NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE, render_limited)
from _reloq_eci_direct import (GENDER, HEAD_SIZE, NATIVE_PITCH, NATIVE_INFLECTION,
                               ROUGHNESS, BREATHINESS, NATIVE_VOLUME)
from compare_eci_builds import TEXTS

# Use full-waveform controls without Japanese Latin words or Catalan /ʎ/.
# The new Catalan lateral has its own indexed comparison with 2.7.0.
SENTENCES = {**TEXTS, 0x80000: 'こんにちは。今日はいい天気です。',
             0x140000: 'He escrit vint-i-dues pàgines en català.'}

CONTROLS = (GENDER, HEAD_SIZE, NATIVE_PITCH, NATIVE_INFLECTION,
            ROUGHNESS, BREATHINESS, NATIVE_SPEED, NATIVE_VOLUME)
# Include both sides of the level/gain transition, odd speeds and low roughness.
PROFILES = ((0, 50, 65, 30, 0, 0, 50, 92), (1, 23, 81, 19, 3, 50, 79, 79),
            (0, 86, 59, 47, 19, 0, 80, 80), (1, 45, 58, 60, 40, 20, 81, 81),
            (0, 31, 78, 35, 100, 25, 99, 100), (0, 50, 65, 30, 0, 0, 50, 92))


# Use the output rate for each head-size threshold. Include
# fully breathy speech and reset the voice before leaving each dialect.
CASES = tuple(((1, 3, 6)[i % 3], profile) for i, profile in enumerate(PROFILES)) + (
    (3, (1, 29, 65, 30, 0, 0, 60, 92)),
    (3, (1, 30, 65, 30, 0, 0, 60, 92)),
    (3, (1, 31, 65, 30, 0, 0, 60, 92)),
    (0, (1, 40, 65, 30, 0, 0, 60, 92)),
    (0, (1, 41, 65, 30, 0, 0, 60, 92)),
    (0, (0, 30, 65, 30, 0, 100, 60, 92)),
    (1, PROFILES[0]),
)


# The separate sibilant tests cover the intentional 8 kHz changes since
# 2.7.0. Use a different context for the affected languages at this rate.
NARROW_TEXTS = {0x40000: 'Anna nimmt den roten Wagen.',
                0x60000: '你好，明天见。', 0x60001: '你好，明天見。'}


def compare(previous, candidate):
    if previous.samefile(candidate):
        raise ValueError('Two distinct builds required')
    count = 0
    for language in COMPARISON_LANGUAGES:
        with ExitStack() as stack:
            engines = []
            for library in (previous, candidate):
                core = DirectEciEngine(library.resolve(), dialect=language.id,
                                       encoding='utf8', native_voice=True)
                stack.callback(core.close)
                core.set_parameter(PROCESS_TAGS, 1)
                engines.append(core)
            for rate, profile in CASES:
                text = SENTENCES[language.id]
                tail = '123.'
                if rate == 0 and language.id in NARROW_TEXTS:
                    text = NARROW_TEXTS[language.id]
                    tail = '8.'
                parts = [EciIndex(1), text, EciIndex(2),
                         ' `p85 `vb65 `vv70 `vs50 ' + tail, EciIndex(3)]
                for core in engines:
                    core.set_parameter(SAMPLE_RATE, rate)
                    for key, value in zip(CONTROLS, profile):
                        core.set_parameter(key, value)
                (pcm, marks), (actual, positions) = [
                    render_limited(core, parts, rate) for core in engines]
                if (not any(pcm) or pcm != actual or marks != positions or
                        [m for m, _ in positions] != [1, 2, 3]):
                    raise AssertionError((language.locale, rate, profile, len(pcm),
                                          len(actual), marks, positions))
                count += 1
    print(f'Voice controls and silent intervals: {count} identical PCM and index sequences')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    args = parser.parse_args()
    compare(args.release, args.candidate)
