"""Small inventory of productive Japanese affixes for the direct word index."""
import csv

from generate_japanese_naist import UNSPECIFIED, encode

# Each of these readings must occur in the pinned NAIST input as an affix,
# even where the standalone noun has a quite different pronunciation.
PREFIXES = {'お': 'オ', 'ご': 'ゴ', '元': 'モト', '各': 'カク', '未': 'ミ',
            '諸': 'ショ', '現': 'ゲン', '主': 'シュ'}
FINAL = {'港': 'コー', '者': 'シャ', '器': 'キ', '率': 'リツ', '費': 'ヒ',
         '機': 'キ', '量': 'リョー', '権': 'ケン', '料': 'リョー', '筋': 'スジ',
         '度': 'ド', '林': 'リン', '額': 'ガク', '数': 'スー', '様': 'サマ',
         '値': 'チ', '国': 'コク', '店': 'テン', '日': 'ビ', '力': 'リョク',
         '員': 'イン', '室': 'シツ', '業': 'ギョー', '社': 'シャ', '地': 'チ',
         '車': 'シャ', '類': 'ルイ', '会': 'カイ', '感': 'カン', '薬': 'ヤク',
         '集': 'シュー', '口': 'グチ', '橋': 'バシ', '物': 'ブツ', '末': 'マツ',
         '箱': 'バコ', '高': 'ダカ', '時': 'ジ', '内': 'ナイ', '紙': 'シ',
         '庫': 'コ', '式': 'シキ', '誌': 'シ', '学': 'ガク', '部': 'ブ',
         '路': 'ロ', '頃': 'ゴロ', '着': 'ギ', '畑': 'バタケ', '級': 'キュー',
         '間': 'カン', '館': 'カン', '油': 'ユ'}
FLAT = {'剤': 'ザイ', '線': 'セン', '金': 'キン', '下': 'カ', '品': 'ヒン',
        '台': 'ダイ', '所': 'ショ', '家': 'カ', '体': 'タイ', '性': 'セー',
        '版': 'バン', '人': 'ニン', '語': 'ゴ', '証': 'ショー', '中': 'チュー',
        '船': 'セン', '場': 'ジョー'}
# Alternate suffixes can have a different accent pattern from the main
# reading of the same kanji. The third field selects a flat compound.
ALTERNATIVES = {
    'mono': ('者', 'モノ', True), 'kin': ('筋', 'キン', False),
    'jo': ('所', 'ジョ', True), 'jin': ('人', 'ジン', False),
    'bridge': ('橋', 'キョー', True), 'family': ('家', 'ケ', False),
    'opening': ('口', 'コー', False), 'medicine': ('薬', 'グスリ', False),
    'wheel': ('車', 'グルマ', False), 'interval': ('日', 'ニチ', False),
    'thing': ('物', 'モノ', True), 'through': ('中', 'ジュー', True),
    'paper': ('紙', 'ガミ', False), 'vessel': ('船', 'ブネ', False),
    'road': ('路', 'ジ', True), 'site': ('場', 'バ', True),
    'occasion': ('時', 'ドキ', True), 'end': ('末', 'スエ', True),
}

# The less common noun reading is sometimes appropriate before one
# particular suffix. Specify the NAIST noun class as well as the kana.
# These choices do not replace the ordinary reading of the stem.
STEMS = {
    ('明日', '頃'): ('副詞可能', 'アス'), ('明後日', '頃'): ('副詞可能', 'アサッテ'),
    ('翌朝', '頃'): ('副詞可能', 'ヨクチョー'), ('身体', '中'): ('一般', 'カラダ'),
    ('出入', '庫'): ('サ変接続', 'シュツニュー'), ('入魂', '式'): ('一般', 'ニューコン'),
    ('前頭', '部'): ('一般', 'ゼントー'), ('上座', '部'): ('一般', 'ジョーザ'),
}


# Adnominal uses only. The suffix どの and the filler あの have
# separate analyses and do not supply a reading or a downstep here.
DEMONSTRATIVES = ('この', 'その', 'あの', 'どの')


def validate(rows):
    missing = {('名詞接続', w, y) for w, y in PREFIXES.items()}
    for pairs in (FINAL.items(), FLAT.items()):
        missing.update(('接尾', w, y) for w, y in pairs)
    missing.update(('接尾', w, y) for w, y, _ in ALTERNATIVES.values())
    missing.update((kind, w, y) for (w, _), (kind, y) in STEMS.items())
    modifiers = {}
    for row in rows:
        kind, word, kana = row[5], row[0], row[12]
        if row[4] == '連体詞' and word in DEMONSTRATIVES:
            option = kana, int(row[13].partition('/')[0])
            if modifiers.setdefault(word, option) != option:
                raise ValueError(f'Ambiguous demonstrative {word}')
        if row[4] != ('接頭詞' if kind == '名詞接続' else '名詞'):
            continue
        if word == '量' and kana == 'リョウ':
            kana = 'リョー'
        missing.discard((kind, word, kana))
    if missing:
        raise ValueError(f'Missing NAIST noun affixes or stems: {sorted(missing)}')
    if modifiers.keys() != set(DEMONSTRATIVES):
        raise ValueError('Missing NAIST demonstrative')
    return modifiers


def affix_table(path):
    with path.open(encoding='utf-8', newline='') as stream:
        modifiers = validate(csv.reader(stream))
    codes = encode([*PREFIXES.values(), *FINAL.values(), *FLAT.values(),
                    *(y for _, y, _ in ALTERNATIVES.values()),
                    *(y for _, y in STEMS.values()), *(y for y, _ in modifiers.values())])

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
    for name, (w, y, flat) in ALTERNATIVES.items():
        lines.append(f'static const struct jp_noun_affix jp_noun_{name} = '
                     + record(w, y, flat) + ';')
    lines.append('static const struct { uint16_t suffix; uint8_t chars, text[6], length, speech[6]; }'
                 ' jp_noun_stems[] = {')
    for (stem, suffix), (_, kana) in STEMS.items():
        key = stem.encode('cp932')
        sounds = codes[kana]
        if (suffix not in FINAL and suffix not in FLAT or len(key) != 2 * len(stem)
                or not 2 <= len(stem) <= 3 or not 1 <= len(sounds) <= 6 or UNSPECIFIED in sounds):
            raise ValueError(f'Unsupported stem {stem} before {suffix}')
        lines.append('    {%d, %d, {%s}, %d, {%s}},' % (
            ord(suffix), len(stem), ','.join(map(str, key)), len(sounds), ','.join(map(str, sounds))))
    lines.extend(['};', 'static const struct { uint16_t first; uint8_t speech[2], accent; }'
                  ' jp_noun_modifiers[] = {'])
    for word in DEMONSTRATIVES:
        kana, accent = modifiers[word]
        sounds = codes[kana]
        if len(sounds) != 2 or UNSPECIFIED in sounds or not 0 <= accent <= 2:
            raise ValueError(f'Unsupported demonstrative {word}')
        lines.append('    {%d, {%d, %d}, %d},' % (ord(word[0]), *sounds, accent))
    return '\n'.join(lines + ['};', ''])
