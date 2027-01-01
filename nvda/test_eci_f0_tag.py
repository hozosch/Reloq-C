"""Persistent F0 tag through real ECI and the NVDA language transport."""
import argparse
from pathlib import Path
import threading
from _reloq_eci_direct import (DirectEciEngine, EciText, EciLanguage, EciIndex,
                               PROCESS_TAGS, PITCH_GLIDE_MS, SAMPLE_RATE,
                               F0_MIN_HZ, F0_MAX_HZ, F0_RANGE, F0_CONTOUR,
                               NATIVE_PITCH, NATIVE_SPEED, NATIVE_INFLECTION,
                               PITCH_DECLINATION, ORIGINAL_QUESTIONS)
from _reloq_languages import LanguageEngine
from test_eci_german_clock_native import render, phonemes


def check_contour(lib):
    fields = (F0_MIN_HZ, F0_MAX_HZ, F0_RANGE)
    defaults = (0, 0, 100)
    for dialect, first, second in (
            (0x10000, 'Would you like ', 'to read this book?'),
            (0x40000, 'Wollen wir heute ', 'ins Kino gehen?'),
            (0x120000, 'γεια ', 'σου.'),
            (0x80000, '今日は ', '世界。')):
        eng = DirectEciEngine(lib, dialect=dialect, encoding='utf8', native_voice=True)
        try:
            def settings():
                return tuple(eng.get_parameter(p) for p in fields)

            def reset():
                for p, value in zip(fields, defaults):
                    eng.set_parameter(p, value)

            assert settings() == defaults
            eng.set_parameter(PROCESS_TAGS, 1)
            eng.set_parameter(SAMPLE_RATE, 3)
            phrase = [first, EciIndex(9), second]
            normal, marks = render(eng, phrase)
            for tag, values in (('`vfrange50 ', (0, 0, 50)), ('`vfrange150 ', (0, 0, 150)),
                                ('`vfmin210 ', (210, 0, 100)), ('`vfmax90 ', (0, 90, 100))):
                reset()
                changed, indices = render(eng, [tag[:3], tag[3:]] + phrase)
                assert settings() == values, (hex(dialect), tag, settings())
                assert marks == indices and len(normal) == len(changed) and changed != normal
                assert render(eng, phrase) == (changed, marks)
                reset()
                for param, value in zip(fields, values):
                    eng.set_parameter(param, value)
                assert render(eng, phrase) == (changed, marks)
            assert render(eng, ['`vfmin80 `vfmax150 `vfrange60'])[0] == b''
            assert settings() == (80, 150, 60)
            assert render(eng, ['`vfmin0 `vfmax0 `vfrange100 '] + phrase) == (normal, marks)
            assert settings() == defaults
            for tag in ('`vfmin24001', '`vfmax-1', '`vfrange201', '`vfrange999999999'):
                render(eng, [tag + ' Test.'])
                assert settings() == defaults, tag
            eng.set_parameter(PROCESS_TAGS, 0)
            render(eng, ['`vfmin110 `vfmax140 `vfrange50 Test.'])
            assert settings() == defaults
            eng.set_parameter(PROCESS_TAGS, 1)
            flat = render(eng, ['`vbhz130 `vfrange0 '] + phrase)
            assert flat == render(eng, ['`vbhz130 `vfrange100 `vfmin130 `vfmax130 '] + phrase)
            reset()
            if dialect in (0x10000, 0x40000):
                assert flat == render(eng, ['`vbhz130 `vf0 '] + phrase)
                switched, indices = render(eng, [first, EciIndex(9), '`vfrange0 ', second])
                assert indices == marks and len(switched) == len(normal)
                cut = marks[0][1]
                assert cut and switched[:cut] == normal[:cut] and switched[cut:] != normal[cut:]
                reset()
                assert render(eng, [first, EciIndex(9), '`vfrange100 ', second]) == (normal, marks)
                assert phonemes(eng, first + second) == phonemes(eng, '`vfmin80 `vfmax150 `vfrange50 ' + first + second)
                assert settings() == defaults
        finally:
            eng.close()


