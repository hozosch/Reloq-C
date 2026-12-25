"""Generate one Japanese function-word inventory with two prefix indexes.

Input is the retained grammar inventory and explicit Japanese kana. No
historical dictionary image, offsets or encoded pronunciations are needed.
"""
from collections import defaultdict
from pathlib import Path
import argparse
import re

from generate_japanese_naist import JP, encode

HERE = Path(__file__).resolve().parent
GRAMMAR = HERE / 'japanese_function_grammar.txt'
KANA = HERE / 'japanese_function_kana.txt'
OUTPUT = JP / 'reloq_japanese_functions.inc'


def lines(source):
    for line in source.read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            yield line.split()


def inventory():
    words = defaultdict(list)
    for word, category, reverse, forward, attachment, context, penalty in lines(GRAMMAR):
        row = tuple(map(int, (category, reverse, 0 if forward == '-' else forward,
                              attachment, context, penalty)))
        if not (1 <= row[0] <= 112 and 1 <= row[1] <= 91 and 0 <= row[2] <= 91
                and 1 <= (row[3] & 63) <= 46 and 0 < row[3] <= 255
                and 1 <= row[4] <= 187 and 1 <= row[5] <= 38):
            raise ValueError((word, row))
        words[word].append(row)
    for word, rows in words.items():
        if len({bool(r[2]) for r in rows}) != 1:
            raise ValueError(f'Inconsistent directions for {word}')
    return words


def from_hiragana(word):
    # The particle は has a different onset from the first syllable of
    # はず or はじめ. A final long vowel is attached to the preceding mora.
    kana = ''.join(chr(ord(c) + 96) if 'ぁ' <= c <= 'ん' else c for c in word)
    if kana in ('ハ', 'ヘ'):
        return {'ハ': 'ワ', 'ヘ': 'エ'}[kana]
    kana = re.sub('(ニ|デ|コソ|ヨウ)ハ', r'\1ワ', kana)
    kana = re.sub('([ヨソ])ウ$', r'\1ー', kana)
    return kana.replace('ヨウ', 'ヨオ').replace('ドウ', 'ドオ').replace('セイ', 'セエ')


def readings(words):
    explicit = {}
    for word, *options in lines(KANA):
        if word in explicit or word not in words or not options:
            raise ValueError(word)
        explicit[word] = options
    choices = {}
    for word in words:
        if re.fullmatch('[ぁ-んー]+', word):
            if word in explicit:
                raise ValueError(f'Redundant kana for {word}')
            choices[word] = [from_hiragana(word)]
        else:
            choices[word] = explicit[word]
    # The volitional う can extend a vowel in the preceding word. Ask the
    # engine for the extension in a real syllable, then keep the suffix.
    choices['う'] = ['ー', 'ウ']
    sounds = encode({'ヨー', 'ヨ'} | {k for a in choices.values() for k in a if k != 'ー'})
    if not sounds['ヨー'].startswith(sounds['ヨ']):
        raise ValueError('Cannot isolate the long vowel')
    sounds['ー'] = sounds['ヨー'][len(sounds['ヨ']):]
    result = {}
    for word, variants in choices.items():
        if len(variants) != (2 if word in ('う', '来', '方', '時') else 1):
            raise ValueError((word, variants))
        for index, row in enumerate(words[word]):
            k = variants[index] if len(variants) > 1 else variants[0]
            if not re.fullmatch('[ァ-ヴー]+', k) or not 1 <= len(sounds[k]) <= 8:
                raise ValueError((word, k))
            result[word, index] = sounds[k]
    return result


