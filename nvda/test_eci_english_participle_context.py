"""English noun/verb senses after participles through the public ECI API."""
import argparse
from pathlib import Path
import re
import tempfile

from _reloq_eci_direct import DICTIONARY, DirectEciEngine, EciIndex, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render


def engine(path, dialect, *, dictionary=True):
    result = DirectEciEngine(path.resolve(), dialect=dialect,
                             native_voice=True, encoding='utf8')
    result.set_parameter(DICTIONARY, 0 if dictionary else 1)
    return result


def groups(text):
    return re.findall(r'`\[[^]]+\]', text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--dictionary', type=Path)
    args = parser.parse_args()
    count = 0
    nouns = {
        'project': ('unsaved project', 'untitled project', 'unnamed project',
                    'unheard project', 'unseen project', 'unprecedented project',
                    'Unsaved project', 'UNSAVED PROJECT',
                    'unsaved project - reaper', 'finished project',
                    'edited project', 'unfinished project',
                    'The phrase unsaved project', 'the unsaved project is open',
                    'the unsaved project the team edited'),
        'record': ('unseen record', 'hidden record', 'unsaved record'),
        'object': ('unseen object', 'unheard object'),
        'protest': ('unseen protest', 'unheard protest'),
        'contest': ('unwanted contest', 'unfinished contest'),
    }
    unchanged = (
        'I project the image', 'They project losses', 'project the screen',
        'We can project images', 'Do not project images',
        'They helped project images', 'unsaved, project', 'unsaved-project',
        'new project', 'the project', 'unopened file', 'unseen entry',
        'finished book', 'edited window', 'The clerk will record it',
        'She finished reading the book', 'They stopped to record the song',
        'He wanted to present the report', 'The project was finished in time',
        'She was asked to read the letter', 'They started recording in the studio',
        'The team completed the project and left', 'She looked at the object',
        'They have changed how we work', 'They loved using their new car',
        'The visitor heard people present the project',
    )
    for dialect in (0x10000, 0x10001):
        current = engine(args.library, dialect, dictionary=False)
        before = engine(args.baseline, dialect, dictionary=False) if args.baseline else None
        try:
            for word, phrases in nouns.items():
                noun = groups(phonemes(current, 'the ' + word))[-1]
                for phrase in phrases:
                    actual = phonemes(current, phrase)
                    assert noun in groups(actual), (hex(dialect), phrase, noun, actual)
                    count += 1
            for word, text in (("project", "Please project images"),
                               ("record", "They helped record the sound"),
                               ("project", "helped project the image")):
                verb = groups(phonemes(current, "We can " + word + " the result"))[2]
                noun = groups(phonemes(current, "the " + word))[-1]
                assert verb != noun and verb in groups(phonemes(current, text)), (hex(dialect), text, verb)
                count += 1
            if before:
                for text in unchanged:
                    assert phonemes(current, text) == phonemes(before, text), (hex(dialect), text)
                    assert render(current, [text]) == render(before, [text]), (hex(dialect), text)
                    count += 1
            for rate in (0, 1, 3, 6):
                current.set_parameter(SAMPLE_RATE, rate)
                complete, _ = render(current, ['unsaved project - reaper'])
                split, marks = render(current, ['unsaved ', EciIndex(123), 'project - reaper'])
                assert split == complete and len(marks) == 1 and 0 <= marks[0][1] <= len(split)
                count += 1
        finally:
            current.close()
            if before:
                before.close()

    if args.dictionary:
        for dialect in (0x10000, 0x10001):
            current = engine(args.library, dialect)
            try:
                current.set_dictionary_path(args.dictionary.resolve())
                noun = groups(phonemes(current, 'the project'))[-1]
                for phrase in ('unsaved project', 'unsaved project - reaper',
                               'untitled project'):
                    assert noun in groups(phonemes(current, phrase)), (dialect, phrase)
                    count += 1
            finally:
                current.close()

    # An explicit user Main dictionary pronunciation must stay authoritative.
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'ENUmain.dic').write_bytes(b'project\t`[.1tEst]\n')
        current = engine(args.library, 0x10000)
        try:
            current.set_dictionary_path(folder)
            assert '`[.1tEst]' in phonemes(current, 'unsaved project')
            count += 1
        finally:
            current.close()
    print(f'English participle contexts: {count} sense, control and dictionary checks passed')


if __name__ == '__main__':
    main()
