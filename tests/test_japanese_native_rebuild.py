"""Reproduce the three native tables with only their declared inputs."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_naist import JP, POOL
from generate_japanese_extensions import OUTPUT
from generate_japanese_native import INDEX, fingerprint, rebuild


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


def clean_build(csv):
    inputs = {
        ROOT / 'tools': ('generate_japanese_native.py', 'generate_japanese_naist.py',
                         'generate_japanese_extensions.py', 'japanese_native_index.py',
                         'japanese_naist_variants.py', 'japanese_naist_accent.py',
                         'japanese_naist_components.py',
                         'japanese_naist_rows.txt', 'japanese_native_compat.txt',
                         'japanese_naist_probe.c'),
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
        print('Three Japanese tables reproduced without reference or runtime tables')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    check_format()
    clean_build(parser.parse_args().csv)
