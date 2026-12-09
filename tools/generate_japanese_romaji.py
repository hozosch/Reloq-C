#!/usr/bin/env python3
"""Generate romaji syllable mappings from the attributed BSD source."""
import argparse
import ast
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/japanese_romaji/roma_dic_maker.py'
DESTINATION = ROOT / 'src/reloq_japanese_romaji_data.inc'
SHA256 = '8742df2bc4df08712f6aad03a35197b21faceac856bf56ae5a816a8ef17e72c5'
CUSTOM = ROOT / 'data/japanese_romaji/nvdajp-custom-dic.csv'
CUSTOM_SHA256 = '6acb5ba91162182061ae109220ff701caf3a62c97aab2c398811c55956e37d10'

def custom_words():
    raw = CUSTOM.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CUSTOM_SHA256:
        raise ValueError('Custom dictionary snapshot changed')
    result = {}
    for row in csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')):
        if len(row) < 12:
            raise ValueError('Unexpected custom dictionary record')
        key = unicodedata.normalize('NFKC', row[0]).casefold()
        kana = row[11]
        if not re.fullmatch('[a-z]{2,}', key) or not kana:
            continue
        if any(not 0x30a1 <= ord(c) <= 0x30ff for c in kana):
            continue
        if len(kana.encode('utf-8')) > 12 * len(key):
            continue
        result.setdefault(key, kana)
    return result


def generate():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError('Romaji source snapshot changed')
    module = ast.parse(raw.decode('utf-8'))
    assignments = [node for node in module.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == 'romadic'
                           for target in node.targets)]
    if len(assignments) != 1:
        raise ValueError('Romaji source table not found uniquely')
    entries = ast.literal_eval(assignments[0].value)
    if len(entries) != 180:
        raise ValueError('Unexpected romaji source table size')
    result = {}
    for word, kana, _mora in entries:
        if not re.fullmatch('[a-z]{1,4}', word) or word in result:
            raise ValueError('Unexpected romaji key')
        if not kana or any(not 0x30a1 <= ord(c) <= 0x30ff for c in kana):
            raise ValueError('Unexpected romaji reading')
        result[word] = kana
    lines = [
        '/* Generated from nishimotz/libkuraji-jtalk-dic romadic and custom CSV; BSD 3-Clause.',
        ' * See data/japanese_romaji/README.md and tools/generate_japanese_romaji.py. */',
        'static const struct romaji_entry romaji_entries[] = {'
    ]
    for word, kana in sorted(result.items()):
        lines.append('    {' + json.dumps(word) + ', ' + json.dumps(kana, ensure_ascii=False) + '},')
    lines += ['};', 'static const struct romaji_entry latin_word_entries[] = {']
    for word, kana in sorted(custom_words().items()):
        lines.append('    {' + json.dumps(word) + ', ' + json.dumps(kana, ensure_ascii=False) + '},')
    return '\n'.join(lines + ['};', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    content = generate()
    if args.check:
        if DESTINATION.read_text(encoding='utf-8') != content:
            raise SystemExit('Japanese romaji data needs regeneration')
        print('Japanese romaji data matches the pinned BSD source')
    else:
        DESTINATION.write_text(content, encoding='utf-8')
        print(f'Generated {DESTINATION.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
