"""Percentage control, language isolation, original sk, and preserved boundaries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile

from _reloq_eci_direct import (DirectEciEngine, EciIndex, GENDER, HEAD_SIZE,
    NATIVE_INFLECTION, PITCH_DECLINATION, PITCH_SMOOTHING, PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import render, phonemes
from test_eci_english_aw70 import ROOT_ENTRIES, AW_ENTRIES

TEXTS = {
    0x10000: 'A longer sentence with several different words should remain understandable throughout the passage.',
    0x10001: 'A longer sentence with several different words should remain understandable throughout the passage.',
    0x40000: 'Eine längere Geschichte mit vielen Wörtern wird hier vollständig vorgelesen.',
    0x20000: 'Una frase larga con muchas palabras diferentes para escuchar el final.',
    0x20001: 'Una frase larga con muchas palabras diferentes para escuchar el final.',
    0x30000: 'Une phrase assez longue avec plusieurs mots différents.',
    0x30001: 'Une phrase assez longue avec plusieurs mots différents.',
    0x50000: 'Una frase lunga con molte parole diverse fino alla fine.',
    0x70000: 'Uma frase longa com muitas palavras diferentes até o fim.',
    0x90000: 'Tämä on kokonainen suomenkielinen lause jossa on monta sanaa.',
    0x60000: '这是一个中文句子，里面有很多不同的字，接下来还有更多内容。',
    0x60001: '這是一個中文句子，裡面有很多不同的字，接下來還有更多內容。',
    0x80000: 'これは日本語の文章です。たくさんの言葉が続きます。',
    0xa0000: '이것은 한국어 문장입니다. 여러 가지 단어가 이어집니다.',
    0x120000: 'Αυτή είναι μια μεγάλη πρόταση με πολλές διαφορετικές λέξεις.',
    0x130000: 'Una frase larga con muitas parolas diferents dica o final.',
}


def engine(path, dialect):
    return DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference-213', type=Path, required=True)
    parser.add_argument('--reference-221', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    for language, text in TEXTS.items():
        current, previous = (engine(path, language) for path in (args.library, args.reference_221))
        try:
            assert current.get_parameter(PITCH_DECLINATION) == 100
            for invalid in (-1, 101):
                assert current._dll.eciSetParam(current._handle, PITCH_DECLINATION, invalid) == -1
            for rate in (0, 3, 6):
                for e in (current, previous): e.set_parameter(SAMPLE_RATE, rate)
                current.set_parameter(PITCH_DECLINATION, 100)
                original = render(current, [text, EciIndex(7)])
                assert original == render(previous, [text, EciIndex(7)]), (hex(language), rate, '100')
                current.set_parameter(PITCH_DECLINATION, 0)
                controlled = render(current, [text, EciIndex(7)])
                assert len(original[0]) == len(controlled[0]) and original[1] == controlled[1]
                # Chinese and Japanese retain their unmodified contour.
                if language in (0x60000, 0x60001, 0x80000):
                    assert original == controlled, (hex(language), rate, 'must preserve melody')
                # Canadian French's native exponential is already flat for
                # this sentence; limiting a zero decline cannot change it.
                elif language != 0x30001:
                    assert original != controlled, (hex(language), rate, '0 had no effect')
                current.set_parameter(PITCH_DECLINATION, 100)
                assert render(current, [text, EciIndex(7)]) == original
                checks += 1
        finally:
            current.close(); previous.close()

    # The former German checkbox set exponent 408. Verify the new 4% is
    # bit-identical, including the low-head-size 8-kHz boundary.
    current, previous = (engine(path, 0x40000) for path in (args.library, args.reference_221))
    try:
        current.set_parameter(PITCH_DECLINATION, 4)
        previous.set_parameter(PITCH_SMOOTHING, 1)
        for rate in (0, 1, 3, 6):
            for gender in (0, 1):
                for head in (30, 31, 40, 41, 50):
                    for e in (current, previous):
                        for key, value in ((SAMPLE_RATE, rate), (GENDER, gender), (HEAD_SIZE, head)):
                            e.set_parameter(key, value)
                    assert render(current, [TEXTS[0x40000]]) == render(previous, [TEXTS[0x40000]]), (rate, gender, head)
                    checks += 1
    finally:
        current.close(); previous.close()

    # The Chinese lexical tones of isolated syllables are unchanged in
    # either writing system, independently of the stored setting.
    for language, characters in ((0x60000, '妈麻马骂'), (0x60001, '媽麻馬罵')):
        current = engine(args.library, language)
        try:
            for char in characters:
                current.set_parameter(PITCH_DECLINATION, 100)
                original = render(current, [char])
                for percent in (0, 4):
                    current.set_parameter(PITCH_DECLINATION, percent)
                    assert render(current, [char]) == original, (hex(language), char, percent)
                    checks += 1
        finally: current.close()

    for language in (0x10000, 0x10001):
        current, old, previous = (engine(path, language) for path in
                                  (args.library, args.reference_213, args.reference_221))
        try:
            for e in (current, old, previous):
                e.set_parameter(NATIVE_INFLECTION, 0)
                e.set_parameter(PROCESS_TAGS, 1)
            for rate in (0, 1, 3, 6):
                for e in (current, old, previous): e.set_parameter(SAMPLE_RATE, rate)
                for text in ('scout', 'sky', 'school', 'skates', 'script', '`[.1skWt]', 'space', 'still', 'speak'):
                    assert phonemes(current, text) == phonemes(old, text)
                    assert render(current, [text]) == render(old, [text]), (hex(language), rate, text)
                    checks += 1
                # The original trans- syllable assignment is restored.
                for text in ('transcribe', 'transcription', 'retranscribe'):
                    assert phonemes(current, text) == phonemes(old, text)
                    assert render(current, [text]) == render(old, [text]), (hex(language), rate, text)
                    checks += 1
                # The separate s/z-before-r correction remains in place.
                for text in ('transracial', 'transriverine', 'Israeli', 'misrate', 'disranking'):
                    assert phonemes(current, text) == phonemes(previous, text)
                    assert render(current, [text]) == render(previous, [text]), (hex(language), rate, text)
                    checks += 1
        finally:
            current.close(); old.close(); previous.close()

    # Preserve the final 2.2.1 /aw/ correction and dictionary-specific
    # rhotic exception through both supported dictionary volumes.
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        content = ''.join(f'{key}\t{value}\n' for key, value in
                          (*ROOT_ENTRIES.items(), *AW_ENTRIES.items()))
        for volume in ('Root', 'main'):
            for path in folder.glob('*.dic'): path.unlink()
            (folder / f'ENU{volume}.dic').write_text(content, encoding='ascii')
            current, previous = (engine(path, 0x10000) for path in (args.library, args.reference_221))
            try:
                for e in (current, previous):
                    e.set_dictionary_path(folder)
                    e.set_parameter(NATIVE_INFLECTION, 0)
                    e.set_parameter(PROCESS_TAGS, 1)
                for rate in (0, 3, 6):
                    for gender in (0, 1):
                        for e in (current, previous):
                            e.set_parameter(SAMPLE_RATE, rate)
                            e.set_parameter(GENDER, gender)
                        for text in (*ROOT_ENTRIES, *AW_ENTRIES, 'the law reads statutes',
                                     'draw-rein', 'straw-yellow', '`[.1c.1ri]', '`[.1c.1ya]'):
                            assert render(current, [text]) == render(previous, [text]), (volume, rate, gender, text)
                            checks += 1
            finally:
                current.close(); previous.close()

    # Two independent engines on separate worker threads cannot leak values.
    text = TEXTS[0x10000]
    def worker(value):
        e = engine(args.library, 0x10000)
        try:
            e.set_parameter(PITCH_DECLINATION, value)
            return [render(e, [text]) for _ in range(3)]
        finally: e.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        unchanged, controlled = pool.map(worker, (100, 0))
    assert all(x == unchanged[0] for x in unchanged)
    assert all(x == controlled[0] for x in controlled) and unchanged[0] != controlled[0]
    checks += 6
    print(f'Pitch decline, tonal preservation, sk rollback and syllable boundaries: {checks} checks passed')


if __name__ == '__main__':
    main()
