"""Compare Japanese spelling and sound conversion against the pinned release."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import random
import re
import string
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_issue81_payloads import arrays, english_exceptions
from test_japanese_loan_lookup import check as check_loans
from generate_japanese_compounds import MODIFIERS, HEADS, ROOTS, ENDINGS, FINALS, generate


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


def inflections():
    yield from ('armed', 'player', 'prayerful', 'medically', 'ghe', 'he', 'hello',
                'Window', 'windows', 'Windows', 'nVDA', 'NVDA', 'WWW', 'WXYZ')
    for prefix, v, c, ending in product(
            ('', 'a', 'w', 'end'), 'aeiou', string.ascii_lowercase,
            ('e', 'ed', 'es', 'ing', 'er', 'or', 'ers', 'le', 'en', 'r', 's', 'ly', 'ally', 'less')):
        yield prefix + v + c + ending
    for initial, stem, ending in product(
            string.ascii_lowercase, ('', 'a', 'e', 'un', 'land', 'play'),
            ('man', 'men', 'ly', 'ment', 'hood', 'less', 'fully', 'woman', 'ically', 'ness')):
        yield initial + stem + ending
    rng = random.Random(81)
    for length in range(2, 18):
        for _ in range(2500):
            yield ''.join(rng.choices(string.ascii_letters, k=length))


def combinations():
    # The same stem can lose or keep its stress when a suffix is detached.
    for prefix, root, ending in product(
            ('', 're', 'pre', 'trans', 'under', 'un', 'up', 'bi', 'ab', 'inter'),
            ('player', 'academic', 'machine', 'science', 'technician', 'class',
             'case', 'land', 'house', 'graph', 'girl', 'meter', 'gram', 'boy',
             'quick', 'sci', 'conscious', 'scio', 'end', 'copy', 'press',
             'wand', 'wang', 'wash', 'upper', 'air', 'sun', 'call', 'occup'),
            ('', 's', 'ed', 'er', 'es', 'y', 'ing', 'ly', 'fully', 'ness', 'ic',
             'ally', 'ically', 'sion', 'tion', 'able', 'ive', 'ian', 'ial')):
        word = prefix + root + ending
        if len(word) <= 17:
            yield word
    yield from ('academician', 'acoustic', 'uplift', 'scious', 'swanger', 'wanna',
                'swann', 'your', 'unify', 'qualified', 'identifies', 'activity')


def boundaries():
    # Keep one-letter stems, alternative splits of -ally and -ically,
    # stacked suffixes and vowel length next to weak word endings.
    for stem, tail, outer in product(
            ('', 'a', 'i', 's', 'bo', 'art', 'over', 'and', 'pre', 'fly', 'tech'),
            ('ally', 'ically', 'lly', 'ly', 'fully', 'ful', 'like', 'some', 'hood',
             'ship', 'less', 'ness', 'man', 'men', 'woman', 'women', 'ment', 'ments',
             'ity', 'ogy', 'ish', 'ss', 'is', 'ess', 'ient', 'ian', 'sition', 'gine',
             'geon', 'eer', 'iage', 'nger', 'oress', 'tler', 'ture', 'tre', 'our'),
            ('', 'ly', 'less', 'ness', 'ment', 'fully', 'ship')):
        yield stem + tail + outer
    for start, group, last in product(
            ('', 'a', 'de', 'super', 'land', 'mis'),
            ('over', 'ind', 'end', 'ign', 'ore', 'are', 'ier', 'ors', 'ear', 'our',
             'age', 'wood', 'wild', 'old', 'ealth', 'eather', 'sant', 'easant',
             'gh', 'dh', 'kh', 'mbl', 'stle', 'zzle', 'accu', 'bui', 'brea',
             'inter', 'ident', 'muni', 'cover', 'friend', 'down', 'how', 'great', 'ouble'),
            ('', 'r', 's', 'd', 'a', 'u', 'y', 'ing', 'ed', 'able', 'ity')):
        yield start + group + last
    yield from ('ly' * 8, 'a' + 'ly' * 8, 'ab' + 'ly' * 7, 'bically', 'awoman')


def compounds():
    # Boundaries before and after each component, including shared onsets,
    # dependent syllables, pronoun forms and stacked detachable endings.
    for stem, part, suffix in product(
            ('', 'a', 'aa', 'de', 'non', 'sy', 'i'),
            sorted(set(MODIFIERS + HEADS + ROOTS + ENDINGS + FINALS + ['sy', 'aero'])),
            ('', 's', 'ly', 'ers', 'u', 'able', 'ic', 'ing', 'hood', 'sly', 'ship',
             'girl', 'book', 'ness', 'sion', 'y', 'k', 'er', 'way', 'ry', 'xe')):
        yield stem + part + suffix
    yield from ('McDonald', 'McKenzie', 'friendship', 'mainland', 'photography',
                'waterproof', 'schoolteacher', 'aerodynamics', 'hypothesis',
                'underground', 'equipment', 'identity', 'suggestion', 'municipal')


def check_dependencies(root, library):
    source = root / 'vendor/openevv61/rom/jajp/rom_tables_jajp.c'
    reference = dict(arrays(source, 'dictman_tables'))['dictman_tables']
    rows = english_exceptions(reference)
    assert len(rows) == 76
    if library:
        image = library.read_bytes()
        assert reference[0xae90:] not in image
        assert not any(row in image for row in rows)
        print(f'{len(rows)} historical English contexts absent')


def build(root, binary, release, *, planner=False):
    provider = root / 'vendor/openevv61'
    jp = provider / 'rom/jajp'
    dirs = [jp, provider / 'include', provider / 'src']
    dirs.extend(p for p in (provider / 'src').rglob('*') if p.is_dir())
    files = ['dictsearch.c', 'dictman.c', 'rom_tables_jajp.c']
    probe = 'japanese_roman_probe.c'
    if not release:
        files.append('reloq_japanese_encoding.c')
    if planner:
        probe = 'test_japanese_loan_boundaries.c'
        files.extend(['inputchar.c', 'jpnutil.c', 'rom_dict_jajp.c'])
    subprocess.run(['cc', '-std=c11', '-O2', '-Wno-attributes', '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    *(['-DRELEASE_PROBE'] if release else []),
                    *('-I'+str(d) for d in dirs), str(ROOT / 'tests' / probe),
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
    parser.add_argument('--library', type=Path)
    args = parser.parse_args()
    check_dependencies(args.reference, args.library)
    folder = ROOT / 'vendor/openevv61/rom/jajp'
    assert not (folder / 'legacy_english_context.inc').exists()
    assert generate(args.cmudict) == (folder / 'reloq_japanese_compounds.inc').read_text()
    check_loans(args.reference, args.cmudict, args.library)
    words = sorted(set(re.findall(rb'^([a-z]{2,17}) ', args.cmudict.read_bytes(), re.M)))
    assert len(words) == 117432
    with tempfile.TemporaryDirectory() as tmp:
        before, after = Path(tmp) / 'before', Path(tmp) / 'after'
        planner = Path(tmp) / 'planner'
        build(ROOT, planner, False, planner=True)
        subprocess.run([planner], check=True)
        build(args.reference, before, True)
        build(ROOT, after, False)
        check(before, after, words)
        check(before, after, [s.encode('ascii') for s in generated()])
        check(before, after, [s.encode('ascii') for s in inflections()])
        check(before, after, [s.encode('ascii') for s in combinations()])
        check(before, after, [s.encode('ascii') for s in boundaries()])
        check(before, after, [s.encode('ascii') for s in compounds()])
