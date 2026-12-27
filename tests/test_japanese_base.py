"""Generate Japanese words without any compatibility inputs, then test real C lookups."""
import argparse
from collections import Counter
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_base import (
    compound_split, consensus, ichidan_alternative, ichidan_key, isolated_reading,
    kanji_reading, name_analyses, name_boundary,
    prefer, supported,
)
from japanese_areas import choices as area_choices, pitch as area_pitch, records as area_records
from japanese_compound_nouns import validate as validate_affixes
from japanese_compound_verbs import TAILS, permissions, sources
from japanese_native_index import (
    BEFORE_ENDING, CIVIC, HEAD, ISOLATED, QUALIFIED_AREA, SCOPED_NAME, TAIL, VERB_HEAD,
)
from japanese_postal import accent, names, pronunciations, rows as postal_rows
from japanese_unidic import (
    compound_boundaries, corroborate, features, reviewed_accent, scoped_name, unanimous, verb_accents,
)
from generate_japanese_extensions import extensions
from generate_japanese_naist import JP, encode


def check_compounds():
    # Standalone nouns are insufficient support for suffix pronunciation.
    try:
        validate_affixes([['器', '', '', '', '名詞', '一般', '', '', '', '', '', '', 'キ']])
    except ValueError as error:
        assert "('接尾', '器', 'キ')" in str(error)
    else:
        raise AssertionError('Accepted unaudited affixes')

    def verb(stem, reading, kind='自立'):
        return [stem, '', '', '', '動詞', kind, '*', '*', '五段・ラ行', '連用形', '', '', reading]
    rows = [verb('降り', 'オリ'), verb('降り', 'フリ'), verb('取り', 'トリ'),
            verb('取り', 'ドリ', '非自立'), verb('とり', 'トリ'), verb('取り', 'トリ')]
    for order in (rows, reversed(rows)):
        heads, _, _ = sources(order, supported)
        assert heads == {'取り': 'トリ'}
    bit = TAILS['続ける']
    assert all(mask & bit for mask in permissions('読み', {}, 2))
    for written in ('読み続け', '読みつづけ'):
        assert not any(mask & bit for mask in permissions('読み', {written: ()}, 2))


def check_scoped_names():
    family = ('名詞', '固有名詞', '人名', '姓', 'オカダ', '0,2')
    place = ('名詞', '固有名詞', '地名', '一般', 'オカタ', '0')
    first = ['岡田', '', '', '5000', *family[:4], '', '', '', '', 'オカダ', '2/3']
    other = ['岡田', '', '', '7000', '名詞', '固有名詞', '地域', '一般',
             '', '', '', '', 'オカタ', '0/3']
    for rows in ([first, other], [other, first]):
        assert scoped_name([family], rows)[-2:] == (True, True)
        assert scoped_name([family, place], rows)[-2:] == (False, True)
        assert scoped_name([family[:-1] + ('1',)], rows) is None
        assert scoped_name([place], rows) is None
    for field, value in ((3, '6000'), (3, '5000'), (5, '一般')):
        alt = other.copy()
        alt[field] = value
        assert scoped_name([family], [first, alt]) is None
    other[6:8] = ['人名', '姓']
    assert scoped_name([family, place], [first, other]) is None


def check_consensus():
    good = bytes([0, 0, 0, 1, 23])
    rows = [(1, '音'), (2, '音')]
    a = {('1',): ('音', good)}
    assert consensus(rows, {**a, ('2',): ('音', good)}) == {'音': good}
    assert consensus(rows, a) == consensus(reversed(rows), a) == {}
    for i in range(len(good)):
        other = bytearray(good)
        other[i] += 1
        b = {**a, ('2',): ('音', bytes(other))}
        assert consensus(rows, b) == consensus(reversed(rows), b) == {}
    assert consensus(rows[:1], {('1',): ('音', b'\xff' + good[1:])}) == {}
    assert supported('学校') and supported('コーヒー') and supported('髙')
    assert all(not supported(w) for w in ('', '一'*11, 'あA', 'あ。', '𠮷', 'ｱ'))
    for entries, result in (([(10, 'a'), (8, 'b')], 'b'),
                            ([(8, 'b'), (8, None)], None),
                            ([(8, 'b'), (8, 'b')], 'b'),
                            ([(8, 'a'), (8, 'b'), (6, 'c')], 'c'),
                            ([(10, 'a'), (7, None)], None)):
        for order in (entries, reversed(entries)):
            best = {}
            for cost, key in order:
                prefer(best, '学校', cost, key)
            assert best['学校'][1] == result


