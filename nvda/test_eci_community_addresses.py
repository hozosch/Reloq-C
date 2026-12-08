"""Community dictionary provenance and native US address/ZIP handling."""
import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from _reloq_dictionary_manager import DictionarySource, merge_sources, _mark_verified_community
from _reloq_dictionaries import _blob, validate_snapshot
from _reloq_eci_direct import (DICTIONARY, PAUSE_MODE, PROCESS_TAGS,
                               DirectEciEngine, EciIndex, EciText)
from test_eci_german_clock_native import render


STATES = set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO '
             'MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split())
ADDRESSES = ('Anchorage, AK 99501', 'New Orleans, LA 70112', 'Boston, MA 02108',
             'Pittsburgh, PA 15219', 'Sacramento, CA 95814', 'Sioux City, IA 51101',
             'Reno, NV 89501', 'Sioux Falls, SD 57104', 'Boston, MA', 'living in CA.')
ENCLOSURES = (('', ''), ('"', '"'), ('„', '“'), ('“', '”'), ('«', '»'), ('«\u00a0', '\u00a0»'))


def open_engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x10000, encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--previous', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path, required=True)
    args = parser.parse_args()
    checks = 0
    state_bytes = {code.encode('ascii') for code in STATES}
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        community = root / 'verified-community'
        shutil.copytree(args.dictionary, community)
        validate_snapshot(community)
        _mark_verified_community(community)
        stripped = root / 'without-state-entries'
        stripped.mkdir()
        # An independent native reference with the same community dictionary,
        # except that its state-code entries are absent. Keep word and ZIP
        # processing in the original native provider, without spelling out
        # synthetic state names or digits in the implementation.
        for path in args.dictionary.iterdir():
            if not path.name.endswith('.dic'):
                continue
            data = path.read_bytes()
            if path.name.startswith('ENU'):
                lines = [line for line in data.splitlines(keepends=True)
                         if line.partition(b'\t')[0] not in state_bytes]
                data = b''.join(lines)
            (stripped / path.name).write_bytes(data)

        engine, reference, previous = (open_engine(p) for p in (args.library, args.library, args.previous))
        try:
            engine.set_dictionary_path(community)
            reference.set_dictionary_path(stripped)
            previous.set_dictionary_path(community)
            for tags in (0, 1):
                for e in (engine, reference, previous): e.set_parameter(PROCESS_TAGS, tags)
                for mode in (0, 1, 2):
                    engine.set_parameter(PAUSE_MODE, mode)
                    reference.set_parameter(PAUSE_MODE, mode)
                    for opening, closing in ENCLOSURES:
                        for address in ADDRESSES:
                            text = opening + address + closing
                            assert engine._phonemes_for_probe(text) == reference._phonemes_for_probe(text), (tags, mode, text, 'phonemes')
                            assert render(engine, [text]) == render(reference, [text]), (tags, mode, text, 'speech')
                            checks += 2
                for e in (engine, reference, previous): e.set_parameter(PAUSE_MODE, 0)
                for text in ('MA', 'CA', 'IA', 'SD', 'the MA card', 'the CA card',
                             'MA near Boston', 'Please note, MA card please', 'TX', 'WI', 'GA'):
                    # The 2.4.0 release incorrectly expanded TX/WI/GA here.
                    # Compare these with the same current engine using the
                    # independent dictionary with state entries removed.
                    expected = reference if text in ('TX', 'WI', 'GA') else previous
                    assert render(engine, [text]) == render(expected, [text]), (tags, text, 'non-address')
                    checks += 1
                engine.set_parameter(DICTIONARY, 1)
                previous.set_parameter(DICTIONARY, 1)
                for text in ADDRESSES[:8]:
                    assert render(engine, [text]) == render(previous, [text]), (tags, text, 'abbreviation dictionary off')
                    checks += 1
                engine.set_parameter(DICTIONARY, 0)
                previous.set_parameter(DICTIONARY, 0)

            engine.set_parameter(PROCESS_TAGS, 1)
            previous.set_parameter(PROCESS_TAGS, 1)
            reference.set_parameter(PROCESS_TAGS, 1)
            for text in ('`da0 Boston, MA 02108', '`ts2 Boston, MA 02108 `ts0'):
                assert render(engine, [text]) == render(previous, [text]), (text, 'explicit controls')
                checks += 1
            assert render(engine, ['`da1 Boston, MA 02108']) == render(reference, ['`da1 Boston, MA 02108'])
            checks += 1
            for source, expected in (
                ('quote Boston, MA quote', 'quote Boston, Massachusetts quote'),
                ('double low quote Sacramento, CA left quote', 'double low quote Sacramento, California left quote'),
                ('quote MA quote', 'quote M A quote'),
            ):
                assert render(engine, [source]) == render(engine, [expected]), (source, 'spoken quotation')
                checks += 1
            guarded = [EciText('Boston, MA 02108', segmentation_guarded=True)]
            assert render(engine, guarded) == render(previous, guarded), 'protected text'
            inside = ['Boston, M', EciIndex(41), 'A 02108']
            assert render(engine, inside) == render(previous, inside), 'index inside state'
            boundary = ['Boston, ', EciIndex(42), 'MA 02108', EciIndex(43)]
            assert render(engine, boundary) == render(reference, boundary), 'indices around state'
            checks += 3

            # One phrase can use the same code as an acronym and as a state.
            phones = engine._phonemes_for_probe('MA card, Boston, MA 02108, MA card')
            native_state = reference._phonemes_for_probe('Boston, MA 02108')
            assert '[.2mA.0sx.1Cu.0sXts]' in phones, (phones, native_state)
            assert phones.count('[.1Em]') >= 2 and phones.count('[.1e]') >= 2, phones
            checks += 1
        finally:
            engine.close(); reference.close(); previous.close()

        # A future community snapshot might contain an entry that expands a
        # state code even outside an address. The contextual abbreviation
        # rule must still spell it, while explicit personal entries win.
        conflict = root / 'conflicting-community'
        shutil.copytree(args.dictionary, conflict)
        manifest_path = conflict / 'manifest.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf8'))
        for name in ('ENUmain.dic', 'ENUabbr.dic'):
            path = conflict / name
            data = b''.join(line for line in path.read_bytes().splitlines(keepends=True)
                            if line.partition(b'\t')[0] not in (b'TX', b'GA', b'SD'))
            if name == 'ENUmain.dic':
                data += b'\nTX\tTexas\nGA\tGeorgia\nSD\tSouth Dakota\n'
            path.write_bytes(data)
            manifest['files'][name] = {'size': len(data), 'sha': _blob(data)}
        manifest_path.write_text(json.dumps(manifest), encoding='utf8')
        validate_snapshot(conflict)
        _mark_verified_community(conflict)
        engine, reference, previous = (open_engine(p) for p in (args.library, args.library, args.previous))
        try:
            engine.set_dictionary_path(conflict); reference.set_dictionary_path(stripped)
            previous.set_dictionary_path(conflict)
            for tags in (0, 1):
                for e in (engine, reference, previous): e.set_parameter(PROCESS_TAGS, tags)
                for text in ('TX', 'GA', 'SD', 'the TX card', 'the GA card', 'the SD card',
                             '"TX"', '„GA“', 'TX, Austin, TX 78701, TX'):
                    assert engine._phonemes_for_probe(text) == reference._phonemes_for_probe(text), (tags, text, 'community must not override spelling')
                    assert render(engine, [text]) == render(reference, [text]), (tags, text, 'community must not override spelling')
                    checks += 2
                for e in (engine, previous): e.set_parameter(DICTIONARY, 1)
                for text in ('TX', 'the TX card', 'Austin, TX 78701'):
                    assert render(engine, [text]) == render(previous, [text]), (tags, text, 'abbreviation dictionary off')
                    checks += 1
                for e in (engine, previous): e.set_parameter(DICTIONARY, 0)
        finally:
            engine.close(); reference.close(); previous.close()

        for value in (b'Texas', b'`[.1tEst]'):
            own = root / 'personal-state.dic'
            own.write_bytes(b'TX\t' + value + b'\n')
            source = DictionarySource(str(own), 0x10000, 0)
            merged, _ = merge_sources(conflict, [source], root / 'cache')
            engine, previous = open_engine(args.library), open_engine(args.previous)
            try:
                engine.set_dictionary_path(merged); previous.set_dictionary_path(merged)
                for text in ('TX', 'the TX card', '"TX"', 'Austin, TX 78701'):
                    assert render(engine, [text]) == render(previous, [text]), (value, text, 'personal state override')
                    checks += 1
            finally:
                engine.close(); previous.close()

        # Identical bytes can have different ownership. In particular a
        # personal entry matching the community spelling remains personal.
        for index, value in enumerate((b'em ay', b'`[.1tEst]')):
            own = root / 'personal.dic'
            own.write_bytes(b'MA\t' + value + b'\n')
            source = DictionarySource(str(own), 0x10000, 0)
            merged, _ = merge_sources(args.dictionary.resolve(), [source], root / 'cache')
            own_reference = root / f'personal-reference-{index}'
            shutil.copytree(stripped, own_reference)
            with (own_reference / 'ENUmain.dic').open('ab') as output:
                output.write(b'\nMA\t' + value + b'\n')
            engine, personal, reference = (open_engine(args.library) for _ in range(3))
            try:
                engine.set_dictionary_path(merged); personal.set_dictionary_path(own_reference)
                reference.set_dictionary_path(stripped)
                for text in ('Boston, MA 02108', '"Boston, MA 02108"', '"Boston, MA"',
                             '„Boston, MA“', "'Boston, MA'", '«Boston, MA»',
                             'quote Boston, MA quote', 'MA card'):
                    assert render(engine, [text]) == render(personal, [text]), (value, text, 'personal override')
                    checks += 1
                # The unrelated community CA entry still yields to an address.
                # Compare with an independent dictionary without state keys;
                # the previous release may already contain the same fix.
                assert engine._phonemes_for_probe('Sacramento, CA 95814') == reference._phonemes_for_probe('Sacramento, CA 95814')
                checks += 1
            finally:
                engine.close(); personal.close(); reference.close()

        # Raw caller-supplied ECI dictionaries are personal, even if the
        # content happens to equal a community spelling.
        own = root / 'own-only'; own.mkdir(); (own / 'ENUmain.dic').write_bytes(b'MA\tem ay\n')
        engine, previous = open_engine(args.library), open_engine(args.previous)
        try:
            engine.set_dictionary_path(own); previous.set_dictionary_path(own)
            assert render(engine, ['Boston, MA 02108']) == render(previous, ['Boston, MA 02108'])
            checks += 1
        finally:
            engine.close(); previous.close()
        unmarked = root / 'unmarked-snapshot'
        shutil.copytree(args.dictionary, unmarked)
        (unmarked/'.reloq-context-origin').unlink(missing_ok=True)
        engine, previous = open_engine(args.library), open_engine(args.previous)
        try:
            engine.set_dictionary_path(unmarked); previous.set_dictionary_path(unmarked)
            assert render(engine, ['Boston, MA 02108']) == render(previous, ['Boston, MA 02108']), 'unverified directory stays personal'
            checks += 1
        finally:
            engine.close(); previous.close()
    print(f'Community addresses: {checks} native dictionary, ZIP, enclosure, control and source-index comparisons passed')


if __name__ == '__main__':
    main()
