"""Check the English declination refinement without changing other voices."""
import argparse
from pathlib import Path

from _reloq_eci_direct import DirectEciEngine, EciIndex, NATIVE_INFLECTION, NATIVE_PITCH, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render
from test_eci_western_long_pitch import AFFECTED, EXCLUDED, EXCLUDED_MIXED

PART = 'The artist admired the beautiful little house in the woods '
LONG = PART * 8 + 'and then they went home.'
ISSUE = ('PHONON_ACCURACY v=1 method=rope_split voice=0.000818532 '
         'text_iso=0.00104073 latent_iso=0.00132946 embed_iso=0.001219 '
         'cache_iso=0.00102327 audio_iso=1.04681 text_chain=0.00109005 '
         'latent_chain=0.0620631 audio_chain=1.13632 chain_status=done.')


def engine(path, lang):
    result = DirectEciEngine(path.resolve(), dialect=lang, encoding='utf8', native_voice=True)
    for key, value in ((PROCESS_TAGS, 1), (SAMPLE_RATE, 3), (NATIVE_SPEED, 50),
                       (NATIVE_PITCH, 65), (NATIVE_INFLECTION, 30)):
        result.set_parameter(key, value)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    for lang in (0x10000, 0x10001):
        current, previous = engine(args.library, lang), engine(args.baseline, lang)
        try:
            for speed in (30, 50, 80):
                for pitch in (40, 65, 90):
                    for level in (0, 30, 60, 100):
                        for e in (current, previous):
                            e.set_parameter(NATIVE_SPEED, speed)
                            e.set_parameter(NATIVE_PITCH, pitch)
                            e.set_parameter(NATIVE_INFLECTION, level)
                        pieces = [PART * 4, EciIndex(7), PART * 4 + 'and then they went home.', EciIndex(8)]
                        new_audio, new_marks = render(current, pieces)
                        old_audio, old_marks = render(previous, pieces)
                        assert new_audio and len(new_audio) == len(old_audio) and new_marks == old_marks, (hex(lang), speed, pitch, level)
                        if level == 0:
                            assert new_audio == old_audio, (hex(lang), 'zero inflection')
                        if level == 30:
                            assert new_audio != old_audio, (hex(lang), 'declination unchanged')
                        checks += 1
            for level in (30, 100):
                for e in (current, previous):
                    e.set_parameter(NATIVE_SPEED, 50)
                    e.set_parameter(NATIVE_PITCH, 65)
                    e.set_parameter(NATIVE_INFLECTION, level)
                for text in (LONG, ISSUE, 'Will the artist come home?', 'The artist will come home.'):
                    a, am = render(current, [text, EciIndex(4)])
                    b, bm = render(previous, [text, EciIndex(4)])
                    assert a and len(a) == len(b) and am == bm, (hex(lang), text)
                    assert phonemes(current, text) == phonemes(previous, text), (hex(lang), 'phonemes', text)
                    checks += 1
                assert render(current, ['Will the artist come home?']) != render(current, ['Will the artist come home.'])
                checks += 1
        finally:
            current.close()
            previous.close()

    # The confirmed German setting and every other language must stay as in dev22.
    remaining = {lang: part for lang, (part, _) in AFFECTED.items()}
    remaining.update(EXCLUDED)
    remaining[0x40000] = 'Eine Sprecherin beschreibt das neue Haus in einer langen Geschichte '
    for lang, part in remaining.items():
        current, previous = engine(args.library, lang), engine(args.baseline, lang)
        try:
            texts = [part * 6 + '.', EXCLUDED_MIXED[lang]] if lang in EXCLUDED_MIXED else [part * 6 + '.']
            for level in (30, 100):
                for e in (current, previous):
                    e.set_parameter(NATIVE_INFLECTION, level)
                for text in texts:
                    assert render(current, [text, EciIndex(9)]) == render(previous, [text, EciIndex(9)]), (hex(lang), level, text)
                    checks += 1
        finally:
            current.close()
            previous.close()
    print('English steady pitch:', checks, 'pitch, timing, marker and other-language checks passed')


if __name__ == '__main__':
    main()
