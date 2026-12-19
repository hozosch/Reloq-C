"""Verify every English dictionary candidate and the rule, CMUdict, kana and prefix paths."""
from collections import defaultdict
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from test_japanese_width_integration import JAPANESE_READINGS
from audit_issue81_payloads import arrays, english_records, matched_english_records
from japanese_loan_trial import ALIASES, ACCENTS, WEIGHTS, JP, check_loans, loan_parts, selection


def fullwidth(key):
    return b''.join(b'\xfa\x56' if c == 0x27 else bytes([0x82, c + (0x1f if 65 <= c <= 90 else 0x20)]) for c in key)


def corpus(reference, cmudict):
    records = defaultdict(list)
    for row in english_records(reference / 'vendor/openevv61/rom/jajp/rom_dict_jajp.c'):
        records[row[4:4+2*row[1]]].append(row)
    assert len(records) == 3243 and sum(map(len, records.values())) == 3254
    # ic_GetCharType only admits fullwidth letters as KIND_LATIN, and
    # ds_LookupEngWordDictFromText also accepts FA56. The reference
    # contains eleven keys with trailing FFFF, outside that domain.
    padded = {k for k in records if k.endswith(b'\xff\xff')}
    assert len(padded) == 11 and all(len(records[k]) == 1 for k in padded)
    assert all(re.fullmatch(rb'(?:\x82[\x81-\x9a])+(?:\xff\xff){1,3}', k) for k in padded)
    for k in padded:
        del records[k]
    assert all(re.fullmatch(rb'(?:\x82[\x81-\x9a]|\xfa\x56){1,17}', k) for k in records)
    entries = check_loans(cmudict)
    keys = {fullwidth(k.encode('ascii')) for k in entries}
    rules = {fullwidth(k.encode('ascii')) for k, flags in entries.items() if 'rules' in flags}
    adapted = {fullwidth(k.encode('ascii')) for k, flags in entries.items() if 'adapted-accent' in flags}
    hiss = {fullwidth(k.encode('ascii')) for k, flags in entries.items() if 'hiss' in flags}
    project = {fullwidth(k.encode('ascii')) for k, flags in entries.items() if 'kana' in flags}
    assert len(project) == 680 and not project & (rules | hiss)
    assert all(fullwidth(k) in project for k in (b'ctrl', b'jpeg', b'alcohol', b'tunnel', b'wireless'))
    # Legacy misspellings remain distinct keys. No autocorrection or
    # substitution of unlisted variants should occur during lookup.
    assert all(fullwidth(k) in project for k in (b'behavior', b'behaviour', b'jersy', b'cammand'))
    assert entries['behavior'][1] == entries['behaviour'][1]
    kana = hiss | project
    compounds = {fullwidth(k.encode('ascii')) for k, flags in entries.items()
                 if len(loan_parts(k, flags)) == 2}
    assert len(compounds & rules) == 86 and len(compounds - rules) == 58
    assert all(fullwidth(k) in compounds & rules for k in (b'checkout', b'weekend', b'skateboard'))
    assert all(fullwidth(k) in compounds - rules for k in (b'network', b'policeman'))
    assert fullwidth(b'bonnet') not in compounds
    assert len(hiss) == 20 and not hiss & (rules | adapted)
    assert all(fullwidth(k) in hiss for k in (b'macintosh', b'quiz', b'readme', b'penguin'))
    formation = {fullwidth(k.encode('ascii')) for k, flags in entries.items() if 'formation' in flags}
    assert len(formation) == 129 and formation <= rules and not formation & compounds
    assert all(fullwidth(k) in formation for k in (b'manual', b'buyer', b'beautifully', b'doorknob'))
    assert len(rules) == 1349 and len(keys - rules - kana) == 1183 and keys == records.keys()
    assert len(adapted & rules) == 199 and len(adapted - rules - project) == 38
    assert all(fullwidth(k) in adapted & rules for k in (b'disk', b'editor', b'elementary', b'manual'))
    assert all(fullwidth(k) in adapted - rules for k in (b'browser', b'event'))
    for key, policy in (('baby', 'diphthong'), ('story', 'lengthen-stress'),
                        ('cousin', 'reduced'), ('heaven', 'reduced'),
                        ('correctly', 'early-accent'), ('succeed', 'heavy-accent'),
                        ('washington', 'joined'), ('childhood', 'clusters'),
                        ('dryer', 'hiatus'), ('defend', 'syllabic'),
                        ('englishman', 'close-first'), ('bouquet', 'lengthen-first'),
                        ('forget', 'shorten'), ('present', 'orthographic'),
                        ('camera', 'literal'), ('fuji', 'literal'), ('radio', 'literal'),
                        ('suzuki', 'literal'), ('orchestra', 'stem-accent'),
                        ('tomorrow', 'stem-accent'), ('friday', 'variant'), ('wednesday', 'variant'),
                        ('message', 'close-stress'), ('english', 'close-final'),
                        ('coffee', 'penult-accent'), ('sofa', 'lengthen-final'),
                        ('nintendo', 'flat-accent'), ('character', 'head-accent'),
                        ('frequent', 'glides'), ('undo', 'glides')):
        assert policy in entries[key]
    for flag, size in (('literal', 134), ('stem-accent', 88), ('variant', 41),
                       ('close-stress', 82), ('close-final', 26), ('lengthen-stress', 136),
                       ('lengthen-final', 28), ('head-accent', 65), ('flat-accent', 16),
                       ('penult-accent', 58), ('joined', 45), ('clusters', 27),
                       ('hiatus', 7), ('syllabic', 16), ('shorten', 29),
                       ('early-accent', 22), ('heavy-accent', 30), ('close-first', 24),
                       ('lengthen-first', 3)):
        assert sum(flag in opts for opts in entries.values() if 'kana' not in opts) == size
    required = (b'he', b'hello', b'window', b'windows', b'apple', b'keyboard', b'reader', b'element')
    assert all(fullwidth(k) in rules for k in required)
    double = {k for k in keys if len(records[k]) == 2}
    assert len(double) == 11 and double <= project
    assert {k for k in double if records[k][0] != records[k][1]} == {
        fullwidth(k) for k in (b'channel', b'exchange', b'copyright', b'impress')}
    assert all(fullwidth(k) in project for k in (b'i', b'fizz', b'pcmcia', b'misunderstanding'))
    assert sum(records[k][0][2] > 9 for k in project) == 10
    # Include misses, longer prefixes, unnormalized capitals, and both
    # sides of the length guard. Only the exact folded key may match.
    probes = {fullwidth(w) for w in re.findall(rb'^([a-z]{2,17}) ', cmudict.read_bytes(), re.M)}
    probes.update(records)
    probes.update(padded)
    for k in padded:
        stem = k.rstrip(b'\xff')
        probes.update((stem, stem + b'\x81\x44', k + fullwidth(b'x')))
    probes.update(fullwidth(bytes([ch])) for ch in range(97, 123))
    probes.update(k + fullwidth(b'x') for k in records)
    probes.update(fullwidth(k.upper().encode('ascii')) for k in entries)
    # Keep the older off-by-one uppercase probes as malformed or shifted keys.
    probes.update(bytes(c+1 if i % 2 and 0x60 <= c <= 0x79 else c
                        for i, c in enumerate(fullwidth(k.upper().encode('ascii')))) for k in entries)
    apostrophe = fullwidth(b"'")
    marked = {key for key in keys if apostrophe in key}
    assert len(marked) == 38 and len(marked & project) == 8 and not marked & (rules | hiss | compounds)
    assert all(fullwidth(w) in marked for w in (b"i'm", b"o'clock", b"we're"))
    assert fullwidth(b"couldn't") in project
    # The distinct CP932 alias, double quotes and repeated apostrophes
    # must not accidentally pick up an English contraction.
    for key in marked:
        for alt in (b'\xee\xfb', b'\xfa\x57', apostrophe * 2):
            probes.add(key.replace(apostrophe, alt))
    probes.update(fullwidth(w) for w in re.findall(rb"^([a-z]+'[a-z]+) ", cmudict.read_bytes(), re.M)
                  if len(w) <= 17)
    probes.update((b'', fullwidth(b'a'*18)))
    flags_by_key = {fullwidth(k.encode('ascii')): v for k, v in entries.items()}
    return records, keys, rules, adapted, hiss, project, sorted(probes), flags_by_key


