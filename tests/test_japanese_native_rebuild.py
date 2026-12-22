"""Reproduce the native and number tables with only their declared inputs."""
import argparse
import csv
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_naist import JP, POOL
from generate_japanese_extensions import OUTPUT
from generate_japanese_native import INDEX, fingerprint, rebuild, source_orders


def check_format():
    a = bytes([0, 0, 126, 2, 71, 72])
    b = bytes([0, 0, 0, 255, 81])
    c = bytes([0, 0, 1, 0, 24])
    rows = {('a',): ('名', a), ('b',): ('名', b), ('c',): ('人', c)}
    ids = {a: b'\x00\x01', b: b'\x00\x02', c: b'\x00\x03'}

    def decode(body):
        return rebuild(rows, ids, fingerprint(rows, body) + '\n' + body)

    group = '2/------01 !0000010048 1\n'
    records = decode(group)
    assert records['人'] == bytes.fromhex('170003')
    assert records['名'] == bytes.fromhex('17ef0002 010000000148 270001')
    assert decode('@20------ 3\n' + group)['人'] == bytes.fromhex('16200003')
    for bad in ('', '1\n', '1 2\n', '1 3\n', group*2, '0\n', '4\n',
                '2/------10 1\n', '2/------01 1/ff------\n', '!0000010048\n',
                '2/------01 1/------02\n', group + '@0 3\n'):
        try:
            decode(bad)
        except ValueError:
            continue
        raise AssertionError(f'Accepted invalid Japanese data {bad!r}')
    try:
        rebuild(rows, ids, fingerprint(rows, group) + '\n' + group + '@20------ 3\n')
    except ValueError:
        return
    raise AssertionError('Accepted changed Japanese metadata')


def check_source_order():
    # The cheaper of two readings is the second row. The second spelling
    # has a tie and a derived form has no direct word cost.
    a = bytes([0, 0, 126, 2, 71, 72])
    b = bytes([0, 0, 0, 1, 81])
    ids = {a: b'\x00\x01', b: b'\x00\x02'}
    rows = {('1',): ('名', a), ('2',): ('名', b)}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'costs.csv'
        with path.open('w', encoding='utf8', newline='') as stream:
            csv.writer(stream).writerows([('名', 1, 1, 42), ('名', 1, 1, 7),
                                          ('人', 1, 1, 3), ('人', 1, 1, 3)])
        order = source_orders(path, rows)
        assert order == {'名': ('2', '1')}
        assert source_orders(path, {**rows, ('3',): ('人', a), ('4',): ('人', b)}) == order
        assert not source_orders(path, {**rows, ('1', '2'): ('名', a)})
        assert not source_orders(path, {**rows, ('2s',): ('名', a)})

        for bad in (('3',), ('5',)):
            try:
                source_orders(path, {**rows, bad: ('名', a)})
            except ValueError:
                continue
            raise AssertionError('Accepted a missing row or mismatched spelling')

    def decode(body, ranks=order):
        return rebuild(rows, ids, fingerprint(rows, body, order) + '\n' + body, ranks)['名']

    assert decode('') == bytes.fromhex('170002 270001')
    assert decode('@20------ 1\n') == bytes.fromhex('170002 26200001')
    assert decode('1 2\n') == bytes.fromhex('270001 170002')
    assert decode('2 1 2\n') == bytes.fromhex('170002 270001 170002')
    for body, ranks in (('@20------ 1\n1 2\n', order), ('@20------ 1 1\n', order),
                        ('', {'名': ('1', '2')}), ('', {})):
        try:
            decode(body, ranks)
        except ValueError:
            continue
        raise AssertionError('Accepted malformed or conflicting reading order')


def clean_build(csv):
    inputs = {
        ROOT / 'tools': ('generate_japanese_native.py', 'generate_japanese_naist.py',
                         'generate_japanese_extensions.py', 'japanese_native_index.py',
                         'japanese_naist_variants.py', 'japanese_naist_accent.py',
                         'japanese_naist_components.py',
                         'japanese_naist_rows.txt', 'japanese_native_compat.txt',
                         'generate_japanese_numbers.py', 'generate_japanese_counters.py',
                         'japanese_counter_rules.py', 'japanese_counter_accents.txt',
                         'japanese_counter_sources.txt', 'japanese_naist_probe.c'),
        ROOT / 'data/open_jtalk': ('njd_set_digit_rule_utf_8.h',),
        ROOT / 'data/unicode': ('kJapanese.txt', 'kJapaneseKun.txt', 'kJapaneseOn.txt',
                                'kTraditionalVariant.txt', 'kSimplifiedVariant.txt'),
        JP: ('reloq_japanese_mora.h', 'reloq_japanese_encoding.c',
             'reloq_japanese_encoding.h', 'reloq_jis0208.inc'),
    }
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for directory, files in inputs.items():
            dest = work / directory.relative_to(ROOT)
            dest.mkdir(parents=True)
            for name in files:
                shutil.copyfile(directory / name, dest / name)
        subprocess.run([sys.executable, '-B', '-E', 'tools/generate_japanese_native.py',
                        csv.resolve(), '--output-dir', 'out'], cwd=work, check=True)
        for name in (INDEX, POOL.name, OUTPUT.name):
            if (work / 'out' / name).read_bytes() != (JP / name).read_bytes():
                raise AssertionError(f'Unexpected rebuilt table {name}')
        for component, filename in [('numbers', 'number_stems'), ('counters', 'counters')]:
            subprocess.run([sys.executable, '-B', '-E', f'tools/generate_japanese_{component}.py',
                            csv.resolve()], cwd=work, check=True)
            file = JP / f'reloq_japanese_{filename}.inc'
            if (work / file.relative_to(ROOT)).read_bytes() != file.read_bytes():
                raise AssertionError(f'Unexpected rebuilt table {file.name}')
        print('Five Japanese tables reproduced without reference or runtime tables')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    check_format()
    check_source_order()
    clean_build(parser.parse_args().csv)
