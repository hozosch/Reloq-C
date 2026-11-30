"""Verify optional 2.2 declination and restore the English /oi/ vowel."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, EciIndex, GENDER, HEAD_SIZE,
    NATIVE_INFLECTION, PITCH_SMOOTHING, SAMPLE_RATE)
from test_eci_german_clock_native import render

TEXTS = {
    0x10000: 'A longer sentence with several different words should stay understandable throughout the passage.',
    0x10001: 'A longer sentence with several different words should stay understandable throughout the passage.',
    0x40000: 'Eine längere Geschichte mit vielen Wörtern wird hier vollständig vorgelesen.',
    0x20000: 'Una frase larga con muchas palabras diferentes para escuchar el final.',
    0x20001: 'Una frase larga con muchas palabras diferentes para escuchar el final.',
    0x30000: 'Une phrase assez longue avec plusieurs mots différents.',
    0x50000: 'Una frase lunga con molte parole diverse fino alla fine.',
    0x70000: 'Uma frase longa com muitas palavras diferentes até o fim.',
    0x120000: 'Αυτή είναι μια μεγάλη πρόταση με πολλές διαφορετικές λέξεις.',
    0x130000: 'Una frase larga con muitas parolas diferents dica o final.',
}


def engine(path, language):
    return DirectEciEngine(path.resolve(), dialect=language, encoding='utf8', native_voice=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', required=True, type=Path)
    p.add_argument('--reference-213', required=True, type=Path)
    p.add_argument('--reference-220', required=True, type=Path)
    args = p.parse_args()
    checks = 0
    for language, text in TEXTS.items():
        old, previous, current = (engine(path, language) for path in
                                  (args.reference_213, args.reference_220, args.library))
        try:
            assert current.get_parameter(PITCH_SMOOTHING) == 0
            assert current._dll.eciSetParam(current._handle, PITCH_SMOOTHING, -1) == -1
            assert current._dll.eciSetParam(current._handle, PITCH_SMOOTHING, 2) == -1
            assert current.get_parameter(PITCH_SMOOTHING) == 0
            for rate in (0, 3, 6):
                for gender in (0, 1):
                    for e in (old, previous, current):
                        for key, value in ((SAMPLE_RATE, rate), (GENDER, gender), (HEAD_SIZE, 50)):
                            e.set_parameter(key, value)
                    current.set_parameter(PITCH_SMOOTHING, 0)
                    plain = render(current, [text, EciIndex(7)])
                    assert plain == render(old, [text, EciIndex(7)]), (hex(language), rate, gender, '2.1.3')
                    current.set_parameter(PITCH_SMOOTHING, 1)
                    smooth = render(current, [text, EciIndex(7)])
                    assert smooth == render(previous, [text, EciIndex(7)]), (hex(language), rate, gender, '2.2.0')
                    assert smooth != plain, (hex(language), rate, gender, 'option has no effect')
                    assert len(smooth[0]) == len(plain[0]) and smooth[1] == plain[1]
                    current.set_parameter(PITCH_SMOOTHING, 0)
                    assert render(current, [text, EciIndex(7)]) == plain
                    checks += 1
        finally:
            for e in (old, previous, current):
                e.close()

    # Both requests run simultaneously in different synthesis threads. An
    # option on one engine must never alter the other's output.
    text = TEXTS[0x10000]
    reference = engine(args.library, 0x10000)
    try:
        expected = []
        for value in (0, 1):
            reference.set_parameter(PITCH_SMOOTHING, value)
            expected.append(render(reference, [text]))
    finally:
        reference.close()
    def worker(value):
        current = engine(args.library, 0x10000)
        try:
            current.set_parameter(PITCH_SMOOTHING, value)
            return [render(current, [text]) for _ in range(4)]
        finally:
            current.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, (0, 1)))
    assert all(result == expected[value] for value, series in enumerate(results) for result in series)
    checks += 8

    # Preserve the accepted 2.2 low-head-size sound when the option is on,
    # including the 8-kHz 31/30 boundary.
    previous, current = (engine(path, 0x40000) for path in
                         (args.reference_220, args.library))
    try:
        current.set_parameter(PITCH_SMOOTHING, 1)
        for rate in (0, 1, 3, 6):
            for gender in (0, 1):
                for head in (30, 31, 40, 41, 50):
                    for e in (previous, current):
                        for key, value in ((SAMPLE_RATE, rate), (GENDER, gender), (HEAD_SIZE, head)):
                            e.set_parameter(key, value)
                    text = 'Die Sprecherin liest eine längere Geschichte vor.'
                    assert render(current, [text]) == render(previous, [text]), (rate, gender, head)
                    checks += 1
    finally:
        previous.close()
        current.close()

    # Languages without the 2.2 decline limiter keep their existing contour.
    for language, text in ((0x30001, 'Une phrase française avec plusieurs mots.'),
                           (0x90000, 'Tämä on kokonainen suomenkielinen lause.'),
                           (0x60000, '这是一个中文句子。'),
                           (0x60001, '這是一個中文句子。'),
                           (0x80000, 'これは日本語の文章です。'),
                           (0xa0000, '이것은 한국어 문장입니다.')):
        previous, current = (engine(path, language) for path in
                             (args.reference_220, args.library))
        try:
            plain = render(current, [text])
            current.set_parameter(PITCH_SMOOTHING, 1)
            assert render(current, [text]) == plain == render(previous, [text]), hex(language)
            checks += 1
        finally:
            previous.close()
            current.close()

    # /oi/ is its own vowel, not /aw/ before a new syllable. Compare to
    # 2.1.3 with flat intonation, independently of pitch-declination changes.
    for language in (0x10000, 0x10001):
        old, previous, current = (engine(path, language) for path in
                                  (args.reference_213, args.reference_220, args.library))
        try:
            for e in (old, previous, current):
                e.set_parameter(NATIVE_INFLECTION, 0)
            for rate in (0, 1, 3, 6):
                for gender in (0, 1):
                    for e in (old, previous, current):
                        for key, value in ((SAMPLE_RATE, rate), (GENDER, gender), (HEAD_SIZE, 50)):
                            e.set_parameter(key, value)
                    for text in ('avoid', 'point', 'Android', 'diploid', 'humanoid', 'boy', 'joy', 'voice'):
                        assert render(current, [text]) == render(old, [text]), (hex(language), rate, gender, text)
                        checks += 1
                    # The accepted /aw/ correction before a following syllable
                    # and the established rhotic /or/ remain in place.
                    for text in ('the law reads statutes', 'law yellow', 'draw rein',
                                 'draw-rein', 'straw-yellow', 'claw-wrench',
                                 'jaw-rope', 'yaw-yaw', 'raw-ribbed', 'straw-yarder',
                                 'saw-wrest', 'saw-wrack', 'strawyard', 'for', 'morning'):
                        assert render(current, [text]) == render(previous, [text]), (hex(language), rate, gender, text)
                        checks += 1
        finally:
            for e in (old, previous, current):
                e.close()
    print(f'2.2.1: {checks} pitch, isolation, /oi/, /aw/ and /or/ comparisons passed')


if __name__ == '__main__':
    main()
