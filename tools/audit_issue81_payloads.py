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
    r'\bconst\s+(uint8_t|unsigned char|uint16_t|int16_t|int32_t)\s+(\w+)\[(\d*)\]'
    r'\s*(?:__attribute__\(\(aligned\(8\)\)\))?\s*=\s*\{([^{}]+)\};')
CODE = {'uint8_t': 'B', 'unsigned char': 'B', 'uint16_t': 'H', 'int16_t': 'h', 'int32_t': 'i'}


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


def english_exceptions(reference):
    """Track the same 76 historical records even after their removal.

    These zero-based indices refer to the 2.4.2 table. They select the
    rows retained at c37d36d4. This test never feeds the generator.
    """
    if len(reference) != 61254:
        raise ValueError('Expected the 2.4.2 English spelling group')
    base = 0xae90

    def vector(start, count):
        return struct.unpack_from(f'<{count}h', reference, base + start)

    def segments(start, offsets):
        points = vector(offsets, 971)
        return [reference[base+start+a:base+start+b] for a, b in zip(points, points[1:])]

    original = list(zip(segments(0, 6848), segments(3384, 8792), segments(6216, 10736),
                        vector(12680, 970), vector(14624, 970), strict=True))
    indices = (12, 17, 18, 19, 142, 186, 191, *range(242, 263), 264, 266, 268, 270,
               273, 275, 277, 279, 280, 281, 286, 287, 288, 289, 300, 303, 304, 305,
               309, 311, 314, 323, 340, 341, 358, 359, 360, 361, 364, 366, 367, 369,
               370, 376, 378, 379, 380, 381, 387, 388, 397, 407, 417, 428, 453, 507,
               611, 649)
    rows = [struct.pack('<9s9s3sbb', *original[i]) for i in indices]
    if len(set(rows)) != 76:
        raise ValueError('Unexpected historical spelling inventory')
    return rows


def english_records(source):
    """Unpadded 2.4.2 rows, including all alternatives and duplicates."""
    for _, page in arrays(source, r'jajp_s_szEng\d+'):
        for start in range(0, len(page), 1000):
            pos = start
            while pos < start + 1000 and page[pos]:
                size, chars, count = page[pos:pos+3]
                if not chars or size != 7 + 2*chars + count or pos + size > start + 1000:
                    raise ValueError('Unexpected English record')
                yield page[pos:pos+size]
                pos += size


def matched_english_records(image, rows):
    """Find exact records in one scan. The first letter begins at byte 4."""
    if any(row[4] != 0x82 for row in rows):
        raise ValueError('Unexpected English key encoding')
    wanted = set(rows)
    found = set()
    for match in re.finditer(rb'\x82', image):
        start = match.start() - 4
        if start >= 0 and image[start] >= 9:
            row = image[start:start+image[start]]
            if row in wanted:
                found.add(row)
    return found


def payloads(provider):
    jp = provider / 'rom/jajp'
    tables = dict(arrays(jp / 'rom_tables_jajp.c', 'dictman_tables'))['dictman_tables']
    if len(tables) != 61254:
        raise ValueError('Use the unmodified v2.4.2 tree for --reference-source')
    for group, start, end in (
            ('function_words_grammar_numbers', 0, 0x62d8),
            # Report subranges separately: removing one number table
            # invalidates the aggregate even when the grammar survives.
            ('function_words', 0, 0x33b0),
            ('phrase_links', 0x33b0, 0x4120),
            ('accent_prefix', 0x4120, 0x4228),
            ('number_forms', 0x4228, 0x42a0),
            ('number_readings', 0x42a0, 0x4408),
            ('counter_dictionary', 0x4408, 0x5ab8),
            ('counter_classes', 0x5ab8, 0x62d8),
            ('word_classes', 0x9568, 0x9838),
            ('phrase_data', 0x9bb8, 0x9e88),
            ('number_characters', 0x9e88, 0x9e88+0x7b),
            ('counter_rules', 0x9e88+0x7b, 0x9e88+0x307),
            ('number_kanji', 0x9e88+0x307, 0xa1b8),
            ('obsolete_lexical_indexes', 0x62d8, 0x84d8),
            ('english_index', 0x84d8, 0x85c8),
            ('obsolete_variant_index', 0x85c8, 0x9568),
            ('kana_and_spelling', 0x9838, 0x9838+548),
            ('width', 0x9838+553, 0x9838+895),
            ('roman_to_kana', 0xa1b8, 0xae90),
            ('english_to_roman', 0xae90, 61254)):
        yield group, tables[start:end]
    for name, body in arrays(jp / 'rom_tables_jajp.c', r'numread_(m_sanTCodes|SINDX)'):
        yield name, body
    # Overlaps the English group semantically. Count the historical
    # exceptions separately in the former reader layout.
    for row in english_exceptions(tables):
        yield 'english_context_records', row
    for name, body in arrays(jp / 'rom_dict_jajp.c', r'jajp_s_sz\w+\d+'):
        key = re.sub(r'\d+$', '', name.removeprefix('jajp_s_sz'))
        yield 'dictionary_' + key, body
        # Track individual Latin records separately even after the
        # compact supplement and the padded pages are both gone.
        if key == 'SuppD':
            for start in range(0, len(body), 1000):
                pos = start
                while pos < start + 1000 and body[pos]:
                    end = pos + body[pos]
                    if end > start + 1000 or end < pos + 6:
                        raise ValueError('Unexpected supplement record')
                    first = int.from_bytes(body[pos+4:pos+6], 'big')
                    if 0x8260 <= first <= 0x8279 or 0x8281 <= first <= 0x829a:
                        yield 'supplement_latin_records', body[pos:end]
                    pos = end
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
    expected = {'english_context_records': 76, 'dictionary_Eng': 105, 'dictionary_Kana': 511, 'dictionary_Normal': 576,
                'dictionary_Tankan': 389, 'dictionary_TankanKana': 140,
                'dictionary_SuppD': 1, 'dictionary_SuppI': 1, 'supplement_latin_records': 45,
                'klatt_tables': 9, 'xml_scanner': 8, 'chinese_strings': 1}
    for key, count in expected.items():
        if groups[key]['blocks'] != count:
            raise ValueError(f'Unexpected v2.4.2 data for {key}')
    # The page match above cannot track individual entries after repacking.
    # Count reference rows with a match, including repeated identical rows.
    rows = list(english_records(source / 'vendor/openevv61/rom/jajp/rom_dict_jajp.c'))
    if len(rows) != 3254:
        raise ValueError('Unexpected English dictionary inventory')
    hits = []
    for image in binaries:
        found = matched_english_records(image, rows)
        hits.append(sum(row in found for row in rows))
    groups['english_records'] = {'blocks': len(rows), 'bytes': sum(map(len, rows)), 'hits': hits}
    return {'libraries': [{'file': p.name, 'sha256': hashlib.sha256(image).hexdigest()}
                          for p, image in zip(libraries, binaries)],
            'blocks': groups}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('library', type=Path, nargs='+')
    opts = parser.parse_args()
    print(json.dumps(audit(opts.reference_source, opts.library), indent=2))
