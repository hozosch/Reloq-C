"""Cross-check Japanese phrase decisions against the 2.7.0 planner."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def build(root, binary, sanitize, reference):
    provider = root / 'vendor/openevv61'
    jp = provider / 'rom/jajp'
    dirs = [jp, provider/'include', provider/'src']
    dirs.extend(p for p in (provider/'src').rglob('*') if p.is_dir())
    flags = ['-O1', '-no-pie', '-fsanitize=address,undefined',
             '-fno-sanitize-recover=all'] if sanitize else ['-O2']
    if reference:
        flags.append('-DREFERENCE')
    subprocess.run(['cc', '-std=c11', *flags, '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    '-Wno-attributes', *('-I'+str(p) for p in dirs),
                    ROOT/'tests/japanese_phrase_probe.c', jp/'jpath.c',
                    jp/'dictman.c', jp/'intonphrase.c', jp/'rom_tables_jajp.c',
                    jp/'comppenalty.c', jp/'phrasetable.c', '-o', binary], check=True)


def check(reference, sanitize):
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as output:
        old, new = Path(folder)/'reference', Path(folder)/'candidate'
        build(reference, old, sanitize, True)
        build(ROOT, new, sanitize, False)
        subprocess.run([old], stdout=output, check=True, timeout=90)
        output.seek(0)
        subprocess.run([new], stdin=output, check=True, timeout=90)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    check(args.reference_source.resolve(), args.sanitize)
