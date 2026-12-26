"""Productive Japanese compound verbs in the standalone NAIST trial."""
from collections import defaultdict
import csv
import re

from generate_japanese_naist import UNSPECIFIED, encode, katakana
from japanese_native_index import AFTER_STEM, VERB_HEAD

# A continuation form can precede one of these productive verbs.
# Keep the kana variants as independent, attested dictionary spellings.
FAMILIES = (('続ける', 'つづける'), ('始める', 'はじめる'), ('終える',),
            ('損ねる',), ('終わる',), ('直す',), ('尽くす', 'つくす'))
TAILS = {lemma: 1 << i for i, family in enumerate(FAMILIES) for lemma in family}
CLASSES = {'一段': 20, '五段・ラ行': 7, '五段・サ行': 21}


def sources(rows, supported):
    heads, tails = defaultdict(set), defaultdict(set)
    ichidan = set()
    for row in rows:
        word, kana = row[0], row[12]
        if row[4] != '動詞':
            continue
        if word in TAILS and row[9] == '基本形' and row[10] == word:
            tails[word].add((row[8], kana))
        if (row[5] == '自立' and row[9] == '連用形' and row[8].startswith(('一段', '五段・'))
                and re.fullmatch('[一-鿿々ぁ-ん]{1,8}', word) and re.search('[一-鿿]', word)
                and supported(word)):
            heads[word].add(kana)
            if row[8] == '一段':
                ichidan.add(word)
    # Multiple readings such as オリ and フリ for 降り need other evidence.
    chosen = {w: y for w, forms in heads.items() if len(forms) == 1
              for y in forms if re.fullmatch('[ァ-ヶー]{1,24}', y)}
    # The noun and the UniDic verb both use a single long vowel here.
    if chosen.get('覆い') == 'オオイ':
        chosen['覆い'] = 'オーイ'
    return chosen, tails, ichidan


def endings(tails):
    for lemma in TAILS:
        if len(tails.get(lemma, ())) != 1:
            raise ValueError(f'Missing or ambiguous verb in NAIST: {lemma}')
        group, reading = next(iter(tails[lemma]))
        if (group not in CLASSES or not reading.endswith(katakana(lemma[-1]))
                or not re.fullmatch('[ァ-ヶー]{2,4}', reading)):
            raise ValueError(f'Unsupported inflection for {lemma}')
        yield lemma[:-1], reading[:-1], CLASSES[group], TAILS[lemma]


# Use only the reviewed combinations in running text. An isolated stem
# needs no decision about joining the rest of the sentence.
READ_WRITE = frozenset(('読み', '書き', '聞き', '聴き'))
COMPLETE = {
    '続ける': (READ_WRITE - {'書き'}) | {'作り', '答え', '休み', '見せ', '考え', '調べ', '覚え', '読み上げ'},
    '始める': {'生き', '答え', '取り', '追い', '読み', '作り', '話し', '見せ', '調べ', '考え'},
    '終える': READ_WRITE | {'作り', '打ち', '見せ', '話し'},
    '損ねる': {'聞き', '聴き', '打ち', '答え'},
    '終わる': READ_WRITE | {'作り', '答え', '打ち', '話し', '見せ'},
    '直す': READ_WRITE | {'答え', '見せ', '調べ', '考え', '乗り'},
    '尽くす': READ_WRITE | {'食い', '話し', '取り', '調べ'},
}


def permissions(word, words, size):
    isolated = inflected = 0
    for family in FAMILIES:
        lemma = family[0]
        if any(word + form[:-1] in words for form in family):
            continue
        bit = TAILS[lemma]
        if lemma != '終わる' and not (lemma == '終える' and word in ('撮り', '跳び', '飛び')):
            isolated |= bit
        if (word in COMPLETE[lemma] or (len(word) == 1 and lemma != '尽くす') or
                (lemma == '続ける' and size <= 2 and word != '書き')):
            inflected |= bit
    return isolated, inflected


def add_heads(words, path, supported):
    with path.open(encoding='utf-8', newline='') as stream:
        heads, choices, ichidan = sources(csv.reader(stream), supported)
    tails = list(endings(choices))
    if len(FAMILIES) > 7:
        raise ValueError('Too many compound verb endings')
    codes = encode([*heads.values(), *(y for _, y, _, _ in tails), 'レ', 'ガキ'])
    # NAIST has both independent カキ and voiced ガキ. Keep the latter
    # after another stem (メモ書き). The regular 書く inflection supplies
    # カキ, including in the two phrases of 書き始める.
    if heads.get('書き') == 'カキ' and '書き' in words:
        words['書き'] = tuple(p[:2] + bytes([AFTER_STEM]) + p[3:]
                            if p[2] == 0 and p[4:] == codes['ガキ'] else p for p in words['書き'])
    # Finish all decisions before adding the context-only candidates.
    additions = {}
    for word, kana in heads.items():
        speech = codes[kana]
        if not 1 <= len(speech) <= 13 or UNSPECIFIED in speech:
            continue
        isolated, inflected = permissions(word, words, len(speech))
        if isolated or inflected:
            # The first mora of 続け carries the accent after many ichidan
            # verbs. Keep the final pattern for short lexical compounds.
            initial = word in ichidan and word not in ('起き', '見せ', '生き', '答え', '寝')
            additions[word] = bytes([isolated, inflected, VERB_HEAD, int(initial)]) + speech
    for word, profile in additions.items():
        words[word] = words.get(word, ()) + (profile,)

    lines = [f'#define JP_AFTER_STEM {AFTER_STEM}', f'#define JP_VERB_HEAD {VERB_HEAD}',
             f'#define JP_VERB_RE {codes["レ"][0]}',
             f'#define JP_VERB_CONTINUE {TAILS["続ける"]}',
             f'#define JP_VERB_BEGIN {TAILS["始める"]}',
             'static const struct jp_verb_tail {',
             ' uint8_t bit, chars, hira, pos, length, text[6], morae[3];',
             '} jp_verb_tails[] = {']
    for word, kana, pos, bit in tails:
        text, speech = word.encode('cp932'), codes[kana]
        if len(text) > 6 or not 1 <= len(speech) <= 3 or UNSPECIFIED in speech:
            raise ValueError(f'Invalid verb ending: {word}')
        hira = sum('ぁ' <= c <= 'ん' for c in word)
        lines.append(' {%d,%d,%d,%d,%d,{%s},{%s}},' % (
            bit, len(word), hira, pos, len(speech), ','.join(map(str, text)), ','.join(map(str, speech))))
    return '\n'.join(lines + ['};', ''])
