"""Build a direct Japanese word index from public inputs alone.

This is a candidate for comparison, never the default shipping dictionary.
Use the pinned NAIST CSV, Unicode data, optionally UniDic, Japan Post and e-Stat, and the
project's kana encoder and planner defaults. A noun can share its spelling
with a stem that needs an inflected ending.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from pathlib import Path
import re

from generate_japanese_extensions import OUTPUT, generate
from generate_japanese_naist import (
    ACCENT_PREFIX, DIGEST, JP, POOL, UNSPECIFIED, annotate, compose, encode, katakana, lengths,
    naist_parts, pool, row_class, unihan_chars, written_parts,
)
from generate_japanese_native import INDEX, linked
from japanese_naist_variants import entries, transcribe
from japanese_compound_nouns import affix_table
from japanese_compound_verbs import add_heads
from japanese_native_index import BEFORE_ENDING, ISOLATED, QUALIFIED_AREA, SCOPED_NAME, pack


def supported(word):
    if not re.fullmatch('[一-鿿々ぁ-ゖァ-ヶー豈-﫿]{1,10}', word):
        return False
    try:
        key = word.encode('cp932')
    except UnicodeEncodeError:
        return False
    return len(key) == 2*len(word) and key.decode('cp932') == word


def consensus(rows, profiles):
    """Abstain on any conflict or missing source row, independent of order."""
    accepted = {}
    rejected = set()
    for i, word in rows:
        result = profiles.get((str(i),))
        if not result:
            rejected.add(word)
            continue
        surface, profile = result
        if word != surface:
            raise ValueError(f'Unexpected direct spelling at NAIST row {i}')
        if UNSPECIFIED in profile or accepted.setdefault(word, profile) != profile:
            rejected.add(word)
    return {word: value for word, value in accepted.items() if word not in rejected}


def prefer(best, word, cost, key):
    """Retain a unique minimum cost. Even an unsupported sense can veto a tie."""
    prior = best.get(word)
    if prior is None or cost < prior[0]:
        best[word] = cost, key
    elif cost == prior[0] and key != prior[1]:
        best[word] = cost, None


# Ordinary digits already have standalone readings in the number parser.
# Place values and indefinite quantities can also occur in spelling mode,
# where the number parser deliberately declines them.
DIGITS = '一二三四五六七八九'
QUANTITIES = '十百千万億兆数何幾'
NOUN_TYPES = ('一般', 'サ変接続', '形容動詞語幹', '副詞可能')


def kanji_forms():
    """Keep the two Unicode sources separate when comparing preferred forms."""
    kana, roman, native = defaultdict(dict), defaultdict(dict), defaultdict(set)
    for char, values in unihan_chars():
        if not supported(char):
            continue
        for reading in values:
            if re.fullmatch('[ァ-ヶー]+', reading):
                kana[char][lengths(reading)] = None
            elif re.fullmatch('[ぁ-ゖ]+', reading):
                native[char].add(katakana(reading))
    for char, values in entries('kJapaneseOn'):
        if not supported(char):
            continue
        for value in values:
            reading = transcribe(value)
            if reading:
                roman[char][lengths(reading)] = None
    return kana, roman, native


def compound_split(speech, left, right):
    """Credit neither character if more than one division is possible."""
    pairs = [(r, speech[len(r):]) for r in left
             if speech.startswith(r) and speech[len(r):] in right]
    return pairs[0] if len(pairs) == 1 else None


def kanji_evidence(path, on, native):
    direct, counts = defaultdict(dict), defaultdict(Counter)
    seen = set()
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            word, speech = row[0], row[12]
            if row[4] != '名詞' or len(word) not in (1, 2):
                continue
            quantity = len(word) == 1 and word in QUANTITIES and row[5] in ('数', '代名詞')
            if row[5] not in NOUN_TYPES and not quantity:
                continue
            if len(word) == 1:
                if word not in on and word not in native:
                    continue
                if re.fullmatch('[0-9]+/[0-9]+', row[13]) and re.fullmatch('[ァ-ヶー]+', speech):
                    accent, size = map(int, row[13].split('/'))
                    if 0 <= accent <= size <= 15:
                        key, cost = (speech, accent, size), int(row[3])
                        forms = direct[word]
                        forms[key] = min(cost, forms.get(key, cost))
                continue
            left, right = word
            if left not in on or right not in on or (word, speech) in seen:
                continue
            seen.add((word, speech))
            pair = compound_split(speech, on[left], on[right])
            if pair:
                counts[left][pair[0]] += 1
                counts[right][pair[1]] += 1
    return direct, counts


def kanji_reading(forms, counts, kana, roman, native):
    """Return kana, downstep and optional known mora count for a noun."""
    frequent = counts.most_common(2)
    winner = None
    if frequent and (len(frequent) == 1 or frequent[0][1] > frequent[1][1]):
        winner = frequent[0][0]
    on = kana.keys() | roman.keys()
    if forms:
        ranked = sorted(forms, key=lambda k: (forms[k], k))
        # Prefer an attested on-reading in common use across compounds
        # only if the cheapest direct analysis is itself an on-reading.
        if len(ranked) > 1 and ranked[0][0] in on and winner and counts[winner] >= 3:
            match = next((k for k in ranked if k[0] == winner), None)
            if match:
                return match
        if len(ranked) == 1 or forms[ranked[0]] < forms[ranked[1]]:
            return ranked[0]
    if len(on) == 1:
        reading = next(iter(on))
    elif winner:
        reading = winner
    elif not counts and len(roman) == 1:
        reading = next(iter(roman))
    elif not on and len(native) == 1:
        reading = next(iter(native))
    elif kana and next(iter(kana)) == next(iter(roman), None):
        reading = next(iter(kana))
    else:
        return None
    return reading, 1, None


def isolated_reading(kana, roman):
    """Use a stable on-reading attested in both Unicode fields for spelling."""
    return next((r for r in roman if r in kana), None)


def add_kanji(path, words):
    kana, roman, native = kanji_forms()
    on = {c: kana[c].keys() | roman[c].keys() for c in kana.keys() | roman.keys()}
    direct, counts = kanji_evidence(path, on, native)
    chosen, isolated = {}, set()
    for c in sorted(on.keys() | native.keys()):
        if c in DIGITS or any(p[2] in (0, 1, 3, 126) for p in words.get(c, ())):
            continue
        reading = kanji_reading(direct[c], counts[c], kana[c], roman[c], native[c])
        if reading:
            chosen[c] = reading
        else:
            speech = isolated_reading(kana[c], roman[c])
            if speech:
                chosen[c] = speech, 0, None
                isolated.add(c)
    encoded = encode(kana for kana, _, _ in chosen.values())
    for c, (speech, accent, size) in chosen.items():
        sounds = encoded[speech]
        if not 1 <= len(sounds) <= 15 or UNSPECIFIED in sounds:
            continue
        if size is not None and len(sounds) != size:
            continue
        # A standalone noun follows any stem or suffix already in the index.
        pos = ISOLATED if c in isolated else 0
        profile = bytes([0x18, 0, pos, accent]) + sounds
        words[c] = words.get(c, ()) + (profile,)


# Only join independently attested words. Each item must have a matching
# surface, noun subtype and spoken form in the pinned NAIST input.
GENERATION = ('代', '接尾', 'ダイ')
COLLECTION = ('集', '接尾', 'シュー')
CITY = ('市', '接尾', 'シ')
COMPOUNDS = (
    (('八', '数', 'ハチ'), GENERATION, COLLECTION),
    (('三', '数', 'サン'), GENERATION, COLLECTION),
    (('上野', '固有名詞', 'ウエノ'), CITY),
    (('中野', '固有名詞', 'ナカノ'), CITY),
    (('東京', '固有名詞', 'トーキョー'), ('都', '接尾', 'ト')),
    (('下水', '一般', 'ゲスイ'), ('管', '接尾', 'カン')),
)


def compound_readings(keys, parts):
    for recipe in COMPOUNDS:
        seq = tuple(keys[piece][1] for piece in recipe)
        word, value = compose(seq, parts)
        # A C3 boundary falls on the preceding syllable. Neither the
        # second half of a long vowel nor the イ of ダイ takes the downstep.
        previous = recipe[-2]
        if parts[seq[-1]].join == 'C3' and (previous == GENERATION or previous[2].endswith('ー')):
            value = bytes([value[0] - 1]) + value[1:]
        yield seq, (word, value)


def name_boundary(word):
    # A two-kanji name ending in an administrative suffix can consume
    # a neighbouring place name, e.g. 野市 inside 上野市.
    # An honorific plus a noun (お米) must not become a given name.
    return word[0] in 'おご' or (len(word) == 2 and word[-1] in '市町村郡県区州')


def name_analyses(word, entries, profiles):
    """Retain distinct name roles only when every row agrees on sound and pitch."""
    costs = {}
    pronunciation = None
    for i, cost in entries:
        analysis = profiles.get((str(i),))
        if not analysis:
            return ()
        spelling, profile = analysis
        if spelling != word or profile[2] != 126 or UNSPECIFIED in profile:
            return ()
        if pronunciation is not None and pronunciation != profile[3:]:
            return ()
        pronunciation = profile[3:]
        costs[profile] = min(cost, costs.get(profile, cost))
    return tuple(sorted(costs, key=lambda p: (costs[p], p)))


# In the mixed spellings the grammar keeps both initial イ morae
# separate. In 焼け出される it carries the downstep on the passive
# ending. Keep the existing nouns and let the grammar form these verbs.
CONTEXTUAL_VERBS = frozenset(('いい過ぎ', '言いすぎ', '焼け出され'))


def ichidan_key(word, entries):
    """Recognize two uses of the same stem, e.g. 食べない and 食べます."""
    # 言いつけ can have a long イ in the verb but separate vowels in
    # お言いつけ. Keep both spellings with the existing contextual path.
    if word in ('言いつけ', '言い付け') or not entries:
        return None
    if {form for _, form, _, _ in entries} != {'未然形', '連用形'}:
        return None
    if len({(kana, pitch) for _, _, kana, pitch in entries}) != 1:
        return None
    return next(key for key, form, _, _ in entries if form == '未然形')


def ichidan_alternative(tags, speech, reading):
    """Distinguish dependent verb forms from competing standalone readings."""
    # A conditional of a spelling without the final れ (e.g. 窶る)
    # supplies an extra レ. It is not a competing stem of 窶れる.
    if tags[:2] == ['動詞', '自立'] and tags[4:] == ['一段', '仮定形']:
        return reading.endswith('レ') and speech == reading + 'レ'
    if tags[:2] == ['動詞', '非自立'] and tags[4] == '一段':
        return tags[5] in ('未然形', '連用形')
    return tags[0] == '名詞' and tags[1] in (*NOUN_TYPES, '接尾') and speech == reading


def direct_words(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected NAIST-JDIC input')
    rows, eligible = [], set()
    nouns, stems, stem_ids, verbs = {}, {}, {}, {}
    honorifics = set()
    names = defaultdict(list)
    excluded = set()
    adverbs = {}
    ichidan = defaultdict(list)
    other_forms = defaultdict(list)
    conditionals = set()
    pieces = {piece for recipe in COMPOUNDS for piece in recipe}
    keys = {}
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            word, cost, tags = row[0], int(row[3]), row[4:10]
            if not supported(word):
                continue
            key = str(i)
            rows.append((i, word))
            component = word, tags[1], row[12]
            if tags[0] == '名詞' and component in pieces:
                prefer(keys, component, cost, key)
            if len(word) >= 2 and re.search('[一-鿿]', word):
                if tags[:2] == ['名詞', '固有名詞']:
                    names[word].append((i, cost))
                else:
                    excluded.add(word)
                if (tags[:2] == ['動詞', '自立'] and tags[4:] == ['一段', '仮定形']
                        and word.endswith('れ') and row[10] == word[:-1] + 'る'
                        and row[12].endswith('レ')):
                    conditionals.add(key)
                # Require an i/e ending. Some entries tagged 一段 actually
                # end in する or ずる and need a different conjugation.
                if word[-1] in 'いきぎしじちぢにひびぴみりえけげせぜてでねへべぺめれ':
                    if (tags[:2] == ['動詞', '自立'] and tags[4] == '一段'
                            and tags[5] in ('未然形', '連用形') and row[10] == word + 'る'):
                        ichidan[word].append((key, tags[5], row[12], row[13]))
                    else:
                        other_forms[word].append((tags, row[12]))
                if tags[0] == '副詞':
                    adverbs[key] = word
            if row_class(tags):
                eligible.add(key)
            # A common noun may also occur as a name (学校). Consider
            # every competing row, even if its grammar is not supported.
            # Ambiguous hiragana nouns can consume particles and
            # inflections across word boundaries. Leave those to the
            # grammar. Honorifics carry an explicit name-suffix tag.
            if tags[:3] == ['名詞', '接尾', '人名'] and row[14] in ('-1', 'C5'):
                honorifics.add(key)
            noun = (tags[0] == '名詞' and tags[1] in NOUN_TYPES
                    and not re.fullmatch('[ぁ-ゖ]+', word))
            prefer(nouns, word, cost, key if noun or key in honorifics else None)
            if (tags[0] in ('動詞', '形容詞') and tags[1] == '自立'
                    and tags[5] == '基本形' and row_class(tags, stem=True)
                    and re.search('[一-鿿]', word[:-1]) and word[-1] in 'うくぐすつぬぶむるい'):
                # Different conjugation labels may yield the same stem.
                # Coalesce only when form, class, sounds and accent agree.
                identity = word, row_class(tags, stem=True), row[12], row[13]
                stem = stem_ids.setdefault(identity, key + 's')
                prefer(stems, word[:-1], cost, stem)
                if tags[0] == '動詞':
                    prefer(verbs, (word[:-1], identity[1]), cost, stem)
    for best in (nouns, stems):
        eligible.update(key for _, key in best.values() if key)
    # Distinct conjugations take different endings. The cheapest
    # analysis of 会す cannot stand in for the stem of 会う in 会います.
    alternatives = defaultdict(list)
    for (word, _), (cost, key) in verbs.items():
        first = stems[word][1]
        if key and first and key != first:
            eligible.add(key)
            alternatives[word].append((cost, key))
    # An adverb cannot displace an existing inflecting stem (尽く).
    eligible.update(key for key, word in adverbs.items() if word not in stems)
    if pieces != keys.keys() or any(not key for _, key in keys.values()):
        raise ValueError('Ambiguous or missing NAIST compound component')
    parts = naist_parts(path, selected=eligible | {key for _, key in keys.values()})
    compounds = dict(compound_readings(keys, parts))
    analyses = compounds.copy()
    for key, part in parts.items():
        if key not in eligible:
            continue
        accent = part.accent
        # Class 20 moves a final downstep back one mora. Encode the
        # conditional レ as part of the stem so 食べれ retains ベ.
        # Leave short bases such as 出れ and three reviewed earlier
        # downsteps alone. This is separate from the accent of the noun.
        if (key in conditionals and 0 < accent == len(part.morae) - 1
                and part.surface not in ('打ち明けれ', '湛えれ', '育てれ')
                and len(part.surface) > 2):
            accent += 1
        if key.endswith('s') and accent == UNSPECIFIED:
            # The removed final kana had carried the downstep.
            accent = len(part.morae)
        analyses[key,] = part.surface, bytes([accent]) + part.morae
    del parts, eligible
    profiles = annotate(path, analyses)
    # A personal suffix can attach to a family or given name. Planner
    # accent 7 keeps an internal downstep on the name. Apply this before
    # consensus so a lone suffix never becomes a second, generic noun.
    for key in honorifics:
        if (key,) in profiles:
            word, profile = profiles[key,]
            profiles[key,] = word, bytes([0x40 | 0x20, 0, 119, 7]) + profile[4:]
    words = {w: (p,) for w, p in consensus(rows, profiles).items()}
    for best in (nouns, stems):
        for word, (_, key) in best.items():
            if not key or (key,) not in profiles:
                continue
            spelling, profile = profiles[key,]
            if spelling != word:
                raise ValueError(f'Unexpected spelling for NAIST key {key}')
            group = words.get(word, ())
            if UNSPECIFIED not in profile and profile not in group:
                words[word] = (profile,) + group if key.endswith('s') else group + (profile,)
    for word, choices in alternatives.items():
        first = profiles.get((stems[word][1],))
        group = words.get(word, ())
        if not first or not group or group[0] != first[1]:
            continue
        additions = []
        for cost, key in choices:
            if (key,) not in profiles:
                continue
            spelling, profile = profiles[key,]
            if spelling != word:
                raise ValueError(f'Unexpected stem for NAIST key {key}')
            if UNSPECIFIED not in profile and profile not in group:
                additions.append((cost, profile))
        # Keep the original first choice and leave any standalone noun last.
        words[word] = group[:1] + tuple(p for _, p in sorted(additions)) + group[1:]
    for word, group in names.items():
        if word in words or word in excluded or name_boundary(word):
            continue
        choices = name_analyses(word, group, profiles)
        if choices:
            words[word] = choices
    for seq in compounds:
        word, profile = profiles[seq]
        if UNSPECIFIED not in profile:
            words.setdefault(word, (profile,))
    # The irrealis form has a stem profile, the continuative does not.
    # An existing noun keeps its own reading outside an inflection.
    for word, group in ichidan.items():
        existing = words.get(word, ())
        if not all(ichidan_alternative(t, y, group[0][2]) for t, y in other_forms.get(word, ())):
            continue
        key = ichidan_key(word, group)
        if key and (key,) in profiles:
            spelling, profile = profiles[key,]
            if spelling == word and profile[2] == 20 and UNSPECIFIED not in profile:
                if not existing:
                    words[word] = (profile,)
                elif word not in CONTEXTUAL_VERBS and all(
                        p[2] in (0, 1, 3) and p[4:] == profile[4:] for p in existing):
                    verb = profile[:2] + bytes([BEFORE_ENDING]) + profile[3:]
                    words[word] = (verb,) + existing
    add_kanji(path, words)
    return words


def isolated_words(path, words):
    """Provide cursor readings without introducing new compound candidates."""
    # Use ReLoq's notation names. The remaining symbols have an explicit
    # katakana reading in NAIST. Keep fullwidth punctuation isolated.
    pitch = {'：': 0, '／': 2, '￥': 1, '＄': 1, '＊': 0, '＆': 0, '＋': 0}
    def add(word, sounds, accent):
        if not 1 <= len(sounds) <= 15 or UNSPECIFIED in sounds or not 0 <= accent <= len(sounds):
            raise ValueError(f'Invalid isolated reading for {word}')
        profile = bytes([0x18, 0, ISOLATED, accent]) + sounds
        words[word] = words.get(word, ()) + (profile,)

    for part in written_parts(surfaces=pitch).values():
        add(part.surface, part.morae, pitch[part.surface])

    # Reviewed readings of uncommon forms without a shared on-reading.
    # See the source notes in docs/JAPANESE-BASE-300.md.
    extra = {'喰': 'クー', '岾': 'ヤマ', '椢': 'クヌギ', '蟐': 'ジョー',
             '襾': 'ア', '駲': 'シュー', '鵈': 'トビ', '閠': 'ジュン'}
    # For a clipped form select the corresponding complete word from
    # NAIST and remove only the final inflection, never the kanji's vowel.
    labels = {
        '＠': ('＠', 'アット'), '〒': ('〒', 'ユービンバンゴー'), '＝': ('＝', 'イコール'),
        '♀': ('♀', 'メス'), '♂': ('♂', 'オス'), '乞食': ('乞食', 'コジキ'),
        '蒔田': ('蒔田', 'マキタ'), '捌口': ('はけ口', 'ハケグチ'),
        '捌か': ('捌か', 'サバカ'), '塞げ': ('塞げ', 'フサゲ'),
        '塞が': ('塞が', 'フサガ'), '喰ら': ('喰らう', 'クラウ'),
        '捩じ': ('捩じる', 'ネジル'), '捩じ切': ('捩じ切る', 'ネジキル'),
        '捩じ合': ('捩じ合う', 'ネジアウ'), '捩じ込': ('捩じ込む', 'ネジコム'),
    }
    selected = set(labels.values())
    readings = {}
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            pair = row[0], row[12]
            if pair in selected:
                readings[pair] = int(row[13].split('/')[0])
    if readings.keys() != selected:
        raise ValueError('Missing source for an isolated reading')
    encoded = encode([*extra.values(), *(kana for _, kana in selected), 'ソクシ'])
    for word, kana in extra.items():
        add(word, encoded[kana], 0)
    # A two-kanji fragment with no okurigana. Read both on-readings.
    add('塞止', encoded['ソクシ'], 0)
    for word, (surface, kana) in labels.items():
        sounds = encoded[kana]
        if surface != word and surface.startswith(word):
            if surface[:-1] != word or kana[-1] != katakana(surface[-1]):
                raise ValueError(f'Unexpected inflection for {word}')
            sounds = sounds[:-1]
        accent = 0 if word == '＠' else readings[surface, kana]
        add(word, sounds, min(len(sounds), accent))


def compressed_records(words):
    """Use the existing inline format when a mora bank runs out of IDs."""
    uses = Counter(p for group in words.values() for p in group)
    counts, shared = Counter(), {}
    # Reuse the most frequent entries first. Break ties deterministically.
    for p in sorted(uses, key=lambda p: (-uses[p], p)):
        n = len(p) - 4
        # Prefix offsets are local to the area table. Keep those rows
        # inline so they do not consume the limited shared trait IDs.
        if p[2] != QUALIFIED_AREA and counts[n] < ACCENT_PREFIX * 255:
            shared[p] = ('', p)
            counts[n] += 1
    ids, table = pool(shared, max_morae=15)

    def store(p):
        if p in ids:
            return linked(p, '--------', ids)
        return bytes([len(p)-4, p[3]]) + p[:3] + p[4:]

    records = {w: b''.join(map(store, group)) for w, group in words.items()}
    inline = sum(count for p, count in uses.items() if p not in ids)
    print(f'{len(words)} spellings, {sum(uses.values())} candidates, '
          f'{len(uses)} distinct profiles, {len(ids)} shared, {inline} inline candidates')
    return records, table


def build(path, output, unidic=None, postal=None, areas=None):
    if areas is not None and postal is None:
        raise ValueError('--areas needs --postal to check for conflicting localities')
    # Never overwrite existing tables, including those in a working checkout.
    if output.resolve() == JP.resolve() or output.exists():
        raise ValueError('Use a new directory for the standalone Japanese index')
    boundaries = {}
    words = direct_words(path)
    isolated_words(path, words)
    if unidic is not None:
        from japanese_unidic import supplement
        boundaries.update(supplement(words, path, unidic, supported, name_boundary))
    if postal is not None:
        from japanese_postal import supplement
        boundaries.update(supplement(words, path, postal, supported))
    area_table = ''
    if areas is not None:
        from japanese_areas import supplement
        added, area_table = supplement(words, path, areas, postal, supported)
        boundaries.update(added)
    verb_table = add_heads(words, path, supported)
    records, table = compressed_records(words)
    index = pack(records, source_only=True, boundaries=boundaries)
    index += f'#define JP_ISOLATED_READING {ISOLATED}\n#define JP_BEFORE_ENDING {BEFORE_ENDING}\n'
    index += f'#define JP_SCOPED_NAME {SCOPED_NAME}\n'
    index += verb_table + area_table + affix_table(path)
    if areas is not None:
        table = '/* Includes adapted e-Stat area readings (CC BY 4.0). See NOTICE. */\n' + table
    if postal is not None:
        table = '/* Includes Japan Post place names. See NOTICE. */\n' + table
    if unidic is not None:
        table = '/* Includes UniDic 2.1.2 data. See NOTICE. */\n' + table
    extra = generate({c for word in words for c in word}, expected=None)
    output.mkdir(parents=True)
    for name, contents in ((POOL.name, table), (INDEX, index), (OUTPUT.name, extra)):
        (output / name).write_text(contents, encoding='ascii', newline='\n')
    return words


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--unidic', type=Path, help='Optional UniDic 2.1.2 sys.dic')
    parser.add_argument('--postal', type=Path, help='Optional Japan Post KEN_ALL.CSV')
    parser.add_argument('--areas', type=Path, help='e-Stat StandardAreaCode.ttl (with --postal)')
    args = parser.parse_args()
    if args.areas and not args.postal:
        parser.error('--areas needs --postal to check for conflicting localities')
    build(args.csv, args.output_dir, args.unidic, args.postal, args.areas)
