#!/usr/bin/env python3
"""Compare selected 2.4.2 data with a little-endian ReLoq core.

This diagnostic reports exact byte matches only. A missing sequence may be
unlinked, rearranged, optimized, or encoded differently. Source provenance
and license review are separate from binary similarity. No data are emitted.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

ARRAY = re.compile(
    r'\bconst\s+(uint8_t|unsigned char|int16_t|int32_t)\s+(\w+)\[(\d*)\]'
    r'\s*(?:__attribute__\(\(aligned\(8\)\)\))?\s*=\s*\{([^{}]+)\};')
CODE = {'uint8_t': 'B', 'unsigned char': 'B', 'int16_t': 'h', 'int32_t': 'i'}


def arrays(source, pattern):
    text = source.read_text(encoding='utf-8')
    for kind, name, size, body in ARRAY.findall(text):
        if not re.fullmatch(pattern, name):
            continue
        body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
        values = [int(x) for x in body.split(',') if x.strip()]
        length = int(size) if size else len(values)
        if len(values) > length or not values:
            raise ValueError(f'Unexpected initializer for {name}')
        values.extend([0] * (length - len(values)))
        yield name, struct.pack(f'<{length}{CODE[kind]}', *values)


def payloads(provider):
    jp = provider / 'rom/jajp'
    tables = dict(arrays(jp / 'rom_tables_jajp.c', 'dictman_tables'))['dictman_tables']
    if len(tables) != 61254:
        raise ValueError('Use the unmodified v2.4.2 tree for --reference-source')
    for group, start, end in (
            ('function_words_grammar_numbers', 0, 0x62d8),
            ('obsolete_lexical_indexes', 0x62d8, 0x84d8),
            ('english_index', 0x84d8, 0x85c8),
            ('obsolete_variant_index', 0x85c8, 0x9568),
            ('kana_and_spelling', 0x9838, 0x9838+548),
            ('width', 0x9838+553, 0x9838+895),
            ('roman_to_kana', 0xa1b8, 0xae90),
            ('english_to_roman', 0xae90, 61254)):
        yield group, tables[start:end]
    for name, body in arrays(jp / 'rom_dict_jajp.c', r'jajp_s_sz\w+\d+'):
        key = re.sub(r'\d+$', '', name.removeprefix('jajp_s_sz'))
        yield 'dictionary_' + key, body
    for group, source, pattern in (
            ('packed_japanese', 'rom/jajp/japanese_words.inc', r'japanese_words_\d+'),
            ('chinese_strings', 'rom/cjk/reloq_cjk_data.inc', 'chinese_strings'),
            ('xml_scanner', 'src/eci/ssml/eci_xmltok_tables.c', r'yy_\w+'),
            ('klatt_tables', 'src/klatt/klatt_tables.c', r'klatt_\w+')):
        for _, body in arrays(provider / source, pattern):
            yield group, body


def audit(source, libraries):
    binaries = [p.read_bytes() for p in libraries]
    groups = {}
    for key, block in payloads(source / 'vendor/openevv61'):
        group = groups.setdefault(key, {'blocks': 0, 'bytes': 0, 'hits': [0]*len(binaries)})
        group['blocks'] += 1
        group['bytes'] += len(block)
        for i, image in enumerate(binaries):
            group['hits'][i] += block in image
    expected = {'dictionary_Eng': 105, 'dictionary_Kana': 511, 'dictionary_Normal': 576,
                'dictionary_Tankan': 389, 'dictionary_TankanKana': 140,
                'dictionary_SuppD': 1, 'dictionary_SuppI': 1,
                'klatt_tables': 9, 'xml_scanner': 8, 'chinese_strings': 1}
    for key, count in expected.items():
        if groups[key]['blocks'] != count:
            raise ValueError(f'Unexpected v2.4.2 data for {key}')
    return {'libraries': [{'file': p.name, 'sha256': hashlib.sha256(image).hexdigest()}
                          for p, image in zip(libraries, binaries)],
            'blocks': groups}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('library', type=Path, nargs='+')
    opts = parser.parse_args()
    print(json.dumps(audit(opts.reference_source, opts.library), indent=2))
