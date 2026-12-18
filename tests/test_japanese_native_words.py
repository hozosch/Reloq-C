"""Verify every native Japanese spelling, ordered reading and source link."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_naist import JP, PLANNER_POS, annotate, selected_rows
from migrate_japanese_words import original, LONG


def check(reference, naist, sanitize):
    groups, words = original(reference)
    sources = selected_rows(naist)
    tagged = annotate(naist, sources)
    classes = {}
    for seq, (word, meta) in tagged.items():
        category = meta[0] >> 4
        if 0 < category < len(PLANNER_POS) and len(meta) <= 15:
            classes[word, meta[1:]] = PLANNER_POS[category]
    pairs = set(sources.values())
    readings = {(word, value[1:]) for word, value in pairs}
    assert len(sources) == 130103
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
    matches = retained = total = source_pos = 0
    used = set()
    for text, surface in probes.items():
        payload.append(len(text)//2)
        payload.extend(text)
        for attributes, value in words.get(surface, ()):
            key = surface, value[1:]
            source = 0
            if key in readings:
                used.add(key)
                source = 1 if (surface, value) in pairs else 2
                retained += source == 2
                if classes.get(key) == attributes[2]:
                    source_pos += 1
                    source += 2
            length = len(value)-1
            if length > 15:
                assert LONG[surface] == length
            expected.extend((length, source, value[0]))
            expected.extend(attributes)
            expected.extend(value[1:])
            total += 1
            matches += bool(source)
        expected.append(0)
    assert source_pos == 55456
    print(f'{source_pos} noun classes from NAIST')
    assert len(words) == 128587 and total == 136733 and matches == 133607
    assert used == readings and retained == 51273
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
    print(f'{len(words)} surfaces, {total} ordered readings, {matches} source matches, '
          f'{retained} retained accents, {len(probes)-len(words)} empty or missing keys verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    check(args.reference_source, args.naist, args.sanitize)