def check_kanji():
    assert compound_split('カイガ', {'カ', 'カイ'}, {'ガ'}) == ('カイ', 'ガ')
    assert compound_split('カイガ', {'カ', 'カイ'}, {'ガ', 'イガ'}) is None
    assert compound_split('カイガ', {'カ'}, {'ガ'}) is None
    forms = {('カイ', 1, 2): 5, ('エ', 1, 1): 6}
    kana = dict.fromkeys(('カイ', 'エ'))
    roman = dict.fromkeys(('エ', 'カイ'))
    assert isolated_reading(kana, roman) == 'エ'
    assert isolated_reading({'オ': None}, roman) is None
    assert isolated_reading(kana, {}) is None
    tied = Counter({'エ': 3, 'カイ': 3})
    for order in (tied, Counter(dict(reversed(tied.items())))):
        assert kanji_reading({}, order, kana, roman, set()) is None
        assert kanji_reading(forms, order, kana, roman, set()) == ('カイ', 1, 2)
    assert kanji_reading(forms, Counter({'エ': 3}), kana, roman, set()) == ('エ', 1, 1)
    assert kanji_reading(forms, Counter({'エ': 2}), kana, roman, set()) == ('カイ', 1, 2)


def check_names():
    a = bytes([0x40, 0, 126, 0, 1, 2, 3])
    b = bytes([0x20]) + a[1:]
    rows = [(1, 10), (2, 9), (3, 5)]
    profiles = {('1',): ('鈴木', a), ('2',): ('鈴木', b), ('3',): ('鈴木', a)}
    for order in (rows, rows[::-1]):
        assert name_analyses('鈴木', order, profiles) == (a, b)
        assert not name_analyses('鈴木', order + [(4, 1)], profiles)
        for i in (2, 3, 4):
            other = bytearray(b)
            other[i] += 1
            invalid = {**profiles, ('2',): ('鈴木', bytes(other))}
            assert not name_analyses('鈴木', order, invalid)
    assert name_boundary('野市') and not name_boundary('上野市')
    assert name_boundary('お米') and not name_boundary('鈴木')


def check_ichidan():
    noun = ['名詞', '一般', '*', '*', '*', '*']
    dependent = ['動詞', '非自立', '*', '*', '一段', '連用形']
    conditional = ['動詞', '自立', '*', '*', '一段', '仮定形']
    assert ichidan_alternative(noun, 'シラベ', 'シラベ')
    assert not ichidan_alternative(noun, 'ヒラケ', 'アケ')
    assert ichidan_alternative(dependent, 'ザメ', 'サメ')
    assert ichidan_alternative(conditional, 'ヤツレレ', 'ヤツレ')
    assert not ichidan_alternative(conditional, 'ヤツレ', 'ヤツレ')
    assert not ichidan_alternative(conditional, 'ミレ', 'ミ')
    pair = [('1', '未然形', 'タベ', '2/2'), ('2', '連用形', 'タベ', '2/2')]
    for rows in (pair, pair[::-1]):
        assert ichidan_key('食べ', rows) == '1'
        assert ichidan_key('食べ', rows[:1]) is None
        for other in (('3', '未然形', 'タベ', '0/2'), ('4', '連用形', 'タマ', '2/2')):
            assert ichidan_key('食べ', [*rows, other]) is None
    assert ichidan_key('言いつけ', [('1', '未然形', 'イーツケ', '4/4'),
                               ('2', '連用形', 'イーツケ', '4/4')]) is None