def standalone_classes(words):
    """Build the planner's classes from the categories that can start a phrase.

    Two forms can share a category but attach differently (for instance,
    category 9 occurs on both a verb and an adjective). Keep the attachment
    family in the lookup key. Class numbers 128..165 are part of the word
    format, with the unqualified verb at 151.
    """
    families = {'verb': {5, 6, 7, 39}, 'adjective': {38, 40, 41, 42, 43},
                'copula': {12, 13, 14, 16}}
    categories = defaultdict(set)
    for variants in words.values():
        for key, _, forward, attachment, _, _ in variants:
            if not forward or not (attachment & 64) or key == 94:
                continue
            roles = [role for role, codes in families.items() if (attachment & 63) in codes]
            if len(roles) != 1:
                raise ValueError(f'Unknown standalone attachment {attachment}')
            categories[roles[0]].add(key)
    output = ['/* Phrase-initial function words. Index by attachment family and category. */']
    output.append('static const uint8_t jfw_family[64] = {')
    for family, (name, codes) in enumerate(families.items(), 1):
        output.append(f'    /* {name} */ ' + ' '.join(f'[{i}]={family},' for i in sorted(codes)))
    output.append('};')
    output.append('static const uint8_t jfw_position[][113] = {')
    groups = []
    for name in families:
        output.append(f'    {{ /* {name} */')
        verb = name == 'verb'
        for key in sorted(categories[name]):
            output.append(f'        [{key}]={128 + len(groups)},')
            groups.append((0, 0x11 if verb else 1, 0 if verb else 0x40, key))
        output.append('    },')
        if verb:
            if len(groups) != 23:
                raise ValueError('Unexpected number of verb classes')
            groups.append((0, 0x11, 0, 0))
    if len(groups) != 38:
        raise ValueError('Unexpected number of standalone classes')
    output.extend(['};', 'static const uint8_t jfw_features[][4] = {'])
    for row in groups:
        output.append('    {' + ','.join(map(str, row)) + '},')
    return output + ['};']


def generate():
    words = inventory()
    sounds = readings(words)
    keys, entries, letters, records = [], [], [], bytearray()
    for word, rows in words.items():
        raw = word.encode('cp932')
        if not 0 < len(word) <= 8 or len(raw) != 2 * len(word):
            raise ValueError(word)
        key = tuple(int.from_bytes(raw[i:i+2], 'big') for i in range(0, len(raw), 2))
        keys.append(key)
        spelling = len(letters)
        letters.extend(key)
        # Reuse an entire ordered set of analyses unless the two searches
        # require different accent classes. The phrase planner still consumes
        # variable-length records containing its five grammar fields.
        def pack(direction):
            offset = len(records)
            for i, row in enumerate(rows):
                morae = sounds[word, i]
                records.extend((6 + len(morae), row[0], row[direction], *row[3:], *morae))
            return offset
        reverse = pack(1)
        if not rows[0][2]:
            forward = None
        elif all(row[1] == row[2] for row in rows):
            forward = reverse
        else:
            forward = pack(2)
        entries.append((spelling, len(key), len(rows), reverse, forward))
    if len(records) > 32767 or len(letters) > 65535 or len(keys) != len(set(keys)):
        raise ValueError('Function-word memory layout')
    out = ['/* Generated by tools/generate_japanese_functions.py.',
           ' * Ordered grammar fields remain compatibility data. */']
    for name, kind, values in [('readings', 'uint8_t', records), ('letters', 'uint16_t', letters)]:
        out.append(f'static const {kind} jfw_{name}[] = {{')
        for i in range(0, len(values), 16):
            out.append('    ' + ','.join(map(str, values[i:i+16])) + ',')
        out.append('};')
    for reverse, name in ((False, 'forward'), (True, 'reverse')):
        out.append(f'static const struct jfw_entry jfw_{name}[] = {{')
        for i in sorted(range(len(keys)), key=lambda i: keys[i][::-1] if reverse else keys[i]):
            spelling, length, count, rev, fwd = entries[i]
            offset = rev if reverse else fwd
            if offset is not None:
                out.append(f'    {{{spelling},{offset},{length},{count}}},')
        out.append('};')
    out.extend(standalone_classes(words))
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    text = generate()
    if args.check:
        if text != OUTPUT.read_text(encoding='ascii'):
            raise SystemExit(f'Stale generated file {OUTPUT.name}')
    else:
        OUTPUT.write_bytes(text.encode('ascii'))
