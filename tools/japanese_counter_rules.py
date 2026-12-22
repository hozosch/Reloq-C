"""Generate counter forms from Open JTalk word sets and local Japanese rules.

Only word membership is imported. The numeral, onset and pitch operations
are implemented in the reader. A shared kana string does not imply a
shared inflection or accent.
"""
import hashlib
from pathlib import Path
import re

from generate_japanese_naist import ROOT, Part, UNSPECIFIED, join_accent

SOURCE = ROOT / 'data/open_jtalk/njd_set_digit_rule_utf_8.h'
DIGEST = 'b176ec4d0e28ae06ce927756a371dc39c7466be429e48bc39e8d07944b63f9c9'
ACCENTS = Path(__file__).with_name('japanese_counter_accents.txt')


def word_sets():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError('Unexpected Open JTalk counter source')
    text = re.sub(r'/\*.*?\*/', '', raw.decode('utf-8'), flags=re.S)
    groups = re.findall(r'njd_set_digit_rule_numerative_class(\w+)\[\] = \{([^}]*)\}', text)
    return {key: set(re.findall(r'"([^"]+)"', body)) for key, body in groups}


def numeral_form(word, kana, groups):
    # Local readings and extensions of the basic date and person counters.
    if word in ('ガロン', '袋', '棟', '品目', '平米', '人称', '都道府県', '都府県'):
        return 'PLAIN'
    if word in ('株', '缶', '羽', '把'):
        return 'K_NO_ONE'
    if word in ('金', '光年', '瓩', '管区', '口径'):
        return 'K_LOAN'
    if word in ('ＴＢ', 'テスラ', '屯'):
        return 'T_LOAN'
    if word == '人' or kana.startswith('ニチ'):
        return 'TIME'
    if kana.startswith('ガツ'):
        return 'MONTH'
    # Choose the matching pronunciation when both classes list the word.
    if word in groups['1g'] and word in groups['1h']:
        return 'K' if kana.startswith('コ') else 'S'
    if word.endswith(('月余り', '国語')):
        return 'K'
    for key, form in (('1b', 'YO'), ('1c1', 'YO'), ('1c2', 'TIME'),
                      ('1d', 'TIME'), ('1e', 'MONTH'), ('1f', 'K_NO_ONE'),
                      ('1h', 'S'), ('1g', 'K'), ('1i', 'K_LOAN'),
                      ('1j', 'T_LOAN'), ('1k', 'P_LOAN')):
        if word in groups[key]:
            return form
    if word[0] in '円圓字次人年':
        return 'YO'
    if word == '本分':
        return 'K'
    if kana[0] in 'カキクケコ':
        return 'K_LOAN' if re.match('[ァ-ヴＡ-Ｚａ-ｚ]', word) else 'K'
    if kana[0] in 'サシスセソタチツテト':
        return 'S'
    if kana[0] in 'パピプペポ':
        return 'P_LOAN'
    return 'PLAIN'


def counter_onset(word, kana, groups):
    if kana.startswith('ニチ'):
        return 'DAY'
    if word in ('羽', '把'):
        return 'WA'
    if word in ('柱', '品'):
        return 'KEEP'
    base = {'階建': '階', '本分': '本'}.get(word, word)
    for key, onset in (('2b', 'P'), ('2c', 'PB'), ('2d', 'WA'),
                       ('2e', 'VOICED'), ('2f', 'FLOOR')):
        if base in groups[key]:
            return onset
    return 'KEEP'


def naist_accent(row):
    if row is None:
        return None
    accent = row[13].split('/')[0]
    part = Part(row[0], b'', int(accent) if accent.isnumeric() else UNSPECIFIED, row[14])
    # Any positive prefix length separates a flat group from the boundary.
    position = join_accent(UNSPECIFIED, 1, part)
    if position == UNSPECIFIED:
        return None
    return position - 1


def predict_accent(word, origin, length, row):
    anchor = naist_accent(row)
    if anchor is not None:
        return anchor, 'NAIST'
    if origin == 'compound':
        return (4 if word.endswith('月余り') else -1), 'compound'
    if word.endswith('目'):
        return length, 'ordinal'
    # With no usable join tag, prefer the first mora of the counter.
    return 1, 'initial'


def compatibility_accents():
    values = {}
    for line in ACCENTS.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        key, value = line.split()
        if key in values:
            raise ValueError(f'Duplicate accent for {key}')
        values[key] = {'flat': -1, 'boundary': 0}[value] if not value.isdigit() else int(value)
    return values


# Number-dependent accents observed at the planner boundary. Keep exceptional
# words explicit, including the two readings each of 着 and 度.
PITCH_GROUPS = {
    'LEG': '脚 局 曲 作 冊 室 石 節 足 滴 拍 発 匹',
    'FLAT_FIVE': '軒 代 台 丁 町 杯 俵 票 本 枚 問 艘',
    'TIMES': '回 巻 貫 銭 点 版',
    'STROKE': '画 角 尺 着/1',
    'YEAR': '段 年 番',
    'YEN': '円 圓',
    'CHAPTER': '升 章',
    'CALENDAR': '月 日 日付',
    'GO': '合',
    'PERSON': '人',
    'SUN': '寸',
    'DEGREE': '度/2',
}
KEEP_SCALE = set('ドット 価 課 缶 間 基 期 機 極 句 区 群 県 子 市 氏 紙 倍速 犯 品'.split())
FLAT_SCALE = set('客 度目 貫目 球目 代目 丁目 日目 幕目'.split())


def pitch_group(key, accent):
    for group, words in PITCH_GROUPS.items():
        if key in words.split():
            return group
    if key in FLAT_SCALE or (accent == 0 and key not in KEEP_SCALE):
        return 'FLAT_SCALE'
    return 'REGULAR'
