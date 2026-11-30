"""Check /aw/ and rhotic vowels with native pronunciation dictionaries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile

from _reloq_eci_direct import (DICTIONARY, DirectEciEngine, EciIndex, GENDER,
    HEAD_SIZE, NATIVE_INFLECTION, PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import phonemes, render


# Reproduce the affected patterns as well as the reported entries. These are
# fixtures for the general rule; the implementation has no word exceptions.
ROOT_ENTRIES = {
    'chorine': '`[.1kc.2rin]',
    'cyclosporine': '`[.2sY.0klx.1spc.2rin]',
    'chlorinity': '`[.2klc.1rI.0nX.0Fi]',
    'macorinos': '`[.2ma.2ko.1ri.2nos]',
    'boradex': '`[.1bc.2rA.0dEks]',
    'toridin': '`[.2tc.1rI.0dXn]',
    'sorulan': '`[.1sc.2ru.0lAn]',
    'loraphon': '`[.2lc.1rA.0fAn]',
}
AW_ENTRIES = {
    'sawroot': '`[.1sc.2rut]',
    'sawrye': '`[.1sc.2rY]',
    'rawreeds': '`[.1rc.2ridz]',
    'lawrencium': '`[.0lc.1rEn.0si.0xm]',
    'strawyard': '`[.1strc.2yard]',
}


def engine(path, dictionary):
    result = DirectEciEngine(path.resolve(), dialect=0x10000,
                             encoding='utf8', native_voice=True)
    for key, value in ((NATIVE_INFLECTION, 0), (PROCESS_TAGS, 1),
                       (DICTIONARY, 0), (HEAD_SIZE, 50)):
        result.set_parameter(key, value)
    result.set_dictionary_path(dictionary)
    return result


def mixed_windows(engines, text):
    before, previous, current = (render(e, [text])[0] for e in engines)
    assert len(before) == len(previous) == len(current), text
    windows = ((before[i:i+1600], previous[i:i+1600], current[i:i+1600])
               for i in range(0, len(before), 1600))
    differences = [(a == c, b == c) for a, b, c in windows if a != b]
    assert (True, False) in differences and (False, True) in differences, text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference-213', type=Path, required=True)
    parser.add_argument('--reference-221', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    paths = (args.reference_213, args.reference_221, args.library)
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        content = ''.join(f'{key}\t{value}\n' for key, value in
                          (*ROOT_ENTRIES.items(), *AW_ENTRIES.items()))
        for volume in ('Root', 'main'):
            for path in folder.glob('*.dic'):
                path.unlink()
            (folder / f'ENU{volume}.dic').write_text(content, encoding='ascii')
            old, previous, current = (engine(path, folder) for path in paths)
            try:
                for rate in (0, 1, 3, 6):
                    for gender in (0, 1):
                        for e in (old, previous, current):
                            e.set_parameter(SAMPLE_RATE, rate)
                            e.set_parameter(GENDER, gender)
                        for word in ROOT_ENTRIES:
                            parts = [word, EciIndex(17)]
                            before, prior, after = (render(e, parts) for e in (old, previous, current))
                            assert before == after and before != prior, (volume, rate, gender, word)
                            checks += 1
                        # These are independent /aw/ before r or y, including
                        # compounds and explicitly supplied phonetic words.
                        for text in ('the law reads statutes', 'draw-rein',
                                     'straw-yellow', *AW_ENTRIES,
                                     '`[.1c.1ri]', '`[.1c] `[.1ri]',
                                     '`[.1c.1ya]'):
                            before, prior, after = (render(e, [text]) for e in (old, previous, current))
                            assert after == prior and before != after, (volume, rate, gender, text)
                            checks += 1

                # A Root entry can be preceded by a productive prefix. Match
                # the root's source position, not merely the whole word.
                if volume == 'Root':
                    for text in ('rechorine', 'recyclosporine'):
                        before, prior, after = (render(e, [text]) for e in (old, previous, current))
                        assert before == after and before != prior, (volume, text)
                        checks += 1

                for e in (old, previous, current):
                    e.set_parameter(SAMPLE_RATE, 3)
                    e.set_parameter(GENDER, 0)
                assert ROOT_ENTRIES['chorine'] in phonemes(current, 'chorine')
                for text in ('the law reads chorine', 'chorine and `[.1c.1ri]',
                             'chorine and macorinos. The law reads statutes.'):
                    mixed_windows((old, previous, current), text)
                    checks += 1
                # Turning a dictionary off or replacing it must not leave a
                # stale source mark on a later literal phonetic annotation.
                for e in (old, previous, current):
                    e.set_parameter(DICTIONARY, 1)
                assert render(current, ['`[.1c.1ri]']) == render(previous, ['`[.1c.1ri]'])
                for e in (old, previous, current):
                    e.set_dictionary_path(None)
                    e.set_parameter(DICTIONARY, 0)
                assert render(current, ['`[.1c.1ri]']) == render(previous, ['`[.1c.1ri]'])
                checks += 2
            finally:
                for e in (old, previous, current):
                    e.close()

        # Each engine owns its own live dictionary and source positions.
        for path in folder.glob('*.dic'):
            path.unlink()
        (folder / 'ENURoot.dic').write_text(content, encoding='ascii')
        def worker(path):
            e = engine(path, folder)
            try:
                return [render(e, ['chorine and macorinos']) for _ in range(3)]
            finally:
                e.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            before, after = list(pool.map(worker, (args.reference_213, args.library)))
        assert before == after
        checks += len(after)
    print(f'English /aw/ dictionary contexts: {checks} voice, rate, source and isolation checks passed')


if __name__ == '__main__':
    main()
