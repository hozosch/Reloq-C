"""Contextual abbreviations through the shared native ECI frontend.

Compare speech and phonemes with independent readings; baseline comparisons
protect the existing address, unit, dictionary and source-index behavior.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from _reloq_eci_direct import (DICTIONARY, PROCESS_TAGS, DirectEciEngine,
                               EciIndex, EciPitch, EciText)
from test_eci_german_clock_native import render


STATES = ('AK AZ AR CA FL GA IL IA KS KY MN MT NE NV NH NJ NM NY '
          'NC ND RI SC SD TN TX UT VA WA WV WI WY').split()


def open_engine(path, language):
    return DirectEciEngine(path.resolve(), dialect=language, encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path)
    args = parser.parse_args()
    checks = 0
    for dialect in (0x10000, 0x10001):
        engine = open_engine(args.library, dialect)
        baseline = open_engine(args.baseline, dialect)
        try:
            for tags in (0, 1):
                engine.set_parameter(PROCESS_TAGS, tags)
                baseline.set_parameter(PROCESS_TAGS, tags)
                for source, expected in (
                    ('connect to WI-FI now', 'connect to Wi-Fi now'),
                    ('the TX card', 'the T X card'),
                    ('SD card', 'S D card'),
                    ('the rule turns Cal. into it', 'the rule turns Cal into it'),
                    ('It has 120 Cal. per serving', 'It has 120 calories per serving'),
                    ('It has 120 CAL. per serving', 'It has 120 calories per serving'),
                    ('It has 120 cal. per serving', 'It has 120 calories per serving'),
                    ('It has 1 Cal. per serving', 'It has 1 calorie per serving'),
                    ('It has 1 CAL.', 'It has 1 calorie.'),
                    ('living in. LOL', 'living in . LOL'),
                    ('in. of rain', 'in . of rain'),
                    ('Ft. Worth', 'Fort Worth'),
                    ('a song ft. Drake', 'a song featuring Drake'),
                    ('approx. 4', 'approximately 4'),
                    ('CO2 levels', 'C O 2 levels'),
                    ('H2O levels', 'H 2 O levels'),
                    ('insert a microSD card', 'insert a micro S D card'),
                    ('a miniUSB device', 'a mini USB device'),
                ):
                    assert engine._phonemes_for_probe(source) == engine._phonemes_for_probe(expected), (hex(dialect), tags, source, 'phones')
                    assert render(engine, [source]) == render(engine, [expected]), (hex(dialect), tags, source, 'speech')
                    checks += 2
                for state in STATES:
                    source = f'test {state} card'
                    # Explicit ECI spelling is an independent reference;
                    # spaces alone turn A into the article in some contexts.
                    baseline.set_parameter(PROCESS_TAGS, 1)
                    expected = baseline._phonemes_for_probe(f'test `ts2 {state} `ts0 card')
                    baseline.set_parameter(PROCESS_TAGS, tags)
                    assert engine._phonemes_for_probe(source) == expected, (hex(dialect), tags, state)
                    checks += 1
                for source in ('Sioux City, IA 51101', 'Boston, MA 02108',
                               'Sacramento, CA 95814', 'Sacramento, Cal. 95814',
                               'Austin, TX', 'living in TX.', 'I live in Cal.',
                               '5 ft. tall', '5 in. of rain', 'one in. of rain',
                               '120 Cal. App. 4th',
                               'Dr., Smith and Ms., Jones', 'https://WI-FI.example/CO2',
                               'mail@example.org', 'SKU2'):
                    assert render(engine, [source]) == render(baseline, [source]), (hex(dialect), tags, source, 'baseline')
                    checks += 1
                # The setting still disables the built-in dictionary rules.
                engine.set_parameter(DICTIONARY, 1)
                baseline.set_parameter(DICTIONARY, 1)
                for source in ('connect to WI-FI now', 'the TX card', 'SD card',
                               'the rule turns Cal. into it', 'It has 120 Cal. per serving',
                               'living in. LOL', 'in. of rain'):
                    assert render(engine, [source]) == render(baseline, [source]), (hex(dialect), tags, source, 'dictionary off')
                    checks += 1
                # Dotted abbreviation expansion follows the same switch.
                # Non-abbreviation text analysis remains independent of it.
                for source in ('Ft. Worth', 'a song ft. Drake', 'approx. 4', '5 ft. tall',
                               '"approx. 4"'):
                    assert render(engine, [source]) == render(baseline, [source]), (hex(dialect), tags, source, 'abbreviation dictionary off')
                    checks += 1
                for source, expected in (('CO2 levels', 'C O 2 levels'),
                                         ('insert a microSD card', 'insert a micro S D card')):
                    assert render(engine, [source]) == render(engine, [expected]), (hex(dialect), tags, source, 'other analysis with dictionary off')
                    checks += 1
                engine.set_parameter(DICTIONARY, 0)
                baseline.set_parameter(DICTIONARY, 0)
            # Explicit spelling, pronunciation and source guards are preserved.
            engine.set_parameter(PROCESS_TAGS, 1)
            baseline.set_parameter(PROCESS_TAGS, 1)
            for source in ('`ts2 TX SD WI-FI CO2`ts0 card', '`[.1tEst] next',
                           '`da0 TX `da1 TX card'):
                if source.startswith('`da0'):
                    assert engine._phonemes_for_probe(source) == engine._phonemes_for_probe('`da0 TX `da1 T X card')
                else:
                    assert render(engine, [source]) == render(baseline, [source]), (hex(dialect), source)
                checks += 1
            assert render(engine, [EciText('TX', segmentation_guarded=True), ' card']) == render(baseline, [EciText('TX', segmentation_guarded=True), ' card'])
            assert render(engine, ['T', EciIndex(41), 'X card']) == render(baseline, ['T', EciIndex(41), 'X card'])
            assert render(engine, ['T', EciPitch(80), 'X card']) == render(baseline, ['T', EciPitch(80), 'X card'])
            assert render(engine, ['Cal', EciIndex(43), '. into it']) == render(baseline, ['Cal', EciIndex(43), '. into it'])
            source = render(engine, [EciIndex(1), 'TX', EciIndex(2), ' card', EciIndex(3)])
            expected = render(engine, [EciIndex(1), 'T X', EciIndex(2), ' card', EciIndex(3)])
            assert source == expected, (hex(dialect), 'indices around TX')
            checks += 5
        finally:
            engine.close()
            baseline.close()

    # Representative native prose and established abbreviations in every
    # supported language should retain their previous audio and contour.
    for dialect, text in (
        (0x10000, 'Dr. Smith lives at 5 Main Street.'),
        (0x10001, 'Dr. Smith lives at 5 Main Street.'),
        (0x20000, 'Sr. García trabaja. 4 km.'),
        (0x20001, 'Sr. García trabaja. 4 km.'),
        (0x30000, 'Mme. Martin travaille. 4 km.'),
        (0x30001, 'Mme. Martin travaille. 4 km.'),
        (0x40000, 'Das sind ca. 5 km und Nr. 10.'),
        (0x50000, 'Sig. Rossi lavora. 4 km.'),
        (0x60000, '这是一个测试。'),
        (0x60001, '這是一個測試。'),
        (0x70000, 'Sr. Silva trabalha. 4 km.'),
        (0x80000, 'これはテストです。'),
        (0x90000, 'Tämä on testi. 4 km.'),
        (0xa0000, '이것은 테스트입니다.'),
        (0x120000, 'Αυτό είναι ένα τεστ.'),
        (0x130000, 'Esto ye una preba. 4 km.'),
    ):
        engine = open_engine(args.library, dialect)
        baseline = open_engine(args.baseline, dialect)
        try:
            assert render(engine, [text]) == render(baseline, [text]), (hex(dialect), text, 'native baseline')
            checks += 1
        finally:
            engine.close()
            baseline.close()

    # The Chinese native path keeps its own letter names and restores the
    # abbreviation setting afterwards. The other affected voices use theirs.
    for dialect, examples in (
        (0x60000, ('SD卡', '检查TX卡', 'SD卡和TX卡')),
        (0x60001, ('SD卡', '檢查TX卡', 'SD卡和TX卡')),
        (0xa0000, ('TX 카드',)),
        (0x120000, ('κάρτα SD', 'κάρτα TX')),
    ):
        engine = open_engine(args.library, dialect)
        baseline = open_engine(args.baseline, dialect)
        try:
            for tags in (0, 1):
                engine.set_parameter(PROCESS_TAGS, tags)
                baseline.set_parameter(PROCESS_TAGS, tags)
                for source in examples:
                    if dialect in (0x60000, 0x60001):
                        baseline.set_parameter(DICTIONARY, 1)
                        assert render(engine, [source]) == render(baseline, [source]), (hex(dialect), tags, source)
                        baseline.set_parameter(DICTIONARY, 0)
                    else:
                        expected = source.replace('SD', 'S D').replace('TX', 'T X')
                        assert render(engine, [source]) == render(engine, [expected]), (hex(dialect), tags, source)
                    checks += 1
                assert render(engine, ['WI-FI']) == render(engine, ['Wi-Fi']), (hex(dialect), tags, 'Wi-Fi')
                checks += 1
                if dialect in (0x60000, 0x60001):
                    # Preserve the Chinese tone where its parser already
                    # handles the formula correctly, and suppress the state
                    # name where an English donor run would select it.
                    assert render(engine, ['CO2浓度']) == render(baseline, ['CO2浓度'])
                    baseline.set_parameter(DICTIONARY, 1)
                    assert render(engine, ['CO2 levels']) == render(baseline, ['CO2 levels'])
                    baseline.set_parameter(DICTIONARY, 0)
                    checks += 2
        finally:
            engine.close()
            baseline.close()

    # Other languages have their own unambiguous uses of dotted forms.
    for dialect, examples in (
        (0x20000, (('aprox. 4 días', 'aproximadamente 4 días'),)),
        (0x20001, (('aprox. 4 días', 'aproximadamente 4 días'),)),
        (0x30000, (('env. 4 jours', 'environ 4 jours'), ('M. Dupont arrive', 'Monsieur Dupont arrive'),
                   ('M. Émile arrive', 'Monsieur Émile arrive'))),
        (0x30001, (('env. 4 jours', 'environ 4 jours'), ('M. Dupont arrive', 'Monsieur Dupont arrive'),
                   ('M. Émile arrive', 'Monsieur Émile arrive'))),
        (0x50000, (('ca. 4 giorni', 'circa 4 giorni'),)),
        (0x70000, (('aprox. 4 dias', 'aproximadamente 4 dias'),)),
    ):
        engine = open_engine(args.library, dialect)
        baseline = open_engine(args.baseline, dialect)
        try:
            for tags in (0, 1):
                engine.set_parameter(PROCESS_TAGS, tags)
                baseline.set_parameter(PROCESS_TAGS, tags)
                for source, expected in examples:
                    assert engine._phonemes_for_probe(source) == engine._phonemes_for_probe(expected), (hex(dialect), source, 'phones')
                    assert render(engine, [source]) == render(engine, [expected]), (hex(dialect), source, 'speech')
                    checks += 2
                engine.set_parameter(DICTIONARY, 1)
                baseline.set_parameter(DICTIONARY, 1)
                for source, _ in examples:
                    assert render(engine, [source]) == render(baseline, [source]), (hex(dialect), source, 'abbreviation dictionary off')
                    checks += 1
                engine.set_parameter(DICTIONARY, 0)
                baseline.set_parameter(DICTIONARY, 0)
        finally:
            engine.close()
            baseline.close()

    # Japanese uses its natural loanword, including when a Japanese word is
    # directly adjacent. Italian already recognizes the mixed-case spelling.
    for dialect, examples in (
        (0x50000, (('WI-FI', 'Wi-Fi'),)),
        (0x80000, (('WI-FI', 'ワイファイ'), ('Wi-Fi接続', 'ワイファイ接続'))),
    ):
        engine = open_engine(args.library, dialect)
        baseline = open_engine(args.baseline, dialect)
        try:
            for tags in (0, 1):
                engine.set_parameter(PROCESS_TAGS, tags)
                baseline.set_parameter(PROCESS_TAGS, tags)
                for source, expected in examples:
                    actual = render(engine, [source])
                    target = render(engine, [expected])
                    if dialect == 0x80000 and source == 'WI-FI':
                        # The Japanese frontend already applies a longer
                        # final silence to Latin source text. The spoken
                        # samples must still match, and the old tail must
                        # not become longer because of the correction.
                        assert actual[0].rstrip(b'\0') == target[0].rstrip(b'\0'), (hex(dialect), source, 'speech')
                        previous = render(baseline, [source])[0]
                        tail = len(actual[0]) - len(actual[0].rstrip(b'\0'))
                        old_tail = len(previous) - len(previous.rstrip(b'\0'))
                        assert tail <= old_tail + 512, (hex(dialect), source, 'final silence')
                    else:
                        assert actual == target, (hex(dialect), source)
                    checks += 1
                engine.set_parameter(DICTIONARY, 1)
                baseline.set_parameter(DICTIONARY, 1)
                for source, _ in examples:
                    assert render(engine, [source]) == render(baseline, [source]), (hex(dialect), source, 'dictionary off')
                    checks += 1
                engine.set_parameter(DICTIONARY, 0)
                baseline.set_parameter(DICTIONARY, 0)
        finally:
            engine.close()
            baseline.close()

    # Exact caller entries take precedence over each automatic rewrite.
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / 'ENUmain.dic').write_bytes(
            b'TX\t`[.1tEst]\nWI-FI\t`[.1tEst]\nCO2\t`[.1tEst]\nmicroSD\t`[.1tEst]\n')
        engine = open_engine(args.library, 0x10000)
        baseline = open_engine(args.baseline, 0x10000)
        try:
            engine.set_dictionary_path(root)
            baseline.set_dictionary_path(root)
            for source in ('TX', 'WI-FI', 'CO2', 'microSD'):
                assert 'tEst' in baseline._phonemes_for_probe(source), (source, 'dictionary fixture')
                assert render(engine, [source]) == render(baseline, [source]), (source, 'dictionary priority')
                checks += 1
        finally:
            engine.close()
            baseline.close()
    # A custom Root or Main entry must still beat the automatic expansion.
    # Include the stock Root alongside a personal Main override as well.
    for own_volume, own_value in (('Root', b'`[.1tEst]'), ('main', b'`[.1tEst]')):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            if own_volume == 'main':
                (root / 'ENURoot.dic').write_bytes(b'approx\t`[.0x.1praks]\n')
            (root / f'ENU{own_volume}.dic').write_bytes(b'approx\t' + own_value + b'\n')
            engine = open_engine(args.library, 0x10000)
            baseline = open_engine(args.baseline, 0x10000)
            try:
                engine.set_dictionary_path(root)
                baseline.set_dictionary_path(root)
                for source in ('approx. 4', '"approx. 4"'):
                    assert 'tEst' in baseline._phonemes_for_probe(source), (own_volume, source)
                    assert render(engine, [source]) == render(baseline, [source]), (own_volume, source, 'own dictionary priority')
                    checks += 1
            finally:
                engine.close()
                baseline.close()
    if args.dictionary:
        engine = open_engine(args.library, 0x10000)
        baseline = open_engine(args.baseline, 0x10000)
        try:
            engine.set_dictionary_path(args.dictionary.resolve())
            baseline.set_dictionary_path(args.dictionary.resolve())
            for source, expected in (
                ('the TX card', 'the T X card'),
                ('SD card', 'S D card'),
                ('connect to WI-FI now', 'connect to Wi-Fi now'),
                ('CO2 levels', 'C O 2 levels'),
                ('insert a microSD card', 'insert a micro S D card'),
                ('approx. 4', 'approximately 4'),
                ('Approx. 4', 'approximately 4'),
                ('"approx. 4"', '"approximately 4"'),
            ):
                assert render(engine, [source]) == render(engine, [expected]), (source, 'community dictionary')
                checks += 1
            assert render(engine, ['SD card']) == render(baseline, ['SD card']), 'community SD entry has priority'
            assert render(engine, ['approx']) == render(baseline, ['approx']), 'ordinary root word retains its pronunciation'
            checks += 1
            checks += 1
            engine.set_parameter(DICTIONARY, 1)
            baseline.set_parameter(DICTIONARY, 1)
            for source in ('approx. 4', '"approx. 4"', 'Ft. Worth', 'a song ft. Drake'):
                assert render(engine, [source]) == render(baseline, [source]), (source, 'community dictionary, abbreviation dictionary off')
                checks += 1
            # Inline dictionary controls have the same scope as the setting.
            engine.set_parameter(DICTIONARY, 0)
            engine.set_parameter(PROCESS_TAGS, 1)
            for source, expected in (
                ('`da0 approx. 4 `da1 approx. 4', '`da0 approx. 4 `da1 approximately 4'),
                ('`da0 Ft. Worth `da1 Ft. Worth', '`da0 Ft. Worth `da1 Fort Worth'),
            ):
                assert render(engine, [source]) == render(engine, [expected]), (source, 'inline abbreviation switch')
                checks += 1
            baseline.set_parameter(DICTIONARY, 0)
            baseline.set_parameter(PROCESS_TAGS, 1)
            assert render(engine, ['approx. ', EciIndex(41), '4']) == \
                   render(engine, ['approximately ', EciIndex(41), '4']), 'index before quantity'
            inside = ['appr', EciIndex(42), 'ox. 4']
            assert render(engine, inside) == render(baseline, inside), 'index inside abbreviation'
            guarded = [EciText('approx. 4', segmentation_guarded=True)]
            assert render(engine, guarded) == render(baseline, guarded), 'protected source text'
            checks += 3
        finally:
            engine.close()
            baseline.close()
    print(f'Contextual abbreviations: {checks} speech, phoneme, language, setting and index checks passed')


if __name__ == '__main__':
    main()
