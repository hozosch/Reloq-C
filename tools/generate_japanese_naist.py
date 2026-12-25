"""Generate the Japanese pronunciation pool from NAIST-JDIC, Unihan and Kana.

Normal generation only needs the public source files and selected sequences.
The separate migration tool checks the correspondence to historical
spellings and updates the residual index when the selection changes.
"""
from japanese_naist_variants import paired_parts, variant_parts
from japanese_naist_components import anchored_parts, component_parts, interior_parts
import argparse
import csv
from collections import Counter, defaultdict
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
JP = ROOT / 'vendor/openevv61/rom/jajp'
ROWS = ROOT / 'tools/japanese_naist_rows.txt'
POOL = JP / 'reloq_japanese_naist.inc'
DIGEST = 'ab4463fb4aa953986b4e4be13d332e5ca4bb0451615f34fdefc46c971ec8016e'


def encode(spellings):
    """Use the same mora encoder as the engine, ignoring its accent heuristics."""
    keys = sorted(set(spellings))
    payload = ''.join(str(len(s)) + ' ' + ' '.join(f'{ord(c):x}' for c in s) + '\n'
                      for s in keys)
    with tempfile.TemporaryDirectory() as folder:
        binary = Path(folder) / 'probe'
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-I'+str(JP), ROOT / 'tools/japanese_naist_probe.c',
                        JP / 'reloq_japanese_encoding.c', '-o', binary], check=True)
        result = subprocess.run([binary], input=payload, text=True,
                                stdout=subprocess.PIPE, check=True).stdout.splitlines()
    return dict(zip(keys, map(bytes.fromhex, result), strict=True))


# A missing compound accent needs a separate compatibility value in the
# planner index. Never write a historical accent into the source table.
UNSPECIFIED = 255
ACCENT_PREFIX = 238
MAX_MORAE = 17


class Part(NamedTuple):
    surface: str
    morae: bytes
    accent: int
    join: str


# An optional change to the onset of a noninitial component. Only the
# selected Japanese spelling and its NAIST row determine the new sound.
VOICE = str.maketrans('カキクケコサシスセソタチツテトハヒフヘホ',
                      'ガギグゲゴザジズゼゾダヂヅデドバビブベボ')


