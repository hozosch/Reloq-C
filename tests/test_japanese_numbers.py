"""Exercise the Japanese number reader with and without the ECI frontend."""
import argparse
from collections import Counter
from pathlib import Path
import random
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_counters import counter_rows


def cases():
    for value in range(10000):
        yield f'P{value}'
        yield f'S{value:04d}'
    for length in range(1, 32):
        for start in range(10):
            yield 'S' + ''.join(str((start+n) % 10) for n in range(length))
    # a..c: ten/hundred/thousand. d..f: man/oku/chou. g..i: suu/nan/iku.
    for digit in '0123456789abcghi':
        for unit in ('', 'a', 'b', 'c'):
            for prefix in ('T', 'J'):
                yield prefix + digit + unit
            for scale in 'def':
                for ending in ('', '1', '23', '4a5', '6b7a8', '8c9b5a2'):
                    yield 'T' + digit + unit + scale + ending
    for length in range(5, 17):
        for digit in '123456789':
            for rest in '059':
                yield 'P' + digit + rest*(length-1)
    # Exercise sparse and dense long groups, including entirely empty
    # lower units after oku or chou. Do not rely on the process RNG.
    rng = random.Random(81)
    for width in range(5, 17):
        for i in range(3000):
            alphabet = '123456789' + '0' * (10 * (i % 3))
            yield 'P' + rng.choice('123456789') + ''.join(rng.choices(alphabet, k=width-1))


def compile_probe(root, output, sanitize):
    provider = root / 'vendor/openevv61'
    jp = provider / 'rom/jajp'
    dirs = [jp, provider/'include', provider/'src']
    dirs.extend(p for p in (provider/'src').rglob('*') if p.is_dir())
    flags = ['-O1', '-no-pie', '-fsanitize=address,undefined',
             '-fno-sanitize-recover=all'] if sanitize else ['-O2']
    units = ('numread', 'dictman', 'rom_tables_jajp', 'inputchar', 'jpnutil',
             'dictsearch', 'reloq_japanese_encoding')
    subprocess.run(['cc', '-std=c11', *flags, '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    '-Wno-attributes', '-Wno-discarded-qualifiers',
                    *('-I'+str(p) for p in dirs), ROOT/'tests/japanese_number_probe.c',
                    *(jp / (name+'.c') for name in units), '-o', output], check=True)


def check_native(reference, naist, sanitize):
    samples = list(dict.fromkeys(cases()))
    numbers = ('\n'.join(samples) + '\n').encode()
    rows = list(counter_rows(naist))
    words = sorted({word for word, _, _ in rows})
    assert len(words) == 517
    keys = sorted(set(words) | {word[:i] for word in words for i in range(1, len(word))}
                  | {'試験', '％です', '一二三', 'あいう', '日本語', '数え方'})
    counters = b''.join(bytes([len(w)]) + w.encode('shift_jis') for w in keys)
    with tempfile.TemporaryDirectory() as folder:
        old, new = (Path(folder) / name for name in ('old', 'new'))
        compile_probe(reference, old, False)
        compile_probe(ROOT, new, sanitize)

        def compare(options=(), payload=b''):
            baseline, actual = [subprocess.run([exe, *options], input=payload,
                                stdout=subprocess.PIPE, check=True).stdout.splitlines()
                                for exe in (old, new)]
            if baseline != actual:
                i = next((i for i, (a, b) in enumerate(zip(baseline, actual)) if a != b),
                         min(len(baseline), len(actual)))
                label = options or samples[i:i+1]
                raise AssertionError((label, i, baseline[i:i+1], actual[i:i+1]))
            return actual

        assert len(compare(['classes'])) == 38
        readings = compare(payload=numbers)
        assert len(readings) == len(samples)
        # Independent kana checks on both implementations, including
        # gemination, voicing, short digits and their paired lengthening.
        from generate_japanese_naist import encode
        fixtures = {'P300': 'サンビャク', 'P600': 'ロッピャク', 'P800': 'ハッピャク',
                    'P3000': 'サンゼン', 'P8000': 'ハッセン', 'P2': 'ニ',
                    'P5': 'ゴ', 'S0025': 'ゼロゼロニーゴー', 'P10000000': 'イッセンマン'}
        sounds = encode(fixtures.values())
        output = dict(zip(samples, readings, strict=True))
        for key, kana in fixtures.items():
            assert output[key].split(b':')[-1] == sounds[kana].hex().encode(), key
        joined = compare(['counters'], counters)
        counts = Counter(line.split()[0] for line in joined)
        classes = {int(line.split()[1]) for line in joined if line.startswith(b'class ')}
        assert classes == set(range(1, 520)) and counts[b'matches'] == len(keys)
        combinations = len(joined) - counts[b'class'] - counts[b'matches']
        assert combinations == 519*25, combinations
    print(f'65536 byte pairs, {len(samples)} number readings, {len(keys)} counter keys, '
          f'{combinations} joins with accent and source positions agree')