def check_unidic():
    # These tests also run in CI without a second dictionary.
    family = ('名詞', '固有名詞', '人名', '姓', 'タカナシ', '2')
    place = ('名詞', '固有名詞', '地名', '一般', 'タカナシ', '2')
    choice = ('固有名詞', 'タカナシ', 2)
    assert unanimous([family, place]) == choice
    for other in (place[:-1] + ('1',), place[:-2] + ('コーナシ', '2'),
                  ('動詞', *place[1:]), ('名詞', '普通名詞', *place[2:])):
        assert unanimous([family, other]) is None
    rail = ('名詞', '普通名詞', '一般', '*', 'デンシャ', '0,1')
    assert unanimous([rail]) is None
    sounds = bytes([1, 2, 3])
    group = (bytes([24, 0, 0, 0]) + sounds,)
    for pitch in (0, 1, 2):
        result = reviewed_accent(group, [rail], ('普通名詞', 'デンシャ', pitch), sounds)
        assert result == (bytes([24, 0, 0, int(pitch == 1)]) + sounds,)
    assert reviewed_accent(group, [rail], ('普通名詞', 'デンシャ', 1), sounds[::-1]) == group
    assert reviewed_accent(group, [place], choice, sounds) == group
    stem = (bytes([0x58, 0, 20, 4, 1, 2, 3, 4]),)
    verb = ('動詞', '一般', '*', '*', 'ヨミアゲ', '0,4')
    noun = ('名詞', '普通名詞', '一般', '*', 'ヨミアゲ', '0')
    read = ('動詞', 'ヨミアゲ', 0)
    assert reviewed_accent(stem, [verb, noun], read, stem[0][4:]) == (
        bytes([0x58, 0, 20, 0, 1, 2, 3, 4]),)
    bound = (bytes([0x58, 0, BEFORE_ENDING, 4, 1, 2, 3, 4]),)
    nominal = (bytes([24, 0, 0, 2, 1, 2, 3, 4]),)
    assert reviewed_accent(bound + nominal, [verb, noun], read, stem[0][4:]) == (
        bytes([0x58, 0, BEFORE_ENDING, 0, 1, 2, 3, 4]), *nominal)
    assert reviewed_accent(bound + nominal, [noun], read, stem[0][4:]) == bound + nominal
    assert reviewed_accent(nominal + bound, [verb], read, stem[0][4:]) == nominal + bound
    for entries in ([noun], [noun, verb[:-1] + ('4',)], [verb, verb[:-2] + ('ヨリアゲ', '0,4')]):
        assert reviewed_accent(stem, entries, read, stem[0][4:]) == stem
    row = ['高梨', '', '', '', '名詞', '固有名詞', '人名', '姓', *([''] * 4), 'タカナシ', '2/4']
    for i, value in ((4, '動詞'), (5, '一般'), (6, '地域'), (12, 'コーナシ'), (13, '1/4')):
        conflict = row.copy()
        conflict[i] = value
        for rows in ([conflict], [row, conflict], [conflict, row], []):
            options = {'高梨': choice}
            corroborate(options, {'高梨': {family}}, rows)
            assert bool(options) == (not rows or row in rows)
    with tempfile.TemporaryDirectory() as tmp:
        wrong = Path(tmp) / 'sys.dic'
        wrong.write_bytes(b'unknown')
        try:
            next(features(wrong))
        except ValueError as error:
            assert 'Unexpected UniDic' in str(error)
        else:
            raise AssertionError('Accepted unrelated UniDic data')


