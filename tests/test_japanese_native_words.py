"""Verify every native Japanese spelling, ordered reading and source link."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_japanese_naist import JP, Part, annotate, compose, connection_features, selected_rows
from migrate_japanese_words import original, LONG, REVISED
from audit_japanese_native_sources import profiles, records
from audit_issue81_payloads import arrays
from japanese_naist_accent import estimate, fold, ending_votes, prefix_predictions


# Independent fixtures for the revised sequences in the planner's
# mora alphabet. Never infer the expected C output from the new recipes.
KATAKANA = {
    'カヤバ': '0090c8', 'パル': '3882', 'ボニータ': 'cc61f120',
    'ホーネン': '4cf463fe', 'ナカボーテック': '6000ccf423fd02',
    'ポシェット': '3c1bfd24', 'フクシマフーズ': '5a0219705af2b2',
    'サイバーエージェント': '10f9c8f0fbf3bbfe24',
    'アチーヴ': 'f829f1ca', 'リヴァプール': '81c83af282',
    'オーヴン': 'fcf4cafe',
    'カヤバ工業': '0090c804f4acf4', 'カワチ薬品': '009829900249fe',
    'ミロク情報サービス': '718402bcf44cf410f0c912', 'ミロク製作所': '71840213f31002bc',
    '伊藤忠エネクス': 'f924f42af2fb630212', '東京エネシス': '24f40cf4fb631912',
}


def check_name_evidence():
    from generate_japanese_naist import NameEvidence
    names = NameEvidence()

    def observe(word, kind, role, count=1):
        for _ in range(count):
            names.observe([word, '', '', '', '名詞', '固有名詞', kind, role])

    # Neither a direct match nor repeated dictionary readings may vote
    # in place of distinct neighbours at both ends of a name.
    observe('美子', '人名', '名')
    observe('美香', '人名', '名', 10)
    observe('美緒', '人名', '名')
    observe('京子', '人名', '名')
    observe('直子', '人名', '名', 10)
    assert names.predict('美子') is None
    observe('明子', '人名', '名')
    assert names.predict('美子') == 'given'
    assert names.predict('美') is None and names.predict('美子町') is None
    # A tie between a place and family name has no winner.
    for word in ('山口', '山本', '石田', '古田', '大田'):
        observe(word, '人名', '姓')
    assert names.predict('山田') == 'family'
    for word in ('山口', '山本', '石田', '古田', '大田'):
        observe(word, '地域', '一般')
    assert names.predict('山田') is None
    observe('山川', '地域', '一般')
    assert names.predict('山田') == '地域'


def check_on_readings():
    from generate_japanese_naist import OnReadings, encode
    on = OnReadings()
    sounds = encode('シンブン シン シンブンキ ガッコー ガッコ ニッポン ニチニチ アサヒ アイキ'.split())
    assert on.matches('新聞', sounds['シンブン'])
    assert on.matches('愛機', sounds['アイキ'])
    assert on.matches('学校', sounds['ガッコー'])
    assert on.matches('日本', sounds['ニッポン'])
    assert on.matches('日々', sounds['ニチニチ'])
    assert on.matches('朝日', sounds['アサヒ']) is False
    assert on.matches('学校', sounds['ガッコ']) is False
    for text in ['シン', 'シンブンキ']:
        assert on.matches('新聞', sounds[text]) is False
    for word in ('', '新', '新聞社', '新聞の', 'かな', '々日'):
        assert on.matches(word, b'') is None
    del on.sounds['新']
    assert on.matches('新聞', sounds['シンブン']) is None


def check_boundaries():
    from generate_japanese_naist import lexical_connections, planner_flags, residual_class
    from japanese_naist_components import loan_glides, inflections, counting_forms
    from generate_japanese_naist import compound_class, compound_flags, row_class, PLANNER_POS
    adverb = ['副詞', '助詞類接続', '*']
    noun = ['名詞', '一般', '*']
    assert compound_class('うかつさ', 'さ', adverb, 15) == 1
    assert compound_class('さ', 'さ', adverb, 15) == 15
    assert compound_class('いぐさ', 'ぐさ', adverb, 15) == 15
    assert compound_class('安定化', '化', ['名詞', '接尾', 'サ変接続'], 1) == 3
    assert compound_class('安定化', '化', noun, 1) == 1
    assert compound_class('はりまや町', '町', noun, 1) == 2
    assert compound_class('城下町', '下町', noun, 1) == 1
    assert compound_class('市内', '市', noun, 1) == 1
    assert compound_class('木村', '村', noun, 3) == 3
    fallback = (3, 0)
    assert compound_flags('大阪市', '市', 'シ', noun, 2, fallback) == (11, 0)
    assert compound_flags('大阪市', '市', 'イチ', noun, 2, fallback) == fallback
    assert compound_flags('大阪市', '市', 'シ', noun, 1, fallback) == fallback
    assert compound_flags('大阪市内', '市', 'シ', noun, 2, fallback) == fallback
    assert compound_flags('大都市', '都市', 'トシ', noun, 2, fallback) == fallback
    assert compound_flags('木村', '村', 'ムラ', noun, 2, fallback) == fallback
    assert compound_flags('東海村', '村', 'ムラ', noun, 2, fallback) == (16, 32)
    assert compound_flags('読谷村', '村', 'ソン', noun, 2, fallback) == (16, 0)
    assert compound_flags('大手町', '町', 'チョー', noun, 2, fallback, noun) == (9, 0)
    assert compound_flags('大手町', '町', 'マチ', noun, 2, fallback, noun) == (16, 32)
    suffix = ['名詞', '接尾', 'サ変接続']
    assert compound_flags('安定化', '化', 'カ', suffix, 3, fallback) == (25, 32)
    assert compound_flags('安定化', '化', 'カ', noun, 3, fallback) == fallback
    assert compound_flags('安定性', '性', 'セー', noun, 1, fallback) == (25, 32)
    common_suffix = ['名詞', '接尾', '一般']
    assert compound_flags('洗濯機', '機', 'キ', noun, 1, fallback) == (25, 0)
    assert compound_flags('洗濯機', '機', 'ハタ', noun, 1, fallback) == fallback
    assert compound_flags('植物', '物', 'ブツ', noun, 1, fallback) == fallback
    assert compound_flags('動植物', '物', 'ブツ', noun, 1, fallback) == (25, 0)
    assert compound_flags('忘れ物', '物', 'モノ', noun, 1, fallback) == (3, 32)
    assert compound_flags('交通費', '費', 'ヒ', common_suffix, 1, fallback) == (25, 0)
    assert compound_flags('交通費', '費', 'ヒ', noun, 1, fallback) == fallback
    assert compound_flags('殺虫剤', '剤', 'ザイ', common_suffix, 1, fallback) == (0, 32)
    assert compound_flags('美智子', '子', 'コ', noun, 2, fallback) == (32, 0)
    assert compound_flags('美智子', '子', 'コ', noun, 1, fallback) == fallback
    counter = ['名詞', '接尾', '助数詞']
    assert compound_flags('横浜港', '港', 'コー', counter, 2, fallback) == (0, 32)
    assert list(inflections('ヘダテル')) == ['ヘダテル', 'ヘダテ', 'ヘダテレ']
    assert list(inflections('カク')) == ['カク', 'カ']
    assert list(inflections('イ')) == ['イ']
    forms = dict(counting_forms())
    assert forms['三ッ'] == 'ミツ' and forms['零'] == 'ゼロ' and forms['ｊ'] == 'ジェー'
    # Verify the defaults independently of the compatibility records.
    def defaults(word, n, pos, head, *, compound=False, conditional=False):
        flags = planner_flags(word, n, pos, head, compound=compound)
        return lexical_connections(word, n, pos, head, compound=compound,
                                   conditional=conditional, flags=flags)

    common = ['名詞', '一般', '*', '*', '*', '*']
    stem = ['動詞', '自立', '*', '*', '一段', '未然形']
    assert defaults('新聞', 4, 0, common) == (0x18, 0)
    assert defaults('新聞', 4, 0, common, compound=True) == (0, 0)
    assert defaults('食べ', 2, 20, stem) == (0x58, 0)
    assert defaults('書け', 2, 20, stem, conditional=True) == (0, 0)
    assert defaults('読み方', 4, 0, common) == (0x58, 1)
    assert defaults('安全さ', 5, 0, common, compound=True) == (0x18, 1)
    assert connection_features(0x98, 0, 0, 3, 2) == (0x18, 0)
    assert connection_features(0x98, 0, 0, 3, 3) == (0x98, 0)
    assert connection_features(0x98, 0x41, 0, 3, 2) == (0x98, 0x41)
    assert planner_flags('新聞', 4, 0, None) == (3, 0)
    assert planner_flags('新聞紙', 5, 0, None, compound=True) == (0, 0)
    assert planner_flags('大阪', 4, 126, ['名詞', '固有名詞', '地域']) == (0x40, 0)
    assert PLANNER_POS[row_class(['動詞', '自立', '*', '*', '五段・バ行', '基本形'], True)] == 45
    assert PLANNER_POS[residual_class('しかし', ['1'], ['接続詞']+['*']*5)] == 9
    assert residual_class('記し', ['1'], ['動詞', '自立', '*', '*', '五段・サ行', '連用形']) == 1
    assert residual_class('見', ['1'], ['動詞', '自立', '*', '*', '一段', '未然形']) == 0
    assert planner_flags('ことば', 3, 0, None) == (0x5b, 1)
    assert planner_flags('テレビ', 3, 0, None) == (0x1d, 0)
    assert planner_flags('入力', 4, 1, None) == (0xbd, 0x10)
    assert loan_glides('ウィン', {'ン': bytes([254])}) == bytes([153, 254])
    assert loan_glides('クウェー', {'ク': bytes([2])}) == bytes([2, 251, 243])
    assert loan_glides('ウェズ', {}) is None
    from japanese_naist_variants import transcribe
    assert transcribe("SHIN") == "シン"
    assert transcribe("CHOU") == "チョウ"
    assert transcribe("GAKKOU") == "ガッコウ"
    assert transcribe("KYO?") is None
    # 々 must refer to the preceding kanji. A contracted final mora
    # requires the actual next onset after the change from h to p.
    parts = {'1': Part('人', b'\x08', 0, '*'), '2': Part('力', b'\x01', 0, '*'),
             '3q': Part('一', bytes([253]), 0, '*'), '4': Part('杯', bytes([72]), 0, '*')}
    assert compose(('1', 'd1'), parts)[0] == '人々'
    assert compose(('3q', '4:p'), parts)[1][1:] == bytes([253, 56])
    parts['5'] = Part('チ', bytes([41]), 0, '*')
    assert compose(('1', '4:v'), parts)[1][1:] == bytes([8, 200])
    from generate_japanese_naist import boundary, encode
    from migrate_japanese_words import find_reading
    plain = 'カ キョ サ シ チ ツ テ ハ ヒャ フ'.split()
    voiced = 'ガ ギョ ザ ジ ジ ズ デ バ ビャ ブ'.split()
    codes = encode(plain + voiced)
    for left, right in zip(plain, voiced):
        assert dict(boundary(codes[left], 0, '字'))['v'] == codes[right]
    lexicon = {'人': [(parts['1'], '1')], '杯': [(parts['4'], '4')]}
    reading = bytes([0, 8, 200])
    assert not find_reading('人杯', reading, lexicon, joins=True)
    assert find_reading('人杯', reading, lexicon, joins=True, rendaku=True) == ('1', '4:v')
    for seq in [('4:v',), ('1', '5:v'), ('3q', '4:v'), ('d1',), ('1', 'd2'), ('3q', '4'), ('1', '4:p'), ('1:',)]:
        try:
            compose(seq, parts)
        except ValueError:
            continue
        raise AssertionError(f'Unexpected boundary accepted in {seq}')


def check_name_alignment():
    from japanese_naist_components import name_interiors
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'names.csv'
        def write(entries):
            with path.open('a', encoding='utf8', newline='') as stream:
                writer = csv.writer(stream)
                for word, kana in entries:
                    writer.writerow([word, '', '', '', '名詞', '固有名詞'] + [''] * 6 + [kana])
        from japanese_naist_variants import name_components
        write([('森田', 'モリタ'), ('森田', 'モリタ'), ('森多', 'モリタ')])
        assert ('森', 'モリ') not in set(name_components(path, neighbors=2))
        write([('森野', 'モリノ')])
        assert ('森', 'モリ') in set(name_components(path, neighbors=2))
        assert ('森', 'モリ') in set(name_components(path))
        write([('高野', 'タカノ'), ('高田', 'タカタ')])
        assert ('高', 'タカ') in set(name_components(path, neighbors=2))
        assert ('高', 'タカ') not in set(name_components(path))
        write([('小', 'ショ'), ('山', 'ヤマ'), ('小川山', 'ショカワヤマ')])
        assert list(name_interiors(path, {'川'})) == [('川', 'カワ')]
        assert not list(name_interiors(path, {'小'}))
        # Splitting ショ inside the digraph is not a second legal cut.
        write([('小', 'シ')])
        assert list(name_interiors(path, {'川'})) == [('川', 'カワ')]
        write([('小', 'ショカ')])
        assert not list(name_interiors(path, {'川'}))


def check_anchored_characters():
    from japanese_naist_components import anchored_characters
    known = {'小': {'ショ', 'シ'}, '山': {'ヤマ'}}
    nouns = [('小川山', 'ショカワヤマ'), ('川田', 'カワダ')]
    first = anchored_characters(nouns, known, {'川', '田'})
    assert first == {'川': {'カワ'}} and '川' not in known
    assert anchored_characters(reversed(nouns), known, {'川', '田'}) == first
    assert anchored_characters(nouns, {**known, **first}, {'田'}) == {'田': {'ダ'}}
    assert not anchored_characters(nouns, {**known, '小': {'ショ', 'ショカ'}}, {'川'})
    assert not anchored_characters(nouns, {'小': {'シ'}, '山': {'ヤマ'}}, {'川'})
    assert not anchored_characters([('高山', 'コーヤマ')], {'高': {'コ'}}, {'山'})
    assert not anchored_characters([('高山', 'コーヤマ')], {'山': {'ーヤマ'}}, {'高'})
    assert not anchored_characters([('高山', 'コーヤマ')], {'山': {'コーヤマ'}}, {'高'})


def check_form_defaults():
    from japanese_naist_accent import form_defaults
    data = [('書け', '動詞', '五段・カ行イ音便', '仮定形'),
            ('見れ', '動詞', '一段', '仮定形'),
            ('出せ', '動詞', '五段・サ行', '命令ｅ'),
            ('書き', '動詞', '五段・カ行イ音便', '連用形'),
            ('高けれ', '形容詞', '形容詞・アウオ段', '仮定形')]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'verbs.csv'
        with path.open('w', encoding='utf8', newline='') as stream:
            writer = csv.writer(stream)
            for word, pos, group, form in data:
                writer.writerow([word, '', '', '', pos, '', '', '', group, form])
        rows = {(str(i),): (w, bytes([1, 2, 3]))
                for i, (w, *_) in enumerate(data, 1)}
        rows['k', '2'] = '夢見れ', bytes([255, 4, 5, 6, 7])
        rows['1s',] = '書', bytes([0, 2])
        rows['k', '1'] = '書物', bytes([0, 2, 3])
        form_defaults(path, rows)
        assert [v[0] for _, v in rows.values()] == [2, 2, 2, 1, 1, 4, 0, 0]
        assert rows['k', '2'][1][1:] == bytes([4, 5, 6, 7])


def check_missing_accents():
    from japanese_naist_accent import form_default
    def propose(ending, pos, group, form, *, stem=False, compound=True, accent=255):
        row = [ending, '', '', '', pos, '', '', '', group, form]
        word = ('前' if compound else '') + (ending[:-1] if stem else ending)
        return form_default(row, stem, compound, word, bytes([accent, 4, 5, 6]))

    for group, form in [('一段', '未然形'), ('五段・ラ行', '体言接続特殊２')]:
        assert propose('見', '動詞', group, form) == 3
        assert propose('見', '動詞', group, form, accent=0) is None
        assert propose('見', '動詞', group, form, accent=1) is None
    assert propose('書く', '動詞', '五段・カ行イ音便', '基本形', stem=True) == 3
    assert propose('書く', '動詞', '五段・カ行イ音便', '基本形') is None
    assert propose('書き', '動詞', '五段・カ行イ音便', '連用形') == 0
    assert propose('書き', '動詞', '五段・カ行イ音便', '連用形', compound=False) is None
    assert propose('高い', '形容詞', '形容詞・アウオ段', '基本形', stem=True) == 3
    assert propose('高', '形容詞', '形容詞・アウオ段', 'ガル接続') == 3
    assert propose('さ', '副詞', '*', '*') == 0
    assert propose('さ', '副詞', '*', '*', compound=False) is None
    assert propose('さ', '副詞', '*', '*', accent=2) is None
    assert propose('さ', '名詞', '*', '*') is None
    assert propose('あさ', '副詞', '*', '*') is None


def check_estimator():
    # A spelling and all its homographs must not vote on their own accent.
    target = '日本語'
    peers = [chr(i) + '本語' for i in range(0x4e00, 0x4e40)
             if fold(chr(i) + '本語') != fold(target)][:8]
    rows = {('a',): (target, bytes([255, 4, 3, 2, 1]))}
    ending = bytes([9, 3, 2, 1])
    votes = [(w, ending, 2) for w in peers]
    from japanese_naist_accent import rhythm_votes, rhythm, onsets
    assert rhythm('日本語', bytes([8, 240, 253, 254])) == rhythm('中国語', bytes([10, 242, 253, 254]))
    assert rhythm('日本語', bytes([8, 240, 253, 254])) != rhythm('日本語', bytes([8, 240, 254, 253]))
    assert rhythm_votes(rows, votes) == {('a',): 2}
    assert not rhythm_votes(rows, votes[:-1] + [(target, ending, 2), votes[0]])
    assert not rhythm_votes(rows, votes + [(peers[0], ending, 1)])
    assert not rhythm_votes(rows, votes[:-1] + [(peers[-1], bytes([9, 3, 254, 1]), 2)])
    from japanese_naist_accent import initial_mora, nucleus_key, tail_votes, written_rhythm
    assert rhythm_votes(rows, votes, written_rhythm) == {('a',): 2}
    assert not rhythm_votes(rows, votes[:-1] + [(target, ending, 2)], written_rhythm)
    assert not rhythm_votes(rows, [(w[:-1]+'字', s, a) for w, s, a in votes], written_rhythm)
    assert written_rhythm(target, bytes([7, 240])) == written_rhythm(target, bytes([9, 254]))
    assert written_rhythm(target, bytes([7, 240])) != written_rhythm(target, bytes([9, 248]))
    onset_votes = [(w, bytes([4, 6, 7, 8]), 2) for w in peers]
    assert rhythm_votes(rows, onset_votes, initial_mora) == {('a',): 2}
    assert not rhythm_votes(rows, votes, initial_mora)
    assert not rhythm_votes(rows, onset_votes[:-1] + [onset_votes[0]], initial_mora)
    assert rhythm_votes(rows, votes, nucleus_key) == {('a',): 2}
    assert nucleus_key(target, bytes([3, 10, 9])) == nucleus_key(target, bytes([2, 2, 1]))
    assert nucleus_key(target, bytes([3, 254, 1])) != nucleus_key(target, bytes([3, 253, 1]))
    assert nucleus_key(target, bytes([3, 243, 254])) is None
    assert not rhythm_votes(rows, votes[:-1] + [(target, ending, 2)], nucleus_key)
    from japanese_naist_accent import initial_rhythm, relative_ending_votes
    short = {('a',): ('日本', bytes([255, 8, 254]))}
    short_peers = [('日'+chr(i), bytes([8, 243]), 1) for i in range(0x4e00, 0x4e40)
                   if fold('日'+chr(i)) != fold('日本')][:8]
    assert rhythm_votes(short, short_peers, initial_rhythm) == {('a',): 1}
    assert not rhythm_votes(short, short_peers[:-1], initial_rhythm)
    assert not rhythm_votes(short, short_peers, written_rhythm)
    assert not relative_ending_votes(short, short_peers)
    longer = [(w, bytes([4, 5, 6, 2, 1]), 3) for w in peers]
    assert relative_ending_votes(rows, longer) == {('a',): 2}
    assert not relative_ending_votes(rows, longer[:-1] + [(target, ending, 2)])
    assert not relative_ending_votes(rows, longer + [(peers[0], ending, 1)])
    assert not relative_ending_votes(rows, [(w, s, 1) for w, s, _ in longer])
    assert relative_ending_votes(rows, [(w, s, 0) for w, s, _ in longer]) == {('a',): 0}
    assert not relative_ending_votes(rows, [(w, s, i % 2) for i, (w, s, _) in enumerate(longer)])
    for mora in (240, 253, 254):
        assert not relative_ending_votes({('a',): (target, bytes([255, 9, mora, 2, 1]))}, longer)
    final = [(w, 5, 3) for w in peers]
    assert tail_votes(rows, final) == {('a',): 2}
    assert tail_votes(rows, [(w, 3, 0) for w in peers]) == {('a',): 0}
    assert not tail_votes(rows, [(w, 5, 1) for w in peers])
    assert not tail_votes(rows, final[:-1] + [(target, 4, 2)])
    assert not tail_votes(rows, final + [(peers[0], 5, 1)])
    starts = [(w, bytes([4, 3, 9, 8]), 2) for w in peers]
    assert ending_votes(rows, starts, onsets) == {('a',): 2}
    assert not ending_votes(rows, starts[:-1] + [(peers[-1], ending, 2)], onsets)
    assert not list(onsets(bytes([8, 9])))
    assert ending_votes(rows, votes) == {('a',): 2}
    assert not ending_votes(rows, votes[:-1] + [(target, ending, 1), votes[0]])
    assert not ending_votes(rows, votes + [(peers[0], ending, 1)])
    assert not ending_votes(rows, [(w, s, i % 2) for i, (w, s, _) in enumerate(votes)])
    assert not ending_votes(rows, [(w, s[1:], a) for w, s, a in votes])
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'votes.csv'
        for n in (7, 8):
            with path.open('w', encoding='utf8', newline='') as stream:
                writer = csv.writer(stream)
                for word in [target, *peers[:n], peers[0]]:
                    writer.writerow([word] + [''] * 12 + ['1/4' if word == target else '2/4'])
            result = estimate(path, {(target, 4)})
            assert result == ({} if n == 7 else {(target, 4): 2})
        stems = ['日本'+chr(i) for i in range(0x4e00, 0x4e40)
                 if fold('日本'+chr(i)) != fold(target)][:8]
        with path.open('w', encoding='utf8', newline='') as stream:
            writer = csv.writer(stream)
            for word in [target, *stems, stems[0]]:
                writer.writerow([word] + [''] * 12 + ['1/4' if word == target else '2/4'])
        assert prefix_predictions(path, rows) == {('a',): 2}
        with path.open('a', encoding='utf8', newline='') as stream:
            csv.writer(stream).writerow([stems[0]] + [''] * 12 + ['1/4'])
        assert not prefix_predictions(path, rows)


def check(reference, naist, sanitize):
    check_name_evidence()
    check_on_readings()
    check_boundaries()
    check_name_alignment()
    check_anchored_characters()
    check_estimator()
    check_form_defaults()
    check_missing_accents()
    groups, words = original(reference)
    assert len(REVISED) == len(KATAKANA) and set(REVISED) == KATAKANA.keys()
    for word, hex_morae in KATAKANA.items():
        (attr, prior), = words[word]
        sounds = bytes.fromhex(hex_morae)
        assert sounds != prior[1:]
        words[word] = [(attr, prior[:1] + sounds)]
    # Decode the prefix flags separately from C. The expected planner
    # bytes below always come from the reference, including ambiguous POS.
    links = {}
    for word, link in records():
        links.setdefault(word, []).append(link)
    sources = selected_rows(naist)
    tagged = annotate(naist, sources)
    tables = profiles()
    expected_sources = set(tagged.values())
    pairs = set(sources.values())
    readings = {(word, value[1:]) for word, value in pairs}
    assert set(links) == set(words)
    assert len(sources) == 132167
    payload = bytearray()
    expected = bytearray()
    # Keep the actual byte path. Encoding the Unicode key back through
    # CP932 would collapse IBM extension code points onto NEC aliases.
    probes = {raw: surface for nodes in groups.values() for _, _, surface, raw in nodes}
    aliases = {s.encode('cp932') for raw, s in probes.items() if s.encode('cp932') != raw}
    probes.update((key, '') for key in aliases if key not in probes)
    for code in range(65536):
        probes.setdefault(code.to_bytes(2, 'big'), '')
    for text in list(probes):
        if len(text) < 20:
            probes.setdefault(text + b'\xff\xff', '')
    matches = retained = total = source_pos = complete = 0
    first_flags = second_flags = flag_pairs = 0
    # Exercise the generated masks against the actual grammar in C, including
    # both outcomes of short hiragana handling for POS zero.
    masks_by_class = bytearray()
    for pos in range(180):
        # The second row tests three morae on a two-character path,
        # where no distribution of character kinds can supply three kana.
        for length, chars in (((4, 4), (3, 2), (3, 3), (3, 3)) if pos == 0 else ((4, 4),)):
            for second in range(256):
                masks_by_class.extend(connection_features(255, second, pos, length, chars))
    projected = 0
    used = set()
    masks = set()
    for text, surface in probes.items():
        payload.append(len(text)//2)
        payload.extend(text)
        assert len(links.get(surface, ())) == len(words.get(surface, ()))
        for (attributes, value), link in zip(words.get(surface, ()), links.get(surface, ())):
            # Use only masks verified by the C probe. Select by the raw
            # reference class, never by the independently proposed class.
            a, b, pos = attributes
            if pos:
                row = pos + 3
            elif len(value) > 4:
                row = 0
            else:
                row = 1 if len(value)-1 > len(text)//2 else 2
            start = (row * 256 + b) * 2
            mask_a, mapped_b = masks_by_class[start:start+2]
            mapped = bytes([a & mask_a, mapped_b, pos])
            projected += mapped != attributes
            attributes = mapped
            key = surface, value[1:]
            source = 0
            if key in readings:
                used.add(key)
                source = 1 if (surface, value) in pairs else 2
                retained += source == 2
                assert link is not None
                n, index, override, mask = link
                profile = tables[n, index]
                assert (surface, profile) in expected_sources
                assert profile[4:] == value[1:]
                assert override == (None if profile[3] == value[0] else value[0])
                # Check all three fields independently against the actual
                # selected source row, including readings with a pitch override.
                expected_mask = sum(1 << i for i in range(3) if profile[i] == attributes[i])
                assert mask == expected_mask
                masks.add(mask)
                first_flags += bool(mask & 1)
                second_flags += bool(mask & 2)
                flag_pairs += (mask & 3) == 3
                source_pos += bool(mask & 4)
                complete += mask == 7 and source == 1
                source += 4 * mask
            else:
                assert link is None
            length = len(value)-1
            if length > 15:
                assert LONG[surface] == length and link is not None
            expected.extend((length, source, value[0]))
            expected.extend(attributes)
            expected.extend(value[1:])
            total += 1
            matches += bool(source)
        expected.append(0)
    assert masks == set(range(8))
    assert (first_flags, second_flags, flag_pairs) == (90271, 113711, 79361)
    assert all(not (p[0] & 7) for p in tables.values())
    assert projected == 90425
    print(f'{projected} records shed unused connection bits')
    assert source_pos == 110566 and complete == 65850
    print(f'{source_pos} generated word classes, {flag_pairs} flag pairs, {complete} complete profiles')
    assert len(words) == 128587 and total == 136733 and matches == 135702
    assert used == readings and retained == 13246
    provider = JP.parents[1]
    dirs = [JP, provider/'include', provider/'src']
    dirs.extend(p for p in (provider/'src').rglob('*') if p.is_dir())
    with tempfile.TemporaryDirectory() as folder:
        binary = Path(folder) / 'probe'
        flags = ['-O1', '-no-pie', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=all'] if sanitize else ['-O2']
        compiler = ['cc', '-std=c11', *flags, '-fno-strict-aliasing',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                    '-Wno-attributes', *('-I'+str(p) for p in dirs)]
        subprocess.run([*compiler, ROOT/'tests/japanese_native_probe.c',
                        JP/'reloq_japanese_encoding.c', '-o', binary], check=True)
        connections = Path(folder) / 'connections'
        subprocess.run([*compiler, ROOT/'tests/japanese_connection_probe.c', JP/'jpath.c',
                        JP/'dictman.c', JP/'rom_tables_jajp.c', '-o', connections], check=True)
        subprocess.run([connections], input=masks_by_class, check=True)
        # Link only the reference side of the output comparison to the
        # historical utility. The new writer needs just the mora header.
        old = reference / JP.relative_to(ROOT)
        writer = Path(folder) / 'writer'
        subprocess.run([*compiler, ROOT/'tests/japanese_mora_output_probe.c',
                        old/'jpnutil.c', old/'rom_tables_jajp.c', '-o', writer], check=True)
        subprocess.run([writer], check=True)
        result = subprocess.run([binary], input=payload, stdout=subprocess.PIPE, check=True)
    stems = dict(arrays(old/'rom_tables_jajp.c','phrasebuf_tables'))['phrasebuf_tables']
    assert len(stems) == 380*3 and not any(stems[2::3])
    accepted = {int.from_bytes(stems[i:i+2], 'big') for i in range(0,len(stems),3)}
    # Two padded empty slots and a second entry for 行 are not new stems.
    accepted.remove(0)
    assert len(accepted) == 377
    actual = {key for key, value in enumerate(result.stdout[:65536]) if value}
    assert accepted == actual, sorted(accepted ^ actual)
    print(f'{len(accepted)} geminating stems verified over all 65,536 keys')
    candidates = result.stdout[65536:]
    if candidates != expected:
        first = next((i for i, (a, b) in enumerate(zip(candidates, expected)) if a != b),
                     min(len(candidates), len(expected)))
        raise AssertionError(f'Native dictionary mismatch at output byte {first}')
    print(f'{len(words)} surfaces, {total} ordered readings, {matches} source matches, '
          f'{retained} retained accents, {len(probes)-len(words)} empty or missing keys verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    check(args.reference_source, args.naist, args.sanitize)
