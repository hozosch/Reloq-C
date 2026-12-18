"""Generate the Japanese pronunciation pool from NAIST-JDIC, Unihan and Kana.

Normal generation only needs the public source files and selected sequences.
The separate migration tool checks the correspondence to historical
spellings and updates the residual index when the selection changes.
"""
import argparse
import csv
from collections import defaultdict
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


def naist_parts(path, *, selected=None, surfaces=None):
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


UNIHAN = ROOT / 'data/unicode/kJapanese.txt'
UNIHAN_SHA256 = '18238d3e59ea3aadeb478f45cdb3ee1dd2b4b61e776a7c2e976dcdab5e897362'


def katakana(word):
    return ''.join(chr(ord(c)+0x60) if 'ぁ' <= c <= 'ゖ' else c for c in word)


def lengths(kana):
    # Alternatives only. The literal sequence is always retained.
    kana = re.sub('([アカガサザタダナハバパマヤラワャァ])ア', r'\1ー', kana)
    kana = re.sub('([イキギシジチヂニヒビピミリィ])イ', r'\1ー', kana)
    kana = re.sub('([オコゴソゾトドノホボポモヨロョォ])(?:ウ|オ)', r'\1ー', kana)
    kana = re.sub('([エケゲセゼテデネヘベペメレェ])(?:イ|エ)', r'\1ー', kana)
    return re.sub('([ウクグスズツヅヌフブプムユルュゥ])ウ', r'\1ー', kana)


def character_parts(*, selected=None, surfaces=None):
    """Expand Unihan ranges and map written Kana without consulting a lexicon."""
    if hashlib.sha256(UNIHAN.read_bytes()).hexdigest() != UNIHAN_SHA256:
        raise ValueError('Unexpected Unicode kJapanese input')
    candidates = {}

    def add(key, word, kana, kanji):
        if not re.fullmatch('[ァ-ヶー]{1,15}', kana):
            return
        variants = [('', kana)]
        contracted = lengths(kana)
        if contracted != kana:
            variants.append(('l', contracted))
        for mode, reading in variants:
            changes = [('', reading)]
            if kanji:
                voiced = reading[0].translate(VOICE)
                if voiced != reading[0]:
                    changes.append(('v', voiced + reading[1:]))
                if len(reading) > 1 and reading[-1] in 'クキツチ':
                    changes.append(('q', reading[:-1] + 'ッ'))
            for change, form in changes:
                ref = key + mode + change
                if selected is None or ref in selected:
                    candidates[ref] = word, form

    if selected is not None:
        surfaces = set()
        for key in selected:
            if key.startswith('u'):
                surfaces.add(chr(int(key[1:5], 16)))
            elif key.startswith('k'):
                data = key[1:].rstrip('l')
                surfaces.add(''.join(chr(int(data[i:i+4], 16)) for i in range(0, len(data), 4)))
    with UNIHAN.open(encoding='utf-8') as stream:
        for line in stream:
            span, readings = line.split('\t')
            limits = [int(x, 16) for x in span.split('..')]
            for code in range(limits[0], min(limits[-1], 0xffff)+1):
                char = chr(code)
                if char not in surfaces:
                    continue
                for index, kana in enumerate(readings.split(), 1):
                    add(f'u{code:04X}.{index}', char, katakana(kana), True)
    for word in sorted(surfaces):
        if re.fullmatch('[ぁ-ゖァ-ヶー]{1,10}', word):
            key = 'k' + ''.join(f'{ord(c):04X}' for c in word)
            add(key, word, katakana(word), False)
    codes = encode(form for _, form in candidates.values())
    return {key: Part(word, codes[kana], UNSPECIFIED, '*')
            for key, (word, kana) in candidates.items() if codes[kana]}


