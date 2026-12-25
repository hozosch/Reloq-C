"""Generate Japanese words without any compatibility inputs, then test real C lookups."""
import argparse
from collections import Counter
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_base import compound_split, consensus, kanji_reading, prefer, supported
from generate_japanese_extensions import extensions
from generate_japanese_naist import JP, encode


def check_consensus():
    good = bytes([0, 0, 0, 1, 23])
    rows = [(1, '音'), (2, '音')]
    a = {('1',): ('音', good)}
    assert consensus(rows, {**a, ('2',): ('音', good)}) == {'音': good}
    assert consensus(rows, a) == consensus(reversed(rows), a) == {}
    for i in range(len(good)):
        other = bytearray(good)
        other[i] += 1
        b = {**a, ('2',): ('音', bytes(other))}
        assert consensus(rows, b) == consensus(reversed(rows), b) == {}
    assert consensus(rows[:1], {('1',): ('音', b'\xff' + good[1:])}) == {}
    assert supported('学校') and supported('コーヒー') and supported('髙')
    assert all(not supported(w) for w in ('', '一'*11, 'あA', 'あ。', '𠮷', 'ｱ'))
    for entries, result in (([(10, 'a'), (8, 'b')], 'b'),
                            ([(8, 'b'), (8, None)], None),
                            ([(8, 'b'), (8, 'b')], 'b'),
                            ([(8, 'a'), (8, 'b'), (6, 'c')], 'c'),
                            ([(10, 'a'), (7, None)], None)):
        for order in (entries, reversed(entries)):
            best = {}
            for cost, key in order:
                prefer(best, '学校', cost, key)
            assert best['学校'][1] == result


def check_kanji():
    assert compound_split('カイガ', {'カ', 'カイ'}, {'ガ'}) == ('カイ', 'ガ')
    assert compound_split('カイガ', {'カ', 'カイ'}, {'ガ', 'イガ'}) is None
    assert compound_split('カイガ', {'カ'}, {'ガ'}) is None
    forms = {('カイ', 1, 2): 5, ('エ', 1, 1): 6}
    kana = dict.fromkeys(('カイ', 'エ'))
    roman = dict.fromkeys(('エ', 'カイ'))
    tied = Counter({'エ': 3, 'カイ': 3})
    for order in (tied, Counter(dict(reversed(tied.items())))):
        assert kanji_reading({}, order, kana, roman, set()) is None
        assert kanji_reading(forms, order, kana, roman, set()) == ('カイ', 1, 2)
    assert kanji_reading(forms, Counter({'エ': 3}), kana, roman, set()) == ('エ', 1, 1)
    assert kanji_reading(forms, Counter({'エ': 2}), kana, roman, set()) == ('カイ', 1, 2)


def isolated(csv, work):
    # No release checkout, active index, selected recipes, overrides, or
    # profiles are available to the generator in this directory.
    inputs = {
        ROOT / 'tools': ('generate_japanese_base.py', 'generate_japanese_naist.py',
                         'generate_japanese_native.py', 'generate_japanese_extensions.py',
                         'japanese_native_index.py', 'japanese_naist_components.py',
                         'japanese_naist_variants.py', 'japanese_naist_probe.c'),
        ROOT / 'data/unicode': ('kJapanese.txt', 'kJapaneseOn.txt'),
        JP: ('reloq_japanese_mora.h', 'reloq_japanese_encoding.c',
             'reloq_japanese_encoding.h', 'reloq_jis0208.inc'),
    }
    for source, files in inputs.items():
        dest = work / source.relative_to(ROOT)
        dest.mkdir(parents=True)
        for name in files:
            shutil.copyfile(source / name, dest / name)
    # Save the source records before any C tables are read back.
    script = """from pathlib import Path
import sys
sys.path.insert(0, 'tools')
from generate_japanese_base import build
words = build(Path(sys.argv[1]), Path('out'))
with open('words.tsv', 'w', encoding='utf-8') as stream:
    for word, group in sorted(words.items()):
        print(word, *(profile.hex() for profile in group), file=stream)
"""
    subprocess.run([sys.executable, '-B', '-I', '-c', script, csv.resolve()], cwd=work, check=True)
    words = {}
    with (work / 'words.tsv').open(encoding='utf-8') as stream:
        for line in stream:
            word, *group = line.split()
            words[word] = [bytes.fromhex(profile) for profile in group]
    return words


