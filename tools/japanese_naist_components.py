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


def name_interiors(path, wanted):
    """Align a kanji in longer proper names between two known edges.

    Both anchors must occur as complete NAIST nouns. Require one unique
    segmentation and never cut a digraph, closure or long vowel.
    """
    nouns = defaultdict(set)
    names = []
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            word, kana = row[0], row[12]
            if (row[4] != '名詞' or not re.fullmatch('[一-鿿]{1,6}', word)
                    or not re.fullmatch('[ァ-ヶー]{1,15}', kana)):
                continue
            nouns[word].add(kana)
            if len(word) >= 3 and row[5] == '固有名詞':
                names.append((word, kana))
    for word, kana in names:
        for i in range(1, len(word)-1):
            char = word[i]
            if char not in wanted:
                continue
            cuts = set()
            for left in nouns.get(word[:i], ()):
                if not kana.startswith(left):
                    continue
                for right in nouns.get(word[i+1:], ()):
                    if len(left) + len(right) >= len(kana) or not kana.endswith(right):
                        continue
                    part = kana[len(left):-len(right)]
                    if part[0] not in 'ァィゥェォッャュョンー' and right[0] not in 'ァィゥェォッャュョンー':
                        cuts.add((left, part, right))
            if len(cuts) == 1:
                yield char, next(iter(cuts))[1]


def interior_parts(path, *, selected=None, surfaces=None):
    """Use only previously unmatched spellings in this last migration pass."""
    from generate_japanese_naist import Part, UNSPECIFIED, encode
    if selected is not None:
        surfaces = {chr(int(k[1:5], 16)) for k in selected if k.startswith('l')}
    if not surfaces:
        return {}
    readings = defaultdict(set)
    for char, kana in name_interiors(path, surfaces):
        readings[char].add(kana)
    requested = {}
    for char, variants in sorted(readings.items()):
        for i, kana in enumerate(sorted(variants), 1):
            key = f'l{ord(char):04X}.{i}'
            if selected is None or key in selected:
                requested[key] = char, kana
    codes = encode(kana for _, kana in requested.values())
    return {key: Part(char, codes[kana], UNSPECIFIED, '*')
            for key, (char, kana) in requested.items() if codes[kana]}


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


def inflections(kana):
    """Offer a stem and the conditional base of potential ichidan verbs."""
    yield kana
    if len(kana) > 1 and kana[-1] in 'スルウクグムブヌツイ':
        yield kana[:-1]
        if kana[-1] == 'ル' and kana[-2] in 'イキギシジチヂニヒビピミリエケゲセゼテデネヘベペメレ':
            yield kana[:-1] + 'レ'


def written_tails(path, surfaces):
    """Require a written hiragana tail and a nonempty kanji reading.

    Different okurigana boundaries can describe the same sound sequence.
    Only a full spelling-and-sound match can select these proposals.
    """
    from generate_japanese_naist import katakana
    from japanese_naist_variants import forms
    targets = defaultdict(set)
    for word in surfaces:
        if re.fullmatch('[一-鿿][ぁ-ゖ]+', word):
            targets[word[0]].add(word)
    if not targets:
        return
    readings = defaultdict(set)
    for char, kana in forms(targets):
        readings[char].add(kana)
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            word, kana = row[0], row[12]
            if (not word or word[0] not in targets or not re.fullmatch('[一-鿿][ぁ-ゖ]*', word)
                    or not re.fullmatch('[ァ-ヶー]{1,15}', kana)):
                continue
            tail = katakana(word[1:])
            if kana.endswith(tail) and len(kana) > len(tail):
                readings[word[0]].update((kana, kana[:len(kana)-len(tail)]))
    for char, words in targets.items():
        stems = {s for k in readings[char] for s in inflections(k)}
        for word in words:
            tail = katakana(word[1:])
            for candidate in stems:
                if len(candidate) > len(tail) and candidate.endswith(tail):
                    yield word, candidate