def check_transfer(lib):
    # The donor changes F0 alone. The ECI handle retains the original
    # dialect and all indices on the native sample clock.
    donors = {'1': 0x10000, '1.1': 0x10001, '2': 0x20000, '2.1': 0x20001,
              '3': 0x30000, '3.1': 0x30001, '4': 0x40000, '5': 0x50000,
              '6': 0x60000, '6.1': 0x60001, '7': 0x70000, '9': 0x90000}
    for dialect, first, second in (
            (0x40000, 'Die Sprachausgabe ist klar. ', 'Wollen wir heute ins Kino gehen?'),
            (0x10000, 'Your computer is ready. ', 'Would you like to read this book?'),
            (0x20000, 'La casa de mi madre. ', '¿Dónde está la música?'),
            (0x20001, 'La casa, la mesa y la puerta. ', '¿Quieres abrir el archivo?'),
            # French marks additional syllables that are not valid targets
            # for the Italian planner. Exercise that pair in both directions.
            (0x30000, 'La communauté utilise un téléphone. ', 'Bonjour !'),
            (0x50000, 'La comunità usa il telefono. ', 'Buongiorno!'),
            (0x80000, '今日は ', '世界。')):
        eng = DirectEciEngine(lib, dialect=dialect, encoding='utf8', native_voice=True)
        try:
            eng.set_parameter(SAMPLE_RATE, 3)
            eng.set_parameter(PROCESS_TAGS, 1)
            parts = [first, EciIndex(2), second]
            original, marks = render(eng, parts)
            for tag, target in donors.items():
                changed, indices = render(eng, ['`vf', 'c' + tag + ' '] + parts)
                assert eng.get_parameter(F0_CONTOUR) == target
                assert len(changed) == len(original) and indices == marks, (dialect, target)
                assert (changed == original) == (target == dialect or dialect == 0x80000), (dialect, target)
            assert render(eng, parts) == (changed, marks)
            assert render(eng, ['`vfc0 '] + parts) == (original, marks)
            if dialect in (0x40000, 0x10000):
                # Before a WH question, a German comma and an ellipsis
                # can have the same internal label. Preserve the delimiter.
                if dialect == 0x40000:
                    tag, start, tail = '`vfc1 ', 'Guten Morgen', ' wie geht es dir?'
                else:
                    tag, start, tail = '`vfc4 ', 'Good morning', ' how are you?'
                for end in ('', tail):
                    audio = []
                    for mark in (',', '...', '…'):
                        # The two spellings can put the native ECI mark on
                        # different sides of the pause. Compare like for like.
                        text = [start, EciIndex(1), mark + end]
                        plain, positions = render(eng, ['`vfc0 '] + text)
                        spoken, indices = render(eng, [tag] + text)
                        assert len(spoken) == len(plain) and indices == positions
                        audio.append(spoken)
                    comma, dots, unicode_dots = audio
                    assert dots == unicode_dots and dots != comma, (dialect, end)
                assert render(eng, ['`vfc0']) == (b'', [])
            for invalid in ('`vfc6.2', '`vfc8', '`vfc10', '`vfc4.1', '`vfc3.65536'):
                render(eng, [invalid + ' Test.'])
                assert eng.get_parameter(F0_CONTOUR) == 0, invalid
            eng.set_parameter(PROCESS_TAGS, 0)
            render(eng, ['`vfc1.1 Test.'])
            assert eng.get_parameter(F0_CONTOUR) == 0
            eng.set_parameter(PROCESS_TAGS, 1)
            if dialect != 0x80000:
                switched, indices = render(eng, [first, EciIndex(2), '`vfc1.1 ', second])
                cut = marks[0][1]
                assert indices == marks and len(original) == len(switched)
                assert switched[:cut] == original[:cut] and switched[cut:] != original[cut:]
                full = render(eng, parts)
                assert full[0][:cut] != original[:cut]
                assert render(eng, ['`vfc0']) == (b'', [])
                eng.set_parameter(F0_CONTOUR, 0x10001)
                assert render(eng, parts) == full
                assert render(eng, ['`vfc0 `vfrange0 '] + parts) == render(eng, ['`vfc3 '] + parts)
                assert phonemes(eng, first + second) == phonemes(eng, '`vfc4 ' + first + second)
        finally:
            eng.close()