def check_verb_accents():
    row = ['植え付ける', '', '', '', '動詞', '自立', '*', '*', '一段', '基本形',
           '植え付ける', 'ウエツケル', 'ウエツケル', '4/5']
    stem = ('動詞', '一般', '*', '*', 'ウエツケ', '4')
    full = stem[:4] + ('ウエツケル', '4')
    noun = ('名詞', '普通名詞', '一般', '*', 'ウエツケ', '0')
    forms = {'植え付け': {stem, noun}, '植え付ける': {full}}
    stems = {'植え付け'}
    assert verb_accents(stems, forms, [row]) == {'植え付け': ('動詞', 'ウエツケ', 4)}
    assert not verb_accents(set(), forms, [row])
    assert not verb_accents(stems, forms, [row, row[:-1] + ['0/5']])
    for word, verb in (('植え付け', stem), ('植え付ける', full)):
        for entries in ({noun}, {verb, verb[:-1] + ('0',)}, {verb[:-1] + ('4,0',)},
                        {verb[:-2] + ('ウエヅケ', '4')}):
            assert not verb_accents(stems, {**forms, word: entries}, [row])


def check_boundaries():
    common = (bytes([24, 0, 0]),)
    name = (bytes([0, 0, 126]),)
    words = {'契約': common, '約書': common, '契機': common, '白糖': name,
             '光学': common, '学系': common, '学力': common}
    assert compound_boundaries(words, {'約書', '白糖', '学系', '学力'}) == {
        '契約': HEAD, '約書': TAIL, '光学': HEAD, '学系': TAIL}
    assert compound_boundaries(words, set()) == {}


def check_postal():
    def row(word, kana, area='', other=''):
        return ['', '', '', '', kana, other, '', word, area]

    records = [row('亀田郡七飯町', 'ｶﾒﾀﾞｸﾞﾝﾅﾅｴﾁｮｳ'), row('二戸郡一戸町', 'ニノヘグンイチノヘマチ'),
               row('三島郡', 'ミシマグン'), row('三島郡', 'サントウグン'),
               row('三宅町', 'ミヤケチョウ', '三宅町', 'ミヤケマチ'),
               row('帯広市', 'オビヒロシ', '八千代町', 'ヤチヨチョウ'),
               row('野市', 'ノイチ'), row('仮名郡町', 'カナグングンマチ')]
    for order in (records, reversed(records)):
        options = dict(names(order, supported))
        assert options['亀田郡'] == ('カメダ', 'グン')
        assert options['七飯町'] == ('ナナエ', 'チョウ')
        assert options['一戸町'] == ('イチノヘ', 'マチ')
        assert options['帯広市'] == ('オビヒロ', 'シ')
        assert not options.keys() & {'三島郡', '三宅町', '八千代町', '野市', '仮名郡'}
    data = [['山ノ内', '', '', '', '名詞', '固有名詞', '地域', '', '', '', '', 'ヤマノウチ', 'ヤマノウチ']]
    result = dict(pronunciations({'山ノ内町': ('ヤマノウチ', 'マチ'),
                                  '小金井市': ('コガネイ', 'シ'), '七飯町': ('ナナエ', 'チョウ')}, data))
    assert result == {'山ノ内町': ('ヤマノウチ', 'マチ'), '小金井市': ('コガネイ', 'シ'),
                      '七飯町': ('ナナエ', 'チョー')}
    assert accent('カワカミ', 4, '村') == 0 and accent('ゲンカイ', 4, '町') == 3
    assert accent('オビヒロ', 4, '市') == 4 and accent('スントー', 4, '郡') == 3
    with tempfile.TemporaryDirectory() as tmp:
        wrong = Path(tmp) / 'KEN_ALL.CSV'
        wrong.write_bytes(b'unknown')
        try:
            next(postal_rows(wrong))
        except ValueError as error:
            assert 'Japan Post' in str(error)
        else:
            raise AssertionError('Accepted unrelated place names')


