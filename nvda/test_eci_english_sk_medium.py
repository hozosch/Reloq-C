"""The accepted English s+k burst and unaffected neighboring sounds."""
import argparse
from pathlib import Path

from _reloq_eci_direct import DirectEciEngine, EciIndex, NATIVE_INFLECTION, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render

CHANGED = ('scout', 'sky', 'school', 'skates', 'script', '`[.1skWt]')
UNCHANGED = ('space', 'still', 'speak', 'spill', 'stop', 'misrate', 'Israeli',
             'discredit', 'misprint', 'transcribe', 'retranscribe',
             'transcription', 'transport', 'transplant')


def make_engine(path, dialect):
    e = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
    e.set_parameter(PROCESS_TAGS, 1)
    return e


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path)
    args = parser.parse_args()
    checks = 0
    for dialect in (0x10000, 0x10001):
        current = make_engine(args.library, dialect)
        before = make_engine(args.baseline, dialect)
        try:
            # Isolate the accepted consonant from the separately changed
            # sentence-level pitch declination.
            for e in (current, before):e.set_parameter(NATIVE_INFLECTION, 0)
            for text in CHANGED + UNCHANGED:
                assert phonemes(current, text) == phonemes(before, text), (hex(dialect), text, 'phonemes')
                checks += 1
            if args.dictionary:
                for e in (current, before):
                    e.set_dictionary_path(args.dictionary.resolve())
            for rate in (1, 3, 6):
                for speed in (50, 105, 200):
                    for e in (current, before):
                        e.set_parameter(SAMPLE_RATE, rate)
                        e.set_parameter(NATIVE_SPEED, speed)
                    for text in CHANGED:
                        a, am = render(current, [text, EciIndex(7)])
                        b, bm = render(before, [text, EciIndex(7)])
                        assert a and a != b and len(a) == len(b) and am == bm, (hex(dialect), rate, speed, text)
                        checks += 1
                    for text in UNCHANGED:
                        if args.dictionary and dialect == 0x10000 and text == 'misprint':
                            # Its community entry supplies an explicit boundary;
                            # honoring that boundary can change the audio.
                            assert 'mIs.1prInt' in phonemes(current, text)
                            audio, marks = render(current, [text, EciIndex(7)])
                            assert audio and marks == [(7, len(audio))]
                        else:
                            assert render(current, [text, EciIndex(7)]) == render(before, [text, EciIndex(7)]), (hex(dialect), rate, speed, text)
                        checks += 1
            # The s+k state must not leak to the next utterance.
            render(current, ['scout'])
            assert render(current, ['misrate']) == render(before, ['misrate'])
            checks += 1
            for e in (current, before):
                e.set_parameter(SAMPLE_RATE, 3)
                e.set_parameter(NATIVE_SPEED, 50)
            long_text = ('The artist admired the beautiful little house in the woods ' * 8 + 'and then they went home.')
            assert render(current, [long_text]) == render(before, [long_text]), (hex(dialect), 'long pitch')
            checks += 1
        finally:
            current.close(); before.close()
    for dialect, text in ((0x40000, 'Eine Sprecherin beschreibt das Haus. ' * 8),
                          (0x90000, 'Puhuja kuvailee taloa metsän lähellä. ' * 5)):
        current = make_engine(args.library, dialect)
        before = make_engine(args.baseline, dialect)
        try:
            for e in (current, before):e.set_parameter(NATIVE_INFLECTION, 0)
            assert render(current, [text]) == render(before, [text]), (hex(dialect), 'isolation')
            checks += 1
        finally:
            current.close(); before.close()
    print('English medium s+k:', checks, 'audio, phoneme, marker, pitch and isolation checks passed')


if __name__ == '__main__':
    main()
