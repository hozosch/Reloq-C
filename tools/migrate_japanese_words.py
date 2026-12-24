"""Match Japanese readings to the 2.4.2 index and retain unmatched data.

This is the compatibility step. It never writes historical pronunciations to
the new source pool. The ordering, surface inventory, grammatical attributes
and residual inline readings in japanese_words.inc remain original-derived.
"""
import argparse
from collections import defaultdict, Counter
import hashlib
import re
from pathlib import Path

from audit_issue81_payloads import arrays
from japanese_native_index import pack
from generate_japanese_native import COMPAT, fingerprint, source_orders
from generate_japanese_naist import (
    connection_features,
    ACCENT_PREFIX, JP, POOL, ROOT, ROWS, UNSPECIFIED,
    aligned_parts, anchored_parts, supplemental_parts, variant_parts, paired_parts,
    component_parts, interior_parts, allowed, annotate,
    character_parts, compose, inferred_parts,
    join_accent, naist_parts, pool, save, written_parts, boundary, additional_parts,
)

ORIGINAL = '15855883b92b1b877658b9d2c4ba8af540341f32a981b062508b0eab14794b64'
LONG = {'ｂ７４７ｘ': 17, '岡本工作機械製作所': 16, '三井住友海上火災保険': 17,
        '電通国際情報サービス': 16, '日本色材工業研究所': 16, '放電精密加工研究所': 16}


# Reviewed native Katakana, separate from the Latin front end. Only
# the spelling is specified. The common encoder supplies every mora.
REVIEWED = 'カヤバ パル ボニータ ホーネン ナカボーテック ポシェット フクシマフーズ サイバーエージェント アチーヴ リヴァプール'.split()


# Require the remaining part of each mixed word to match in full. An
# edge is taken directly from its written Katakana, never from Latin text.
MIXED = 'カヤバ工業 カワチ薬品 ミロク情報サービス ミロク製作所 伊藤忠エネクス 東京エネシス'.split()
REVISED = REVIEWED + MIXED + ['オーヴン']


def literal_recipe(word, prior, parts, lexicon):
    edges = re.fullmatch('([ァ-ヶー]*)([一-鿿]*)([ァ-ヶー]*)', word)
    if not edges:
        raise ValueError(f'Unsupported Katakana spelling {word}')
    left, middle, right = edges.groups()

    def kana(text):
        if not text:
            return (), b''
        key = 'k' + ''.join(f'{ord(c):04X}' for c in text)
        return (key,), parts[key].morae

    head, start = kana(left)
    tail, end = kana(right)
    core = ()
    if middle:
        sounds = prior[1+len(start):len(prior)-len(end)]
        core = find_reading(middle, bytes([UNSPECIFIED])+sounds, lexicon, joins=True)
        if not core or compose(core, parts)[1][1:] != sounds:
            raise ValueError(f'Unmatched non-Katakana component of {word}')
    recipe = head + core + tail
    spelling, generated = compose(recipe, parts)
    if (spelling != word or prior[0] >= len(generated) or prior[1:] == generated[1:]
            or (middle and len(prior) != len(generated))):
        raise ValueError(f'Invalid literal reading for {word}')
    return recipe, prior[:1] + generated[1:]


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


