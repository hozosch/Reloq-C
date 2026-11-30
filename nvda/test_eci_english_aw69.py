"""Correct US /aw/ before another syllable while preserving rhotic /or/."""
import argparse
from array import array
import math
from pathlib import Path

from _reloq_eci_direct import (BREATHINESS, DirectEciEngine, EciIndex, GENDER,
    HEAD_SIZE, NATIVE_INFLECTION, NATIVE_PITCH, NATIVE_SPEED, NATIVE_VOLUME,
    PROCESS_TAGS, SAMPLE_RATE, SAMPLE_RATES, PITCH_SMOOTHING)
from test_eci_german_clock_native import phonemes, render


def engine(path, dialect):
    result = DirectEciEngine(path.resolve(), dialect=dialect,
                             encoding='utf8', native_voice=True)
    for key, value in ((PROCESS_TAGS, 1), (SAMPLE_RATE, 3), (GENDER, 0),
                       (HEAD_SIZE, 50), (NATIVE_SPEED, 50),
                       (NATIVE_PITCH, 65), (NATIVE_INFLECTION, 0),
                       (NATIVE_VOLUME, 30), (BREATHINESS, 0)):
        result.set_parameter(key, value)
    return result


def rms(audio, start, end):
    samples = array('h', audio)[start:end]
    assert samples
    return math.sqrt(sum(float(x) * x for x in samples) / len(samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--previous', type=Path, required=True)
    args = parser.parse_args()
    old, new = (engine(path, 0x10000) for path in (args.baseline, args.library))
    new.set_parameter(PITCH_SMOOTHING, 1)
    previous = engine(args.previous, 0x10000)
    checks = 0
    try:
        # These are phonetic contexts, not a word list in the implementation.
        # Include ordinary word joins, explicitly marked syllables inside one
        # phonetic word and different stress levels.
        examples = ('the law reads statutes', 'draw-rein', 'straw-yellow',
                    'claw-wrench', 'jaw-rope', 'yaw-yaw', 'raw-ribbed',
                    'straw-yarder', 'saw-wrest', 'saw-wrack', 'saw red',
                    'raw yellow', 'draw your', 'law review', 'straw reef',
                    'law remember', 'saw repeat', 'draw resolve', 'strawyard',
                    '`vf0 `[.0c.1ri]', '`vf0 `[.2c.1rA]',
                    '`vf0 `[.1lc.1ri.0zA]', '`vf0 `[.1c.1rA]')
        for text in examples:
            before = render(old, [text, EciIndex(7)])
            after = render(new, [text, EciIndex(7)])
            assert len(before[0]) == len(after[0]) and before[1] == after[1], text
            assert before[0] != after[0], (text, 'aw level was not changed')
            assert after == render(previous, [text, EciIndex(7)]), (text, 'aw changed since dev1')
            assert phonemes(old, text) == phonemes(new, text), (text, 'phonemes')
            checks += 1

        # Exercise the context as a rule rather than relying on particular
        # words: vary the onset, primary/secondary stress, next phone and
        # following vowel. ECI requires at least one primary stress per tag.
        for onset in ('', 'l', 'dr', 'st'):
            for stress, next_stress in ((0, 1), (1, 1), (1, 2), (2, 1)):
                for following in ('r', 'y'):
                    for vowel in ('a', 'i', 'u'):
                        text = f'`vf0 `[.{stress}{onset}c.{next_stress}{following}{vowel}]'
                        before, after, prior = (render(e, [text]) for e in (old, new, previous))
                        assert before[0] != after[0] and after == prior, (text, 'general aw context')
                        checks += 1
            for vowel in ('a', 'i', 'u'):
                text = f'`vf0 `[.1{onset}c.0y{vowel}]'
                before, after, prior = (render(e, [text]) for e in (old, new, previous))
                assert before[0] != after[0] and after == prior, (text, 'unstressed y')
                checks += 1

        # In one continuous utterance, both decisions must apply: the /aw/
        # in "law" retains dev1's correction, while the rhotic /or/ later
        # in the following word keeps the pre-fix sound.
        for text in ('law reform', 'law reporter'):
            before, after, prior = (render(e, [text])[0] for e in (old, new, previous))
            assert len(before) == len(after) == len(prior), text
            aw = slice(int(16000 * .10) * 2, int(16000 * .20) * 2)
            or_part = slice(int(16000 * .50) * 2, int(16000 * .60) * 2)
            assert before[aw] != after[aw] == prior[aw], (text, 'aw')
            assert before[or_part] == after[or_part] != prior[or_part], (text, 'or')
            checks += 1

        # Check voiced and unaffected paths across the rates and the head-size
        # boundaries whose tuning was accepted in dev34.
        for rate in range(7):
            for gender in (0, 1):
                for head in (30, 31, 40, 41, 50):
                    for e in (old, new, previous):
                        for key, value in ((SAMPLE_RATE, rate), (GENDER, gender),
                                           (HEAD_SIZE, head)):
                            e.set_parameter(key, value)
                    for text in ('`vf0 `[.1c.1ri]', '`vf0 `[.1c.1ya]'):
                        before, after = (render(e, [text, EciIndex(8)]) for e in (old, new))
                        assert len(before[0]) == len(after[0]) and before[1] == after[1], (rate, gender, head, text)
                        assert before[0] != after[0], (rate, gender, head, text)
                        assert after == render(previous, [text, EciIndex(8)]), (rate, gender, head, text, 'dev1')
                        hz = SAMPLE_RATES[rate]
                        start, end = int(hz * .02), int(hz * .08)
                        earlier, corrected = rms(before[0], start, end), rms(after[0], start, end)
                        assert earlier > 0 and .5 < corrected / earlier < .75, (rate, gender, head, text, earlier, corrected)
                        checks += 1
                    for text in ('`vf0 `[.1c]', '`vf0 `[.1cr]', '`vf0 `[.1bcrn]',
                                 '`vf0 `[.1c.1ma]', '`vf0 `[.1c.1wa]',
                                 '`vf0 `[.1a.1ri]'):
                        assert render(old, [text]) == render(new, [text]), (rate, gender, head, text)
                        checks += 1

        for e in (old, new, previous):
            for key, value in ((SAMPLE_RATE, 3), (GENDER, 0), (HEAD_SIZE, 50)):
                e.set_parameter(key, value)
        for text in ('the law likes statutes', 'law. reads', 'law, reads',
                     'claw-white', 'the bee reads',
                     '`vf0 `[.1cya]',
                     'A clear sentence with different vowel sounds.'):
            assert render(old, [text, EciIndex(9)]) == render(new, [text, EciIndex(9)]), text
            checks += 1
        # US rhotic /or/ shares a base token with /aw/, but the /r/ belongs
        # to the same syllable. These must remain exactly like dev34 even
        # when another /r/ or /y/ begins the next word.
        rhotic = ('or', 'for', 'four', 'floor', 'more', 'door', 'born',
                  'morning', 'order', 'transport', 'underscore', 'sport',
                  'story', 'sore', 'moral', 'orange', 'foreign', 'Florida',
                  'for you', 'four years', 'corn yard', 'transport relay',
                  '`vf0 `[.1cr]', '`vf0 `[.1pcrt]', '`[not_valid]')
        for rate in (0, 3, 6):
            for gender in (0, 1):
                for e in (old, new):
                    e.set_parameter(SAMPLE_RATE, rate)
                    e.set_parameter(GENDER, gender)
                for text in rhotic:
                    before, after = (render(e, [text, EciIndex(6)]) for e in (old, new))
                    assert before == after, (SAMPLE_RATES[rate], gender, text, 'rhotic /or/')
                    checks += 1
        for e in (old, new):
            e.set_parameter(SAMPLE_RATE, 3)
            e.set_parameter(GENDER, 0)
        # Full breathiness has no voiced source to reduce; partial breathiness
        # still needs the correction. Neither setting should alter duration.
        for breath in (0, 50, 100):
            for e in (old, new):
                e.set_parameter(BREATHINESS, breath)
            before, after = (render(e, ['`vf0 `[.1c.1ya]']) for e in (old, new))
            assert len(before[0]) == len(after[0])
            assert (before[0] != after[0]) == (breath < 100), breath
            checks += 1
        for e in (old, new):
            e.set_parameter(BREATHINESS, 0)
            e.set_parameter(NATIVE_VOLUME, 100)
        for gender in (0, 1):
            for e in (old, new):
                e.set_parameter(GENDER, gender)
            before, after = (render(e, ['the law reads statutes'])[0] for e in (old, new))
            old_peak = max(abs(x) for x in array('h', before))
            new_peak = max(abs(x) for x in array('h', after))
            assert new_peak <= old_peak and new_peak < 32767, (gender, old_peak, new_peak)
            checks += 1
    finally:
        old.close()
        new.close()
        previous.close()

    # The same words and other languages must retain their dev34 PCM.
    for dialect, text in ((0x10001, 'the law reads statutes and straw yellow'),
                          (0x40000, 'Die Frau liest die neuen Texte.'),
                          (0x90000, 'Siiri seisoo sisällä.')):
        old, new = (engine(path, dialect) for path in (args.baseline, args.library))
        new.set_parameter(PITCH_SMOOTHING, 1)
        try:
            for rate in (0, 1, 3, 6):
                for e in (old, new):
                    e.set_parameter(SAMPLE_RATE, rate)
                assert render(old, [text, EciIndex(4)]) == render(new, [text, EciIndex(4)]), (dialect, rate)
                checks += 1
        finally:
            old.close()
            new.close()
    print(f'American English aw and or: {checks} level, rhotic-vowel, timing and rate comparisons')


if __name__ == '__main__':
    main()