def check_areas():
    # Two districts share one spelling in Osaka and Niigata. An ambiguous
    # locality vetoes a bare name but cannot introduce one.
    rows = [('27000', 'Prefecture', '大阪府', 'オオサカフ', ''),
            ('15000', 'Prefecture', '新潟県', 'ニイガタケン', ''),
            ('27300', 'District', '三島郡', 'ミシマグン', ''),
            ('15400', 'District', '三島郡', 'サントウグン', ''),
            ('29000', 'Prefecture', '奈良県', 'ナラケン', ''),
            ('29360', 'District', '磯城郡', 'シキグン', ''),
            ('29362', 'Town', '三宅町', 'ミヤケチョウ', '29360'),
            ('27001', 'City', '野市', 'ノイチ', '')]
    local = [['', '', '', '', '', 'ﾐﾔｹﾏﾁ', '大阪府', '', '三宅町']]
    for order in (rows, reversed(rows)):
        choices = dict(area_choices(order, local, {'奈良県', '新潟県'}, supported))
        assert choices['三島郡', '大阪府'] == ('ミシマ', 'グン')
        assert choices['三島郡', '新潟県'] == ('サントウ', 'グン')
        assert choices['三宅町', '磯城郡'] == choices['三宅町', '奈良県'] == ('ミヤケ', 'チョウ')
        assert set(choices) == {('三島郡', '新潟県'), ('三島郡', '大阪府'),
                                ('三宅町', '奈良県'), ('三宅町', '磯城郡'), ('磯城郡', '')}
    conflict = rows + [('27301', 'District', '三島郡', 'サントウグン', '')]
    assert ('三島郡', '大阪府') not in dict(area_choices(conflict, [], {}, supported))
    assert area_pitch('ヤチヨ', 3, 'チョー') == 0
    assert area_pitch('ヤチヨ', 3, 'マチ') == 3
    assert area_pitch('サントー', 4, 'グン') == 3
    with tempfile.TemporaryDirectory() as tmp:
        wrong = Path(tmp) / 'StandardAreaCode.ttl'
        wrong.write_bytes(b'unknown')
        try:
            next(area_records(wrong))
        except ValueError as error:
            assert 'e-Stat' in str(error)
        else:
            raise AssertionError('Accepted unrelated administrative data')


def isolated(csv, work, unidic, postal=None, areas=None):
    # No release checkout, active index, selected recipes, overrides, or
    # profiles are available to the generator in this directory.
    inputs = {
        ROOT / 'tools': ('generate_japanese_base.py', 'generate_japanese_naist.py',
                         'generate_japanese_native.py', 'generate_japanese_extensions.py',
                         'japanese_native_index.py', 'japanese_naist_components.py',
                         'japanese_naist_variants.py', 'japanese_naist_probe.c',
                         'japanese_unidic.py', 'japanese_postal.py', 'japanese_areas.py',
                         'japanese_compound_verbs.py', 'japanese_compound_nouns.py'),
        ROOT / 'data/unicode': ('kJapanese.txt', 'kJapaneseOn.txt'),
        JP: ('reloq_japanese_mora.h', 'reloq_japanese_encoding.c',
             'reloq_japanese_encoding.h', 'reloq_jis0208.inc'),
    }
    for source, files in inputs.items():
        dest = work / source.relative_to(ROOT)
        dest.mkdir(parents=True)
        for name in files:
            shutil.copyfile(source / name, dest / name)
    # Save the source records before any C tables are read back.
    script = """from pathlib import Path
import sys
sys.path.insert(0, 'tools')
from generate_japanese_base import build
words = build(Path(sys.argv[1]), Path('out'), *(Path(p) if p else None for p in sys.argv[2:]))
with open('words.tsv', 'w', encoding='utf-8') as stream:
    for word, group in sorted(words.items()):
        print(word, *(profile.hex() for profile in group), file=stream)
"""
    args = [sys.executable, '-B', '-I', '-c', script, csv.resolve()]
    args.extend(p.resolve() if p else '' for p in (unidic, postal, areas))
    subprocess.run(args, cwd=work, check=True)
    words = {}
    with (work / 'words.tsv').open(encoding='utf-8') as stream:
        for line in stream:
            word, *group = line.split()
            words[word] = [bytes.fromhex(profile) for profile in group]
    return words