def check_contour_reuse(lib):
    # Each new phrase must behave like the first, even after a different
    # phrase, a stop during playback or a switch to another dialect.
    engine = DirectEciEngine(lib, dialect=0x40000, encoding='utf8', native_voice=True)
    try:
        engine.set_parameter(PROCESS_TAGS, 1)
        engine.set_parameter(SAMPLE_RATE, 3)
        parts = ['Wählen Sie einen ', EciIndex(2), 'Vorgang aus']
        native = render(engine, parts)
        references = {}
        for contour in (0x30000, 0x30001, 0x70000, 0x10000, 0x50000, 0x60000, 0x30000):
            engine.set_parameter(F0_CONTOUR, contour)
            expected = references.setdefault(contour, render(engine, parts))
            assert expected != native and expected[1] == native[1]
            render(engine, ['Heute. Morgen? Am Montag!'])
            assert render(engine, parts) == expected, hex(contour)
            if contour in (0x30000, 0x70000, 0x60000):
                # Stop immediately after the first real chunk, while the
                # reader still owns the guide. Never depend on a timer.
                chunks = []

                def stop(data):
                    chunks.append(len(data))
                    engine.cancel()

                assert not engine.speak(['Die Datei ist da. ' * 6], stop, lambda index: None)
                assert chunks and render(engine, parts) == expected, hex(contour)
        engine.set_parameter(F0_CONTOUR, 0)
        assert render(engine, parts) == native
    finally:
        engine.close()


def check_independent_guides(lib):
    # The short phrase before a new score must never influence duration
    # or pitch. In particular English remembers duration state across
    # phrases unless its rule engine is restarted.
    def reader(donor):
        e = DirectEciEngine(lib, dialect=0x40000, encoding='utf8', native_voice=True)
        for k, v in ((PROCESS_TAGS, 1), (SAMPLE_RATE, 3), (NATIVE_PITCH, 65),
                     (NATIVE_SPEED, 82), (NATIVE_INFLECTION, 47), (F0_CONTOUR, donor)):
            e.set_parameter(k, v)
        return e

    for donor in (0x10000, 0x10001, 0x20000, 0x20001, 0x30000, 0x30001,
                  0x50000, 0x60000, 0x60001, 0x70000, 0x90000):
        e = reader(donor)
        try:
            for parts in (['Wählen Sie einen ', EciIndex(2), 'Vorgang aus'],
                          ['Eine Datei ', EciIndex(3), 'öffnen?'],
                          ['Datum (heute) ', EciIndex(4), 'und Uhrzeit.'],
                          # Start with the closing half of an aside, as in
                          # a reading chunk that begins inside parentheses.
                          # Spanish must use the same timing after a prompt.
                          ['Datei ', EciIndex(5), 'schließen) Alt F4.']):
                fresh = reader(donor)
                try:
                    expected = render(fresh, parts)
                finally:
                    fresh.close()
                render(e, ['Taste'])
                assert render(e, parts) == expected, (hex(donor), parts)
                render(e, ['Ordner öffnen. Zurück!'])
                assert render(e, parts) == expected, (hex(donor), parts)
        finally:
            e.close()


