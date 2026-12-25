"""Rebuild the function-word tables and compare both lookup directions."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "nvda")]
from generate_japanese_functions import OUTPUT, generate, inventory, readings
from compare_japanese_native import compare_phones, voices, indexed
from check_legacy_japanese_numbers_absent import present

BLOCKS = (
    (6728, '16d25b764ebb83381982a160695bc2c5aa03d0d6413db181e349af253bc02b93'),
    (6504, '5156820f99440d4c5c432dc3a3f3075a2e548a3fbb48f68887725cd5d73ebba7'),
)


def binaries(library, expected):
    image = library.read_bytes()
    if not image.startswith((b'MZ', b'\x7fELF')):
        raise ValueError('Expected a native Windows or Linux library')
    for size, digest in BLOCKS:
        if present(image, '0000000bffff', size, digest) != expected:
            raise AssertionError((library, size, expected))


def compile_probe(root, output, sanitize=False):
    provider = root / 'vendor/openevv61'
    jp = provider / 'rom/jajp'
    dirs = [jp, provider/'include', provider/'src']
    dirs.extend(p for p in (provider/'src').rglob('*') if p.is_dir())
    flags = ['-O1', '-no-pie', '-fsanitize=address,undefined',
             '-fno-sanitize-recover=all'] if sanitize else ['-O2']
    units = ('dictman', 'rom_tables_jajp', 'inputchar', 'jpnutil',
             'dictsearch', 'reloq_japanese_encoding')
    subprocess.run(['cc', '-std=c11', *flags, '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    '-Wno-attributes', '-Wno-discarded-qualifiers',
                    *('-I'+str(p) for p in dirs), ROOT / "tests/japanese_function_probe.c",
                    *(jp / (name+'.c') for name in units), '-o', output], check=True)


def queries(words):
    for word in words:
        yield 'P', -1, 1, 3, word
        for mode in 'RFS':
            text = word[::-1] if mode == 'R' else word
            # Full context, no context and every single grammar bit.
            for bit in range(-2, 112):
                yield mode, bit, 1, 0, text
            for suffix in ('っ', 'ゃ', 'ゅ', 'ょ', 'ん', '雨', 'ー', 'ーー', 'です'):
                yield mode, -1, 0, 3, text + suffix
            if mode != 'R':
                for i in range(1, len(text)):
                    yield mode, -1, 2, 0, text[:i] + 'ー' + text[i:]
    for text in ('ヰ', '零', '日本語', '新語', 'ー', 'っ', '一', '龠', '未知'):
        for mode in 'RFS':
            yield mode, -1, 1, 0, text


def lookup(probe, cases):
    data = ''.join(f"{m} {bit} {at} {slot} {text.encode('cp932').hex()}\n"
                   for m, bit, at, slot, text in cases)
    return subprocess.run([probe], text=True, input=data, stdout=subprocess.PIPE,
                          check=True).stdout.splitlines()


def check_native(reference, sanitize):
    if generate() != OUTPUT.read_text(encoding="ascii"):
        raise AssertionError('The Japanese function index is stale')
    words = inventory()
    sounds = readings(words)
    pairs = {(word, m) for (word, index), m in sounds.items()}
    assert (len(words), len(sounds), len(pairs)) == (327, 510, 331)
    # The reference overcounts two terminal nodes. The next branch's
    # spelling becomes a length and a category, both outside the grammar.
    # Require exactly those malformed hits on the reference only.
    invalid = {('せよ', 186, 'invalid-130'), ('申し上げ', 220, 'invalid-144')}
    observed = set()
    with tempfile.TemporaryDirectory() as tmp:
        old, new = (Path(tmp) / s for s in ('previous', 'candidate'))
        compile_probe(reference, old)
        compile_probe(ROOT, new, sanitize)
        cases = list(queries(words))
        before, after = lookup(old, cases), lookup(new, cases)
        for key, original, current in zip(cases, before, after, strict=True):
            matches = []
            for match in original.split():
                fields, data = match.split(':')
                if data.startswith('invalid-'):
                    length, _, category, *_ = map(int, fields.split(','))
                    row = (key[-1][:length].replace('ー', ''), category, data)
                    if key[0] != 'F' or row not in invalid:
                        raise AssertionError((key, match))
                    observed.add(row)
                else:
                    matches.append(match)
            if matches != current.split():
                raise AssertionError((key, original, current))
        assert observed == invalid
        # Class 151 is the unqualified verb. All 37 keyed classes must
        # actually occur in the input passed to the phrase planner.
        classes = {int(match.split(',')[0]) for query, result in zip(cases, after)
                   if query[0] == 'P' for match in result.split()}
        assert classes == set(range(128, 166)) - {151}, classes
        # The reverse reader also has to protect the last result slot
        # when several analyses match the same input character.
        for mode in ('R', 'F', 'S'):
            sample = [(mode, -1, 0, n, 'い') for n in (0, 725, 726)]
            full, last, none = lookup(new, sample)
            assert full and full.split()[:1] == last.split() and not none
    print(f'{len(cases)} ordered Japanese lookups, {len(sounds)} analyses, '
          f'{len(pairs)} readings, two invalid reference records excluded')


SENTENCES = (
    ('これ', 'は', '日本語です。'), ('図書館', 'へ', '行きます。'),
    ('行く', 'からには', '最後まで頑張ります。'), ('雨', 'が', '降りそうです。'),
    ('出発', 'する', '時です。'), ('この', '方', 'です。'),
    ('音声', 'に関する', '設定です。'), ('利用者', 'に対する', '説明です。'),
    ('お礼を', '申し上げ', 'ます。'), ('よく', '存じ上げ', 'ています。'),
    ('早く', 'せよ', '。'), ('行く', 'ぜよ', '。'),
    ('来', 'る', 'のですか。'), ('明日', '来', 'てください。'),
    ('読む', 'か否か', 'を決める。'), ('今日', 'こそは', '行こう。'),
    ('行こ', 'う', 'と思う。'), ('雨', 'では', 'ありません。'),
    ('ぬらほみ', 'の', '設定です。'), ('ヌラホミ', 'を', '選択します。'),
    ('きょう', 'はー', '晴れです。'), ('入力', 'し', 'てください。'),
)


def check_speech(release, candidate):
    if release.samefile(candidate):
        raise ValueError('Supply two different ECI builds')
    binaries(release, True)
    binaries(candidate, False)
    from _reloq_eci_direct import SAMPLE_RATE, NATIVE_SPEED
    with voices(release, candidate) as cores:
        count = 0
        for rate in (1, 6):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
                core.set_parameter(NATIVE_SPEED, 95)
            for sentence in SENTENCES:
                for chunks in (sentence, (''.join(sentence),)):
                    indexed(cores, chunks)
                    count += 1
    words = inventory()
    contexts = (('', ''), ('日本語', 'です。'), ('ヌラホミ', 'ます。'),
                ('ぽぬらほみ', '。'), ('音声', 'ー。'))
    for before, after in contexts:
        texts = [before + word + after for word in words]
        silent = compare_phones(release, candidate, texts)
        if silent:
            raise AssertionError(('Silent function words', silent))
    print(f'{len(words) * len(contexts)} Japanese function-word phone comparisons')
    print(f'{count} byte-identical Japanese function-word speech and index checks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path)
    parser.add_argument('--sanitize', action='store_true')
    parser.add_argument('--release', type=Path)
    parser.add_argument('--candidate', type=Path)
    args = parser.parse_args()
    if args.reference_source:
        check_native(args.reference_source.resolve(), args.sanitize)
    if args.release and args.candidate:
        check_speech(args.release, args.candidate)
    elif not args.reference_source:
        parser.error('Supply a reference source or two ECI libraries')