def counting_forms():
    # Historical small tsu for the full-size counter, also in place names.
    for digit, stem in zip('一二三四五六七八九', 'ヒト フタ ミ ヨ イツ ム ナナ ヤ ココノ'.split(),
                           strict=True):
        yield digit+'ッ', stem+'ツ'
    for separator in 'ヶケ':
        yield separator, 'カ'
    for digit, reading in zip('０１２３４５６７８９', 'ゼロ イチ ニー サン ヨン ゴー ロク ナナ ハチ キュー'.split(),
                              strict=True):
        yield digit, reading
    for letter, reading in zip('ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ',
                               ('エー ビー シー ディー イー エフ ジー エイチ アイ ジェー ケー エル エム '
                                'エヌ オー ピー キュー アール エス ティー ユー ブイ ダブリュー エックス ワイ ゼット').split(),
                               strict=True):
        yield letter, reading
    yield '零', 'ゼロ'
    yield '＆', 'アンド'


def component_parts(path, *, selected=None, surfaces=None):
    from generate_japanese_naist import Part, UNSPECIFIED, encode, lengths
    if selected is not None:
        surfaces = set()
        for key in selected:
            if key.startswith(('c', 'g', 'z', 'r', 'v')):
                raw = key[1:].split('.')[0]
                surfaces.add(''.join(chr(int(raw[i:i+4], 16)) for i in range(0, len(raw), 4)))
    candidates = defaultdict(set)
    for word, kana in notation():
        if word in surfaces:
            candidates['c', word].update((kana, lengths(kana)))
    for word, kana in aligned_nouns(path, surfaces):
        candidates['g', word].add(kana)
    for word, kana in written_tails(path, surfaces):
        candidates['r', word].add(kana)
    for word, kana in counting_forms():
        if word in surfaces:
            candidates['v', word].add(kana)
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


def anchored_characters(nouns, known, wanted):
    """Align a single kanji between complete nouns or at either edge.

    A cut is usable only if the other written components account for
    exactly one interval in the reading. Reject splits inside a syllable.
    Keep new evidence separate until the entire pass has finished.
    """
    dependent = 'ァィゥェォッャュョンー'
    result = defaultdict(set)
    for word, kana in nouns:
        for i, char in enumerate(word):
            if char not in wanted:
                continue
            heads = known.get(word[:i], ()) if i else ('',)
            tails = known.get(word[i+1:], ()) if i+1 < len(word) else ('',)
            cuts = set()
            for left in heads:
                if not kana.startswith(left):
                    continue
                for right in tails:
                    if not kana.endswith(right) or (right and right[0] in dependent):
                        continue
                    begin, end = len(left), len(kana)-len(right)
                    if begin < end and kana[begin] not in dependent:
                        cuts.add((begin, end))
            if len(cuts) == 1:
                begin, end = next(iter(cuts))
                reading = kana[begin:end]
                if reading not in known.get(char, ()):
                    result[char].add(reading)
    return result


def anchored_parts(path, *, selected=None, surfaces=None):
    """Offer two fixed rounds of noun alignment as a last resort.

    Both NAIST kana fields can supply evidence. The first round runs
    over the entire input so a rebuild with selected IDs has the same
    anchors as migration. No historical readings or accents are used here.
    """
    from generate_japanese_naist import Part, UNSPECIFIED, encode
    from japanese_naist_variants import forms
    if selected is not None:
        surfaces = {chr(int(k[1:5], 16)) for k in selected if k.startswith('q')}
    if not surfaces:
        return {}
    known = defaultdict(set)
    nouns = set()
    chars = set()
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            word = row[0]
            if row[4] != '名詞' or not re.fullmatch('[一-鿿]{1,6}', word):
                continue
            chars.update(word)
            for kana in row[11:13]:
                if not re.fullmatch('[ァ-ヶー]{1,15}', kana):
                    continue
                known[word].add(kana)
                if len(word) > 1:
                    nouns.add((word, kana))
    for char, kana in forms(chars):
        known[char].add(kana)
    first = anchored_characters(nouns, known, chars)
    for char, readings in first.items():
        known[char].update(readings)
    second = anchored_characters(nouns, known, surfaces)
    requested = {}
    for char in sorted(chars & surfaces):
        readings = sorted(first.get(char, ())) + sorted(second.get(char, ()))
        for i, kana in enumerate(readings, 1):
            key = f'q{ord(char):04X}.{i}'
            if selected is None or key in selected:
                requested[key] = char, kana
    codes = encode(kana for _, kana in requested.values())
    return {key: Part(char, codes[kana], UNSPECIFIED, '*')
            for key, (char, kana) in requested.items() if codes[kana]}
