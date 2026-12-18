"""Verify every native Japanese spelling, ordered reading and source link."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_naist import JP, PLANNER_POS, Part, annotate, compose, selected_rows
from migrate_japanese_words import original, LONG
from audit_japanese_native_sources import records
from japanese_naist_accent import estimate, fold


def check_boundaries():
    # 々 must refer to the preceding kanji. A contracted final mora
    # requires the actual next onset after the change from h to p.
    parts = {'1': Part('人', b'\x08', 0, '*'), '2': Part('力', b'\x01', 0, '*'),
             '3q': Part('一', bytes([253]), 0, '*'), '4': Part('杯', bytes([72]), 0, '*')}
    assert compose(('1', 'd1'), parts)[0] == '人々'
    assert compose(('3q', '4:p'), parts)[1][1:] == bytes([253, 56])
    for seq in [('d1',), ('1', 'd2'), ('3q', '4'), ('1', '4:p'), ('1:',)]:
        try:
            compose(seq, parts)
        except ValueError:
            continue
        raise AssertionError(f'Unexpected boundary accepted in {seq}')


def check_estimator():
    # A spelling and all its homographs must not vote on their own accent.
    target = '日本語'
    peers = [chr(i) + '本語' for i in range(0x4e00, 0x4e40)
             if fold(chr(i) + '本語') != fold(target)][:8]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'votes.csv'
        for n in (7, 8):
            with path.open('w', encoding='utf8', newline='') as stream:
                writer = csv.writer(stream)
                for word in [target, *peers[:n], peers[0]]:
                    writer.writerow([word] + [''] * 12 + ['1/4' if word == target else '2/4'])
            result = estimate(path, {(target, 4)})
            assert result == ({} if n == 7 else {(target, 4): 2})


def check(reference, naist, sanitize):
    check_boundaries()
    check_estimator()
    groups, words = original(reference)
    # Decode the prefix flags separately from C. The expected planner
    # bytes below always come from the reference, including ambiguous POS.
    links = {}
    for word, link in records():
        links.setdefault(word, []).append(link)
    sources = selected_rows(naist)
    tagged = annotate(naist, sources)
    classes = {}
    exact = {}
    for seq, (word, meta) in tagged.items():
        category = meta[0] >> 4
        if 0 < category < len(PLANNER_POS) and len(meta) <= 15:
            pos = PLANNER_POS[category]
        else:
            pos = None
        # The same morae may have different classes at different accents.
        exact.setdefault(sources[seq], set()).add(pos)
        classes.setdefault((word, meta[1:]), set()).add(pos)
    pairs = set(sources.values())
    readings = {(word, value[1:]) for word, value in pairs}
    assert len(sources) == 131083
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
    matches = retained = total = source_pos = defaults = 0
    used = set()
    for text, surface in probes.items():
        payload.append(len(text)//2)
        payload.extend(text)
        assert len(links.get(surface, ())) == len(words.get(surface, ()))
        for (attributes, value), link in zip(words.get(surface, ()), links.get(surface, ())):
            key = surface, value[1:]
            source = 0
            if key in readings:
                used.add(key)
                source = 1 if (surface, value) in pairs else 2
                retained += source == 2
                assert link is not None
                options = exact[surface, value] if source == 1 else classes[key]
                assert link[3] in {pos == attributes[2] for pos in options}
                if link[3]:
                    source_pos += 1
                    source += 2
                    if source == 3 and attributes[:2] == bytes(2):
                        source += 4
                        defaults += 1
            else:
                assert link is None
            length = len(value)-1
            if length > 15:
                assert LONG[surface] == length
            expected.extend((length, source, value[0]))
            expected.extend(attributes)
            expected.extend(value[1:])
            total += 1
            matches += bool(source)
        expected.append(0)
    assert source_pos == 90117 and defaults == 12631
    print(f'{source_pos} generated word classes')
    assert len(words) == 128587 and total == 136733 and matches == 134608
    assert used == readings and retained == 28539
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
