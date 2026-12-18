"""Additional offline candidates for the Japanese compatibility matcher."""
from collections import defaultdict
import csv
import re


def aligned_nouns(path, surfaces):
    """Strip a complete, independently attested noun at either edge.

    A particular written split must admit exactly one cut in the reading.
    The remaining component can span several characters. Never transfer
    the noun's accent or word class to the inferred component.
    """
    nouns = defaultdict(set)
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            if (row[4] == '名詞' and re.fullmatch('[一-鿿]{1,5}', row[0])
                    and re.fullmatch('[ァ-ヶー]{1,15}', row[12])):
                nouns[row[0]].add(row[12])
    for word, readings in nouns.items():
        for j in range(1, len(word)):
            left, right = word[:j], word[j:]
            for anchor, part, suffix in ((left, right, False), (right, left, True)):
                if part not in surfaces or anchor not in nouns:
                    continue
                for kana in readings:
                    cuts = set()
                    for known in nouns[anchor]:
                        if len(known) >= len(kana):
                            continue
                        if suffix and kana.endswith(known):
                            cuts.add(kana[:-len(known)])
                        if not suffix and kana.startswith(known):
                            cuts.add(kana[len(known):])
                    if len(cuts) != 1:
                        continue
                    reading, = cuts
                    if reading[0] in 'ァィゥェォッャュョンー':
                        continue
                    if suffix and kana[len(reading)] in 'ァィゥェォッャュョー':
                        continue
                    yield part, reading


def notation():
    """Calendar spellings, conventional ateji and written components."""
    for kanji, kana in zip('一 二 三 四 五 六 七 八 九 十 二十'.split(),
                           'ツイタチ フツカ ミッカ ヨッカ イツカ ムイカ ナノカ ヨーカ ココノカ トーカ ハツカ'.split(),
                           strict=True):
        yield kanji+'日', kana
    for i, reading in enumerate(('マル', 'イチ', 'ニ', 'サン', 'ヨン', 'ゴ',
                                 'ロク', 'ナナ', 'ハチ', 'キュウ')):
        yield chr(0xff10+i), reading
    yield from {
        '一〇日': 'トーカ', '二〇日': 'ハツカ', '一昨日': 'オトツイ', '月立': 'ツイタチ',
        '二～三': 'ニサン', '２～３': 'ニサン', '２１': 'トゥエンティーワン',
        '亜爾然丁': 'アルゼンチン', '亜富汗斯坦': 'アフガニスタン', '越南': 'ベトナム',
        '華盛頓': 'ワシントン', '欧羅巴': 'ヨーロッパ', '維納': 'ウイーン',
        '濠太剌利亜': 'オーストラリア', '豪太剌利亜': 'オーストラリア',
        '濠太刺利亜': 'オーストラリア', '豪太刺利亜': 'オーストラリア',
        '瑞西': 'スイス', '瑞典': 'スウェーデン', '伯剌西爾': 'ブラジル',
        '保里備屋': 'ボリビア', '仏蘭西': 'フランス', '葡萄牙': 'ポルトガル',
        '阿蘭陀': 'オランダ', '和蘭': 'オランダ', '西班牙': 'スペイン',
        'ｏｓ': 'オーエス', 'ｃｌｏｓｅ': 'クローズ', 'ｇｒｏｗｎ': 'グロウン',
        'ｕｐ': 'アップ', 'ｐａｓｓｅｒ': 'パッサー', 'ｂｙ': 'バイ', 'ｔ': 'ティ',
        '義兄': 'ニー', '義姉': 'ネー', '左右衛門': 'サエモン', '右衛門': 'エモン',
        '何方': 'ドナタ', '何奴': 'ドイツ', '何某': 'ナニガシ',
        '為人': 'ヒトトナリ', '為体': 'テイタラク', '斯う': 'コー', '而して': 'シコーシテ',
        '各々': 'オノオノ', '交々': 'コモゴモ', '区々': 'マチマチ', '略々': 'ホボ',
    }.items()


def loan_glides(word, codes):
    """Contract ウ plus a small vowel without changing the general encoder."""
    # A previous u can supply the glide. Else use the planner's W row.
    items = re.split('(ウ[ィェォ])', word)
    if len(items) == 1:
        return None
    sounds = bytearray()
    for i, item in enumerate(items):
        if not item:
            continue
        if i % 2:
            vowel = 'ァィゥェォ'.index(item[1])
            row = 31 if sounds and sounds[-1] % 8 == 2 else 19
            sounds.append(row*8 + vowel)
        else:
            if item.startswith('ー') and sounds:
                sounds.append(240 + sounds[-1] % 8)
                item = item[1:]
            if item:
                code = codes.get(item)
                if not code:
                    return None
                sounds.extend(code)
    return bytes(sounds)


def component_parts(path, *, selected=None, surfaces=None):
    from generate_japanese_naist import Part, UNSPECIFIED, encode, lengths
    if selected is not None:
        surfaces = set()
        for key in selected:
            if key.startswith(('c', 'g', 'z')):
                raw = key[1:].split('.')[0]
                surfaces.add(''.join(chr(int(raw[i:i+4], 16)) for i in range(0, len(raw), 4)))
    candidates = defaultdict(set)
    for word, kana in notation():
        if word in surfaces:
            candidates['c', word].update((kana, lengths(kana)))
    for word, kana in aligned_nouns(path, surfaces):
        candidates['g', word].add(kana)
    loans = {w for w in surfaces if re.fullmatch('[ァ-ヶー]+', w) and re.search('ウ[ィェォ]', w)}
    chunks = {s.removeprefix('ー') for w in loans for s in re.split('ウ[ィェォ]', w)}
    codes = encode({k for readings in candidates.values() for k in readings} | (chunks - {''}))
    result = {}
    for (prefix, word), readings in sorted(candidates.items()):
        for i, kana in enumerate(sorted(readings), 1):
            key = prefix + ''.join(f'{ord(c):04X}' for c in word) + f'.{i}'
            if codes[kana] and (selected is None or key in selected):
                result[key] = Part(word, codes[kana], UNSPECIFIED, '*')
    for word in sorted(loans):
        key = 'z' + ''.join(f'{ord(c):04X}' for c in word)
        sounds = loan_glides(word, codes)
        if sounds and (selected is None or key in selected):
            result[key] = Part(word, sounds, UNSPECIFIED, '*')
    return result