def lookup(folder, payload):
    provider = JP.parents[1]
    dirs = [folder, JP, provider/'include', provider/'src']
    dirs.extend(p for p in (provider/'src').rglob('*') if p.is_dir())
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / 'probe'
        subprocess.run(['cc', '-std=c11', '-O1', '-fno-strict-aliasing',
                        '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                        '-Wno-attributes', *('-I'+str(p) for p in dirs),
                        ROOT/'tests/japanese_native_probe.c', JP/'reloq_japanese_encoding.c',
                        JP/'jpnutil.c', '-o', binary], check=True)
        output = subprocess.run([binary], input=payload, stdout=subprocess.PIPE, check=True).stdout
    # The first block is the probe's separate index of geminating stems.
    return output[65536:]


def decoded(data, *, storage=None):
    offset = 0
    while offset < len(data):
        rows = []
        while data[offset]:
            size = data[offset]
            if storage is not None:
                # The probe reports 1 + 4*7 when the source supplies
                # all three flags, pitch and morae in the shared pool.
                # Inline entries use 0. No partial overrides are valid.
                assert data[offset+1] in (0, 29)
                storage[data[offset+1]] += 1
            rows.append(data[offset+3:offset+6] + data[offset+2:offset+3]
                        + data[offset+6:offset+6+size])
            offset += size + 6
        offset += 1
        yield rows


def differences(words, data):
    """Report the first difference from the standard index for each key."""
    counts = Counter()
    for group, rows in zip(words.values(), decoded(data), strict=True):
        if not rows:
            counts['additional'] += 1
        elif len(rows) != len(group):
            counts['candidate_count'] += 1
        elif any(a[4:] != b[4:] for a, b in zip(rows, group)):
            counts['reading'] += 1
        elif any(a[3] != b[3] for a, b in zip(rows, group)):
            counts['accent'] += 1
        elif any(a[2] != b[2] for a, b in zip(rows, group)):
            counts['class'] += 1
        elif rows != group:
            counts['flags'] += 1
        else:
            counts['identical'] += 1
    return counts


