"""Match Japanese readings to the 2.4.2 index and retain unmatched data.

This is the compatibility step. It never writes historical pronunciations to
the new source pool. The ordering, surface inventory, grammatical attributes
and residual inline readings in japanese_words.inc remain original-derived.
"""
import argparse
from collections import defaultdict, Counter
import hashlib
from pathlib import Path

from audit_issue81_payloads import arrays
from generate_japanese_naist import (
    ACCENT_PREFIX, JP, POOL, ROOT, ROWS, UNSPECIFIED,
    aligned_parts, supplemental_parts, variant_parts, allowed, annotate, character_parts, compose, inferred_parts,
    join_accent, naist_parts, pool, save, written_parts, boundary, additional_parts,
)

ORIGINAL = '15855883b92b1b877658b9d2c4ba8af540341f32a981b062508b0eab14794b64'
LONG = {'ｂ７４７ｘ': 17, '岡本工作機械製作所': 16, '三井住友海上火災保険': 17,
        '電通国際情報サービス': 16, '日本色材工業研究所': 16, '放電精密加工研究所': 16}


def original(source):
    path = source / JP.relative_to(ROOT) / 'japanese_words.inc'
    if hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() != ORIGINAL:
        raise ValueError('Use the unmodified Japanese word banks from ReLoq 2.4.2')
    banks = {int(name.split('_')[-1]): data for name, data in arrays(path, r'japanese_words_\d+')}
    groups = {}
    words = {}

    def visit(prefix, offset, span):
        level = len(prefix) // 2
        page = level * 10 + (offset >> 17)
        data = banks[page]
        at = offset & 0x1ffff
        end = at + span
        assert level < 10 and (page, at) not in groups and data[end] == 255
        nodes = groups[page, at] = []
        while at < end:
            assert data[at] == 255
            key = data[at+1:at+3]
            assert not nodes or nodes[-1][0] < key
            a, b = divmod(data[at+3], 16)
            at += 4
            child = size = 0
            for v in data[at:at+a]:
                child = child*128 + v
            for v in data[at+a:at+a+b]:
                size = size*128 + v
            at += a+b
            address = None
            if size:
                address = visit(prefix + key, child, size)
            limit = data.index(255, at)
            assert limit <= end
            word = (prefix+key).decode('cp932')
            choices = []
            while at < limit:
                accent, length = divmod(data[at], 16)
                # A four-bit field has wrapped at sixteen on these six leaves.
                if word in LONG:
                    assert not choices and limit-at == LONG[word]+4 and length == LONG[word] % 16
                    length = LONG[word]
                assert length and at + 4 + length <= limit
                choices.append((data[at+1:at+4], bytes([accent])+data[at+4:at+4+length]))
                at += 4+length
            if choices:
                assert word not in words
                words[word] = choices
            nodes.append((key, address, word, prefix + key))
        assert at == end
        return page, end - span

    visit(b'', 0, 0x189f0)
    assert len(words) == 128587 and LONG.keys() <= words.keys()
    return groups, words


def varint(value):
    out = bytearray([value & 127])
    while value >= 128:
        value >>= 7
        out.append(value & 127)
    return out[::-1]


def pack(records):
    """Build a fresh radix tree from spellings and their ordered candidates.

    Only the word list and per-word choices are compatibility inputs. No
    original branch nodes, character codes or storage boundaries are used.
    """
    from generate_japanese_extensions import extensions
    special = extensions({c for word in records for c in word})
    levels = [defaultdict(dict) for _ in range(10)]
    for word in records:
        if not 1 <= len(word) <= len(levels):
            raise ValueError(f'Unsupported key length for {word}')
        prefix = ''
        for depth, char in enumerate(word):
            key = special[char].to_bytes(2, 'big') if char in special else char.encode('cp932')
            if len(key) != 2 or 255 in key or key.decode('cp932') != char:
                raise ValueError(f'Invalid index character {char}')
            levels[depth][prefix][key] = prefix + char
            prefix += char

    children = {}
    root_starts = []
    pages = [bytearray() for _ in levels]
    for depth in reversed(range(len(levels))):
        out = pages[depth]
        ranges = {}
        for prefix, siblings in sorted(levels[depth].items()):
            start = len(out)
            for key, word in sorted(siblings.items()):
                if depth == 0:
                    # CP932 lead bytes 81..9F and E0..FC have distinct
                    # low six bits. Folding those ranges preserves order.
                    lead = key[0]
                    if not (0x81 <= lead <= 0x9f or 0xe0 <= lead <= 0xfc):
                        raise ValueError(f'Unsupported lead byte in {word}')
                    bucket = int.from_bytes(key, 'big') & 0x3fff
                    root_starts.extend([len(out)] * (bucket + 1 - len(root_starts)))
                child = span = b''
                if word in children:
                    offset, size = children[word]
                    child, span = varint(offset), varint(size)
                    if max(len(child), len(span)) > 4:
                        raise ValueError(f'Index too large at {word}')
                out.append(255)
                out.extend(key)
                out.append(len(child)*16 + len(span))
                out.extend(child)
                out.extend(span)
                out.extend(records.get(word, b''))
            ranges[prefix] = (start, len(out) - start)
        children = ranges
        out.append(255)
    lines = ['/* Japanese spelling index generated by tools/migrate_japanese_words.py.',
             ' * The inventory, ordering of alternatives and overrides are',
             ' * original-derived. See NOTICE and the Japanese dependency audit. */',
             '#include <stdint.h>', '#include <stddef.h>',
             'struct jp_word_bank {const uint8_t *data;uint32_t size;};']
    for page, out in enumerate(pages):
        lines.append(f'static const uint8_t japanese_words_{page}[{len(out)}]={{')
        for start in range(0, len(out), 24):
            lines.append(' ' + ','.join(map(str, out[start:start+24]))+',')
        lines.append('};')
    root_starts.extend([len(pages[0])-1] * (16385-len(root_starts)))
    assert len(root_starts) == 16385 and root_starts[0] == 0
    lines.append('static const uint32_t jp_root_starts[16385] = {')
    for start in range(0, len(root_starts), 16):
        lines.append(' '+','.join(map(str, root_starts[start:start+16]))+',')
    lines.append('};')
    lines.append('static const struct jp_word_bank japanese_words[10]={')
    lines.extend(f' {{japanese_words_{p},{len(out)}}},' for p, out in enumerate(pages))
    return '\n'.join(lines + ['};', ''])


