"""Build a direct Japanese word index from public inputs alone.

This is a candidate for comparison, never the default shipping dictionary.
The pinned NAIST CSV, Unicode data and the project's kana encoder and
planner defaults supply every candidate. A noun can share its spelling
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
    DIGEST, JP, POOL, UNSPECIFIED, annotate, encode, katakana, lengths,
    naist_parts, pool, row_class, unihan_chars,
)
from generate_japanese_native import INDEX, linked
from japanese_naist_variants import entries, transcribe
from japanese_native_index import pack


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


def add_kanji(path, words):
    kana, roman, native = kanji_forms()
    on = {c: kana[c].keys() | roman[c].keys() for c in kana.keys() | roman.keys()}
    direct, counts = kanji_evidence(path, on, native)
    chosen = {}
    for c in sorted(on.keys() | native.keys()):
        if c in DIGITS or any(p[2] in (0, 1, 3, 126) for p in words.get(c, ())):
            continue
        reading = kanji_reading(direct[c], counts[c], kana[c], roman[c], native[c])
        if reading:
            chosen[c] = reading
    encoded = encode(kana for kana, _, _ in chosen.values())
    for c, (speech, accent, size) in chosen.items():
        sounds = encoded[speech]
        if not 1 <= len(sounds) <= 15 or UNSPECIFIED in sounds:
            continue
        if size is not None and len(sounds) != size:
            continue
        # A standalone noun follows any stem or suffix already in the index.
        profile = bytes([0x18, 0, 0, accent]) + sounds
        words[c] = words.get(c, ()) + (profile,)


def direct_words(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected NAIST-JDIC input')
    rows, eligible = [], set()
    nouns, stems, stem_ids = {}, {}, {}
    honorifics = set()
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            word, cost, tags = row[0], int(row[3]), row[4:10]
            if not supported(word):
                continue
            key = str(i)
            rows.append((i, word))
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
    for best in (nouns, stems):
        eligible.update(key for _, key in best.values() if key)
    parts = naist_parts(path, selected=eligible)
    analyses = {}
    for key, part in parts.items():
        accent = part.accent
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
    add_kanji(path, words)
    return words


def build(path, output):
    # Never overwrite existing tables, including those in a working checkout.
    if output.resolve() == JP.resolve() or output.exists():
        raise ValueError('Use a new directory for the standalone Japanese index')
    words = direct_words(path)
    # Direct CSV rows have up to 15 morae. The 16 and 17 mora banks
    # are used only by the multi-row compatibility generator.
    tagged = {(word, i): (word, profile) for word, group in words.items()
              for i, profile in enumerate(group)}
    ids, table = pool(tagged, max_morae=15)
    records = {w: b''.join(linked(p, '--------', ids) for p in group)
               for w, group in words.items()}
    index = pack(records, source_only=True)
    extra = generate({c for word in words for c in word}, expected=None)
    output.mkdir(parents=True)
    for name, contents in ((POOL.name, table), (INDEX, index), (OUTPUT.name, extra)):
        (output / name).write_text(contents, encoding='ascii', newline='\n')
    print(f'{len(words)} spellings, {len(tagged)} candidates, '
          f'{len(ids)} distinct profiles with readings')
    return words


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    build(args.csv, args.output_dir)
