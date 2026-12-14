"""Check a few important abbreviation cases with the bundled community data."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from _reloq_dictionaries import validate_snapshot
from _reloq_dictionary_manager import _mark_verified_community
from _reloq_eci_direct import DirectEciEngine
from test_eci_german_clock_native import render


STATES = set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO '
             'MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path, required=True)
    args = parser.parse_args()
    snapshot = validate_snapshot(args.dictionary)
    assert snapshot['repository'].lower() == 'eigencrow/ibmttsdictionaries'
    state_bytes = {code.encode('ascii') for code in STATES}
    with TemporaryDirectory(prefix='reloq-community-smoke-') as temporary:
        root = Path(temporary)
        community = root / 'community'
        shutil.copytree(args.dictionary, community)
        _mark_verified_community(community)
        stripped = root / 'without-state-entries'
        stripped.mkdir()
        for path in args.dictionary.glob('*.dic'):
            data = path.read_bytes()
            if path.name.startswith('ENU'):
                data = b''.join(line for line in data.splitlines(keepends=True)
                                if line.partition(b'\t')[0] not in state_bytes)
            (stripped / path.name).write_bytes(data)
        engine = DirectEciEngine(args.library.resolve(), dialect=0x10000,
                                 encoding='utf8', native_voice=True)
        reference = DirectEciEngine(args.library.resolve(), dialect=0x10000,
                                    encoding='utf8', native_voice=True)
        try:
            engine.set_dictionary_path(community)
            reference.set_dictionary_path(stripped)
            for text in ('Boston, MA', '"Boston, MA"', 'the TX card', 'SD card'):
                assert render(engine, [text]) == render(reference, [text]), text
            for source, expected in (
                ('approx. 4', 'approximately 4'),
                ('"approx. 4"', '"approximately 4"'),
                ('connect to WI-FI now', 'connect to Wi-Fi now'),
            ):
                assert render(engine, [source]) == render(engine, [expected]), source
        finally:
            engine.close()
            reference.close()
    print(f'Community snapshot {snapshot["commit"]}: 7 targeted native checks passed')


if __name__ == '__main__':
    main()
