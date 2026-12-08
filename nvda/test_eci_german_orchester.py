"""German unstressed Orchester endings, through the shared ECI engine."""
import argparse
from pathlib import Path
import tempfile

from _reloq_eci_direct import (DirectEciEngine, EciIndex, EciText, NATIVE_SPEED,
                               PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import render


def engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x40000, encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path)
    args = parser.parse_args()
    current, previous = engine(args.library), engine(args.reference)
    checks = 0
    try:
        for tags in (0, 1):
            current.set_parameter(PROCESS_TAGS, tags); previous.set_parameter(PROCESS_TAGS, tags)
            if args.dictionary:
                current.set_dictionary_path(args.dictionary.resolve())
                previous.set_dictionary_path(args.dictionary.resolve())
            # The vocalic R is independently present in the native Fenster
            # pronunciation, rather than a synthetic spelling of 'er'.
            assert '.0stR]' in current._phonemes_for_probe('Fenster')
            for source, expected in (
                ('Orchester', '.0Or.1kE.0stR]'),
                ('orchester', '.0Or.1kE.0stR]'),
                ('ORCHESTER', '.0Or.1kE.0stR]'),
                ('Das Orchester spielt.', '.0Or.1kE.0stR]'),
                ('„Orchester“', '.0Or.1kE.0stR]'),
                ('des Orchesters', '.0Or.1kE.0stRs]'),
                ('den Orchestern', '.0Or.1kE.0stRn]'),
                ('Orchestermusik', '.0Or.1kE.0stR.0mu.2zik]'),
                ('Orchestermusiker', '.0Or.1kE.0stR.2mu.0zi.0kR]'),
                ('Orchesterprobe', '.2Or.0XE.0stR.1pro.0b@]'),
                ('Sinfonieorchester', '.2zIn.0fo.1ni.0Or.2kE.0stR]'),
                ('Jugendorchester', '.1ju.0g@nt.0Or.2kE.0stR]'),
            ):
                result = current._phonemes_for_probe(source)
                assert expected in result, (tags, source, result)
                checks += 1
            for source in ('Fenster', 'Muster', 'Schwester', 'Versterben', 'Poster',
                           'Orchesterinstrument', 'Orchesterintendant', 'Orchesterauftritt', 'Orchesterakademie',
                           'Tester', 'Orchidee', 'Orchestral', 'Der Laster steht dort.'):
                assert render(current, [source]) == render(previous, [source]), (tags, source, 'unchanged')
                checks += 1
            # An explicitly supplied phonetic form must not be rewritten.
            explicit = '`[.0Or.1kE.0ster]'
            assert current._phonemes_for_probe(explicit) == previous._phonemes_for_probe(explicit)
            checks += 1
        current.set_parameter(PROCESS_TAGS, 1); previous.set_parameter(PROCESS_TAGS, 1)
        for rate in (0, 1, 3, 2, 4, 5, 6):
            for speed in (50, 90):
                for e in (current, previous):
                    e.set_parameter(SAMPLE_RATE, rate); e.set_parameter(NATIVE_SPEED, speed)
                for text in ('Orchester', 'Das Orchester spielt.', 'Orchestermusik'):
                    fixed, marks = render(current, [text, EciIndex(17)])
                    original, _ = render(previous, [text, EciIndex(17)])
                    assert fixed and fixed != original and marks == [(17, len(fixed))], (rate, speed, text)
                    checks += 1
                # The engine's existing explicit ER phoneme is an independent
                # sound reference, including its timing and transitions.
                assert render(current, ['Orchester', EciIndex(17)]) == \
                       render(current, ['`[.0Or.1kE.0stR]', EciIndex(17)]), (rate, speed, 'native ER sound')
                checks += 1
                assert render(current, ['Fenster']) == render(previous, ['Fenster'])
                checks += 1
        for e in (current, previous): e.set_parameter(SAMPLE_RATE, 3); e.set_parameter(NATIVE_SPEED, 50)
        # Index markers at word boundaries and normal text fragmentation must
        # not change the sound or lose callbacks.
        text = 'Das Orchester spielt.'
        audio, marks = render(current, [text, EciIndex(31)])
        for cut in range(1, len(text)):
            split, split_marks = render(current, [text[:cut], text[cut:], EciIndex(31)])
            assert split == audio and split_marks == marks, cut
            checks += 1
        for before, after in (('Das Orchest', 'er spielt.'), ('Das Orcheste', 'r spielt.')):
            split, split_marks = render(current, [before, EciIndex(32), after, EciIndex(33)])
            assert split == audio and [number for number, _ in split_marks] == [32, 33], (before, split_marks)
            checks += 1
        assert render(current, [EciText('Orchester', character_mode=True)]) == \
               render(previous, [EciText('Orchester', character_mode=True)])
        assert render(current, ['`ts2 Orchester `ts0']) == render(previous, ['`ts2 Orchester `ts0'])
        checks += 2
    finally:
        current.close(); previous.close()

    # Even a personal entry whose spelling and values look like the old
    # default is intentional and must retain precedence, also in compounds.
    for name, contents in (
        ('DEUmain.dic', b'Orchester\t`[.0Or.1kE.0ster]\n'),
        ('DEURoot.dic', b'orchester\t`[.0Or.1kE.0ster]\n'),
        ('DEURoot.dic', b'orchester\t`[.1tEst]\n'),
    ):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, name).write_bytes(contents)
            current, previous = engine(args.library), engine(args.reference)
            try:
                for e in (current, previous):
                    e.set_parameter(PROCESS_TAGS, 1); e.set_dictionary_path(Path(folder))
                for text in ('Orchester', 'Orchestermusik', 'Sinfonieorchester'):
                    assert render(current, [text]) == render(previous, [text]), (name, contents, text, 'personal dictionary')
                    checks += 1
            finally:
                current.close(); previous.close()
    print(f'German Orchester: {checks} pronunciation, inflection, compound, dictionary and index checks')


if __name__ == '__main__':
    main()