def lookup(folder, payload):
    provider = JP.parents[1]
    dirs = [folder, JP, provider/'include', provider/'src']
    dirs.extend(p for p in (provider/'src').rglob('*') if p.is_dir())
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / 'probe'
        subprocess.run(['cc', '-std=c11', '-O1', '-fno-strict-aliasing',
                        '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                        '-Wno-attributes', *('-I'+str(p) for p in dirs),
                        ROOT/'tests/japanese_native_probe.c', JP/'reloq_japanese_encoding.c',
                        '-o', binary], check=True)
        output = subprocess.run([binary], input=payload, stdout=subprocess.PIPE, check=True).stdout
    # The first block is the probe's separate index of geminating stems.
    return output[65536:]


def decoded(data, *, standalone=False):
    offset = 0
    while offset < len(data):
        rows = []
        while data[offset]:
            size = data[offset]
            if standalone:
                # The probe reports 1 + 4*7 when the source supplies
                # all three flags, pitch and morae in the shared pool.
                assert data[offset+1] == 29
            rows.append(data[offset+3:offset+6] + data[offset+2:offset+3]
                        + data[offset+6:offset+6+size])
            offset += size + 6
        offset += 1
        yield rows


def differences(words, data):
    """Report the first difference from the standard index for each key."""
    counts = Counter()
    for group, rows in zip(words.values(), decoded(data), strict=True):
        if not rows:
            counts['additional'] += 1
        elif len(rows) != len(group):
            counts['candidate_count'] += 1
        elif any(a[4:] != b[4:] for a, b in zip(rows, group)):
            counts['reading'] += 1
        elif any(a[3] != b[3] for a, b in zip(rows, group)):
            counts['accent'] += 1
        elif any(a[2] != b[2] for a, b in zip(rows, group)):
            counts['class'] += 1
        elif rows != group:
            counts['flags'] += 1
        else:
            counts['identical'] += 1
    return counts


def check(csv):
    check_consensus()
    check_kanji()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        words = isolated(csv, work)
        assert len(words) == 231155 and sum(map(len, words.values())) == 232846
        assert {'学校', '駅', '今日', '明日', '開', '聞', '行', 'さん'} <= words.keys()
        # The lower-cost common noun wins over a place name. An ambiguous
        # hiragana word may not swallow the particle in 今日はいい天気.
        assert words['学校'][0][2] == 0 and 'はいい' not in words
        assert words['さん'][0][:4] == bytes([0x60, 0, 119, 7])
        assert len(words['使']) == 2 and words['使'][0][2] == 8
        # A stem or personal suffix stays first. A complete noun is never
        # duplicated. Ordinary digits remain with the numeral reader.
        assert [p[2] for p in words['集']] == [8, 0]
        assert [p[2] for p in words['氏']] == [119, 0]
        assert [p[2] for p in words['駅']] == [0]
        assert not words.keys() & set('一二三四五六七八九')
        sounds = encode(['シュー', 'ユ', 'ジュー'])
        for word, reading in (('集', 'シュー'), ('兪', 'ユ'), ('十', 'ジュー')):
            assert words[word][-1] == bytes([0x18, 0, 0, 1]) + sounds[reading]
        folder = work / 'out'
        # Quoted includes in dictsearch.c must resolve to the new banks.
        shutil.copyfile(JP / 'dictsearch.c', folder / 'dictsearch.c')
        special = extensions(set(''.join(words)), expected=None)
        payload = bytearray()
        for word in words:
            payload.append(len(word))
            for c in word:
                payload.extend(special[c].to_bytes(2, 'big') if c in special else c.encode('cp932'))
        actual = decoded(lookup(folder, payload), standalone=True)
        for word, group in zip(words, actual, strict=True):
            assert group == words[word], word
        print(f'{len(words)} standalone C lookups match the direct source')
        counts = differences(words, lookup(JP, payload))
        print('First differences from the standard word index:', dict(counts))
        assert sum(counts.values()) == len(words)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    check(parser.parse_args().csv)
