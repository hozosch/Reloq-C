"""Bound long-sentence pitch in the affected western and derived voices."""
import argparse
from pathlib import Path

from _reloq_eci_direct import DirectEciEngine, EciIndex, NATIVE_INFLECTION, NATIVE_PITCH, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render

AFFECTED = {
    0x20000: ('Una persona describe una casa cerca del bosque ', 'Hola mundo.'),
    0x20001: ('Una persona describe una casa cerca del bosque ', 'Hola mundo.'),
    0x30000: ('Une personne decrit une maison calme pres de la foret ', 'Bonjour.'),
    0x50000: ('Una persona descrive una casa vicino al bosco ', 'Buongiorno.'),
    0x70000: ('Uma pessoa descreve uma casa perto da floresta ', 'Bom dia.'),
    0x120000: ('Η Μαρία περιγράφει ένα μικρό σπίτι κοντά στο δάσος ', 'Καλημέρα.'),
    0x130000: ('Una persona describe una casa chicota cerca d\'o bosque ', 'Buenos días.'),
}
EXCLUDED = {
    0x90000: 'Puhuja kuvailee taloa metsän lähellä ',
    0x30001: 'Une personne decrit une maison pres de la foret ',
    0x60000: '这是一个很长的句子我们一起继续读下去',
    0x60001: '這是一個很長的句子我們一起繼續讀下去',
    0x80000: 'これは長い文章で自然に読み続けます',
    0xa0000: '이것은 긴 문장이며 자연스럽게 계속 읽습니다 ',
}
EXCLUDED_MIXED = {
    0x90000: 'Tämä on The artist admired the beautiful little house in the woods tässä.',
    0x30001: 'Ceci est The artist admired the beautiful little house in the woods ici.',
    0x60000: '你好 The artist admired the beautiful little house in the woods 然后继续。',
    0x60001: '你好 The artist admired the beautiful little house in the woods 然後繼續。',
    0x80000: 'これは The artist admired the beautiful little house in the woods です。',
    0xa0000: '이것은 The artist admired the beautiful little house in the woods 입니다.',
}
QUESTIONS = {
    0x20000: '¿Vienes a casa?', 0x20001: '¿Vienes a casa?',
    0x30000: 'Vous venez à la maison?', 0x50000: 'Vieni a casa?',
    0x70000: 'Você vem para casa?', 0x120000: 'Έρχεσαι στο σπίτι;',
    0x130000: 'Vienes ta casa?',
}


def engine(path, lang, rate=3, speed=50):
    result = DirectEciEngine(path.resolve(), dialect=lang, encoding='utf8', native_voice=True)
    for key, value in ((PROCESS_TAGS, 1), (SAMPLE_RATE, rate), (NATIVE_SPEED, speed),
                       (NATIVE_PITCH, 65), (NATIVE_INFLECTION, 30)):
        result.set_parameter(key, value)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    for lang, (part, short) in AFFECTED.items():
        current, old = engine(args.library, lang), engine(args.baseline, lang)
        try:
            for e in (current, old):e.set_parameter(NATIVE_INFLECTION, 0)
            assert render(current, [short]) == render(old, [short]), (hex(lang), 'short')
            assert render(current, [QUESTIONS[lang]]) == render(old, [QUESTIONS[lang]]), (hex(lang), 'question')
            checks += 2
            for e in (current, old):e.set_parameter(NATIVE_INFLECTION, 30)
            question = QUESTIONS[lang]
            statement = question.rstrip('?;') + '.'
            assert render(current, [question]) != render(current, [statement]), (hex(lang), 'question contour')
            checks += 1
            phrase = part * 8 + '.'
            for speed, rate in ((30, 1), (50, 3), (80, 6)):
                for e in (current, old):
                    e.set_parameter(NATIVE_SPEED, speed); e.set_parameter(SAMPLE_RATE, rate)
                pieces = [part * 4, EciIndex(7), part * 4 + '.', EciIndex(8)]
                a, am = render(current, pieces); b, bm = render(old, pieces)
                assert a and a != b and len(a) == len(b) and am == bm, (hex(lang), speed, rate, 'long')
                assert phonemes(current, phrase) == phonemes(old, phrase), (hex(lang), 'phonemes')
                checks += 2
            for level in (60, 100):
                for e in (current, old):
                    e.set_parameter(SAMPLE_RATE, 3); e.set_parameter(NATIVE_SPEED, 50)
                    e.set_parameter(NATIVE_INFLECTION, level)
                pieces = [part * 4, EciIndex(7), part * 4 + '.', EciIndex(8)]
                a, am = render(current, pieces); b, bm = render(old, pieces)
                assert a and a != b and len(a) == len(b) and am == bm, (hex(lang), level, 'long')
                checks += 1
            for e in (current, old):
                e.set_parameter(SAMPLE_RATE, 3); e.set_parameter(NATIVE_SPEED, 50)
                e.set_parameter(NATIVE_INFLECTION, 0)
            assert render(current, [part * 6]) == render(old, [part * 6]), (hex(lang), 'zero inflection')
            checks += 1
        finally:
            current.close(); old.close()
    for lang, part in EXCLUDED.items():
        current, old = engine(args.library, lang), engine(args.baseline, lang)
        try:
            for text in (part, part * 6, EXCLUDED_MIXED[lang]):
                assert render(current, [text, EciIndex(9)]) == render(old, [text, EciIndex(9)]), (hex(lang), text)
                checks += 1
        finally:
            current.close(); old.close()
    print('Western long pitch:', checks, 'affected voice, marker, phoneme and excluded voice comparisons passed')


if __name__ == '__main__':
    main()
