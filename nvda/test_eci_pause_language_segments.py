"""Final-only pause shortening must span language changes in one utterance."""
import argparse
from itertools import groupby
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, EciBreak, EciIndex, EciLanguage, EciText,
    NATIVE_SPEED, NATIVE_WPM, PAUSE_MODE, PAUSE_NATIVE, PAUSE_PERIOD, PAUSE_COUNT, PROCESS_TAGS, SAMPLE_RATE, SAMPLE_RATES)
from _reloq_languages import GERMAN, LanguageEngine
from test_eci_german_clock_native import render


def check_silent_intervals(lib):
    # Measure whole silent runs in the output, not merely the increase in
    # stream length. At slow rates the /s/ in Eins already ends in zeros.
    e = DirectEciEngine(lib, native_voice=True, encoding="utf8", dialect=GERMAN.id)
    words = ['Eins,', ' zwei.', ' Drei!', ' Vier?', ' Fünf:', ' sechs;', ' sieben (',
             'acht)', ' neun —', ' zehn']
    order = (4, 0, 2, 3, 1, 5, 6, 7, 8, 9)
    values = [700 + 31 * i for i in range(PAUSE_COUNT)]
    marked = [item for i, word in enumerate(words) for item in (word, EciIndex(i + 1))]
    checks = 0
    try:
        for i in range(PAUSE_COUNT):
            assert e.get_parameter(PAUSE_PERIOD + i) == PAUSE_NATIVE
        # Compare PCM and index positions, including mixed profiles and
        # restoring a single field from a fixed zero back to automatic.
        for speed in (55, 95, 160):
            e.set_parameter(NATIVE_SPEED, speed)
            for rate in SAMPLE_RATES:
                e.set_parameter(SAMPLE_RATE, rate)
                e.set_parameter(PAUSE_MODE, 0)
                native = render(e, marked)
                no_comma = render(e, ['Ein Satz. Noch einer?', EciIndex(1)])
                e.set_parameter(PAUSE_MODE, 3)
                assert render(e, marked) == native
                e.set_parameter(PAUSE_PERIOD + 4, 0)
                assert render(e, marked)[0] != native[0]
                assert render(e, ['Ein Satz. Noch einer?', EciIndex(1)]) == no_comma
                e.set_parameter(PAUSE_PERIOD + 4, PAUSE_NATIVE)
                assert render(e, marked) == native
                checks += 4
        e.set_parameter(PAUSE_MODE, 3)
        for i, ms in enumerate(values):
            e.set_parameter(PAUSE_PERIOD + i, ms)
        # Percentages from the native per-word duration clock. The
        # default speed is ECI 50, whereas NVDA's midpoint sends ECI 95.
        for speed, percent in ((50, 100), (55, 92), (95, 41), (160, 11)):
            e.set_parameter(NATIVE_SPEED, speed)
            for rate, hz in SAMPLE_RATES.items():
                e.set_parameter(SAMPLE_RATE, rate)
                pcm = render(e, [''.join(words)])[0]
                assert render(e, marked)[0] == pcm, (speed, hz, 'index changed silence')
                runs = (sum(1 for _ in samples) for sound, samples in
                        groupby(memoryview(pcm).cast('h'), bool) if not sound)
                actual = [n for n in runs if n > hz * 5 * percent // 1000]
                scaled = [(values[i] * percent + 50) // 100 for i in order]
                expected = [(ms * hz + 500) // 1000 for ms in scaled]
                assert actual == expected, (speed, hz, actual, expected)
                checks += len(order)
        e.set_parameter(PROCESS_TAGS, 1)
        e.set_parameter(SAMPLE_RATE, 3)
        for i in range(PAUSE_COUNT):
            e.set_parameter(PAUSE_PERIOD + i, PAUSE_NATIVE)
        # One field must follow the actual rate at each punctuation event.
        # Test very short original pauses at maximum speed and WPM changes.
        for speed, wpm, text, expected in (
                (50, 0, 'Eins, zwei.', 1000),
                (95, 0, 'Eins, zwei.', 410),
                (250, 0, 'Eins, zwei.', 20),
                (95, 178, 'Eins, zwei.', 1000),
                (95, 356, 'Eins, zwei.', 500),
                (95, 0, '`vs50 Eins, zwei. `vs95 Drei, vier.', 1410),
                (95, 0, '`vwpm178 Eins, zwei. `vwpm356 Drei, vier.', 1500)):
            e.set_parameter(NATIVE_SPEED, speed)
            e.set_parameter(NATIVE_WPM, wpm)
            e.set_parameter(PAUSE_PERIOD + 4, 0)
            baseline = render(e, [text])[0]
            e.set_parameter(PAUSE_PERIOD + 4, 1000)
            timed = render(e, [text])[0]
            assert len(timed) - len(baseline) == 32 * expected, (speed, wpm, text)
            checks += 1
        e.set_parameter(NATIVE_SPEED, 55)
        for ms in (0, 1, 5000):
            e.set_parameter(PAUSE_PERIOD + 4, ms)
            plain = render(e, ['Eins, zwei'])[0]
            explicit = render(e, ['Eins, `p500 zwei'])[0]
            assert len(explicit) >= len(plain) + 450 * 32, 'lost explicit pause after comma'
            checks += 1
    finally:
        e.close()
    return checks


def check_custom_pauses(lib):
    # Compare delivered PCM, including pauses shorter than a control frame.
    checks = 0
    for language in (GERMAN.id, 0x10000):
        e = DirectEciEngine(lib, native_voice=True, encoding="utf8", dialect=language)
        try:
            e.set_parameter(PAUSE_MODE, 3)
            e.set_parameter(SAMPLE_RATE, 3)
            e.set_parameter(NATIVE_SPEED, 50)
            e.set_parameter(PROCESS_TAGS, 1)
            # Provider indices take space in the internal word counter.
            # Public marks must never move a pause to the next punctuation
            # class, even with an explicit period immediately before EOF.
            for i in range(PAUSE_COUNT):
                e.set_parameter(PAUSE_PERIOD + i, 20 + i * 20)
            for text in ('Haus, Baum.', 'Eins zwei drei vier fünf sechs, sieben acht neun!',
                         'Eins, zwei. Drei! Vier? Fünf: sechs; sieben (acht) neun — zehn.'):
                plain = render(e, [text])[0]
                words = text.split(' ')
                marked = []
                for i, word in enumerate(words):
                    marked.extend([(' ' if i else '') + word, EciIndex(i + 1)])
                audio, positions = render(e, marked)
                assert plain == audio, (language, text)
                assert [i for i, _ in positions] == list(range(1, len(words) + 1))
                assert render(e, [text, EciIndex(9)])[0] == plain
                checks += 3
            for i in range(PAUSE_COUNT):
                e.set_parameter(PAUSE_PERIOD + i, 0)
            if language == GERMAN.id:
                text = 'eins, zwei. drei! vier? fünf: sechs; sieben (acht) neun — zehn'
                base = render(e, [text])[0]
                for i, ms in enumerate((5000, 1, 21, 33, 99, 123, 487, 600, 801, 1500)):
                    e.set_parameter(PAUSE_PERIOD + i, ms)
                    timed = render(e, [text, EciIndex(9)])
                    assert len(timed[0]) == len(base) + ms * 32, (i, ms)
                    assert timed[1] == [(9, len(timed[0]))]
                    e.set_parameter(PAUSE_PERIOD + i, 0)
                    checks += 1
                # Punctuation with no native pause must never generate one.
                for text, i in [('3,14 Euro', 4), ('Herr Dr. Müller', 0),
                                ('Das ist z. B. ein Test', 0), ('Haus`p500 neu', 9)]:
                    plain = render(e, [text])
                    e.set_parameter(PAUSE_PERIOD + i, 700)
                    expected = 700 * 32 if i == 9 else 0  # one implicit text end
                    assert len(render(e, [text])[0]) == len(plain[0]) + expected, text
                    e.set_parameter(PAUSE_PERIOD + i, 0)
                    checks += 1
            else:
                # The NPA is a group of digits even at the start of the line.
                # Neither parenthesis should be treated as a phrase break.
                for i in (6, 7, 8, 9):
                    e.set_parameter(PAUSE_PERIOD + i, 250 + i)
                for mode in range(4):
                    e.set_parameter(PAUSE_MODE, mode)
                    for prefix in ('', 'Please call '):
                        for npa in ('555', '212'):
                            a = render(e, [prefix + f'({npa}) 555-5555'])
                            b = render(e, [prefix + f'{npa}-555-5555'])
                            assert a[0] and a == b, (mode, prefix, npa)
                            checks += 1
        finally:
            e.close()
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    args = parser.parse_args()
    engine = LanguageEngine(args.library.resolve(), language=GERMAN.id)
    checks = check_custom_pauses(args.library.resolve())
    checks += check_silent_intervals(args.library.resolve())
    try:
        parts = [EciText('Erster Satz.'), EciIndex(1), EciLanguage(0x10000, '1'),
                 EciText(' Second sentence.'), EciIndex(2), EciLanguage(GERMAN.id, '1'),
                 EciText(' Dritter Satz.'), EciIndex(3)]
        for rate in (0, 1, 3, 6):
            engine.set_parameter(SAMPLE_RATE, rate)
            # NVDA can send only a break when the symbol has no description.
            silence = bytes(SAMPLE_RATES[rate] * 2)
            for mode in range(4):
                engine.set_parameter(PAUSE_MODE, mode)
                pause = [EciBreak(1000), EciIndex(9)]
                assert render(engine, pause) == (silence, [(9, len(silence))])
                name = [EciText('Anton')]
                assert render(engine, pause + name)[0] == silence + render(engine, name)[0]
                checks += 2
            values = []
            for mode in (0, 1, 2):
                engine.set_parameter(PAUSE_MODE, mode)
                values.append(render(engine, parts))
            original, final, always = values
            assert original[0].startswith(final[0]), (rate, 'internal pause shortened')
            assert original[1][:-1] == final[1][:-1], (rate, 'internal index moved')
            assert final[1][-1] == (3, len(final[0]))
            assert len(always[0]) < len(final[0]) < len(original[0])
            checks += 4
            # A language marker with no later speech must not prevent final
            # shortening of the text that actually ended the utterance.
            tail = [EciText('Letzter Satz.'), EciIndex(7),
                    EciLanguage(0x10000, '1'), EciIndex(8)]
            engine.set_parameter(PAUSE_MODE, 0)
            plain = render(engine, tail)
            engine.set_parameter(PAUSE_MODE, 1)
            shortened = render(engine, tail)
            assert plain[0].startswith(shortened[0]) and len(shortened[0]) < len(plain[0])
            assert [number for number, _ in shortened[1]] == [7, 8]
            checks += 2
            # The temporary language-run setting must not leak into the
            # next utterance or change the caller's persistent setting.
            again = render(engine, [EciText('Letzter Satz.'), EciIndex(7)])
            assert again[0] == shortened[0], (rate, 'setting not restored')
            checks += 1
    finally:
        engine.close()
    print(f'Language boundaries and final-only pauses: {checks} audio/index comparisons passed')


if __name__ == '__main__':
    main()
