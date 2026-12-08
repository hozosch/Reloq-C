"""Quoted contexts for issue 85 through the real native ECI interface."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from _reloq_eci_direct import (DICTIONARY, PAUSE_MODE, PROCESS_TAGS, DirectEciEngine,
                               EciIndex, EciText)
from test_eci_german_clock_native import render


QUOTES = (('"', '"'), ('„', '“'), ('“', '”'), ('«', '»'), ('»', '«'), ('«\u00a0', '\u00a0»'),
          ("'", "'"), ('‘', '’'), ('‚', '‘'), ('(', ')'), ('[', ']'))


def open_engine(path, dialect):
    return DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--previous', '--dev1', dest='previous', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    cases = (
        ('connect to WI-FI now', 'connect to Wi-Fi now'),
        ('the TX card', 'the T X card'),
        ('SD card', 'S D card'),
        ('the rule turns Cal. into it', 'the rule turns Cal into it'),
        ('It has 120 Cal. per serving', 'It has 120 calories per serving'),
        ('120 Cal.', '120 calories.'),
        ('1 Cal.', '1 calorie.'),
        ('living in. LOL', 'living in . LOL'),
        ('in. of rain', 'in . of rain'),
        ('5 in. of rain', '5 inches of rain'),
        ('1 in. of rain', '1 inch of rain'),
        ('5 in.', '5 inches.'),
        ('1 in.', '1 inch.'),
        ('5 ft. tall', '5 feet tall'),
        ('1 ft.', '1 foot.'),
        ('Ft. Worth', 'Fort Worth'),
        ('a song ft. Drake', 'a song featuring Drake'),
        ('approx. 4', 'approximately 4'),
        ('CO2 levels', 'C O 2 levels'),
        ('insert a microSD card', 'insert a micro S D card'),
    )
    addresses = ('Austin, TX', 'Sioux City, IA 51101', 'Boston, MA 02108',
                 'Sacramento, CA 95814', 'Sacramento, Cal. 95814',
                 'living in TX.')
    for dialect in (0x10000, 0x10001):
        engine = open_engine(args.library, dialect)
        old = open_engine(args.previous, dialect)
        try:
            for tags in (0, 1):
                engine.set_parameter(PROCESS_TAGS, tags)
                old.set_parameter(PROCESS_TAGS, tags)
                for opening, closing in QUOTES:
                    for source, expected in cases:
                        actual = opening + source + closing
                        assert engine._phonemes_for_probe(actual) == engine._phonemes_for_probe(expected), (hex(dialect), tags, actual, 'phones')
                        assert render(engine, [actual]) == render(engine, [expected]), (hex(dialect), tags, actual, 'speech')
                        checks += 2
                    for source in addresses:
                        actual = opening + source + closing
                        assert render(engine, [actual]) == render(old, [source]), (hex(dialect), tags, actual, 'address')
                        checks += 1
                    for source, expected in (('Boston, MA', 'Boston, Massachusetts'),
                                             ('Sacramento, CA', 'Sacramento, California'),
                                             ('Sioux City, IA', 'Sioux City, Iowa')):
                        # A closing single quote must not turn the expanded
                        # state into a possessive in the native grammar.
                        target_closing = '' if closing in ("'", '‘', '’') else closing
                        actual, target = opening + source + closing, opening + expected + target_closing
                        assert engine._phonemes_for_probe(actual) == engine._phonemes_for_probe(target), (hex(dialect), tags, actual, 'quoted state')
                        assert render(engine, [actual]) == render(engine, [target]), (hex(dialect), tags, actual, 'quoted state')
                        checks += 2
                # NVDA can remove an opening apostrophe while preserving the
                # closing one, so this must work without a paired opener.
                for closing in ("'", '’', '»'):
                    target_closing = '' if closing in ("'", '’') else closing
                    source, target = 'Boston, MA' + closing, 'Boston, Massachusetts' + target_closing
                    assert render(engine, [source]) == render(engine, [target]), (hex(dialect), tags, source, 'unpaired closing quote')
                    checks += 1
                # Neither enclosing punctuation nor intervening punctuation
                # should erase the adjacent name, number or unit context.
                for source, expected in (
                    ('It has "120" Cal. per serving', 'It has "120" calories per serving'),
                    ('It has "120 Cal." per serving', 'It has "120 calories" per serving'),
                    ('"5" in. of rain', '"5" inches of rain'),
                    ('5 "in." of rain', '5 "inches" of rain'),
                    ('"1 ft." tall', '"1 foot" tall'),
                    ('Ft. "Worth"', 'Fort "Worth"'),
                    ('a song "ft." Drake', 'a song "featuring" Drake'),
                    ('approx. "4"', 'approximately "4"'),
                    ('Austin, "TX"', 'Austin, Texas'),
                    ('living in "TX".', 'living in Texas.'),
                    ('quote Austin, TX quote', 'quote Austin, Texas quote'),
                    ('double low quote Austin, TX left quote', 'double low quote Austin, Texas left quote'),
                    ('quote 120 Cal. quote', 'quote 120 calories. quote'),
                    ('quote 5 in. quote', 'quote 5 inches. quote'),
                    ('quote 5 in. quote. Next', 'quote 5 inches. quote. Next'),
                    ('quote 5 in. quote of rain', 'quote 5 inches quote of rain'),
                    ('Please note, TX card please', 'Please note, T X card please'),
                    ('5. "in. of rain"', '5. "in . of rain"'),
                ):
                    assert render(engine, [source]) == render(engine, [expected]), (hex(dialect), tags, source, 'context')
                    checks += 1
                for source in ('"https://example.org/CO2"', '"user@WI-FI.example"',
                               '"Mr., Ms., and MRS. Johnson"', '"SAPI5"'):
                    assert render(engine, [source]) == render(old, [source]), (hex(dialect), tags, source, 'unchanged')
                    checks += 1
                # The abbreviation-dictionary toggle still leaves the original
                # non-measurement readings to the caller's selected mode.
                engine.set_parameter(DICTIONARY, 1)
                old.set_parameter(DICTIONARY, 1)
                for opening, closing in QUOTES:
                    for source in ('the TX card', 'connect to WI-FI now',
                                   '120 Cal.', 'living in. LOL', 'in. of rain'):
                        text = opening + source + closing
                        assert render(engine, [text]) == render(old, [text]), (hex(dialect), tags, text, 'dictionary off')
                        checks += 1
                engine.set_parameter(DICTIONARY, 0)
                old.set_parameter(DICTIONARY, 0)

            # A spoken closing quotation can have an implicit full stop
            # appended by the synthesizer. Preserve the same sentence pause
            # as the expanded unit under each pause-shortening policy.
            for mode in (0, 1, 2):
                engine.set_parameter(PAUSE_MODE, mode)
                for tags in (0, 1):
                    engine.set_parameter(PROCESS_TAGS, tags)
                    for source, expected in (
                        ('quote 120 Cal. quote', 'quote 120 calories. quote'),
                        ('quote 5 in. quote', 'quote 5 inches. quote'),
                        ('quote 5 in. quote. Next', 'quote 5 inches. quote. Next'),
                        ('"5 in."', '"5 inches."'),
                    ):
                        assert render(engine, [source]) == render(engine, [expected]), (hex(dialect), mode, tags, source)
                        checks += 1
            engine.set_parameter(PAUSE_MODE, 0)
            engine.set_parameter(PROCESS_TAGS, 1)
            old.set_parameter(PROCESS_TAGS, 1)
            spelled = '`ts2 "120 Cal. and 5 in." `ts0 next'
            assert render(engine, [spelled]) == render(old, [spelled]), (hex(dialect), 'explicit spelling')
            assert render(engine, [EciText('"120 Cal."', segmentation_guarded=True)]) == \
                   render(old, [EciText('"120 Cal."', segmentation_guarded=True)]), (hex(dialect), 'guarded')
            source = render(engine, ['"5 ', EciIndex(41), 'in. of rain"', EciIndex(42)])
            expected = render(engine, ['5 ', EciIndex(41), 'inches of rain', EciIndex(42)])
            assert source == expected, (hex(dialect), 'indices around unit')
            assert render(engine, ['"5 in', EciIndex(43), '. of rain"']) == \
                   render(old, ['"5 in', EciIndex(43), '. of rain"']), (hex(dialect), 'index inside unit')
            checks += 4
        finally:
            engine.close()
            old.close()

    # Quotes must be transparent to language-specific abbreviations as well.
    for dialect, examples in (
        (0x20000, (('aprox. 4 días', 'aproximadamente 4 días'),)),
        (0x20001, (('aprox. 4 días', 'aproximadamente 4 días'),)),
        (0x30000, (('env. 4 jours', 'environ 4 jours'), ('M. Émile arrive', 'Monsieur Émile arrive'))),
        (0x30001, (('env. 4 jours', 'environ 4 jours'), ('M. Émile arrive', 'Monsieur Émile arrive'))),
        (0x50000, (('ca. 4 giorni', 'circa 4 giorni'), ('WI-FI', 'Wi-Fi'))),
        (0x70000, (('aprox. 4 dias', 'aproximadamente 4 dias'),)),
    ):
        engine = open_engine(args.library, dialect)
        try:
            for source, expected in examples:
                for opening, closing in QUOTES[:4]:
                    actual = opening + source + closing
                    assert engine._phonemes_for_probe(actual) == engine._phonemes_for_probe(opening + expected + closing), (hex(dialect), actual)
                    checks += 1
        finally:
            engine.close()

    # The previously corrected CJK and Greek paths retain their own voice
    # and pronunciation when the entire expression is quoted.
    for dialect, examples in (
        (0x60000, ('SD卡', '检查TX卡')),
        (0x60001, ('SD卡', '檢查TX卡')),
    ):
        engine = open_engine(args.library, dialect)
        old = open_engine(args.previous, dialect)
        try:
            old.set_parameter(DICTIONARY, 1)
            for opening, closing in QUOTES[:4]:
                for source in examples:
                    text = opening + source + closing
                    assert render(engine, [text]) == render(old, [text]), (hex(dialect), text, 'native letters')
                    checks += 1
        finally:
            engine.close()
            old.close()
    for dialect, examples in (
        (0xa0000, (('TX 카드', 'T X 카드'), ('WI-FI', 'Wi-Fi'))),
        (0x120000, (('κάρτα TX', 'κάρτα T X'), ('WI-FI', 'Wi-Fi'))),
        (0x80000, (('WI-FI', 'ワイファイ'), ('Wi-Fi接続', 'ワイファイ接続'))),
    ):
        engine = open_engine(args.library, dialect)
        try:
            for opening, closing in QUOTES[:4]:
                for source, expected in examples:
                    actual = opening + source + closing
                    target = opening + expected + closing
                    assert engine._phonemes_for_probe(actual) == engine._phonemes_for_probe(target), (hex(dialect), actual)
                    checks += 1
        finally:
            engine.close()

    # Caller dictionary entries, including an explicit abbreviation, remain
    # authoritative regardless of surrounding quotation marks.
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        (folder / 'ENUmain.dic').write_bytes(b'TX\t`[.1tEst]\nCal\t`[.1tEst]\nin\t`[.1tEst]\n')
        engine = open_engine(args.library, 0x10000)
        old = open_engine(args.previous, 0x10000)
        try:
            engine.set_dictionary_path(folder)
            old.set_dictionary_path(folder)
            for source in ('"the TX card"', '"120 Cal. per serving"', '"5 in. of rain"'):
                assert render(engine, [source]) == render(old, [source]), (source, 'dictionary priority')
                checks += 1
        finally:
            engine.close()
            old.close()
    print(f'Quoted abbreviations: {checks} context, quotation, punctuation, language, setting and source-index comparisons passed')


if __name__ == '__main__':
    main()