def find_reading(word, value, lexicon, *, joins=False, iteration=False, rendaku=False):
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
                        surface = piece if rendaku else ''
                        rule = next((name for name, sounds in boundary(part.morae, target[offset-1], surface)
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


def compatibility(words, links, tagged, orders):
    """Export just the differences. No old graph, page or pool offsets."""
    ids = {seq: i for i, seq in enumerate(sorted(tagged), 1)}
    groups = defaultdict(list)
    alternatives = []
    ranked = 0
    for word, choices in sorted(words.items()):
        items = []
        has_source = False
        for attr, value in choices:
            seq = links.get((word, value))
            if seq is None:
                items.append('!' + (attr + value).hex())
                continue
            has_source = True
            spelling, profile = tagged[seq]
            if word != spelling or value[1:] != profile[4:]:
                raise ValueError(f'Inconsistent recipe for {word}')
            fields = ''.join('--' if a == b else f'{a:02x}'
                             for a, b in zip(attr + value[:1], profile[:4], strict=True))
            if len(choices) == 1:
                if fields != '--------':
                    groups[fields].append(ids[seq])
                break
            items.append(str(ids[seq]) + ('' if fields == '--------' else '/' + fields))
        else:
            # A repeated ID, extra inline reading or different order
            # requires the whole explicit list, including its duplicates.
            if tuple(item.partition('/')[0] for item in items) == orders.get(word):
                for item in items:
                    key, sep, fields = item.partition('/')
                    if sep:
                        groups[fields].append(int(key))
                ranked += 1
                continue
            if not has_source:
                items.insert(0, '=' + word.encode().hex())
            alternatives.append(' '.join(items))
    lines = []
    for fields, members in sorted(groups.items()):
        indices = sorted(members)
        for start in range(0, len(indices), 16):
            lines.append('@' + fields + ' ' + ' '.join(map(str, indices[start:start+16])))
    body = '\n'.join(lines + alternatives + [''])
    print(f'{ranked} complete alternative orders from NAIST costs')
    return fingerprint(tagged, body, orders) + '\n' + body


def migrate(source, csv, check):
    words = original(source)[1]
    # Keep original() byte-exact for audits. Reduce each candidate by
    # its actual class, including inline and ambiguous pronunciations.
    for word, choices in words.items():
        words[word] = [(bytes(connection_features(*attr, len(value)-1, len(word))) + attr[2:], value)
                       for attr, value in choices]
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
    late = (additional_parts, aligned_parts, supplemental_parts, variant_parts,
            component_parts, interior_parts, paired_parts, anchored_parts)
    for build in (character_parts, inferred_parts, written_parts, *late):
        missing = {word[i:j] for word, _ in remaining for i in range(len(word))
                   for j in range(i+1, len(word)+1)}
        if build is inferred_parts:
            inferred = build(csv, surfaces=missing)
            anchored = {k: v for k, v in inferred.items() if k.startswith('m')}
            extra = {k: v for k, v in inferred.items() if k not in anchored}
        elif build in (aligned_parts, variant_parts, component_parts, interior_parts,
                       paired_parts, anchored_parts):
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
                                  joins=build is written_parts or build in late,
                                  iteration=build in late,
                                  rendaku=build in (paired_parts, anchored_parts))
            if recipe:
                links[word, value] = recipe
            else:
                unmatched.append((word, value))
        remaining = unmatched
    # Do this last so a reviewed change cannot affect the source match
    # of another spelling. Keep class, flags and pitch from the same slot.
    for word in REVISED:
        (attr, prior), = words[word]
        if (word, prior) not in remaining:
            raise ValueError(f'Unexpected Katakana review candidate {word}')
        recipe, value = literal_recipe(word, prior, parts, lexicon)
        words[word] = [(attr, value)]
        links[word, value] = recipe
    for (word, value), recipe in links.items():
        spelling, source_value = compose(recipe, parts)
        assert word == spelling and value[1:] == source_value[1:]
        selected[recipe] = spelling, source_value
    # Select an independently estimated accent only if it preserves a
    # candidate and cannot displace another exact match for this recipe.
    from japanese_naist_accent import ESTIMATORS, form_defaults
    form_defaults(csv, selected)
    accents = defaultdict(set)
    for (_, value), seq in links.items():
        accents[seq].add(value[0])
    pending = {seq: entry for seq, entry in selected.items()
               if entry[1][0] not in accents[seq]}
    alternatives = {}
    for marker, predict in ESTIMATORS.items():
        for seq, estimate in predict(csv, pending).items():
            if estimate in accents[seq]:
                word, value = pending.pop(seq)
                alternatives[seq] = marker
                selected[seq] = word, bytes([estimate]) + value[1:]
    print('estimated sequences', Counter(alternatives.values()), flush=True)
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
                if any(key.startswith('q') for key in recipe):
                    kind = 'anchored_component'
                elif any(key.startswith(('c', 'g', 'z', 'r', 'v', 'l')) for key in recipe):
                    kind = 'component'
                elif any(key.startswith(('e', 'f')) for key in recipe):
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
    save(ROWS, ''.join(' '.join(keys)+(' '+alternatives[keys] if keys in alternatives else '')+'\n' for keys in sorted(selected)), check)
    save(COMPAT, compatibility(words, links, tagged, source_orders(csv, tagged)), check)
    save(POOL, text, check)
    save(JP / 'japanese_words.inc', pack(records), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    migrate(args.reference_source, args.naist, args.check)
