"""Generate the Japanese pronunciation pool from pinned NAIST-JDIC rows and compounds.

Normal generation only needs the public CSV and the selected row sequences.
The separate migration tool checks the correspondence to historical
spellings and updates the residual index when the selection changes.
"""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
JP = ROOT / 'vendor/openevv61/rom/jajp'
ROWS = ROOT / 'tools/japanese_naist_rows.txt'
POOL = JP / 'reloq_japanese_naist.inc'
DIGEST = 'ab4463fb4aa953986b4e4be13d332e5ca4bb0451615f34fdefc46c971ec8016e'


def encode(spellings):
    """Use the same mora encoder as the engine, ignoring its accent heuristics."""
    keys = sorted(set(spellings))
    payload = ''.join(str(len(s)) + ' ' + ' '.join(f'{ord(c):x}' for c in s) + '\n'
                      for s in keys)
    with tempfile.TemporaryDirectory() as folder:
        binary = Path(folder) / 'probe'
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-I'+str(JP), ROOT / 'tools/japanese_naist_probe.c',
                        JP / 'reloq_japanese_encoding.c', '-o', binary], check=True)
        result = subprocess.run([binary], input=payload, text=True,
                                stdout=subprocess.PIPE, check=True).stdout.splitlines()
    return dict(zip(keys, map(bytes.fromhex, result), strict=True))


# A missing compound accent needs a separate compatibility value in the
# planner index. Never write a historical accent into the source table.
UNSPECIFIED = 255
ACCENT_PREFIX = 238


class Part(NamedTuple):
    surface: str
    morae: bytes
    accent: int
    join: str


# An optional change to the onset of a noninitial component. Only the
# selected Japanese spelling and its NAIST row determine the new sound.
VOICE = str.maketrans('カキクケコサシスセソタチツテトハヒフヘホ',
                      'ガギグゲゴザジズゼゾダヂヅデドバビブベボ')