def check(reference, cmudict, library=None, binary=None):
    records, keys, rules, adapted, hiss, project, probes, flags_by_key = corpus(reference, cmudict)
    corrected = {fullwidth(k.encode('ascii')): v for k, v in JAPANESE_READINGS.items()}
    assert len(corrected) == 20 and corrected.keys() <= project
    for key, kana in corrected.items():
        # The Japanese analyzer joins ウェ after ス. Store the resulting
        # morae in the loan reader, which normally retains both vowels.
        spelling = 'エルスエア' if kana == 'エルスウェア' else kana
        assert flags_by_key[key][1].replace('’', '') == spelling
        assert len(records[key]) == 1
    for filename in ('rom_dict_jajp.c', 'reloq_japanese_lookup.h'):
        assert 'jajp_legacy_' not in (JP / filename).read_text()
    # The final supplement key was also an exact English record. Check
    # the ordinary spelling and every case-sensitive prefix candidate.
    original = reference / 'vendor/openevv61/rom/jajp/rom_dict_jajp.c'
    parts = []
    for _, page in arrays(original, r'jajp_s_szSuppD\d+'):
        for pos in range(0, len(page), 1000):
            end = pos + 1000
            while pos < end and page[pos]:
                row = page[pos:pos+page[pos]]
                if row[4] == 0x82 and (0x60 <= row[5] <= 0x79 or 0x81 <= row[5] <= 0x9a):
                    parts.append(row)
                pos += len(row)
    prefix = fullwidth(b'element')
    assert len(parts) == 45 and parts[-1:] == records[prefix]
    assert 'jajp_latin_supplement' not in (JP / 'rom_dict_jajp.c').read_text()
    all_parts = {r[4:4+2*r[1]]: r for r in parts}
    assert len(all_parts) == len(parts)
    ordered = sorted(all_parts)
    assert not any(b.startswith(a) for a, b in zip(ordered, ordered[1:]))
    shared = {fullwidth(word.encode('ascii')) for word in ALIASES} | {prefix}
    assert len(shared) == 14 and shared <= all_parts.keys()
    assert len(all_parts.keys() - shared) == 31
    probes = set(probes)
    for key in all_parts:
        probes.update(key[:i] for i in range(0, len(key)+1, 2))
        probes.add(key + fullwidth(b'extension')[:2*(18-len(key)//2)])
        for i in range(1, len(key), 2):
            for delta in (-1, 1, -33, 33):
                if 0 <= key[i]+delta <= 255:
                    probes.add(key[:i] + bytes([key[i]+delta]) + key[i+1:])
    probes = sorted(probes)
    assert all(fullwidth(w) in probes for w in (b'element', b'elements', b'elementary'))
    if library:
        image = library.read_bytes()
        assert not any(row in image for row in parts)
        removed = list(english_records(original))
        assert not matched_english_records(image, removed), 'Original loan entries still present'
    with tempfile.TemporaryDirectory() as name:
        invalid = Path(name) / 'invalid-keys.txt'
        for line in ('check+out\ncheckout', 'ch+eckout', 'check++out', 'check+out hiss',
                     'check+out rules secondary', 'checkout left', 'check+out prefix',
                     'check+out glides', 'baby rules diphthong', 'camera orthographic orthographic',
                     'radio literal', 'radio rules variant', 'police+man variant',
                     'radio rules stem-accent adapted-accent', 'book native-accent stem-accent',
                     'message close-final close-stress', 'check+out rules lengthen-final',
                     'word rules head-accent penult-accent', 'word hiss lengthen-stress',
                     'word lengthen-stress lengthen-stress', 'word secondary flat-accent',
                     'word rules clusters', 'word joined', 'word syllabic hiatus',
                     'word secondary early-accent', 'word shorten close-first',
                     'word kana', 'word kana ワード', 'word kana word flat-accent',
                     'word kana ワー’ド head-accent', 'word kana ワード heavy-accent',
                     'word kana ワード flat-accent prefix', 'check+out kana ア native-accent',
                     "'i kana アイ flat-accent", "i'm kana アイム marked",
                     'word kana ワード attr03', 'word kana ワード native-accent attr03',
                     'word kana ワード native-accent also', 'word kana ワード marked',
                     'word kana ワ’ー’ド marked', 'word kana ワード native-accent repeat repeat',
                     'word kana ワード native-accent also ウード wrong',
                     'word kana ワード native-accent also ウード flat-accent repeat',
                     'word kana ーワド head-accent', 'abcdefghijklmnopqr kana ア flat-accent',
                     'word kana アアアアアアアアアアアアアアアア flat-accent',
                     'word rules heavy-accent early-accent', 'word formation',
                     'word rules literal formation', 'word rules formation joined',
                     'check+out rules formation', "i'm rules formation",
                     "'word", "word'", "i''m", "i'm rules", "i'm hiss", "i'm prefix",
                     "he's+here", "i'd've", "averylong'word"):
            invalid.write_text(line, encoding='utf-8')
            try:
                selection(invalid)
            except ValueError:
                continue
            raise AssertionError(f'Invalid loan selection accepted: {line}')
        if binary is None:
            binary = Path(name) / 'lookup'
            subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                            '-I'+str(JP), ROOT / 'tests/japanese_loan_lookup.c',
                            JP / 'rom_dict_jajp.c', JP / 'reloq_japanese_encoding.c',
                            '-o', binary], check=True)
        payload = b''.join(bytes([len(k)//2]) + k for k in probes)
        output = subprocess.run([binary], input=payload, stdout=subprocess.PIPE,
                                check=True).stdout.splitlines()
    assert len(output) == len(probes)
    for key, actual in zip(probes, output):
        extra, actual = actual.split(b'|')
        match = next((p for p in all_parts if key.startswith(p)), None)
        expected_prefix = b'P' + all_parts[match].hex().encode() if match else b''
        if extra != expected_prefix:
            raise AssertionError((key, expected_prefix, extra))
        source = b'R' if key in rules else b'C' if key in keys else b'-'
        flags = flags_by_key.get(key, ())
        if key in keys:
            if 'formation' in flags:
                source = b'F'
            elif 'joined' in flags:
                source = b'J' if 'literal' in flags else b'G'
            elif 'literal' in flags:
                source = b'V'
            elif key in hiss or key in project:
                source = b'K'
                flags = flags[:3]  # The C probe reports the first reading's policy.
            weight = next((i for i, flag in enumerate(WEIGHTS, 1) if flag in flags), 0)
            accent = next((i for i, flag in enumerate(ACCENTS, 1) if flag in flags), 0)
            source += f'{accent:x}{weight:x}'.encode()
        expected = b''.join(records.get(key, ()))
        assert actual.startswith(source), (key, source, actual)
        result = bytes.fromhex(actual[len(source):].decode('ascii'))
        if key in corrected:
            # ECI checks the new pronunciation against independently spelled
            # Japanese text. Keep all non-reading fields and record bounds strict.
            assert result != expected and result[1] == len(key)//2
            assert result[0] == len(result) == 7 + len(key) + result[2]
            assert 0 < result[2] <= 9 and result[3] <= result[2]
            assert result[4:4+len(key)] == key and result[-3:] == expected[-3:]
        elif result != expected:
            raise AssertionError((key, source, expected.hex(), actual))
    print(f'{len(rules)} rule readings, {len(keys-rules-hiss-project)} CMUdict readings, '
          f'{len(hiss)} HISS readings, {len(project)} project readings, '
          f'{sum(len(records[k]) for k in project)} project records, '
          f'{len(corrected)} revised readings, no retained records, '
          f'{len(probes)-len(records)} negative keys, all candidate checks passed')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--cmudict', type=Path, required=True)
    parser.add_argument('--library', type=Path)
    args = parser.parse_args()
    check(args.reference, args.cmudict, args.library)
