"""Exercise long English and German declination through the real ECI interface."""
import argparse
from pathlib import Path
from _reloq_eci_direct import (DirectEciEngine, EciIndex, NATIVE_INFLECTION,
                               NATIVE_PITCH, NATIVE_SPEED, PITCH_GLIDE_MS,
                               PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import phonemes, render

ISSUE = ('PHONON_ACCURACY v=1 method=rope_split voice=0.000818532 '
         'text_iso=0.00104073 latent_iso=0.00132946 embed_iso=0.001219 '
         'cache_iso=0.00102327 audio_iso=1.04681 text_chain=0.00109005 '
         'latent_chain=0.0620631 audio_chain=1.13632 chain_status=done.')
PART = 'The artist admired the beautiful little house in the woods '
LONG = PART * 8 + 'and then they went home.'
GERMAN_PART = 'Eine Sprecherin beschreibt das neue Haus in einer langen Geschichte '
GERMAN_LONG = GERMAN_PART * 8 + 'und geht danach wieder nach Hause.'


def engine(path, dialect, speed, rate, pitch=65, inflection=30):
    e = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
    for key, value in ((PROCESS_TAGS, 1), (SAMPLE_RATE, rate), (NATIVE_SPEED, speed),
                       (NATIVE_PITCH, pitch), (NATIVE_INFLECTION, inflection)):
        e.set_parameter(key, value)
    return e


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    for dialect in (0x10000, 0x10001, 0x40000):
        part, long_text = (GERMAN_PART, GERMAN_LONG) if dialect == 0x40000 else (PART, LONG)
        short = (('Hallo Welt.', 'Kommst du nach Hause?', 'Du wachst, wenn ihr wachst.')
                 if dialect == 0x40000 else
                 ('Hello world.', 'Will the artist come home?', 'cat space still misrate Israeli.'))
        for speed in (30, 50, 80):
            for rate in (1, 3, 6):
                current = engine(args.library, dialect, speed, rate)
                original = engine(args.baseline, dialect, speed, rate)
                try:
                    for e in (current, original):e.set_parameter(NATIVE_INFLECTION, 0)
                    for text in (*short, '`vf0 `vbhz125 ma `vbhz185 ma.'):
                        assert render(current, [text]) == render(original, [text]), (hex(dialect), speed, rate, text)
                        checks += 1
                    for e in (current, original):e.set_parameter(NATIVE_INFLECTION, 30)
                    for text in (long_text, ISSUE):
                        first, second = text[:len(text)//2], text[len(text)//2:]
                        a, am = render(current, [first, EciIndex(7), second, EciIndex(8)])
                        b, bm = render(original, [first, EciIndex(7), second, EciIndex(8)])
                        assert a and len(a) == len(b) and am == bm, (hex(dialect), speed, rate, 'timing')
                        assert a != b, (hex(dialect), speed, rate, 'pitch unchanged')
                        assert phonemes(current, text) == phonemes(original, text), (hex(dialect), text, 'phonemes')
                        checks += 3
                finally:
                    current.close(); original.close()
        for pitch in (0, 50, 100):
            for inflection in (0, 30, 60, 100):
                current = engine(args.library, dialect, 50, 3, pitch, inflection)
                original = engine(args.baseline, dialect, 50, 3, pitch, inflection)
                try:
                    a, am = render(current, [long_text, EciIndex(1)])
                    b, bm = render(original, [long_text, EciIndex(1)])
                    assert a and len(a) == len(b) and am == bm
                    if inflection == 0:
                        assert a == b, (hex(dialect), pitch, 'zero inflection')
                    checks += 1
                finally:
                    current.close(); original.close()
        current = engine(args.library, dialect, 50, 3)
        try:
            prefix = part * 5
            phrase = prefix + '`vbhz125 ma `vbhz185 ma `vbhz125 ma.'
            current.set_parameter(PITCH_GLIDE_MS, 80)
            reference = render(current, [phrase])
            current.set_parameter(PITCH_GLIDE_MS, 0)
            tagged = render(current, ['`vfg80 ', phrase])
            assert tagged == reference and current.get_parameter(PITCH_GLIDE_MS) == 80
            current.set_parameter(PITCH_GLIDE_MS, 0)
            zero = render(current, [phrase])
            assert zero != reference and len(zero[0]) == len(reference[0]) and zero[1] == reference[1]
            assert render(current, ['`vfg0'])[0] == b'' and current.get_parameter(PITCH_GLIDE_MS) == 0
            checks += 3
        finally:
            current.close()
    for dialect, text in ((0x30001, 'Une phrase francaise doit rester inchangee. ' * 10),
                          (0x90000, 'Puhuja kuvailee taloa metsän lähellä. ' * 5)):
        current = engine(args.library, dialect, 50, 3)
        original = engine(args.baseline, dialect, 50, 3)
        try:
            assert render(current, [text]) == render(original, [text]), hex(dialect)
            checks += 1
        finally:
            current.close(); original.close()
    print('Long English and German pitch: ', checks, 'timing, markers, phonemes, voice settings and tag checks passed')


if __name__ == '__main__':
    main()