def check_contour_patterns(lib):
    # The synthetic carriers can agree even if the consonants, vowel
    # lengths and the location of a reading index are very different.
    def reader():
        e = DirectEciEngine(lib, dialect=0x40000, encoding='utf8', native_voice=True)
        e.set_parameter(PROCESS_TAGS, 1)
        e.set_parameter(SAMPLE_RATE, 3)
        return e

    def setup(e, contour, pitch=65, speed=82, inflection=47, limit=100, questions=0):
        for param, value in ((F0_CONTOUR, contour), (NATIVE_PITCH, pitch),
                             (NATIVE_SPEED, speed), (NATIVE_INFLECTION, inflection),
                             (PITCH_DECLINATION, limit), (ORIGINAL_QUESTIONS, questions)):
            e.set_parameter(param, value)

    warm = reader()
    try:
        for donor in (0x30000, 0x70000, 0x60000):
            # For Mandarin the punctuation follows the embedded score terminator.
            for options, mark in (({}, ''), ({}, '?'), (dict(questions=1), '?'),
                                  (dict(pitch=53), ''), (dict(speed=120), ''),
                                  (dict(inflection=22), ''), (dict(limit=4), ''),
                                  ({}, ')'), ({}, '!'), ({}, '')):
                parts = ['Taste', EciIndex(27), mark]
                fresh = reader()
                try:
                    setup(fresh, donor, **options)
                    expected = render(fresh, parts)
                finally:
                    fresh.close()
                setup(warm, donor, **options)
                render(warm, ['Kiste' + mark])
                for _ in range(2):
                    assert render(warm, parts) == expected, (hex(donor), options, mark)
    finally:
        warm.close()


# One sentence with no internal punctuation. Its private German score
# exceeded the phrase limit in dev62, even with an all-open carrier.
LONG_SPANISH = (
    "Al pulsar el botón de la ventana siguiente se mostrará una lista de los elementos que están "
    "disponibles en la carpeta seleccionada para que puedas elegir la opción que mejor se adapte "
    "a tus necesidades y cambiar el idioma de la aplicación antes de guardar las modificaciones "
    "realizadas en la configuración del sistema y volver a la página principal donde encontrarás "
    "más información sobre las funciones de este programa y las herramientas que se pueden utilizar "
    "para crear un documento nuevo con las preferencias que has indicado durante la instalación "
    "en el equipo de la oficina"
).split()


# The reverse direction could also fall back to the reader for both
# Spanish contours. Use a single phrase without a punctuation break.
LONG_GERMAN = (
    "Wenn Sie die nächste Schaltfläche drücken erscheint eine Liste aller verfügbaren Einträge aus "
    "dem ausgewählten Ordner damit Sie die passende Option auswählen und auf der nächsten Seite "
    "die Sprache der Anwendung ändern können bevor Sie die Änderungen an den Einstellungen des "
    "Systems speichern und zur Startseite mit weiteren Informationen über die Möglichkeiten dieses "
    "Programms zurückkehren um ein neues Dokument mit den aktuellen Einstellungen zu erstellen und "
    "es anschließend in einem Ordner Ihrer Wahl unter einem anderen Namen abzuspeichern oder das "
    "Dokument über die Zwischenablage direkt in die bereits geöffnete Anwendung auf dem anderen "
    "Bildschirm zu übernehmen"
).split()