def source_parts(path, *, selected=None, surfaces=None):
    """Expand CSV records, including regular stems and reading alternatives."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected NAIST-JDIC source, see JAPANESE-ISSUE81-ENCODING.md')
    candidates = []
    ids = {int(re.match(r'[0-9]+', key)[0]) for key in selected} if selected is not None else None
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            if ids is not None and i not in ids:
                continue
            word = row[0]
            if surfaces is not None and word not in surfaces and word[:-1] not in surfaces:
                continue
            if not re.fullmatch('[0-9]+/[0-9]+', row[13]):
                continue
            accent, count = map(int, row[13].split('/'))
            if not 0 <= accent <= count <= 15:
                continue
            for field, mode in ((12, ''), (11, 'r')):
                kana = row[field]
                if (mode and kana == row[12]) or not re.fullmatch('[ァ-ヶー]{1,30}', kana):
                    continue
                forms = [(word, kana, mode, count)]
                if (len(word) > 1 and count > 1 and row[9] == '基本形'
                        and (row[8].startswith('五段') or row[4] == '形容詞')
                        and word[-1] in 'うくぐすつぬぶむるい'
                        and ord(word[-1]) + 0x60 == ord(kana[-1])):
                    forms.append((word[:-1], kana[:-1], mode+'s', count-1))
                for surface, reading, flags, n in forms:
                    if not reading or (surfaces is not None and surface not in surfaces):
                        continue
                    variants = [('', reading)]
                    if re.search('[一-鿿]', surface):
                        voiced = reading[0].translate(VOICE)
                        if voiced != reading[0]:
                            variants.append(('v', voiced + reading[1:]))
                        if n > 1 and reading[-1] in 'クキツチ':
                            variants.append(('q', reading[:-1] + 'ッ'))
                    for change, form in variants:
                        key = str(i) + flags + change
                        if selected is None or key in selected:
                            candidates.append((key, surface, form, n,
                                               accent if accent <= n else UNSPECIFIED, row[14]))
    codes = encode(c[2] for c in candidates)
    return {key: Part(word, codes[kana], a, join)
            for key, word, kana, n, a, join in candidates if len(codes[kana]) == n}


def join_accent(previous, offset, part):
    # Project policy for the NAIST compound tags. Unclassified boundaries
    # do not provide evidence for an independent accent.
    if part.join == 'C1' and part.accent != UNSPECIFIED:
        return offset + part.accent if part.accent else 0
    if part.join == 'C2':
        return offset + 1
    if part.join == 'C3':
        return offset
    if part.join == 'C4':
        return 0
    if part.join == 'C5':
        return previous
    return UNSPECIFIED


def allowed(key, first, following):
    if key.endswith('v') and first:
        return False
    if key.endswith('q'):
        # The following mora must start with k/s/t/p or a related onset.
        return bool(following) and following[0] // 8 in range(9)
    return True


def compose(keys, parts):
    surface = ''
    morae = b''
    accent = UNSPECIFIED
    for i, key in enumerate(keys):
        part = parts[key]
        following = parts[keys[i+1]].morae if i+1 < len(keys) else b''
        if not allowed(key, i == 0, following):
            raise ValueError(f'Invalid boundary in {keys}')
        accent = join_accent(accent, len(morae), part) if i else part.accent
        surface += part.surface
        morae += part.morae
    if not 1 <= len(morae) <= 15 or len(surface) > 10:
        raise ValueError(f'Invalid dimensions for {keys}')
    return surface, bytes([accent]) + morae


def selected_rows(path):
    recipes = [tuple(line.split()) for line in ROWS.read_text(encoding='ascii').splitlines()]
    if recipes != sorted(set(recipes)) or not all(recipes):
        raise ValueError('Expected unique ordered NAIST row sequences')
    keys = {key for recipe in recipes for key in recipe}
    if not all(re.fullmatch(r'[1-9][0-9]*r?s?[vq]?', key) for key in keys):
        raise ValueError('Invalid NAIST source reference')
    parts = source_parts(path, selected=keys)
    if keys != parts.keys():
        raise ValueError('Missing or invalid NAIST source record')
    return {seq: compose(seq, parts) for seq in recipes}


def pool(rows):
    by_length = [[] for _ in range(16)]
    indexes = {}
    for value in sorted({value for _, value in rows.values()}):
        n = len(value) - 1
        index = len(by_length[n])
        if index >= (ACCENT_PREFIX if n == 1 else ACCENT_PREFIX * 255):
            raise ValueError('Pronunciation index exceeds the space available')
        by_length[n].append(value)
        indexes[value] = bytes([index]) if n == 1 else bytes(divmod(index, 255))
    lines = ['/* Generated by tools/generate_japanese_naist.py. NAIST-JDIC, see NOTICE.',
             ' * Accent (255 if unspecified), then the encoded pronunciation. */']
    lines.append(f'enum {{ JP_COMPAT_ACCENT = {ACCENT_PREFIX} }};')
    for n, items in enumerate(by_length[1:], 1):
        if not items:
            raise ValueError(f'No readings with {n} morae')
        lines.append(f'static const uint8_t jp_naist_{n}[] = {{')
        data = b''.join(items)
        for start in range(0, len(data), 24):
            lines.append(' ' + ','.join(map(str, data[start:start+24])) + ',')
        lines.append('};')
    lines.extend(['static const struct jp_word_bank jp_naist[16] = {', ' {NULL,0},'])
    lines.extend(f' {{jp_naist_{n},sizeof jp_naist_{n}}},' for n in range(1, 16))
    return indexes, '\n'.join(lines + ['};', ''])


def save(path, text, check):
    if check:
        if path.read_text(encoding='ascii') != text:
            raise ValueError(f'Regenerate {path.name}')
    else:
        path.write_text(text, encoding='ascii', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    rows = selected_rows(args.csv)
    indexes, body = pool(rows)
    save(POOL, body, args.check)
    print(f'{len(rows)} selected NAIST-JDIC sequences, {len(indexes)} unique accent and reading pairs')
