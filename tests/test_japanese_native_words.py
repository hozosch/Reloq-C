"""Verify every native Japanese spelling, ordered reading and source link."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_naist import JP, ROWS, source_rows
from migrate_japanese_words import original, LONG


def check(reference, naist, sanitize):
    groups, words = original(reference)
    selected = set(map(int, ROWS.read_text().split()))
    sources = source_rows(naist, selected=selected)
    assert len(sources) == len(selected) == 61466
    pairs = set(sources.values())
    assert len(pairs) == len(sources)
    payload = bytearray()
    expected = bytearray()
    # Keep the actual byte path. Encoding the Unicode key back through
    # CP932 would collapse IBM extension code points onto NEC aliases.
    probes = {raw: surface for nodes in groups.values() for _, _, surface, raw in nodes}
    aliases = {s.encode('cp932') for raw, s in probes.items() if s.encode('cp932') != raw}
    probes.update((key, '') for key in aliases if key not in probes)
    for code in range(65536):
        probes.setdefault(code.to_bytes(2, 'big'), '')
    for text in list(probes):
        if len(text) < 20:
            probes.setdefault(text + b'\xff\xff', '')
    matches = total = 0
    used = set()
    for text, surface in probes.items():
        payload.append(len(text)//2)
        payload.extend(text)
        for attributes, value in words.get(surface, ()):
            source = (surface, value) in pairs
            if source:
                used.add((surface, value))
            length = len(value)-1
            if length > 15:
                assert LONG[surface] == length
            expected.extend((length, source, value[0]))
            expected.extend(attributes)
            expected.extend(value[1:])
            total += 1
            matches += source
        expected.append(0)
    assert len(words) == 128587 and total == 136733 and matches == 62423
    assert used == pairs
    provider = JP.parents[1]
    dirs = [JP, provider/'include', provider/'src']
    dirs.extend(p for p in (provider/'src').rglob('*') if p.is_dir())
    with tempfile.TemporaryDirectory() as folder:
        binary = Path(folder) / 'probe'
        flags = ['-O1', '-no-pie', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=all'] if sanitize else ['-O2']
        subprocess.run(['cc', '-std=c11', *flags, '-fno-strict-aliasing',
                        '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                        '-Wno-attributes', *('-I'+str(p) for p in dirs),
                        ROOT/'tests/japanese_native_probe.c', '-o', binary], check=True)
        result = subprocess.run([binary], input=payload, stdout=subprocess.PIPE, check=True)
    if result.stdout != expected:
        first = next((i for i, (a, b) in enumerate(zip(result.stdout, expected)) if a != b),
                     min(len(result.stdout), len(expected)))
        raise AssertionError(f'Native dictionary mismatch at output byte {first}')
    print(f'{len(words)} surfaces, {total} ordered readings, {matches} NAIST matches, '
          f'{len(probes)-len(words)} empty or missing keys verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    check(args.reference_source, args.naist, args.sanitize)