def find_reading(word, value, lexicon, *, joins=False, iteration=False):
    """Match both the written form and the sounds, consuming both completely.

    At each pair of boundaries only the accent can affect the next join.
    Keep the least modified path per accent. Prefer a direct pronunciation
    even when splitting it could produce a different accent.
    """
    target = value[1:]
    paths = [dict() for _ in range(len(word)+1)]
    paths[0][0, UNSPECIFIED] = (0, 0, ())
    for start, states in enumerate(paths[:-1]):
        if not states:
            continue
        for end in range(start+1, len(word)+1):
            piece = word[start:end]
            repeat = (iteration and start > 0 and piece == '々'
                      and '一' <= word[start-1] <= '鿿')
            for part, key in lexicon.get(word[start-1] if repeat else piece, ()):
                if key.startswith('t') and (start or end < len(word)):
                    continue
                for (offset, accent), (size, changes, keys) in states.items():
                    token = key
                    if not part.morae and (not start or end == len(word)):
                        continue
                    if not target.startswith(part.morae, offset):
                        if not joins or not offset:
                            continue
                        rule = next((name for name, sounds in boundary(part.morae, target[offset-1])
                                     if target.startswith(sounds, offset)), None)
                        if not rule:
                            continue
                        token = key + ':' + rule
                    if repeat:
                        token = 'd' + token
                    stop = offset + len(part.morae)
                    if (end == len(word)) != (stop == len(target)):
                        continue
                    if not allowed(key, not start, target[stop:]):
                        continue
                    a = join_accent(accent, offset, part) if start else part.accent
                    path = (size+1, changes+int(not token.isdigit()), keys+(token,))
                    old = paths[end].get((stop, a))
                    if old is None or path < old:
                        paths[end][stop, a] = path
    if not paths[-1]:
        return None

    def priority(item):
        (_, accent), (size, changes, keys) = item
        return (size > 1, changes, size, accent != value[0], keys)

    return min(paths[-1].items(), key=priority)[1][2]


