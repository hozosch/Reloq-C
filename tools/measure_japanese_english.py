#!/usr/bin/env python3
"""Measure inherited English exceptions in isolation from dictionary lookup.

Only builds temporary probes. Each experiment masks one exception group
or all three. --rank additionally masks each record in isolation.
No generated pronunciation is saved as replacement data.
"""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / 'vendor/openevv61'
JP = PROVIDER / 'rom/jajp'
GROUPS = ('suffix', 'end', 'context')
CMU_SHA256 = '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'


def build(folder, sources):
    dirs = [folder, JP, PROVIDER / 'include', PROVIDER / 'src']
    dirs.extend(p for p in (PROVIDER / 'src').rglob('*') if p.is_dir())
    exe = folder / 'readings'
    subprocess.run(['cc', '-std=c11', '-O2', '-Wno-attributes', '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    *('-I'+str(d) for d in dirs), *sources, JP / 'reloq_japanese_encoding.c',
                    JP / 'dictman.c', JP / 'rom_tables_jajp.c', '-o', exe], check=True)
    return exe


def rank(folder, words):
    # The temporary probe includes dictsearch.c so it can mask static records.
    name = 'legacy_english_context.inc'
    text = (JP / name).read_text(encoding='ascii')
    (folder / name).write_text(text.replace('static const struct jp_context',
                                            'static struct jp_context'), encoding='ascii')
    exe = build(folder, [ROOT / 'tools/japanese_english_impact.c'])
    data = b'\n'.join(words) + b'\n'
    rows = subprocess.run([exe, str(len(words))], input=data, stdout=subprocess.PIPE,
                          check=True).stdout.decode('ascii').splitlines()
    if len(rows) != len(re.findall(r'^\s*\{"', text, re.M)):
        raise ValueError('Incomplete exception ranking')
    print('changed stress_only group key')
    for row in sorted(rows, key=lambda x: -int(x.split()[0])):
        print(row)


def probe(folder, words, disabled):
    exceptions = 'legacy_english_context.inc'
    text = (JP / exceptions).read_text(encoding='ascii')
    for group in disabled:
        # A nonalphabetic key cannot match a letter, initial guard or boundary.
        # Keep a nonempty array so the probe can use standard C.
        key = '!~#' if group == 'suffix' else '~'
        pattern = rf'(jp_{group}_exceptions\[\] = \{{\n).*?(\n\}};)'
        text, changes = re.subn(pattern, rf'\g<1>    {{"{key}", "", "", 0, 0}},\g<2>',
                                text, flags=re.S)
        if changes != 1:
            raise ValueError(f'Cannot isolate {group} exceptions')
    (folder / exceptions).write_text(text, encoding='ascii')
    exe = build(folder, [ROOT / 'tests/japanese_roman_probe.c', folder / 'dictsearch.c'])
    data = b'\n'.join(words) + b'\n'
    values = subprocess.run([exe], input=data, stdout=subprocess.PIPE, check=True).stdout.splitlines()
    if len(values) != len(words):
        raise ValueError('Incomplete spelling probe')
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cmudict', type=Path)
    parser.add_argument('--rank', action='store_true', help='also measure individual records')
    args = parser.parse_args()
    data = args.cmudict.read_bytes()
    if hashlib.sha256(data).hexdigest() != CMU_SHA256:
        parser.error('Use the CMUdict revision pinned in japanese-release-encoding.yml')
    words = sorted(set(re.findall(rb'^([a-z]{2,17}) ', data, re.M)))
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        for file in ('dictsearch.c', 'reloq_japanese_english.h'):
            shutil.copyfile(JP / file, folder / file)
        baseline = probe(folder, words, ())
        print(f'{len(words)} isolated spellings')
        for label in (*GROUPS, 'all'):
            values = probe(folder, words, GROUPS if label == 'all' else (label,))
            changed = stress_only = 0
            for a, b in zip(baseline, values):
                if a == b:
                    continue
                changed += 1
                left, right = a.split(), b.split()
                if (left[0] == right[0] == b'0' and left[1] == right[1]
                        and left[3:] == right[3:]):
                    stress_only += 1
            print(f'{label} disabled, {changed} differences including {stress_only} in stress only')
        if args.rank:
            rank(folder, words)


if __name__ == '__main__':
    main()