def check_long_transfer(lib, dialect, words, contours, short):
    # Check before and after the internal guide handover on the reader's
    # own sample clock. A short changed prefix alone is insufficient.
    parts = [' '.join(words[:18]) + ' ', EciIndex(71), ' '.join(words[18:75]) + ' ',
             EciIndex(72), ' '.join(words[75:]) + '.']
    engine = DirectEciEngine(lib, dialect=dialect, encoding='utf8', native_voice=True)
    try:
        for param, value in ((SAMPLE_RATE, 3), (NATIVE_PITCH, 65), (NATIVE_SPEED, 82),
                             (NATIVE_INFLECTION, 47), (PROCESS_TAGS, 1)):
            engine.set_parameter(param, value)
        original, marks = render(engine, parts)
        assert [idx for idx, _ in marks] == [71, 72]
        a, b = [at for _, at in marks]
        assert 0 < a < b < len(original)
        previous = None
        for tag, contour in contours:
            engine.set_parameter(F0_CONTOUR, contour)
            projected, indices = render(engine, parts)
            assert len(projected) == len(original) and indices == marks
            for start, end in ((0, a), (a, b), (b, len(original))):
                assert projected[start:end] != original[start:end], (dialect, tag, start, end)
            assert projected != previous, (dialect, tag)
            previous = projected
            # A cancelled guide must not leak into the following short prompt.
            expected = render(engine, short)
            assert not engine.speak(parts, lambda data: engine.cancel(), lambda index: None)
            assert render(engine, short) == expected
            assert render(engine, ['`vfc0 '] + parts) == (original, marks)
            assert render(engine, ['`vfc' + tag + ' '] + parts) == (projected, marks)
            assert engine.get_parameter(F0_CONTOUR) == contour
            assert render(engine, ['`vfc0 '] + parts) == (original, marks)
    finally:
        engine.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    lib = parser.parse_args().library.resolve()
    check_contour(lib)
    check_transfer(lib)
    check_long_transfer(lib, 0x20000, LONG_SPANISH, [('4', 0x40000)],
                        ['Seleccione el ', EciIndex(2), 'archivo.'])
    check_long_transfer(lib, 0x40000, LONG_GERMAN, [('2', 0x20000), ('2.1', 0x20001)],
                        ['Wählen Sie einen ', EciIndex(2), 'Vorgang aus.'])
    check_contour_reuse(lib)
    check_contour_patterns(lib)
    check_independent_guides(lib)
    count = 0
    for dialect, phrase in ((0x40000, '`vf0 `vbhz125 `[.1ma] `vbhz185 `[.1ma] `vbhz125 `[.1ma]'),
                            (0x10000, '`vf0 `vbhz125 `[.1ma] `vbhz185 `[.1ma] `vbhz125 `[.1ma]'),
                            (0x120000, '`vf0 `vbhz125 γεια `vbhz185 σου.')):
        eng = DirectEciEngine(lib, dialect=dialect, encoding='utf8', native_voice=True)
        try:
            eng.set_parameter(PROCESS_TAGS, 1)
            eng.set_parameter(SAMPLE_RATE, 3)
            eng.set_parameter(PITCH_GLIDE_MS, 80)
            reference = render(eng, [phrase])
            eng.set_parameter(PITCH_GLIDE_MS, 0)
            tagged = render(eng, ['`vfg80 ', phrase])
            assert tagged == reference, (hex(dialect), 'leading tag must match configured glide')
            assert eng.get_parameter(PITCH_GLIDE_MS) == 80
            assert render(eng, [phrase]) == reference, (hex(dialect), 'glide not persistent')
            zero = render(eng, ['`vfg0 ', phrase])
            assert eng.get_parameter(PITCH_GLIDE_MS) == 0
            assert zero != reference and len(zero[0]) == len(reference[0]), (hex(dialect), 'disable')
            assert render(eng, [phrase]) == zero, (hex(dialect), 'zero not persistent')
            eng.set_parameter(PITCH_GLIDE_MS, 0)
            split = render(eng, ['`vf', 'g80 ', phrase])
            assert split == reference and eng.get_parameter(PITCH_GLIDE_MS) == 80
            for invalid in ('`vfg501 ', '`vfg-1 ', '`vfg999999999 '):
                render(eng, [invalid + 'Test.'])
                assert eng.get_parameter(PITCH_GLIDE_MS) == 80, invalid
            eng.set_parameter(PROCESS_TAGS, 0)
            render(eng, ['`vfg0 Test.'])
            assert eng.get_parameter(PITCH_GLIDE_MS) == 80, 'disabled tags changed state'
            eng.set_parameter(PROCESS_TAGS, 1)
            assert render(eng, ['`vfg0'])[0] == b'', 'tag alone must be silent'
            assert eng.get_parameter(PITCH_GLIDE_MS) == 0, 'tag-only command did not persist'
            count += 9
        finally:
            eng.close()
    eng = DirectEciEngine(lib, dialect=0x40000, encoding='utf8', native_voice=True)
    try:
        eng.set_parameter(PROCESS_TAGS, 1)
        phrase = '`vf0 `vbhz125 `[.1ma] `vfg80 `vbhz185 `[.1ma] `vbhz125 `[.1ma]'
        expected = '`vfg80 `vf0 `vbhz125 `[.1ma] `vbhz185 `[.1ma] `vbhz125 `[.1ma]'
        eng.set_parameter(PITCH_GLIDE_MS, 0)
        mid = render(eng, [phrase])
        eng.set_parameter(PITCH_GLIDE_MS, 0)
        early = render(eng, [expected])
        assert mid == early, 'enabling immediately before first pitch change should glide'
        assert eng.get_parameter(PITCH_GLIDE_MS) == 80
        prefix = '`vf0 `vbhz125 `[.1ma] `vbhz185 `[.1ma] '
        suffix = '`vbhz125 `[.1ma]'
        eng.set_parameter(PITCH_GLIDE_MS, 80)
        all_smooth = render(eng, [prefix, EciIndex(7), suffix])
        eng.set_parameter(PITCH_GLIDE_MS, 80)
        switched = render(eng, [prefix, EciIndex(7), '`vfg0 ', suffix])
        assert switched[1] == all_smooth[1] and len(switched[0]) == len(all_smooth[0])
        boundary = switched[1][0][1]
        assert switched[0][:boundary] == all_smooth[0][:boundary]
        assert switched[0][boundary:] != all_smooth[0][boundary:]
        assert eng.get_parameter(PITCH_GLIDE_MS) == 0
        eng.set_parameter(PITCH_GLIDE_MS, 0)
        implicit = render(eng, ['`vfg40 Hallo. `l1.0 `vf0 `vbhz125 Hello `vbhz185 world.'])
        eng.set_parameter(PITCH_GLIDE_MS, 0)
        explicit = render(eng, ['`vfg40 Hallo. `l1.0 `vfg40 `vf0 `vbhz125 Hello `vbhz185 world.'])
        assert implicit == explicit and eng.get_parameter(PITCH_GLIDE_MS) == 40
        assert render(eng, ['`vfg0'])[0] == b'' and eng.get_parameter(PITCH_GLIDE_MS) == 0
        count += 7
    finally:
        eng.close()
    for dialect, text in ((0x60000, '你好 `vbhz170 世界。'),
                          (0x80000, '今日は `vbhz170 世界。'),
                          (0xa0000, '안녕하세요 `vbhz170 세상입니다.'),
                          (0x60000, '这是 Windows `vbhz170 系统。')):
        eng = DirectEciEngine(lib, dialect=dialect, encoding='utf8', native_voice=True)
        try:
            eng.set_parameter(PROCESS_TAGS, 1)
            eng.set_parameter(SAMPLE_RATE, 3)
            eng.set_parameter(PITCH_GLIDE_MS, 80)
            reference = render(eng, [text])
            eng.set_parameter(PITCH_GLIDE_MS, 0)
            tagged = render(eng, ['`vfg80 ', text])
            assert tagged == reference, (hex(dialect), text, 'leading tag')
            assert eng.get_parameter(PITCH_GLIDE_MS) == 80
            count += 2
        finally:
            eng.close()
    for dialect, first, second in ((0x60000, '你好 ', '世界。'),
                                   (0x80000, '今日は ', '世界。'),
                                   (0xa0000, '안녕하세요 ', '세상입니다.')):
        eng = DirectEciEngine(lib, dialect=dialect, encoding='utf8', native_voice=True)
        try:
            eng.set_parameter(PROCESS_TAGS, 1)
            eng.set_parameter(SAMPLE_RATE, 3)
            prefix = '`vf0 `vbhz125 ' + first
            suffix = '`vbhz170 ' + second
            eng.set_parameter(PITCH_GLIDE_MS, 80)
            reference = render(eng, [prefix, suffix])
            eng.set_parameter(PITCH_GLIDE_MS, 0)
            assert render(eng, [prefix, '`vfg80 ', suffix]) == reference, (hex(dialect), 'mid enable')
            eng.set_parameter(PITCH_GLIDE_MS, 0)
            direct = render(eng, [prefix, suffix])
            # CJK selects its pitch-marker planner for the whole request
            # whenever any nonzero glide can occur. A trailing tag forces
            # that same planner without changing the preceding audio.
            eng.set_parameter(PITCH_GLIDE_MS, 0)
            direct_same_planner = render(eng, [prefix, suffix, '`vfg80'])
            eng.set_parameter(PITCH_GLIDE_MS, 80)
            assert render(eng, [prefix, '`vfg0 ', suffix]) == direct_same_planner, (hex(dialect), 'mid disable')
            assert eng.get_parameter(PITCH_GLIDE_MS) == 0
            assert render(eng, [prefix, suffix]) == direct, (hex(dialect), 'disabled next request')
            count += 4
        finally:
            eng.close()
    multi = LanguageEngine(lib)
    try:
        multi.set_parameter(PROCESS_TAGS, 1)
        out = bytearray()
        vfg = lambda value: EciText(f'`vfg{value}', tag_control=f'`vfg{value}')
        assert multi.speak([vfg(40), EciText(' Hallo Welt.')], out.extend, lambda _: None)
        assert multi._parameters[PITCH_GLIDE_MS] == 40
        out.clear()
        assert multi.speak([EciLanguage(0x10000, '1'), 'Hello world.'], out.extend, lambda _: None)
        assert multi._engines[0x10000].get_parameter(PITCH_GLIDE_MS) == 40
        out.clear()
        assert multi.speak([EciLanguage(0x10000, '1'), vfg(0), 'Hello world.'], out.extend, lambda _: None)
        assert multi._parameters[PITCH_GLIDE_MS] == 0
        assert multi._engines[0x40000].get_parameter(PITCH_GLIDE_MS) == 0
        commands = [EciText(t, tag_control=t) for t in ('`vfmin90', '`vfmax160', '`vfrange50', '`vfc3.1')]
        assert multi.speak(commands + [' Guten Tag.', EciLanguage(0x10000, '1'), ' Hello.'],
                           out.extend, lambda _: None)
        for parameter, value in ((F0_MIN_HZ, 90), (F0_MAX_HZ, 160), (F0_RANGE, 50),
                                 (F0_CONTOUR, 0x30001)):
            assert multi._parameters[parameter] == value
            for dialect in (0x10000, 0x40000):
                assert multi._engines[dialect].get_parameter(parameter) == value
        assert multi.speak(['`vfra', 'nge100 `vf', 'c0 Hallo.'], out.extend, lambda _: None)
        assert multi._parameters[F0_RANGE] == 100 and multi._parameters[F0_CONTOUR] == 0
        count += 4
    finally:
        multi.close()
    # Stopping speech must preserve a tag already reached, but must not
    # apply a later tag merely because it was queued in the same sentence.
    def cancelled_state(text):
        first_audio, release = threading.Event(), threading.Event()
        shared = {}
        def worker():
            e = DirectEciEngine(lib, dialect=0x40000, encoding='utf8', native_voice=True)
            shared['engine'] = e
            try:
                e.set_parameter(PROCESS_TAGS, 1)
                def on_pcm(_):
                    first_audio.set()
                    assert release.wait(5), 'cancellation did not arrive'
                shared['success'] = e.speak([text], on_pcm, lambda _: None)
                shared['glide'] = (e.get_parameter(PITCH_GLIDE_MS), e.get_parameter(F0_RANGE), e.get_parameter(F0_CONTOUR))
            except BaseException as error:
                shared['error'] = error
                first_audio.set()
            finally:
                e.close()
        thread = threading.Thread(target=worker)
        thread.start()
        assert first_audio.wait(10), 'synthesis did not start'
        if 'error' not in shared:
            shared['engine'].cancel()
        release.set()
        thread.join(10)
        assert not thread.is_alive(), 'cancellation hung'
        if 'error' in shared:
            raise shared['error']
        assert shared['success'] is False
        return shared['glide']
    assert cancelled_state('`vfg40 `vfrange70 `vfc5 Die ersten Worte werden gesprochen. Noch ein Satz.') == (40, 70, 0x50000)
    assert cancelled_state('Die ersten Worte werden gesprochen. `vfg40 `vfrange70 `vfc5 Noch ein Satz.') == (0, 100, 0)
    count += 2
    print(f'F0 controls: contour tests and {count} glide comparisons passed')

if __name__ == '__main__':
    main()