def migrate(source, csv, check):
    words = original(source)[1]
    surfaces = {word[i:j] for word in words for i in range(len(word))
                for j in range(i+1, len(word)+1)}
    parts = naist_parts(csv, surfaces=surfaces)
    lexicon = defaultdict(list)
    seen = set()
    for key, part in parts.items():
        # Keep distinct boundary restrictions. Equal parts with the same
        # operations use the first matching row in CSV order.
        identity = part, key.lstrip('0123456789')
        if identity not in seen:
            seen.add(identity)
            lexicon[part.surface].append((part, key))
    links = {}
    selected = {}
    remaining = []
    for word, choices in words.items():
        for _, value in choices:
            recipe = find_reading(word, value, lexicon)
            if recipe:
                links[word, value] = recipe
            else:
                remaining.append((word, value))
    # Restrict character-based decompositions to otherwise unmatched words.
    anchored = {}
    for build in (character_parts, inferred_parts, written_parts, additional_parts, aligned_parts, supplemental_parts, variant_parts):
        missing = {word[i:j] for word, _ in remaining for i in range(len(word))
                   for j in range(i+1, len(word)+1)}
        if build is inferred_parts:
            inferred = build(csv, surfaces=missing)
            anchored = {k: v for k, v in inferred.items() if k.startswith('m')}
            extra = {k: v for k, v in inferred.items() if k not in anchored}
        elif build in (aligned_parts, variant_parts):
            extra = build(csv, surfaces=missing)
        else:
            extra = build(surfaces=missing)
        if build is additional_parts:
            # Do not displace a previously confirmed, simpler reading.
            extra.update(anchored)
        parts.update(extra)
        for key, part in extra.items():
            lexicon[part.surface].append((part, key))
        unmatched = []
        for word, value in remaining:
            recipe = find_reading(word, value, lexicon,
                                  joins=build in (written_parts, additional_parts, aligned_parts, supplemental_parts, variant_parts),
                                  iteration=build in (additional_parts, aligned_parts, supplemental_parts, variant_parts))
            if recipe:
                links[word, value] = recipe
            else:
                unmatched.append((word, value))
        remaining = unmatched
    for (word, value), recipe in links.items():
        spelling, source_value = compose(recipe, parts)
        assert word == spelling and value[1:] == source_value[1:]
        selected[recipe] = spelling, source_value
    # Select an independently estimated accent only if it preserves a
    # candidate and cannot displace another exact match for this recipe.
    from japanese_naist_accent import predictions
    accents = defaultdict(set)
    for (_, value), seq in links.items():
        accents[seq].add(value[0])
    pending = {seq: entry for seq, entry in selected.items()
               if entry[1][0] not in accents[seq]}
    alternatives = set()
    for seq, estimate in predictions(csv, pending).items():
        if estimate in accents[seq]:
            word, value = selected[seq]
            alternatives.add(seq)
            selected[seq] = word, bytes([estimate]) + value[1:]
    print('estimated sequences', len(alternatives), flush=True)
    tagged = annotate(csv, selected)
    indexes, text = pool(tagged)
    counts = Counter()
    records = {}
    for word, choices in words.items():
        result = bytearray()
        hits = 0
        for attr, value in choices:
            n = len(value)-1
            recipe = links.get((word, value))
            if recipe:
                source_value = selected[recipe][1]
                packed = tagged[recipe][1]
                mask = sum(1 << i for i in range(3) if packed[i] == attr[i])
                # Bit three extends the high-nibble length for long
                # compounds, retaining all three independent field bits.
                header = (n << 4) if n <= 15 else (((n-15) << 4) | 8)
                result.append(header | mask)
                for i, field in enumerate(('first', 'second', 'pos')):
                    if mask & (1 << i):
                        counts['source_' + field] += 1
                    else:
                        result.append(attr[i])
                counts['pair'] += mask & 3 == 3
                counts['full'] += mask == 7 and source_value[0] == value[0]
                if recipe in alternatives and source_value[0] == value[0]:
                    counts['estimated_accent'] += 1
                if any(key.startswith(('e', 'f')) for key in recipe):
                    kind = 'variant'
                elif any(key.startswith(('y', 'w')) for key in recipe):
                    kind = 'supplemental'
                elif any(key.startswith(('a', 'b', 'h', 'i', 't')) for key in recipe):
                    kind = 'aligned'
                elif any(key.startswith(('j', 's', 'd')) for key in recipe):
                    kind = 'number_stem_or_iteration'
                elif any(key.startswith('x') or ':' in key for key in recipe):
                    kind = 'boundary_or_symbol'
                elif any(key.startswith('m') for key in recipe):
                    kind = 'anchored_name'
                elif any(key.startswith('n') for key in recipe):
                    kind = 'name'
                elif any(key.startswith('o') for key in recipe):
                    kind = 'okurigana'
                elif any(key.startswith('u') for key in recipe):
                    kind = 'unihan'
                elif any(key.startswith('k') for key in recipe):
                    kind = 'kana'
                elif len(recipe) > 1:
                    kind = 'compound'
                elif recipe[0].isdigit():
                    kind = 'direct'
                else:
                    kind = 'alternate'
                if source_value[0] != value[0]:
                    result.append(ACCENT_PREFIX + value[0])
                    kind += '_retained_accent'
                counts[kind] += 1
                result.extend(indexes[packed])
                hits += 1
            elif n > 15:
                raise ValueError(f'No generated reading for long compound {word}')
            else:
                result.extend(bytes([n, value[0]]) + attr + value[1:])
        assert 255 not in result
        records[word] = result
        counts['readings'] += len(choices)
        counts['replaced'] += hits
        counts['all'] += hits == len(choices)
        counts['mixed'] += 0 < hits < len(choices)
    print(dict(counts), 'sequences', len(selected), 'distinct readings', len(indexes))
    assert counts['direct'] + counts['direct_retained_accent'] == 77589
    save(ROWS, ''.join(' '.join(keys)+(' @' if keys in alternatives else '')+'\n' for keys in sorted(selected)), check)
    save(POOL, text, check)
    save(JP / 'japanese_words.inc', pack(records), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    migrate(args.reference_source, args.naist, args.check)