def check_audio(release, candidate):
    from test_japanese_width_integration import EciIndex, engine, render
    from _reloq_eci_direct import NUMBER_READING
    from contextlib import ExitStack
    phrases = (
        '0 1 2 3 4 5 6 7 8 9', '０１２３４５６７８９', '〇一二三四五六七八九',
        '1', '2', '3', '4', '5', '7', '8', '10', '13', '25', '53', '61', '88',
        '99', '100', '300', '600', '800', '1000', '3000', '8000', '9999',
        '10000', '10000000', '100000000', '1000000000000', '1234567890123456',
        '１億２千３百４５万６千７百８９円', '三百六十八', '八千三百円', '一兆円',
        '何百人', '数千万', '幾千', '0.5', '1.8', '2.5', '5.01', '8.12', '10.05',
        '3.14159265', '１２．５', '1/3', '３／４', '1,234,567', '４、５人',
        '１０～２０分', '０９０－１２３４－５６７８', '0102030405060708', '0025',
        '一人', '二人', '三人', '1本', '3本', '6本', '8本', '10本', '何本',
        '１匹', '３匹', '６匹', '１冊', '８冊', '１個', '６個', '１杯', '３杯',
        '４時', '７時', '９時', '１分', '３分', '６分', '８分', '１０分', '１日',
        '２０日', '１か月余り', '２カ国語', '3年生まれ', '３度目', '２着', '５階建',
        '２０２６年１２月２２日', '２０度', '１５％', '５キロワット時', '１００円安',
        '１ｋΩ', '１ウォン', '２フィート', '３呎', '２平方米', '５００キログラム',
    )
    checks = 0
    with ExitStack() as stack:
        engines = []
        for file in (release, candidate):
            core = engine(file)
            stack.callback(core.close)
            engines.append(core)
        for mode in range(3):
            for core in engines:
                core.set_parameter(NUMBER_READING, mode)
            for text in phrases:
                parts = [EciIndex(1), text, EciIndex(2), 'です。', EciIndex(3)]
                a, b = [render(core, parts) for core in engines]
                if (a != b or not a[0] or [i for i, _ in a[1]] != [1, 2, 3]
                        or a[1][0][1] or a[1][1][1] <= 0 or a[1][-1][1] != len(a[0])):
                    raise AssertionError((mode, text, len(a[0]), len(b[0]), a[1], b[1]))
                checks += 1
    print(f'{checks} byte-identical Japanese audio and ECI index comparisons in 3 modes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference-source', 'naist', 'release', 'candidate'):
        parser.add_argument('--' + name, type=Path)
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    if (bool(args.reference_source) != bool(args.naist) or bool(args.release) != bool(args.candidate)
            or not (args.reference_source or args.release) or (args.sanitize and not args.reference_source)):
        parser.error('Supply --reference-source and --naist, and/or --release and --candidate')
    if args.reference_source:
        check_native(args.reference_source, args.naist, args.sanitize)
    if args.release:
        check_audio(args.release, args.candidate)