def inferred_parts(path, *, selected=None, surfaces=None):
    """Infer name components and omitted okurigana from NAIST alone.

    This runs after naist_parts has checked the CSV digest. A proposed name
    reading must occur with at least two different neighboring characters.
    It cannot supply an accent. Only previously unmatched candidates use
    this tier, and only with all their original morae intact.
    """
    single = defaultdict(set)
    pairs = []
    variants = {}

    def add(key, surface, kana, accent=UNSPECIFIED):
        if selected is not None and key not in selected:
            return
        if surfaces is not None and surface not in surfaces:
            return
        variants[key] = surface, kana, accent

    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            word, kana = row[0], row[12]
            if not re.fullmatch('[ァ-ヶー]{1,15}', kana):
                continue
            if row[4] == '名詞' and re.fullmatch('[一-鿿]{1,2}', word):
                if len(word) == 1:
                    single[word].add(kana)
                elif row[5] == '固有名詞':
                    pairs.append((word, kana))
            # The kana tail may be omitted in writing while retained in
            # speech. Require the exact same tail in the source reading.
            if (row[4] in ('動詞', '名詞', '形容詞') and re.search('[一-鿿]', word)
                    and re.fullmatch('[0-9]+/[0-9]+', row[13])):
                for n in range(1, min(len(word), len(kana))):
                    tail = word[-n:]
                    if not re.fullmatch('[ぁ-ゖ]+', tail) or not kana.endswith(katakana(tail)):
                        break
                    add(f'o{i}.{n}', word[:-n], kana, int(row[13].split('/')[0]))

    evidence = defaultdict(set)
    for word, kana in pairs:
        for side in (0, 1):
            char, other = word[side], word[1-side]
            for known in single[other]:
                if len(known) >= len(kana):
                    continue
                if side == 0 and kana.endswith(known):
                    part = kana[:-len(known)]
                elif side == 1 and kana.startswith(known):
                    part = kana[len(known):]
                else:
                    continue
                if part[0] not in 'ァィゥェォッャュョンー':
                    evidence[char, part].add(other)
    count = defaultdict(int)
    for (char, reading), neighbors in sorted(evidence.items()):
        if len(neighbors) >= 2:
            count[char] += 1
            add(f'n{ord(char):04X}.{count[char]}', char, reading)
    codes = encode(form for _, form, _ in variants.values())
    return {key: Part(word, codes[kana], a, '*')
            for key, (word, kana, a) in variants.items()
            if codes[kana] and (a == UNSPECIFIED or a <= len(codes[kana]))}


def source_parts(path, *, selected=None, surfaces=None):
    ids = {key for key in selected if key[0].isdigit()} if selected is not None else None
    parts = naist_parts(path, selected=ids, surfaces=surfaces)
    parts.update(character_parts(selected=selected, surfaces=surfaces))
    parts.update(inferred_parts(path, selected=selected, surfaces=surfaces))
    return parts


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
    pattern = (r'(?:[1-9][0-9]*r?s?[vq]?|u[0-9A-F]{4}\.[1-9][0-9]*l?[vq]?|'
               r'k(?:[0-9A-F]{4}){1,10}l?|n[0-9A-F]{4}\.[1-9][0-9]*|o[1-9][0-9]*\.[1-9][0-9]*)')
    if not all(re.fullmatch(pattern, key) for key in keys):
        raise ValueError('Invalid Japanese source reference')
    parts = source_parts(path, selected=keys)
    if keys != parts.keys():
        raise ValueError('Missing or invalid NAIST source record')
    return {seq: compose(seq, parts) for seq in recipes}


# Index zero means that the planner must take the class from the residual
# index. The numeric values here are the existing planner's POS interface.
NOUN_CLASSES = {'一般': 1, '固有名詞': 2, 'サ変接続': 3, '形容動詞語幹': 4}
PLANNER_POS = (None, 0, 0x7e, 1, 3)


def annotate(path, rows):
    """Attach noun classes only to direct rows with one unambiguous class.

    Inspect every CSV analysis of the same spelling and pronunciation,
    even if its accent differs or it was not selected for the pool.
    """
    direct = {int(seq[0]) for seq in rows if len(seq) == 1 and seq[0].isdigit()}
    surfaces = {rows[(str(i),)][0] for i in direct}
    classes = {}
    identities = {}
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            if row[0] not in surfaces:
                continue
            identity = row[0], row[12]
            tag = NOUN_CLASSES.get(row[5], 0) if row[4] == '名詞' else 0
            if classes.setdefault(identity, tag) != tag:
                classes[identity] = 0
            if i in direct:
                identities[(str(i),)] = identity
    result = rows.copy()
    for seq, identity in identities.items():
        word, value = rows[seq]
        if word != identity[0] or value[0] > 15:
            raise ValueError(f'Unexpected direct reading for {seq}')
        result[seq] = word, bytes([(classes[identity] << 4) | value[0]]) + value[1:]
    return result


def pool(rows):
    by_length = [[] for _ in range(16)]
    indexes = {}
    for value in sorted({value for _, value in rows.values()}):
        n = len(value) - 1
        index = len(by_length[n])
        if index >= ACCENT_PREFIX * 255:
            raise ValueError('Pronunciation index exceeds the space available')
        by_length[n].append(value)
        indexes[value] = bytes(divmod(index, 255))
    lines = ['/* Generated by tools/generate_japanese_naist.py. NAIST-JDIC, Unihan and Kana, see NOTICE.',
             ' * Class and accent (255 if unspecified), then the encoded pronunciation. */']
    lines.append(f'enum {{ JP_COMPAT_ACCENT = {ACCENT_PREFIX} }};')
    lines.append('static const uint8_t jp_noun_pos[] = {' +
                 ','.join(str(v) for v in PLANNER_POS[1:]) + '};')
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
    indexes, body = pool(annotate(args.csv, rows))
    save(POOL, body, args.check)
    print(f'{len(rows)} selected sequences, {len(indexes)} distinct encoded values')
