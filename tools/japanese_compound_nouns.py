"""Small inventory of productive Japanese affixes for the direct word index."""
import csv

from generate_japanese_naist import UNSPECIFIED, encode

# Each of these readings must occur in the pinned NAIST input as an affix,
# even where the standalone noun has a quite different pronunciation.
PREFIXES = {'お': 'オ', 'ご': 'ゴ', '元': 'モト'}
FINAL = {'港': 'コー', '者': 'シャ', '器': 'キ', '率': 'リツ', '費': 'ヒ',
         '機': 'キ', '量': 'リョー', '権': 'ケン', '料': 'リョー', '筋': 'スジ',
         '度': 'ド', '林': 'リン', '額': 'ガク', '数': 'スー', '様': 'サマ'}
FLAT = {'剤': 'ザイ', '線': 'セン', '金': 'キン', '下': 'カ', '品': 'ヒン',
        '台': 'ダイ', '所': 'ショ'}
ALTERNATIVES = {'mono': ('者', 'モノ'), 'kin': ('筋', 'キン'), 'jo': ('所', 'ジョ')}


def validate(rows):
    missing = {('名詞接続', w, y) for w, y in PREFIXES.items()}
    for pairs in (FINAL.items(), FLAT.items(), ALTERNATIVES.values()):
        missing.update(('接尾', w, y) for w, y in pairs)
    for row in rows:
        kind, word, kana = row[5], row[0], row[12]
        if (row[4], kind) not in (('名詞', '接尾'), ('接頭詞', '名詞接続')):
            continue
        if word == '量' and kana == 'リョウ':
            kana = 'リョー'
        missing.discard((kind, word, kana))
    if missing:
        raise ValueError(f'Missing NAIST noun affixes: {sorted(missing)}')


def affix_table(path):
    with path.open(encoding='utf-8', newline='') as stream:
        validate(csv.reader(stream))
    codes = encode([*PREFIXES.values(), *FINAL.values(), *FLAT.values(),
                    *(y for _, y in ALTERNATIVES.values())])

    def record(w, y, flat):
        sounds = codes[y]
        if not 1 <= len(sounds) <= 3 or UNSPECIFIED in sounds:
            raise ValueError(f'Unsupported affix {w} {y}')
        data = ','.join(map(str, sounds))
        return f'{{{ord(w)}, {len(sounds)}, {int(flat)}, {{{data}}}}}'

    lines = ['#define JP_NOUN_COMPOUNDS 1',
             'struct jp_noun_affix { uint16_t letter; uint8_t length, flat, speech[3]; };']
    for name, entries in (('prefixes', PREFIXES), ('suffixes', FINAL | FLAT)):
        lines.append('static const struct jp_noun_affix jp_noun_' + name + '[] = {')
        lines.extend('    ' + record(w, y, w in FLAT) + ',' for w, y in entries.items())
        lines.append('};')
    for name, (w, y) in ALTERNATIVES.items():
        lines.append(f'static const struct jp_noun_affix jp_noun_{name} = '
                     + record(w, y, w != '筋') + ';')
    return '\n'.join(lines + [''])
