#!/usr/bin/env python3
"""Compile a compact, independent CMUdict pronunciation index.

The input is the pinned CMUdict source and the pinned CMU-trained model's
phone alphabet. No legacy tables or reference-synthesizer output are used.
All spellings and pronunciation variants remain attributable to CMUdict.
"""
import argparse
import hashlib
from pathlib import Path
import re
import struct

from generate_japanese_latin_oov import MODEL, MODEL_SHA256
from generate_japanese_loanwords import CMUDICT_SHA256

MAGIC = b'RJPCMU01'
VERSION = 1
BLOCK_SIZE = 32
HEADER = struct.Struct('<8s7I32s')
DIRECTORY = struct.Struct('<I')
ENTRY = re.compile(r"([a-z]+(?:'[a-z]+)*)(?:\(([0-9]+)\))? +([A-Z0-9 ]+)(?: *#.*)?$")


def phone_alphabet(model):
    raw = model.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MODEL_SHA256:
        raise ValueError('Unexpected independent model hash')
    phones = set()
    for line in raw.decode('ascii').splitlines():
        if line and not line.startswith('#'):
            label = line.split('\t')[2]
            if label != '-':
                phones.update(label.split('+'))
    return sorted(phones)


def compile_cmu(source, model=MODEL):
    raw = source.read_bytes()
    digest = hashlib.sha256(raw).digest()
    if digest.hex() != CMUDICT_SHA256:
        raise ValueError('Unexpected CMUdict source hash')
    phones = phone_alphabet(model)
    code = {phone: i + 1 for i, phone in enumerate(phones)}
    words = {}
    for line in raw.decode('utf8').splitlines():
        match = ENTRY.fullmatch(line)
        if not match:
            continue
        word, number, value = match.groups()
        tokens = value.split()
        if not tokens or any(phone not in code for phone in tokens):
            raise ValueError('Unexpected CMUdict phoneme in ' + word)
        variant = int(number or '1')
        variants = words.setdefault(word, {})
        if variant in variants:
            raise ValueError('Duplicate CMUdict variant for ' + word)
        variants[variant] = tokens
    data = bytearray()
    offsets = []
    previous = ''
    max_variants = 0
    for row, (word, variants) in enumerate(sorted(words.items())):
        if row % BLOCK_SIZE == 0:
            previous = ''
            offsets.append(len(data))
        prefix = 0
        while prefix < min(len(word), len(previous)) and word[prefix] == previous[prefix]:
            prefix += 1
        suffix = word[prefix:].encode('ascii')
        if prefix > 255 or not 1 <= len(suffix) <= 255 or not 1 <= len(variants) <= 255:
            raise ValueError('Word or variant count does not fit compact format')
        data.extend((prefix, len(suffix), len(variants)))
        data.extend(suffix)
        for number, tokens in sorted(variants.items()):
            if number > 255 or len(tokens) > 255:
                raise ValueError('Pronunciation does not fit compact format')
            data.extend((number, len(tokens)))
            data.extend(code[phone] for phone in tokens)
        max_variants = max(max_variants, len(variants))
        previous = word
    directory_offset = HEADER.size
    data_offset = directory_offset + len(offsets) * DIRECTORY.size + len(phones) * 4
    total = data_offset + len(data)
    if total > 0xffffffff:
        raise ValueError('Index too large')
    output = bytearray(HEADER.pack(MAGIC, VERSION, len(words), len(offsets), BLOCK_SIZE,
                                   directory_offset, data_offset, total, digest))
    output.extend(b''.join(DIRECTORY.pack(offset) for offset in offsets))
    output.extend(b''.join(phone.encode('ascii').ljust(4, b'\0') for phone in phones))
    output.extend(data)
    return bytes(output), {'words': len(words), 'blocks': len(offsets),
                           'max_variants': max_variants, 'phones': len(phones), 'bytes': total}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    output, stats = compile_cmu(args.source)
    if args.check:
        if args.output.read_bytes() != output:
            raise SystemExit('Compiled CMUdict index differs from its pinned source')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temp = args.output.with_name(args.output.name + '.tmp')
        temp.write_bytes(output)
        temp.replace(args.output)
    print('Independent compact CMUdict:', stats,
          'sha256=' + hashlib.sha256(output).hexdigest())


if __name__ == '__main__':
    main()