def check(csv, unidic, postal=None, areas=None):
    check_areas()
    check_boundaries()
    check_postal()
    check_names()
    check_ichidan()
    check_unidic()
    check_verb_accents()
    check_compounds()
    check_scoped_names()
    check_consensus()
    check_kanji()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        entries = isolated(csv, work, unidic, postal, areas)
        expected = (319158, 328477, 26911) if unidic else (244755, 254073, 3122)
        if postal:
            expected = (321956, 331275, 27287) if unidic else (247558, 256876, 3499)
        if areas:
            expected = (324759, 334895, 28866) if unidic else (250425, 260655, 5221)
        counts = len(entries), sum(map(len, entries.values()))
        assert counts == expected[:2], counts
        heads = {w: g[-1] for w, g in entries.items() if g[-1][2] == VERB_HEAD}
        assert len(heads) == 12193 and '降り' not in heads
        assert heads['読み'][4:] == encode(['ヨミ'])['ヨミ']
        scoped = {w: g[0][1] for w, g in entries.items() if g[0][2] == SCOPED_NAME}
        if unidic:
            assert Counter(scoped.values()) == {1: 22, 2: 23, 3: 21}
            assert scoped['渋谷'] == 1 and scoped['中川'] == 2 and scoped['岡田'] == 3
            assert '三次' not in scoped and '上坂' not in scoped
        else:
            assert not scoped
        # The additional head records are private to the compound lookup.
        words = {w: g[:-1] if w in heads else g for w, g in entries.items()
                 if w not in heads or len(g) > 1}
        qualified = {w for w, g in words.items() if any(p[2] == QUALIFIED_AREA for p in g)}
        if areas:
            assert {'三宅町', '三島郡', '八千代町', 'むつみ村'} <= qualified
            assert all(p[2] == QUALIFIED_AREA for w in qualified for p in words[w])
            assert len(words['三島郡']) == 2 and len(words['八千代町']) == 6
            assert {p[4:] for p in words['三島郡']} == set(encode(['ミシマグン', 'サントーグン']).values())
            civic = {w for w, g in words.items() if g[0][2] == CIVIC}
            assert len(civic) == 472 and {'愛知県警', '茨城県庁', '京都市立'} <= civic
            if unidic:
                assert len(qualified) == 522
            words = {w: g for w, g in words.items() if w not in qualified}
        else:
            assert not qualified
        assert len(words['鈴木']) == 3 and len({p[3:] for p in words['鈴木']}) == 1
        assert '野市' not in words and len(words['尽く']) == 1
        examples = {'何で': ('ナンデ', 1), '何でも': ('ナンデモ', 1),
                    '電車': ('デンシャ', 1 if unidic else 0), '高梨': ('タカナシ', 2 if unidic else 0)}
        examples.update({'三代集': ('サンダイシュー', 3), '八代集': ('ハチダイシュー', 3),
                         '上野市': ('ウエノシ', 3), '中野市': ('ナカノシ', 3),
                         '東京都': ('トーキョート', 3), '下水管': ('ゲスイカン', 0)})
        assert '言いつけ' not in words and '言い付け' not in words
        assert words['食べ'][0][2] == 20 and words['読み上げ'][0][2] == 20
        examples.update({'食べ': ('タベ', 2), '聞こえ': ('キコエ', 0), '噎せ': ('ムセ', 2),
                         '読み上げ': ('ヨミアゲ', 0 if unidic else 4),
                         '塞き止め': ('セキトメ', 0 if unidic else 4),
                         '振り当て': ('フリアテ', 4 if unidic else 0),
                         '立てかけ': ('タテカケ', 4 if unidic else 0),
                         '縫い上げ': ('ヌイアゲ', 4 if unidic else 0)})
        assert [p[2] for p in words['調べ']] == [BEFORE_ENDING, 0]
        assert [p[2] for p in words['受け付け']] == [BEFORE_ENDING, 1]
        assert [p[2] for p in words['受け入れ']] == [BEFORE_ENDING, 0]
        assert words['受け入れ'][1][3] == 0
        assert sum(group[0][2] == BEFORE_ENDING for group in words.values()) == 402
        for word in ('言いすぎ', 'いい過ぎ', '焼け出され'):
            assert all(p[2] in (0, 1, 3) for p in words[word])
        assert words['言い過ぎ'][0][2] == BEFORE_ENDING
        assert words['蒔'][-1][2] == ISOLATED and words['蒔'][0][2] != ISOLATED
        assert all(words[c][-1][2] == ISOLATED for c in '＋＊＆／：＠＄￥〒＝♂♀閠駲')
        assert all(words[w][0][2] == 20 for w in ('分け', '冷め', '覚め', '窶れ', '食べれ'))
        examples.update({'受け入れ': ('ウケイレ', 0 if unidic else 4),
                         '受け付け': ('ウケツケ', 0 if unidic else 4),
                         '植え付け': ('ウエツケ', 4 if unidic else 0),
                         '抱き合わせ': ('ダキアワセ', 5 if unidic else 0),
                         '受入れ': ('ウケイレ', 0 if unidic else 4),
                         '書きつけ': ('カキツケ', 4 if unidic else 0),
                         '調べ': ('シラベ', 3), '食べれ': ('タベレ', 3), '育てれ': ('ソダテレ', 3),
                         '起きれ': ('オキレ', 3), '聞こえれ': ('キコエレ', 0),
                         '分け': ('ワケ', 2), '冷め': ('サメ', 2), '窶れ': ('ヤツレ', 3),
                         '蒔田': ('マキタ', 1 if unidic else 0), '乞食': ('コジキ', 3),
                         '〒': ('ユービンバンゴー', 5), '＋': ('プラス', 0), '／': ('スラッシュ', 2)})
        if unidic:
            assert 'お米' not in words and '三代' not in words
            examples.update({'相沢': ('アイザワ', 0), '快便': ('カイベン', 0),
                             '右図': ('ウズ', 1), '生っ粋': ('キッスイ', 0)})
        if postal:
            assert not words.keys() & {'三島郡', '三宅町'}
            examples.update({'七飯町': ('ナナエチョー', 3), '一戸町': ('イチノヘマチ', 4),
                             '小金井市': ('コガネイシ', 4), '帯広市': ('オビヒロシ', 4),
                             '大和村': ('ヤマトソン', 0), '川上村': ('カワカミムラ', 0),
                             '玄海町': ('ゲンカイチョー', 3), '西桂町': ('ニシカツラチョー', 5),
                             '豊浦町': ('トヨウラチョー', 4), '鮫川村': ('サメガワムラ', 0),
                             '鮭川村': ('サケガワムラ', 0)})
        if areas:
            assert not words.keys() & {'三宅町', '三島郡', '八千代町', 'むつみ村', '大磯町'}
            examples.update({'京都市立': ('キョートシリツ', 4), '愛知県警': ('アイチケンケー', 4),
                             '西有家町': ('ニシアリエチョー', 5), '江戸崎町': ('エドサキマチ', 4),
                             '小野田市': ('オノダシ', 3), '大野村': ('オーノムラ', 0),
                             '龍ヶ岳町': ('リューガタケマチ', 5)})
        kana = encode(s for s, _ in examples.values())
        for word, (reading, accent) in examples.items():
            assert words[word][0][3:] == bytes([accent]) + kana[reading], word
        assert {'学校', '駅', '今日', '明日', '開', '聞', '行', 'さん'} <= words.keys()
        # The lower-cost common noun wins over a place name. An ambiguous
        # hiragana word may not swallow the particle in 今日はいい天気.
        assert words['学校'][0][2] == 0 and 'はいい' not in words
        assert words['さん'][0][:4] == bytes([0x60, 0, 119, 7])
        assert len(words['使']) == 2 and words['使'][0][2] == 8
        # A stem or personal suffix stays first. A complete noun is never
        # duplicated. Ordinary digits remain with the numeral reader.
        assert [p[2] for p in words['集']] == [8, 7, 19, 0]
        assert [p[2] for p in words['会']] == [21, 8, 0]
        assert words['会'][1][4:] == encode(['ア'])['ア']
        assert [p[2] for p in words['氏']] == [119, 0]
        assert [p[2] for p in words['駅']] == [0]
        assert not words.keys() & set('一二三四五六七八九')
        sounds = encode(['シュー', 'ユ', 'ジュー'])
        for word, reading in (('集', 'シュー'), ('兪', 'ユ'), ('十', 'ジュー')):
            assert words[word][-1] == bytes([0x18, 0, 0, 1]) + sounds[reading]
        words = entries
        folder = work / 'out'
        # Quoted includes in dictsearch.c must resolve to the new banks.
        shutil.copyfile(JP / 'dictsearch.c', folder / 'dictsearch.c')
        special = extensions(set(''.join(words)), expected=None)
        payload = bytearray()
        for word in words:
            payload.append(len(word))
            for c in word:
                payload.extend(special[c].to_bytes(2, 'big') if c in special else c.encode('cp932'))
        storage = Counter()
        actual = decoded(lookup(folder, payload), storage=storage)
        for word, group in zip(words, actual, strict=True):
            assert group == words[word], word
        assert storage == {0: expected[2], 29: expected[1] - expected[2]}, storage
        print(f'{len(words)} standalone C lookups match the direct source')
        counts = differences(words, lookup(JP, payload))
        print('First differences from the standard word index:', dict(counts))
        assert sum(counts.values()) == len(words)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--unidic', type=Path)
    parser.add_argument('--postal', type=Path)
    parser.add_argument('--areas', type=Path)
    args = parser.parse_args()
    if args.areas and not args.postal:
        parser.error('--areas needs --postal to check for conflicting localities')
    check(args.csv, args.unidic, args.postal, args.areas)
