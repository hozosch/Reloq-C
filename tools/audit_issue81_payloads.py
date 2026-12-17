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


def english_exceptions(reference):
    """Check retained records against 2.4.2, including both stress fields.

    Only used by the audit. No spelling or pronunciation data are written.
    """
    if len(reference) != 61254:
        raise ValueError('Expected the 2.4.2 English spelling group')
    base = 0xae90

    def vector(start, count):
        return struct.unpack_from(f'<{count}h', reference, base + start)

    def segments(start, offsets):
        points = vector(offsets, 971)
        return [reference[base+start+a:base+start+b] for a, b in zip(points, points[1:])]

    original = set(zip(segments(0, 6848), segments(3384, 8792), segments(6216, 10736),
                       vector(12680, 970), vector(14624, 970)))
    path = Path(__file__).resolve().parents[1] / 'vendor/openevv61/rom/jajp/legacy_english_context.inc'
    rows = []
    group = None
    counts = {}
    for line in path.read_bytes().splitlines():
        declaration = re.search(rb'jp_(suffix|end|context)_exceptions\[\]', line)
        if declaration:
            group = declaration[1]
            counts[group] = 0
            initial = b''
            continue
        if not line.lstrip().startswith(b'{'):
            continue
        match = re.fullmatch(rb'    \{"([^"]+)", "([^"]*)", "([^"]*)", (\d+), (-?\d+)\},', line)
        if not match:
            raise ValueError('Malformed English exception')
        key, sounds, resume, weight, previous = match.groups()
        counts[group] += 1
        if group != b'suffix' and (key[:1] < initial or b'@' in key[:2] or len(key) < 2):
            raise ValueError('Exception order or literal prefix changed')
        if group == b'suffix' and not (re.fullmatch(rb'![a-z]{4}#', key) and
                                       sounds.startswith(b'!')):
            raise ValueError('Lexical suffix length or marker changed')
        if (not key.endswith(resume) or
                (b'@' in key and (resume != b'@' or key.count(b'@') != 1))):
            raise ValueError('Lookahead must preserve the input suffix')
        if group == b'end' and (not key.endswith(b'#') or not 3 <= len(key) <= 7):
            raise ValueError('Word ending outside reader bounds')
        initial = key[:1]
        row = (key, sounds, resume, int(weight), int(previous))
        if row not in original or not (len(resume) < len(key) <= 8 and
                                       len(sounds) <= 8 and len(resume) <= 2):
            raise ValueError('Unexpected English exception or field width')
        rows.append(struct.pack('<9s9s3sbb', *row))
    if counts != {b'suffix': 4, b'end': 3, b'context': 69}:
        raise ValueError('Unexpected Japanese exception inventory')
    if len(rows) != len(set(rows)):
        raise ValueError('Repeated English exception')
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
            ('obsolete_lexical_indexes', 0x62d8, 0x84d8),
            ('english_index', 0x84d8, 0x85c8),
            ('obsolete_variant_index', 0x85c8, 0x9568),
            ('kana_and_spelling', 0x9838, 0x9838+548),
            ('width', 0x9838+553, 0x9838+895),
            ('roman_to_kana', 0xa1b8, 0xae90),
            ('english_to_roman', 0xae90, 61254)):
        yield group, tables[start:end]
    # Overlaps the English group semantically. Count the retained
    # original exceptions separately in the new record layout.
    for row in english_exceptions(tables):
        yield 'english_context_records', row
    for name, body in arrays(jp / 'rom_dict_jajp.c', r'jajp_s_sz\w+\d+'):
        key = re.sub(r'\d+$', '', name.removeprefix('jajp_s_sz'))
        yield 'dictionary_' + key, body
        # The compact supplement keeps original records even though the
        # complete padded pages are gone. Count them separately (overlap).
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
