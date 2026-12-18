"""Verify every native Japanese spelling, ordered reading and source link."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_naist import JP, Part, annotate, compose, selected_rows
from migrate_japanese_words import original, LONG
from audit_japanese_native_sources import profiles, records
from japanese_naist_accent import estimate, fold, ending_votes


def check_boundaries():
    from japanese_naist_variants import transcribe
    assert transcribe("SHIN") == "シン"
    assert transcribe("CHOU") == "チョウ"
    assert transcribe("GAKKOU") == "ガッコウ"
    assert transcribe("KYO?") is None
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
    rows = {('a',): (target, bytes([255, 4, 3, 2, 1]))}
    ending = bytes([9, 3, 2, 1])
    votes = [(w, ending, 2) for w in peers]
    assert ending_votes(rows, votes) == {('a',): 2}
    assert not ending_votes(rows, votes[:-1] + [(target, ending, 1), votes[0]])
    assert not ending_votes(rows, votes + [(peers[0], ending, 1)])
    assert not ending_votes(rows, [(w, s, i % 2) for i, (w, s, _) in enumerate(votes)])
    assert not ending_votes(rows, [(w, s[1:], a) for w, s, a in votes])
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
    tables = profiles()
    expected_sources = set(tagged.values())
    pairs = set(sources.values())
    readings = {(word, value[1:]) for word, value in pairs}
    assert set(links) == set(words)
    assert len(sources) == 131871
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
    matches = retained = total = source_pos = complete = 0
    used = set()
    masks = set()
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
                n, index, override, mask = link
                profile = tables[n, index]
                assert (surface, profile) in expected_sources
                assert profile[4:] == value[1:]
                assert override == (None if profile[3] == value[0] else value[0])
                # Check all three fields independently against the actual
                # selected source row, including readings with a pitch override.
                expected_mask = sum(1 << i for i in range(3) if profile[i] == attributes[i])
                assert mask == expected_mask
                masks.add(mask)
                source_pos += bool(mask & 4)
                complete += mask == 7 and source == 1
                source += 4 * mask
            else:
                assert link is None
            length = len(value)-1
            if length > 15:
                assert LONG[surface] == length and link is not None
            expected.extend((length, source, value[0]))
            expected.extend(attributes)
            expected.extend(value[1:])
            total += 1
            matches += bool(source)
        expected.append(0)
    assert masks == set(range(8))
    assert source_pos == 105526 and complete == 18136
    print(f'{source_pos} generated word classes')
    assert len(words) == 128587 and total == 136733 and matches == 135401
    assert used == readings and retained == 24936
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
