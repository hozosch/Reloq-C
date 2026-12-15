"""Compare Japanese spelling and sound conversion against the pinned release."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import random
import re
import string
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def generated():
    alphabet = string.ascii_lowercase
    for length in (2, 3):
        for letters in product(alphabet, repeat=length):
            yield ''.join(letters)
    rng = random.Random(81)
    for i in range(110000):
        word = ''.join(rng.choices(alphabet, k=rng.randint(4, 17)))
        yield (word, word.capitalize(), word.upper())[i % 3]
    for v, prefix, c, d, end in product(
            'aoieuy', ('', 'ba', 'tor', 'anal'), 'bcdfghjklmnprstvwxyz',
            ('', 'y', 'w', 'h', 's', 't', 'c', 'z'),
            ('', 's', 'ly', 'ing', 'ation', 'ed', 'er')):
        yield prefix + c + d + v + end


def build(root, binary, release):
    provider = root / 'vendor/openevv61'
    jp = provider / 'rom/jajp'
    dirs = [jp, provider / 'include', provider / 'src']
    dirs.extend(p for p in (provider / 'src').rglob('*') if p.is_dir())
    files = ['dictsearch.c', 'dictman.c', 'rom_tables_jajp.c']
    if not release:
        files.append('reloq_japanese_encoding.c')
    subprocess.run(['cc', '-std=c11', '-O2', '-Wno-attributes', '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    *(['-DRELEASE_PROBE'] if release else []),
                    *('-I'+str(d) for d in dirs), str(ROOT / 'tests/japanese_roman_probe.c'),
                    *(str(jp / f) for f in files), '-o', str(binary)], check=True)


def check(before, after, words):
    payload = b'\n'.join(words) + b'\n'

    def readings(binary):
        return subprocess.run([binary], input=payload, stdout=subprocess.PIPE,
                              check=True).stdout.splitlines()
    a, b = readings(before), readings(after)
    assert len(a) == len(b) == len(words)
    for word, expected, actual in zip(words, a, b):
        if expected != actual:
            raise AssertionError((word, expected, actual))
    print(f'{len(words)} identical conversion results including status, morae and accent')


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--cmudict', type=Path, required=True)
    args = parser.parse_args()
    words = sorted(set(re.findall(rb'^([a-z]{2,17}) ', args.cmudict.read_bytes(), re.M)))
    assert len(words) == 117432
    with tempfile.TemporaryDirectory() as tmp:
        before, after = Path(tmp) / 'before', Path(tmp) / 'after'
        build(args.reference, before, True)
        build(ROOT, after, False)
        check(before, after, words)
        check(before, after, [s.encode('ascii') for s in generated()])
