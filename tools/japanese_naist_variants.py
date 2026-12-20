"""Offline variants. Only exact, selected readings go into the planner."""
from collections import defaultdict
import csv
import hashlib
from pathlib import Path
import re
import unicodedata

DATA = Path(__file__).resolve().parents[1] / 'data/unicode'
DIGESTS = {
    'kJapaneseKun': '638365ae4c9ba2a83ef6c3cd4bd37b118884ae367d4feb9bd6bc587c986269d1',
    'kJapaneseOn': 'a6e02f7982f01d4e2fd2082501bfd86e47887f65f60f91411685d7ccb826733f',
    'kTraditionalVariant': '4eca6285d45070548e6e6c06e4b48c3ca6866d4380e8cb980c512f5d1fc71895',
    'kSimplifiedVariant': 'a7f0c9dbbca85cffd90517fa6ea9be97d2e6f811328a59b6b303d58a418ac9be',
}


def entries(name):
    data = (DATA / (name+'.txt')).read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGESTS[name]:
        raise ValueError(f'Unexpected Unicode input {name}')
    for line in data.decode().splitlines():
        span, readings = line.split('\t')
        codes = [int(x, 16) for x in span.split('..')]
        for code in range(codes[0], min(65535, codes[-1])+1):
            yield chr(code), readings.split()


def syllables():
    table = {}
    for onset, row in zip(('', 'K','G','S','Z','T','D','N','H','B','P','M','Y','R','W'),
            ('アイウエオ','カキクケコ','ガギグゲゴ','サシスセソ','ザジズゼゾ',
             'タチツテト','ダヂヅデド','ナニヌネノ','ハヒフヘホ','バビブベボ',
             'パピプペポ','マミムメモ','ヤイユエヨ','ラリルレロ','ワヰウヱヲ')):
        for v, c in zip('AIUEO', row):
            table[onset+v] = c
    for onset, c in zip(('KY','GY','SY','SH','ZY','J','JY','TY','CH','DY','NY','HY','BY','PY','MY','RY'),
                        'キギシシジジジチチヂニヒビピミリ'):
        for v, glide in zip('AUO','ャュョ'):
            table[onset+v] = c+glide
    table.update(SHI='シ', CHI='チ', TSU='ツ', FU='フ', JI='ジ')
    return table


ROMAJI = syllables()


def transcribe(word):
    # The Unihan on/kun fields use uppercase, including doubled vowels.
    # Skip a form as a whole if any syllable is unsupported.
    kana = ''
    while word:
        if word.startswith('N') and (len(word) == 1 or word[1] not in 'AIUEOY'):
            kana += 'ン'
            word = word[1:]
        elif len(word) > 1 and word[0] == word[1] and word[0] in 'KSTPC':
            kana += 'ッ'
            word = word[1:]
        else:
            part = next((word[:n] for n in (3,2,1) if word[:n] in ROMAJI), None)
            if not part:
                return None
            kana += ROMAJI[part]
            word = word[len(part):]
    return kana


def forms(chars):
    """Offer alternate readings only for explicitly selected characters."""
    from generate_japanese_naist import katakana, lengths, unihan_chars
    readings = defaultdict(set)
    for c, values in unihan_chars():
        readings[c].update(katakana(k) for k in values)
    for name in ('kJapaneseOn', 'kJapaneseKun'):
        for c, values in entries(name):
            for value in values:
                kana = transcribe(value)
                if kana:
                    readings[c].add(kana)
                    if name == 'kJapaneseKun' and len(kana) > 1 and kana[-1] in 'ウクグスツヌブムルイ':
                        readings[c].add(kana[:-1])
    variants = defaultdict(set)
    for name in ('kSimplifiedVariant', 'kTraditionalVariant'):
        for c, values in entries(name):
            for v in values:
                if re.fullmatch(r'U[+][0-9A-F]{4}', v):
                    variants[c].add(chr(int(v[2:], 16)))
    for char in sorted(chars):
        normalized = unicodedata.normalize('NFC', char)
        # One hop only. Keep the written character, and never apply a
        # simplified/traditional substitution in the runtime tokenizer.
        for c in {char, normalized} | variants[normalized]:
            for kana in readings[c]:
                if re.fullmatch('[ァ-ヶー]{1,15}', kana):
                    yield char, kana
                    contracted = lengths(kana)
                    yield char, contracted
                    if contracted.endswith('ー') and len(contracted) > 1:
                        yield char, contracted[:-1]


def name_components(path, *, neighbors=3):
    # Infer a shared onset or ending from proper names that
    # differ immediately after or before their common written character.
    groups = defaultdict(list)
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            word, kana = row[0], row[12]
            if (row[4:6] != ['名詞', '固有名詞'] or not re.fullmatch('[一-鿿]{2,5}', word)
                    or not re.fullmatch('[ァ-ヶー]{2,15}', kana)):
                continue
            groups[word[0], False].append((kana, word[1]))
            groups[word[-1], True].append((kana[::-1], word[-2]))
    for (char, reverse), samples in sorted(groups.items()):
        evidence = defaultdict(set)
        for sounds, neighbor in samples:
            for n in range(1, min(len(sounds), 6)):
                part = sounds[:n]
                following = sounds[n]
                if reverse:
                    part = part[::-1]
                if part[0] in 'ァィゥェォッャュョンー' or (not reverse and following in 'ァィゥェォッャュョー'):
                    continue
                evidence[part].add((neighbor, following))
        for kana, pairs in sorted(evidence.items()):
            if len({c for c, _ in pairs}) >= neighbors and len({k for _, k in pairs}) >= 2:
                yield char, kana


def paired_parts(path, *, selected=None, surfaces=None):
    """Last resort for names with two distinct written and spoken edges.

    Keep a separate key space so the stronger three-neighbor proposals and
    their indices do not change. Both readings must diverge at the cut.
    """
    return variant_parts(path, selected=selected, surfaces=surfaces, paired=True)


def variant_parts(path, *, selected=None, surfaces=None, paired=False):
    """Stable character-local recipe IDs, independent of the requested subset."""
    from generate_japanese_naist import Part, UNSPECIFIED, VOICE, encode
    prefixes = ('p',) if paired else ('e', 'f')
    if selected is not None:
        chars = {chr(int(k[1:5], 16)) for k in selected if k.startswith(prefixes)}
    elif surfaces is not None:
        chars = {s for s in surfaces if re.fullmatch('[一-鿿豈-﫿]', s)}
    else:
        raise ValueError('Specify selected keys or target spellings')
    if not chars:
        return {}
    candidates = defaultdict(set)
    if not paired:
        for char, kana in forms(chars):
            candidates['e', char].add(kana)
    for char, kana in name_components(path, neighbors=2 if paired else 3):
        if char in chars:
            candidates['p' if paired else 'f', char].add(kana)
    requested = {}
    for (prefix, char), readings in sorted(candidates.items()):
        for i, kana in enumerate(sorted(readings), 1):
            key = f'{prefix}{ord(char):04X}.{i}'
            if selected is None or key in selected:
                requested[key] = (char, kana)
            voiced = kana[0].translate(VOICE) + kana[1:]
            if voiced != kana and (selected is None or key+'v' in selected):
                requested[key+'v'] = (char, voiced)
    codes = encode(kana for _, kana in requested.values())
    return {key: Part(char, codes[kana], UNSPECIFIED, '*')
            for key, (char, kana) in requested.items() if codes[kana]}