def naist_parts(path, *, selected=None, surfaces=None):
    """Expand CSV records, including regular stems and reading alternatives."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected NAIST-JDIC source, see JAPANESE-ISSUE81-ENCODING.md')
    candidates = []
    ids = {int(re.match(r'[0-9]+', key)[0]) for key in selected} if selected is not None else None
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            if ids is not None and i not in ids:
                continue
            word = row[0]
            if surfaces is not None and word not in surfaces and word[:-1] not in surfaces:
                continue
            if not re.fullmatch('[0-9]+/[0-9]+', row[13]):
                continue
            accent, count = map(int, row[13].split('/'))
            if not 0 <= accent <= count <= 15:
                continue
            for field, mode in ((12, ''), (11, 'r')):
                kana = row[field]
                if (mode and kana == row[12]) or not re.fullmatch('[ァ-ヶー]{1,30}', kana):
                    continue
                forms = [(word, kana, mode, count)]
                if (len(word) > 1 and count > 1 and row[9] == '基本形'
                        and (row[8].startswith('五段') or row[4] == '形容詞')
                        and word[-1] in 'うくぐすつぬぶむるい'
                        and ord(word[-1]) + 0x60 == ord(kana[-1])):
                    forms.append((word[:-1], kana[:-1], mode+'s', count-1))
                for surface, reading, flags, n in forms:
                    if not reading or (surfaces is not None and surface not in surfaces):
                        continue
                    variants = [('', reading)]
                    if re.search('[一-鿿]', surface):
                        voiced = reading[0].translate(VOICE)
                        if voiced != reading[0]:
                            variants.append(('v', voiced + reading[1:]))
                        if n > 1 and reading[-1] in 'クキツチ':
                            variants.append(('q', reading[:-1] + 'ッ'))
                    for change, form in variants:
                        key = str(i) + flags + change
                        if selected is None or key in selected:
                            candidates.append((key, surface, form, n,
                                               accent if accent <= n else UNSPECIFIED, row[14]))
    codes = encode(c[2] for c in candidates)
    return {key: Part(word, codes[kana], a, join)
            for key, word, kana, n, a, join in candidates if len(codes[kana]) == n}


UNIHAN = ROOT / 'data/unicode/kJapanese.txt'
UNIHAN_SHA256 = '18238d3e59ea3aadeb478f45cdb3ee1dd2b4b61e776a7c2e976dcdab5e897362'


def katakana(word):
    return ''.join(chr(ord(c)+0x60) if 'ぁ' <= c <= 'ゖ' else c for c in word)


def lengths(kana):
    # Alternatives only. The literal sequence is always retained.
    kana = re.sub('([アカガサザタダナハバパマヤラワャァ])ア', r'\1ー', kana)
    kana = re.sub('([イキギシジチヂニヒビピミリィ])イ', r'\1ー', kana)
    kana = re.sub('([オコゴソゾトドノホボポモヨロョォ])(?:ウ|オ)', r'\1ー', kana)
    kana = re.sub('([エケゲセゼテデネヘベペメレェ])(?:イ|エ)', r'\1ー', kana)
    return re.sub('([ウクグスズツヅヌフブプムユルュゥ])ウ', r'\1ー', kana)


def unihan_chars():
    if hashlib.sha256(UNIHAN.read_bytes()).hexdigest() != UNIHAN_SHA256:
        raise ValueError('Unexpected Unicode kJapanese input')
    with UNIHAN.open(encoding='utf-8') as stream:
        for line in stream:
            span, readings = line.split('\t')
            limits = [int(x, 16) for x in span.split('..')]
            for code in range(limits[0], min(limits[-1], 0xffff)+1):
                yield chr(code), readings.split()


def character_parts(*, selected=None, surfaces=None):
    """Expand Unihan ranges and map written Kana without consulting a lexicon."""
    candidates = {}

    def add(key, word, kana, kanji):
        if not re.fullmatch('[ァ-ヶー]{1,15}', kana):
            return
        variants = [('', kana)]
        contracted = lengths(kana)
        if contracted != kana:
            variants.append(('l', contracted))
        for mode, reading in variants:
            changes = [('', reading)]
            if kanji:
                voiced = reading[0].translate(VOICE)
                if voiced != reading[0]:
                    changes.append(('v', voiced + reading[1:]))
                if len(reading) > 1 and reading[-1] in 'クキツチ':
                    changes.append(('q', reading[:-1] + 'ッ'))
            for change, form in changes:
                ref = key + mode + change
                if selected is None or ref in selected:
                    candidates[ref] = word, form

    if selected is not None:
        surfaces = set()
        for key in selected:
            if key.startswith('u'):
                surfaces.add(chr(int(key[1:5], 16)))
            elif key.startswith('k'):
                data = key[1:].rstrip('l')
                surfaces.add(''.join(chr(int(data[i:i+4], 16)) for i in range(0, len(data), 4)))
    for char, readings in unihan_chars():
        if char in surfaces:
            for index, kana in enumerate(readings, 1):
                add(f'u{ord(char):04X}.{index}', char, katakana(kana), True)
    for word in sorted(surfaces):
        if re.fullmatch('[ぁ-ゖァ-ヶー]{1,10}', word):
            key = 'k' + ''.join(f'{ord(c):04X}' for c in word)
            add(key, word, katakana(word), False)
    codes = encode(form for _, form in candidates.values())
    return {key: Part(word, codes[kana], UNSPECIFIED, '*')
            for key, (word, kana) in candidates.items() if codes[kana]}


def inferred_parts(path, *, selected=None, surfaces=None):
    """Infer names and omitted okurigana from NAIST with two anchor sets.

    This runs after naist_parts has checked the CSV digest. A proposed name
    reading must occur with at least two different neighboring characters.
    It cannot supply an accent. Only previously unmatched candidates use
    this tier, and only with all their original morae intact.
    """
    single = defaultdict(set)
    pairs = []
    variants = {}

    def add(key, surface, kana, accent=UNSPECIFIED):
        if selected is not None and key not in selected:
            return
        if surfaces is not None and surface not in surfaces:
            return
        variants[key] = surface, kana, accent

    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            word, kana = row[0], row[12]
            if not re.fullmatch('[ァ-ヶー]{1,15}', kana):
                continue
            if row[4] == '名詞' and re.fullmatch('[一-鿿]{1,2}', word):
                if len(word) == 1:
                    single[word].add(kana)
                elif row[5] == '固有名詞':
                    pairs.append((word, kana))
            # The kana tail may be omitted in writing while retained in
            # speech. Require the exact same tail in the source reading.
            if (row[4] in ('動詞', '名詞', '形容詞') and re.search('[一-鿿]', word)
                    and re.fullmatch('[0-9]+/[0-9]+', row[13])):
                for n in range(1, min(len(word), len(kana))):
                    tail = word[-n:]
                    if not re.fullmatch('[ぁ-ゖ]+', tail) or not kana.endswith(katakana(tail)):
                        break
                    add(f'o{i}.{n}', word[:-n], kana, int(row[13].split('/')[0]))

    def infer(known_readings, prefix):
        evidence = defaultdict(set)
        for word, kana in pairs:
            for side in (0, 1):
                char, other = word[side], word[1-side]
                for known in known_readings[other]:
                    if len(known) >= len(kana):
                        continue
                    if side == 0 and kana.endswith(known):
                        part = kana[:-len(known)]
                    elif side == 1 and kana.startswith(known):
                        part = kana[len(known):]
                    else:
                        continue
                    if part[0] not in 'ァィゥェォッャュョンー':
                        evidence[char, part].add(other)
        count = defaultdict(int)
        for (char, reading), neighbors in sorted(evidence.items()):
            if len(neighbors) >= 2:
                count[char] += 1
                add(f'{prefix}{ord(char):04X}.{count[char]}', char, reading)

    infer(single, 'n')
    # A separate pass permits the neighboring kanji to be read from
    # Unihan. Both attestations still have to be distinct NAIST names.
    anchors = defaultdict(set)
    for ch, sounds in unihan_chars():
        for sound in sounds:
            anchors[ch].add(katakana(sound))
            anchors[ch].add(lengths(katakana(sound)))
    infer(anchors, 'm')
    codes = encode(form for _, form, _ in variants.values())
    return {key: Part(word, codes[kana], a, '*')
            for key, (word, kana, a) in variants.items()
            if codes[kana] and (a == UNSPECIFIED or a <= len(codes[kana]))}


def additional_parts(*, selected=None, surfaces=None):
    """Read counters, short Japanese stems and numerals in identifiers."""
    entries = {}

    def add(key, word, kana):
        if selected is not None and key not in selected:
            return
        if surfaces is None or word in surfaces:
            entries[key] = word, kana

    # Keep reference numbers separate from the English digit names in x.
    digits = ('レイ マル ゼロ', 'イチ イッ ヒト', 'ニ フタ', 'サン ミ ミッ',
              'シ ヨ ヨン', 'ゴ イツ', 'ロク ロッ ム', 'シチ ナナ', 'ハチ ハッ ヤ',
              'ク キュー ココノ')
    for i, variants in enumerate(digits):
        for j, kana in enumerate(variants.split(), 1):
            add(f'j{i}.{j}', chr(0xff10+i), kana)
    # Irregular people counters and the ten-place contraction in e.g. 二十世紀.
    for i, kana in enumerate(('ヒトリ', 'フタリ'), 1):
        add(f'j{i}.0', chr(0xff10+i)+'人', kana)
    units = ('', 'イチ', 'ニ', 'サン', 'ヨン', 'ゴ', 'ロク', 'ナナ', 'ハチ', 'キュー')
    for number in range(10, 100):
        tens, ones = divmod(number, 10)
        prefix = units[tens] if tens > 1 else ''
        word = chr(0xff10+tens) + chr(0xff10+ones)
        add(f'j{number}.0', word, prefix+'ジュー'+units[ones])
        if not ones:
            add(f'j{number}.1', word, prefix+'ジュッ')
    for char, readings in unihan_chars():
        if surfaces is not None and char not in surfaces:
            continue
        for index, kana in enumerate(readings, 1):
            # Only native kana forms, never trim the last sound
            # from a katakana on-reading to manufacture a stem.
            if re.fullmatch('[ぁ-ゖ]+[うくぐすつぬぶむるい]', kana):
                base = katakana(kana[:-1])
                key = f's{ord(char):04X}.{index}'
                add(key, char, base)
                if lengths(base) != base:
                    add(key+'l', char, lengths(base))
    codes = encode(kana for _, kana in entries.values())
    return {key: Part(word, codes[kana], UNSPECIFIED, '*')
            for key, (word, kana) in entries.items() if codes[kana]}


def aligned_parts(path, *, selected=None, surfaces=None):
    """Infer components from a uniquely anchored edge of a NAIST spelling.

    These are candidates, not general replacements for arbitrary text. No
    accent or grammatical features are borrowed from the longer word.
    """
    variants = {}

    def add(key, word, kana):
        if not word or not kana or kana[0] in 'ァィゥェォッャュョンー':
            return
        if surfaces is not None and word not in surfaces:
            return
        if selected is None or key in selected:
            variants[key] = word, kana

    anchors = defaultdict(set)
    for char, readings in unihan_chars():
        for reading in readings:
            kana = katakana(reading)
            anchors[char].update((kana, lengths(kana)))
    pairs = []
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            word, kana = row[0], row[12]
            if not re.fullmatch('[ァ-ヶー]{1,15}', kana):
                continue
            if re.fullmatch('[一-鿿]', word):
                anchors[word].add(kana)
            if re.fullmatch('[一-鿿]{2}', word) and row[4] == '名詞':
                pairs.append((i, word, kana, row[5] == '固有名詞'))
            if not re.search('[ぁ-ゖ]', word):
                continue
            # Keep the written kana on both sides aligned with the
            # pronunciation. Never cut into a digraph or a long vowel.
            match = re.fullmatch('([ぁ-ゖ]*)([一-鿿]+)([ぁ-ゖ]*)', word)
            if match:
                left, base, right = match.groups()
                if kana.startswith(katakana(left)) and kana.endswith(katakana(right)):
                    part = kana[len(left):len(kana)-len(right)]
                    add(f'h{i}', base, part)
            # Omitted medial okurigana in compound spellings.
            for m in re.finditer('(?<=[一-鿿])[ぁ-ゖ]+(?=[一-鿿])', word):
                if katakana(m[0]) in kana:
                    add(f'i{i}.{m.start()}', word[:m.start()]+word[m.end():], kana)

    for i, word, kana, name in pairs:
        for side in (0, 1):
            char = word[side]
            if surfaces is not None and char not in surfaces:
                continue
            cuts = set()
            for known in anchors[word[1-side]]:
                if not 0 < len(known) < len(kana):
                    continue
                if side == 0 and kana.endswith(known):
                    cuts.add(kana[:-len(known)])
                elif side == 1 and kana.startswith(known):
                    cuts.add(kana[len(known):])
            if len(cuts) == 1:
                reading, = cuts
                add(f'{"b" if name else "a"}{i}.{side}', char, reading)
    # A final sokuon is possible in a bound stem, e.g. before suru.
    for char, readings in unihan_chars():
        for j, reading in enumerate(readings, 1):
            if re.fullmatch('[ァ-ヶー]+[クキチツ]', reading):
                add(f't{ord(char):04X}.{j}', char, reading[:-1] + 'ッ')
    codes = encode(kana for _, kana in variants.values())
    return {key: Part(word, codes[kana], UNSPECIFIED, '*')
            for key, (word, kana) in variants.items() if codes[kana]}


def supplemental_parts(*, selected=None, surfaces=None):
    """Project readings for personal-name elements and written abbreviations.

    These possible nanori are restricted to the compatibility matcher. They
    do not change the default reading of a character in ordinary text.
    """
    names = {
        '明': 'アキ アキラ ハル', '昭': 'アキ アキラ テル', '旭': 'アキ アサヒ',
        '映': 'アキ テル', '英': 'ヒデ ハナブサ アキラ', '栄': 'ヒデ ハル シゲ サカエ',
        '瑛': 'アキ アキラ', '永': 'ナガ ヒサ', '維': 'コレ マサ ユキ', '一': 'カズ ハジメ',
        '郁': 'イク カオル', '宇': 'タカ イエ', '央': 'オウ ヒロ ナカ',
        '隆': 'タカ タカシ', '貴': 'タカ ヨシ', '孝': 'タカ タカシ ノリ',
        '雅': 'マサ ミヤビ', '正': 'マサ タダシ', '政': 'マサ', '昌': 'マサ アキ',
        '将': 'マサ ススム', '真': 'マ マコト サネ', '秀': 'ヒデ', '介': 'スケ',
        '義': 'ヨシ ノリ', '良': 'ヨシ アキラ', '吉': 'ヨシ', '喜': 'ヨシ ノブ',
        '宜': 'ヨシ ノリ', '美': 'ミ ヨシ ハル', '偉': 'ヒデ タケシ', '善': 'ヨシ',
        '幸': 'ユキ サチ コウ', '行': 'ユキ ミチ', '之': 'ユキ ノ スケ',
        '彦': 'ヒコ', '雄': 'オ タケ シゲル', '夫': 'オ フ', '男': 'オ',
        '樹': 'キ イツキ シゲ', '伸': 'ノブ シン', '信': 'ノブ マコト シン',
        '史': 'フミ シ', '志': 'シ ユキ', '士': 'シ オ', '人': 'ト ヒト',
        '臣': 'オミ', '治': 'ジ ハル オサム', '朗': 'ロウ アキラ オ',
        '生': 'オ キ ミ イク', '和': 'カズ ヤス', '安': 'ヤス', '康': 'ヤス',
        '輝': 'テル アキラ', '光': 'ミツ テル ヒカル', '博': 'ヒロ ヒロシ',
        '浩': 'ヒロ ヒロシ', '宏': 'ヒロ ヒロシ', '広': 'ヒロ ヒロシ',
        '洋': 'ヒロ ヒロシ ヨウ', '寛': 'ヒロ ヒロシ カン', '幹': 'ミキ モト',
        '亨': 'トオル ミチ ユキ', '享': 'トオル タカ ユキ', '毅': 'ツヨシ タケシ タケ',
        '智': 'トモ サトシ ノリ', '知': 'トモ カズ', '仁': 'ヒト ヒトシ マサ',
        '紀': 'ノリ キ トシ', '徳': 'ノリ トク ヨシ', '則': 'ノリ',
        '淑': 'ヨシ トシ', '範': 'ノリ', '文': 'フミ アヤ ノリ',
        '淳': 'アツシ ジュン キヨシ', '尚': 'ナオ タカシ', '直': 'ナオ タダ',
        '淵': 'フチ ブチ', '俊': 'トシ シュン', '敏': 'トシ サトシ',
        '敬': 'タカ ケイ ノリ', '久': 'ヒサ キュウ', '長': 'ナガ オサ',
        '勝': 'カツ マサル', '満': 'ミツ ミツル', '達': 'タツ サトシ',
        '泰': 'ヤス ヒロ', '健': 'ケン タケシ タケ', '剛': 'ツヨシ タケシ ゴウ',
        '章': 'アキ アキラ フミ', '彰': 'アキ アキラ', '弘': 'ヒロ ヒロシ',
        '恭': 'ヤス キョウ', '修': 'オサム シュウ', '憲': 'ノリ ケン',
        '清': 'キヨ キヨシ', '豊': 'トヨ ユタカ', '宗': 'ムネ', '実': 'ミノル ミ サネ',
    }
    forms = {
        'ｂ': 'ボーイング', 'ｃｄ': 'シーディー', 'ｒｏｍ': 'ロム', 'ｎｏｔｅ': 'ノート',
        'ｍａｉｌ': 'メール', 'ｅ': 'イー', 'ｃｔｒｌ': 'コントロール', '＋': 'プラス',
        'ｉｍａｐ': 'アイマップ', 'ｍｐｅｇ': 'エムペグ', 'ｃｏｐ': 'コップ',
        'ｍｒ．': 'ミスター', 'ｍｒｓ．': 'ミセス', 'ｍｓ．': 'ミズ', 'ｌｔｄ．': 'リミテッド',
        'ｎｏ．': 'ナンバー', 'ｐｒｏｆ．': 'プロフェッサー', 'ｍｔ．': 'マウント',
        'ｊｒ．': 'ジュニア', 'ｗ杯': 'ワールドカップ', '１０': 'テン',
        '７７７': 'スリーセブン', '５': 'ゴー', 'ヶ': 'ガ', 'ケ': 'ガ',
        'お兄': 'オニー', 'お姉': 'オネー', 'お婆': 'オバー', 'お爺': 'オジー',
        '伯父': 'オジ', '伯母': 'オバ', '叔父': 'オジ', '叔母': 'オバ',
    }
    variants = {}
    for char, readings in names.items():
        for i, reading in enumerate(readings.split(), 1):
            variants[f'y{ord(char):04X}.{i}'] = char, lengths(reading)
    for word, kana in forms.items():
        variants['w' + ''.join(f'{ord(c):04X}' for c in word)] = word, kana
    variants = {k: v for k, v in variants.items()
                if (selected is None or k in selected) and (surfaces is None or v[0] in surfaces)}
    codes = encode(kana for _, kana in variants.values())
    return {key: Part(word, codes[kana], UNSPECIFIED, '*')
            for key, (word, kana) in variants.items() if codes[kana]}


def written_parts(selected=None, surfaces=None):
    """Project readings for notation, dates and abbreviated numeric forms."""
    forms = {
        '．': 'ドット', '：': 'コロン', '／': 'スラッシュ', '＼': 'バックスラッシュ',
        '￥': 'エン', '＄': 'ダラー', '￠': 'セント', '￡': 'パウンド', '＊': 'ホシジルシ',
        '＆': 'アンド', '＋': 'プラス', '・': '', '－': '',
    }
    for day, kana in zip((1,2,3,4,5,6,7,8,9,10,20),
                         'ツイタチ フツカ ミッカ ヨッカ イツカ ムイカ ナノカ ヨーカ ココノカ トーカ ハツカ'.split()):
        forms[''.join(chr(0xff10+int(c)) for c in str(day))+'日'] = kana
    for i, kana in enumerate(('エー ビー シー ディー イー エフ ジー エイチ アイ ジェー ケー エル '
                              'エム エヌ オー ピー キュー アール エス ティー ユー ブイ ダブリュー エックス ワイ ゼット').split()):
        forms[chr(0xff41+i)] = kana
    for i, kana in enumerate('ゼロ ワン ツー スリー フォー ファイブ シックス セブン エイト ナイン'.split()):
        forms[chr(0xff10+i)] = kana
    parts = {}
    codes = encode(k for k in forms.values() if k)
    for i, (word, kana) in enumerate(sorted(forms.items()), 1):
        key = f'x{i}'
        if selected is not None and key not in selected:
            continue
        if surfaces is None or word in surfaces:
            parts[key] = Part(word, codes[kana] if kana else b'', UNSPECIFIED, '*')
    return parts


# Rendaku changes the initial consonant only. The encoder has separate
# rows for palatalized sounds, chi, tsu and fu. The same voiced mora
# represents ji/di and zu/du in this interface.
VOICED_ONSETS = {0: 20, 1: 21, 2: 22, 3: 23, 4: 24,
                 5: 23, 6: 22, 9: 25, 10: 26, 11: 25}


def boundary(first, previous, surface=''):
    """Possible alternations of the first mora across a component boundary."""
    if not first or previous is None:
        return
    onset, vowel = divmod(first[0], 8)
    last = previous % 8
    if onset == 31 and vowel <= 4 and (last == vowel or (last, vowel) in ((4, 2), (3, 1))):
        yield 'l', bytes([240+last]) + first[1:]
    if previous in (253, 254) and onset in (9, 10, 11):
        # ha/hi/fu/he/ho and h-glides after a closure or syllabic n.
        yield 'p', bytes([(8 if onset == 10 else 7)*8+vowel]) + first[1:]
    if (previous != 253 and onset in VOICED_ONSETS
            and re.fullmatch('[一-鿿々豈-﫿]+', surface)):
        yield 'v', bytes([VOICED_ONSETS[onset] * 8 + vowel]) + first[1:]


def split_key(key):
    # A leading d repeats the preceding kanji as an iteration mark.
    return key.removeprefix('d').partition(':')


def source_parts(path, *, selected=None, surfaces=None):
    ids = {key for key in selected if key[0].isdigit()} if selected is not None else None
    parts = naist_parts(path, selected=ids, surfaces=surfaces)
    parts.update(character_parts(selected=selected, surfaces=surfaces))
    parts.update(inferred_parts(path, selected=selected, surfaces=surfaces))
    parts.update(written_parts(selected=selected, surfaces=surfaces))
    parts.update(additional_parts(selected=selected, surfaces=surfaces))
    parts.update(aligned_parts(path, selected=selected, surfaces=surfaces))
    parts.update(supplemental_parts(selected=selected, surfaces=surfaces))
    parts.update(variant_parts(path, selected=selected, surfaces=surfaces))
    parts.update(component_parts(path, selected=selected, surfaces=surfaces))
    parts.update(interior_parts(path, selected=selected, surfaces=surfaces))
    parts.update(paired_parts(path, selected=selected, surfaces=surfaces))
    parts.update(anchored_parts(path, selected=selected, surfaces=surfaces))
    return parts


def join_accent(previous, offset, part):
    # Project policy for the NAIST compound tags. Unclassified boundaries
    # do not provide evidence for an independent accent.
    if part.join == 'C1' and part.accent != UNSPECIFIED:
        return offset + part.accent if part.accent else 0
    if part.join == 'C2':
        return offset + 1
    if part.join == 'C3':
        return offset
    if part.join == 'C4':
        return 0
    if part.join == 'C5':
        return previous
    return UNSPECIFIED


def allowed(key, first, following):
    if key.endswith('v') and first:
        return False
    if key.endswith('q'):
        # The following mora must start with k/s/t/p or a related onset.
        return bool(following) and following[0] // 8 in range(9)
    return True


def compose(keys, parts):
    surface = ''
    morae = b''
    accent = UNSPECIFIED
    checks = []
    for i, token in enumerate(keys):
        key, _, rule = split_key(token)
        part = parts[key]
        following = parts[split_key(keys[i+1])[0]].morae if i+1 < len(keys) else b''
        if key.startswith('t') and len(keys) != 1:
            raise ValueError(f'Expected an isolated stem in {keys}')
        if token.startswith('d'):
            if not re.fullmatch('[一-鿿]', part.surface) or not surface.endswith(part.surface):
                raise ValueError(f'Invalid iteration mark in {keys}')
            part = part._replace(surface='々')
        if ':' in token and rule not in ('l', 'p', 'v'):
            raise ValueError(f'Invalid operation in {keys}')
        if rule:
            options = dict(boundary(part.morae, morae[-1] if morae else None, part.surface))
            if rule not in options:
                raise ValueError(f'Invalid boundary operation in {keys}')
            part = part._replace(morae=options[rule])
        if not part.morae and (not morae or not following):
            raise ValueError(f'Misplaced punctuation in {keys}')
        checks.append((key, i == 0, len(morae)+len(part.morae)))
        accent = join_accent(accent, len(morae), part) if i else part.accent
        surface += part.surface
        morae += part.morae
    # Validate after all onset changes, including q followed by :p.
    if any(not allowed(key, first, morae[end:]) for key, first, end in checks):
        raise ValueError(f'Invalid boundary in {keys}')
    if not 1 <= len(morae) <= MAX_MORAE or len(surface) > 10:
        raise ValueError(f'Invalid dimensions for {keys}')
    return surface, bytes([accent]) + morae


def selected_rows(path, *, raw=False):
    from japanese_naist_accent import ESTIMATORS, form_defaults
    recipes = []
    alternatives = {}
    for line in ROWS.read_text(encoding='ascii').splitlines():
        seq = tuple(line.split())
        if seq and seq[-1] in ESTIMATORS:
            alternatives[seq[:-1]] = seq[-1]
            seq = seq[:-1]
        recipes.append(seq)
    if recipes != sorted(set(recipes)) or not all(recipes):
        raise ValueError('Expected unique ordered NAIST row sequences')
    keys = {split_key(key)[0] for recipe in recipes for key in recipe}
    pattern = (r'(?:[cgrv](?:[0-9A-F]{4}){1,10}\.[1-9][0-9]*|z(?:[0-9A-F]{4}){1,10}|'
               r'[lq][0-9A-F]{4}\.[1-9][0-9]*|[efp][0-9A-F]{4}\.[1-9][0-9]*v?|y[0-9A-F]{4}\.[1-9][0-9]*|w(?:[0-9A-F]{4}){1,10}|'
               r'[ab][1-9][0-9]*\.[01]|h[1-9][0-9]*|i[1-9][0-9]*\.[1-9][0-9]*|'
               r't[0-9A-F]{4}\.[1-9][0-9]*|j[0-9]+\.[0-9]|s[0-9A-F]{4}\.[1-9][0-9]*l?|x[1-9][0-9]*|'
               r'[1-9][0-9]*r?s?[vq]?|u[0-9A-F]{4}\.[1-9][0-9]*l?[vq]?|'
               r'k(?:[0-9A-F]{4}){1,10}l?|[nm][0-9A-F]{4}\.[1-9][0-9]*|o[1-9][0-9]*\.[1-9][0-9]*)')
    if not all(re.fullmatch(pattern, key) for key in keys):
        raise ValueError('Invalid Japanese source reference')
    parts = source_parts(path, selected=keys)
    if keys != parts.keys():
        raise ValueError('Missing or invalid NAIST source record')
    rows = {seq: compose(seq, parts) for seq in recipes}
    if not raw:
        form_defaults(path, rows)
        estimates = {}
        for marker, predict in ESTIMATORS.items():
            subset = {seq: rows[seq] for seq, kind in alternatives.items() if kind == marker}
            if subset:
                estimates.update(predict(path, subset))
        for seq in alternatives:
            word, value = rows[seq]
            if seq not in estimates or estimates[seq] == value[0]:
                raise ValueError(f'Invalid alternative accent for {seq}')
            rows[seq] = word, bytes([estimates[seq]]) + value[1:]
    return rows


# Index zero means that the planner must take the class from the residual
# index. The numeric values here are the existing planner's POS interface.
NOUN_CLASSES = {'一般': 1, '固有名詞': 2, 'サ変接続': 3, '形容動詞語幹': 4}
PLANNER_POS = (None, 0, 126, 1, 3, 120, 20, 7, 21, 10, 19, 25, 8, 26, 18, 6, 23, 45, 9)
GODAN = {'カ': 10, 'ガ': 14, 'サ': 8, 'マ': 11, 'ワ': 12, 'タ': 13, 'ラ': 7, 'バ': 17}


def row_class(tags, stem=False):
    pos, kind, _, _, group, form = tags
    if pos == '名詞':
        return NOUN_CLASSES.get(kind, 0)
    if pos == '形容詞' and (stem or form == 'ガル接続'):
        return 9
    if pos == '動詞':
        if group.startswith('五段・'):
            if stem:
                return GODAN.get(group[3:4], 0)
            if form == '仮定形':
                return 6
            if group.startswith('五段・ラ行') and form == '体言接続特殊２':
                return 7
        if group.startswith('一段') and form in ('未然形', '仮定形'):
            return 6
    return 0


def planner_flags(word, n, pos, head, *, compound=False):
    """Propose the two bytes independently of any selected legacy record.

    These are category defaults. The index retains each disagreement,
    including an explicit zero for words that lack an expected feature.
    """
    first = second = 0
    hira = re.fullmatch('[ぁ-ゖ]+', word)
    kata = re.fullmatch('[ァ-ヶー]+', word)
    kanji = re.fullmatch('[一-鿿々]+', word)
    if pos == 126 and head and head[2] == '人名':
        if head[3] == '名':
            first = 0x21 if n >= 3 else 0x20
        elif head[3] == '姓':
            first = 0x40
    elif pos == 126 and kanji:
        if head and head[2] in ('地域', '一般'):
            first = 0x40 if len(word) == 2 and n >= 4 else 0x03
        elif compound and len(word) == 2:
            first = 0x20
        elif compound and len(word) == 3:
            first = 0x10
    elif pos == 0 and kanji:
        if len(word) == 1:
            first = 0x1b
        elif not compound or len(word) >= 4:
            first = 0x03
    elif pos in (1, 3) and kanji and not (compound and len(word) > 2):
        # Simple verbal and adjectival nouns share a nominal default.
        first = 0xbd
    elif pos == 0 and kata:
        first = 0x1d
    elif hira and pos in (0, 6):
        first = 0x5b
    elif hira and pos == 10:
        first = 0x5d
    if pos == 1 and not kata and not (compound and kanji and len(word) > 2):
        second = 0x10
    if hira:
        second |= 1
    return first, second


def residual_class(word, keys, head):
    """Class proposal for selected forms without an existing analysis."""
    if len(keys) == 1 and keys[0].startswith('o'):
        # Nominal stems written without their final okurigana.
        return 1
    if not head:
        if re.fullmatch('[ァ-ヶー]+', word):
            return 2
        return 0
    pos, kind, _, _, group, form = head
    if pos == '接続詞':
        return 18
    if pos == '名詞' and kind == 'ナイ形容詞語幹':
        return 1
    if pos == '動詞' and group.startswith('サ変') and form == '未然レル接続':
        return 6
    if pos == '副詞':
        return 15
    if pos == '名詞' and kind in ('副詞可能', '非自立', '代名詞', '接尾'):
        return 1
    if pos == '連体詞':
        return 12
    if pos == '動詞' and group.startswith('五段・'):
        if form == '連用形':
            return 1  # nominalized continuative
        if form == '未然形':
            return 8
        if form == '命令ｅ':
            return 6
    return 0


def compound_class(word, ending, head, category):
    """Propose a whole-word class for selected compound analyses only."""
    if not ending or not head or word == ending or not word.endswith(ending):
        return category
    # A standalone adverb can supply the reading of nominalizing -sa.
    if ending == 'さ' and head[0] == '副詞':
        return 1
    if category == 1:
        if head[:3] == ['名詞', '接尾', 'サ変接続']:
            return 3
        # Administrative and physical features used as name suffixes.
        if head[:2] == ['名詞', '一般'] and ending in ('市', '町', '村', '川', '山', '島'):
            return 2
    return category


# Only an independently selected final component can supply these defaults.
# The same surface can have a different pronunciation as a name or noun.
DISTRICT_FLAGS = {
    ('市', 'シ'): (0x0b, 0), ('区', 'ク'): (0x0b, 0),
    ('郡', 'グン'): (0x09, 0), ('県', 'ケン'): (0x0d, 0),
    ('町', 'マチ'): (0x10, 0x20), ('町', 'チョー'): (0x10, 0x20),
    ('村', 'ムラ'): (0x10, 0x20), ('村', 'ソン'): (0x10, 0),
}


def compound_flags(word, ending, reading, head, category, flags, previous=None):
    """Refine the planner defaults using the selected NAIST head."""
    if len(word) < 3 or len(ending) != 1 or not word.endswith(ending):
        return flags
    component = ending, reading
    if head[:2] == ['名詞', '一般']:
        if category == 2:
            if component == ('子', 'コ'):
                return 0x20, 0
            if (component == ('町', 'チョー') and previous
                    and previous[:2] == ['名詞', '一般']):
                return 0x09, 0
            return DISTRICT_FLAGS.get(component, flags)
        if category == 1:
            if component in (('性', 'セー'), ('品', 'ヒン')):
                return 0x19, 0x20
            if component in (('器', 'キ'), ('機', 'キ'), ('率', 'リツ'),
                             ('量', 'リョー'), ('物', 'ブツ')):
                return 0x19, 0
            if component == ('物', 'モノ'):
                return 0x03, 0x20
            if component == ('線', 'セン'):
                return 0, 0x20
    if head[:2] == ['名詞', '接尾']:
        if category == 1 and head[2] == '一般':
            if component == ('費', 'ヒ'):
                return 0x19, 0
            if component == ('剤', 'ザイ'):
                return 0, 0x20
        if category in (1, 2) and component == ('港', 'コー') and head[2] == '助数詞':
            return 0, 0x20
        if category == 3 and component == ('化', 'カ') and head[2] == 'サ変接続':
            return 0x19, 0x20
    return flags


def lexical_connections(word, morae, pos, head, *, compound, conditional, flags):
    """Use the written form and NAIST analysis to propose affix permissions.

    Native stems share the matching feature with kana words. Short kanji
    nouns admit affixes on both sides. A compound does not inherit these
    permissions merely because its last component is a productive stem.
    """
    if not head:
        return flags
    first, second = flags
    part, kind, _, _, group, form = head
    affixes = 0x08 | 0x10
    native = affixes | 0x40
    kanji = re.fullmatch('[一-鿿々]+', word)
    mixed = (re.match('[一-鿿]', word) and re.search('[ぁ-ゖ]', word)
             and re.fullmatch('[一-鿿々ぁ-ゖ]+', word))
    if not compound:
        # For example, 書け is also the conditional stem of 書く. Keep
        # conditional forms separate from independent lexical stems.
        if part == '動詞' and group.startswith(('五段', '一段')):
            if not conditional and form in ('基本形', '未然形', '体言接続特殊２', '連用形'):
                first = native
        elif part == '形容詞' and pos == 10:
            first = native
        elif kanji and len(word) == 2 and morae <= 4 and (
                (pos == 0 and kind in ('一般', '副詞可能')) or part == '副詞'):
            first = affixes
        if pos in (0, 3) and part == '名詞' and re.search('[ぁ-ゖ].*[一-鿿]', word):
            second |= 1
    if mixed and pos in (0, 1, 3, 6) and part in ('名詞', '副詞'):
        first = native
        if pos == 3:
            second |= 1
    # Adjectival nouns with the nominalizing suffix -sa keep the
    # permissions of the kanji stem and take a kana ending.
    if pos == 0 and re.fullmatch('[一-鿿々]+さ', word):
        first, second = affixes, 1
    return first, second


def connection_features(first, second, pos, morae, characters):
    """Keep the features consumed for this candidate's planner class.

    Apply this independently to proposed and actual classes. If the class
    changes, compatibility fields must still restore every required bit.
    No runtime grammar table is needed to rebuild the pronunciation pool.
    """
    if pos is not None and (0 <= pos <= 75 or pos == 120):
        # Plain words and modifiers use the two affix permissions and
        # matching 0x40. Class 8 (POS 120) needs only the matching bit.
        mask = 0x40 if pos == 120 else 0x58
        # jp_SetWordAttr tests the join flag only with both 0x41 bits.
        # After lookup, a short POS 0 reading can acquire those bits
        # only if its mora count equals the number of hiragana. Even
        # when the input marks every character as kana that count can
        # never exceed the number of edges traversed in the word index.
        if second & 0x41 == 0x41 or (pos == 0 and morae < 4 and morae <= characters):
            mask |= 0x80
        return first & mask, second & 0xef
    if pos is not None and 76 <= pos <= 85:
        # Prefixes and suffixes use the matching bit and the second byte.
        return first & 0x40, second
    if pos in (118, 119, 126):
        # Name components intersect five first-byte features. Keep the
        # pruning, katakana-analysis and singleton flags in the second.
        return first & 0xf8, second & 0x45
    return first & 0xf8, second


class OnReadings:
    """Recognize two-character Sino-Japanese nouns for affix prediction.

    An analysis must account for both characters and the full reading.
    No pronunciation, class or accent is selected by this test.
    """
    def __init__(self):
        from japanese_naist_variants import entries, transcribe
        forms = defaultdict(set)
        for char, readings in entries('kJapaneseOn'):
            for roman in readings:
                kana = transcribe(roman)
                if kana:
                    forms[char].update((kana, lengths(kana)))
        codes = encode(k for values in forms.values() for k in values)
        self.sounds = {char: {codes[k] for k in values if codes[k]}
                       for char, values in forms.items()}
        self.closures = {codes[k][0] for k in ('ク', 'キ', 'ツ', 'チ')}

    def matches(self, word, morae):
        if not re.fullmatch('[一-鿿][一-鿿々]', word):
            return None
        first, last = word
        if last == '々':
            last = first
        left, right = self.sounds.get(first), self.sounds.get(last)
        if not left or not right:
            return None
        for prefix in left:
            n = len(prefix)
            if n >= len(morae):
                continue
            rest = morae[n:]
            if not morae.startswith(prefix):
                # A final ku, ki, tsu or chi can contract before a
                # compatible consonant, e.g. 学 + 校 -> ガッコー.
                if not (n > 1 and prefix[-1] in self.closures
                        and morae[:n-1] == prefix[:-1] and morae[n-1] == 253
                        and allowed('q', True, rest)):
                    continue
            if rest in right or any(sounds == rest for suffix in right
                                   for _, sounds in boundary(suffix, morae[n-1], last)):
                return True
        return False


class NameEvidence:
    """Estimate the roles of two-kanji compounds from NAIST neighbours.

    Count distinct spellings rather than dictionary analyses. Multiple
    readings of one name should not give either character extra votes.
    No selected recipes, compatibility fields or accents enter the model.
    """
    def __init__(self):
        self.observed = defaultdict(set)
        self.left = defaultdict(Counter)
        self.right = defaultdict(Counter)

    def observe(self, row):
        word = row[0]
        if row[4] != '名詞' or not re.fullmatch('[一-鿿]{2}', word):
            return
        role = 'noun'
        if row[5] == '固有名詞':
            role = {'姓': 'family', '名': 'given'}.get(row[7], row[6])
        if role not in self.observed[word]:
            self.observed[word].add(role)
            self.left[word[0]][role] += 1
            self.right[word[1]][role] += 1

    def predict(self, word):
        if len(word) != 2 or word[0] not in self.left or word[1] not in self.right:
            return None
        # Leave the query out, even when it also has a direct analysis.
        omit = Counter(self.observed.get(word, ()))
        left, right = self.left[word[0]] - omit, self.right[word[1]] - omit
        pairs = {role: left[role] * right[role] for role in left.keys() & right.keys()}
        for role, votes in pairs.items():
            # Require several distinct neighbours on both sides, a strict
            # majority of pairings and a majority on at least one edge.
            if (left[role] >= 2 and right[role] >= 3 and votes * 2 > sum(pairs.values())
                    and (left[role] * 2 > sum(left.values()) or right[role] * 2 > sum(right.values()))):
                return role
        return None


def annotate(path, rows, *, strict=False):
    """Derive two flags, class and pitch independently.

    Strict mode is for the unrestricted inventory experiment. There is no
    selected analysis to break ties in that experiment.
    """
    ids = {int(re.match('[0-9]+', key)[0]) for seq in rows for k in seq
           if (key := split_key(k)[0])[0].isdigit()}
    direct = {int(seq[0]) for seq in rows if len(seq) == 1 and seq[0].isdigit()}
    surfaces = {rows[(str(i),)][0] for i in direct}
    classes = {}
    conditionals = set()
    identities = {}
    tags = {}
    components_by_id = {}
    names = NameEvidence()
    on = None if strict else OnReadings()
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            if not strict:
                names.observe(row)
            if i in ids:
                tags[i] = row[4:10]
                components_by_id[i] = row[0], row[12]
            if row[0] not in surfaces:
                continue
            identity = row[0], row[12]
            if row[4] == '動詞' and row[8].startswith('五段') and row[9] == '仮定形':
                conditionals.add(identity)
            tag = row_class(row[4:10])
            if classes.setdefault(identity, tag) != tag:
                classes[identity] = 0
            if i in direct:
                identities[(str(i),)] = identity
    result = {}
    for seq, (word, value) in rows.items():
        keys = [split_key(k)[0] for k in seq]
        parsed = [tags[int(re.match('[0-9]+', k)[0])] if k[0].isdigit() else None
                  for k in keys]
        head = parsed[-1]
        category = row_class(head, 's' in keys[-1]) if head else 0
        if seq in identities:
            identity = identities[seq]
            if word != identity[0]:
                raise ValueError(f'Unexpected direct reading for {seq}')
            consensus = classes[identity]
            # For selected homophones keep the attested source row as
            # an option, but never silently overwrite the planner class.
            if strict or consensus:
                category = consensus
        elif len(seq) == 1 and keys[0].startswith(('u', 'e')):
            category = 5
        elif keys[0].startswith('t'):
            category = 16
        elif any(k.startswith(('n', 'm', 'b', 'y', 'f')) for k in keys):
            category = 2
        elif len(seq) > 1 and re.fullmatch('[一-鿿々豈-﫿]+', word):
            # Preserve the proper name in e.g. a place plus a district.
            if category in (0, 1) and any(t and t[1] == '固有名詞' for t in parsed[:-1]):
                category = 2
            elif not category:
                category = 1
        if not strict and not category:
            category = residual_class(word, keys, head)
        # Keep the existing flag prediction independent from the new
        # whole-word analysis. In particular a place name may still use
        # the flag defaults of its common-noun head.
        first, second = planner_flags(word, len(value)-1, PLANNER_POS[category],
                                      head, compound=len(seq) > 1)
        if not strict and len(keys) > 1 and head:
            last_id = int(re.match('[0-9]+', keys[-1])[0])
            ending, reading = components_by_id[last_id]
            category = compound_class(word, ending, head, category)
            first, second = compound_flags(word, ending, reading, head, category,
                                           (first, second), parsed[-2])
        elif not strict and category == 2 and head and head[2] == '地域':
            if re.fullmatch('[ァ-ヶー]+', word):
                first = 0x10
            elif len(word) >= 3 and re.search('[一-鿿]', word):
                first = 0x03
        pos = PLANNER_POS[category]
        if not strict:
            first, second = lexical_connections(
                word, len(value)-1, pos, head, compound=len(keys) > 1,
                conditional=identities.get(seq) in conditionals, flags=(first, second))
            if len(keys) == 2 and pos in (0, 126):
                role = names.predict(word)
                if role in ('given', 'family', '地域'):
                    # A given name can follow a surname. Family and place
                    # names can introduce a longer name.
                    pos = 126
                    first = 0x20 if role == 'given' else 0x40
            if pos == 0 and len(word) == 2 and len(value) <= 5:
                # Short on-on nouns can take a prefix or suffix. Use
                # the same test for direct entries and decompositions.
                # An undocumented character leaves the prior intact.
                pair = on.matches(word, value[1:])
                if pair is not None:
                    first = first | 0x18 if pair else first & ~0x18
            first, second = connection_features(first, second, pos, len(value)-1, len(word))
        result[seq] = word, bytes([first, second, UNSPECIFIED if pos is None else pos]) + value
    return result


def pool(rows, *, max_morae=MAX_MORAE):
    by_length = [[] for _ in range(max_morae + 1)]
    indexes = {}
    for value in sorted({value for _, value in rows.values()}):
        n = len(value) - 4
        index = len(by_length[n])
        if index >= ACCENT_PREFIX * 255:
            raise ValueError('Pronunciation index exceeds the space available')
        by_length[n].append(value)
        indexes[value] = bytes(divmod(index, 255))
    lines = ['/* Generated by tools/generate_japanese_naist.py. NAIST-JDIC, Unihan and Kana, see NOTICE.',
             ' * Profiles store two planner flags, word class and accent.',
             ' * A reading is a profile number followed by N encoded morae. */']
    lines.append(f'enum {{ JP_COMPAT_ACCENT = {ACCENT_PREFIX}, JP_MAX_MORAE = {max_morae} }};')
    for n, items in enumerate(by_length[1:], 1):
        profiles = sorted({item[:4] for item in items})
        if not 1 <= len(profiles) <= 256:
            raise ValueError(f'Invalid number of profiles for {n} morae')
        ids = {v: bytes([i]) for i, v in enumerate(profiles)}
        readings = [ids[item[:4]] + item[4:] for item in items]
        for name, records in [('jp_traits', profiles), ('jp_naist', readings)]:
            lines.append(f'static const uint8_t {name}_{n}[] = {{')
            data = b''.join(records)
            for start in range(0, len(data), 24):
                lines.append(' ' + ','.join(map(str, data[start:start+24])) + ',')
            lines.append('};')
    for name in ('jp_traits', 'jp_naist'):
        lines.extend([f'static const struct jp_word_bank {name}[JP_MAX_MORAE + 1] = {{', ' {NULL,0},'])
        lines.extend(f' {{{name}_{n},sizeof {name}_{n}}},' for n in range(1, max_morae + 1))
        lines.append('};')
    return indexes, '\n'.join(lines + [''])


def save(path, text, check):
    if check:
        if path.read_text(encoding='ascii') != text:
            raise ValueError(f'Regenerate {path.name}')
    else:
        path.write_text(text, encoding='ascii', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    rows = selected_rows(args.csv)
    indexes, body = pool(annotate(args.csv, rows))
    save(POOL, body, args.check)
    print(f'{len(rows)} selected sequences, {len(indexes)} distinct encoded values')
