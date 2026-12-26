#!/usr/bin/env python3
"""Check Japanese compatibility, loan readings and irregular family names."""
import argparse
import json
import re
from pathlib import Path
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, EciIndex, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import render


def extract(text):
    return " ".join(re.findall(r"`\[[^]]+\]", text))

# Whole words with an intentional change from the original English table.
# Test the public output against Japanese text, including pitch and particles.
JAPANESE_READINGS = {
    'beyond': 'ビヨンド',
    'bridegroom': 'ブライドグルーム',
    'busiest': 'ビジエスト',
    'charade': 'シャレード',
    'chicago': 'シカゴ',
    'dandelion': 'ダンデライオン',
    'disaster': 'ディザスター',
    'elsewhere': 'エルスウェア',
    'mason': 'メイソン',
    'netherlands': 'ネザーランズ',
    'palindrome': 'パリンドローム',
    'plague': 'プレイグ',
    'poultry': 'ポールトリー',
    'radium': 'ラジウム',
    'schweitzer': 'シュバイツァー',
    'shudder': 'シャダー',
    'sip': 'シップ',
    'souvenir': 'スーベニア',
    'switzerland': 'スイッツァーランド',
    'windowpane': 'ウインドーペーン',
}


def word_forms(word):
    for form in (word, word.capitalize(), word.upper()):
        yield form
        yield ''.join(chr(ord(c) + 0xfee0) for c in form)


# Changes in the independent word bank must be reviewed before they
# can reach the default engine. Keep both pitch and segmentation under
# test, also after number, name and particle handling.
NATIVE_READINGS = (
    '何で', '何でも', '快便', '電車', '高梨', '八代集', 'ヘルプ',
    '上野市', '中野市', '鈴木', '田中', '相沢', '東京都', 'お米', '三代集', '下水管',
    '契約書', '光学系', '上白糖', '白糖', '見積書', '一戸町', '帯広市', '小金井市',
    '七飯町', '川上村', '玄海町', '姫路市', '小野田市',
    '食べ', '食べる', '食べた', '噎せ', '捩じ上げ', '塞き止め', '読み上げ',
    '振り当て', '立てかけ', '縫い上げ', 'お言いつけ', 'お言い付け',
    '食べれ', '信じれ', '起きれ', '育てれ', '調べ', '調べれ', '受け入れ', '受け入れれ',
    '冷め', '分け', '窶れ', '蒔田', '乞食', '捌口', '惹き付け', '蒔絵師',
    '♀', '♂', '＋', '＊', '＆', '／', '：', '＠', '＄', '￥', '〒', '＝',
)
NATIVE_SENTENCES = (
    '何ですか。', '何で来たの。', '何でもいいです。', '駅から学校まで電車で行きます。',
    '東京都に住んでいます。', 'ヘルプを表示します。', '高梨さんに会いました。',
    '鈴木さんと田中さんです。', '八代集を読みます。', '上野市に行きます。', '下水管の工事',
    '契約書を読みます。', '北海道帯広市', 'ご飯を食べます。', '食べましょう。',
    '読み上げます。', '読み上げる。', '聞こえる。',
    '食べればいい。', '信じればいい。', '冷めた。', '分けます。', '目が覚める。',
    '調べる。', '調べます。', '調べを聞く。', '受け入れる。', '受け入れます。',
    '受け入れれば。', '受け付ける。', '受付ける。', '涸れかかる。', '窶れる。',
)
WORDS = (
    *NATIVE_READINGS,
    'kaki', 'Kaki', 'KAKI', 'kupa', 'manu', 'nono', 'motorola', 'kikaku',
    'kibako', 'tomato', 'siro', 'banda', 'babinda', 'BANBINDO', 'kanban',
    'motora', 'niniko', 'sakana', 'minato', 'kikukaku', 'キーボード',
    *'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz',
    'テュデュフュ', 'きゃきゅきょ', 'ジェット', 'ぎゅうにゅう', 'ヴァイオリン',
    'Hello', 'HELLO', 'Ｈｅｌｌｏ', 'hello world', 'おう', 'きょう', 'とうきょう',
    'now', 'how', 'down', 'brown', 'bow', 'house', 'cloud', 'Tokyo',
    'WINDOW', 'WINDOWS', 'ＷＩＮＤＯＷＳ', 'Windows 11', 'window window',
    'Microsoft Windows', 'Microsoft windows', 'Windowsとhello',
    'he', 'He', 'hE', 'Windows', 'windows', 'Window', 'window', 'NVDA',
    'ＮＶＤＡ', 'Ｗｉｎｄｏｗｓ', 'computer', 'hello', 'screen reader',
    'ｺﾝﾋﾟｭｰﾀｰ', 'ｳｨﾝﾄﾞｳｽﾞ', 'ｶﾞｷﾞｸﾞｹﾞｺﾞ',
    'ｻﾞｼﾞｽﾞｾﾞｿﾞ', 'ﾀﾞﾁﾞﾂﾞﾃﾞﾄﾞ', 'ﾊﾞﾋﾞﾌﾞﾍﾞﾎﾞ', 'ﾊﾟﾋﾟﾌﾟﾍﾟﾎﾟ',
    'ｳﾞ', 'ｶﾅ', 'ｶ･ﾅ', '､ｶﾅ｡', 'ｶﾀｶﾅ', 'ｳｪﾌﾞ', 'ｱｲｳｴｵ',
    'オランダ', 'スイス', 'ネザーランズ', 'スイッツァーランド',
    'コンピューター', 'ウィンドウズ', '日本語', 'これは日本語です。',
    '123', '１２３', '3.14', 'a+b', 'A-B', 'a/b', 'C++', 'x@y',
    'a=b', 'a_b', 'a*b', 'a|b', 'a~b', 'C:\\Windows',
    '"hello"', "'hello'", 'hello!', 'hello?', '（日本語）',
)
TEXTS = NATIVE_SENTENCES + tuple(dict.fromkeys(
    text for word in WORDS
    for text in (word, word + 'の音です。', 'これは' + word + 'を使います。')
))
AUDIO = (
    *NATIVE_READINGS, *NATIVE_SENTENCES,
    'kikakuの音です。', 'babindaを使います。', 'kupa', 'kanban',
    'ABC', 'NVDA', 'ジェット', 'きゃきゅきょ', 'テュデュフュ', 'ぎゅうにゅう',
    'hello', 'Hello', 'HELLO', 'Ｈｅｌｌｏ', 'hello world', 'helloの音です。',
    'helloを使います。', 'きょうのおうち。', 'now', 'how', 'down', 'Window', 'Windows',
    'これは日本語です。', '私の本を読みます。', 'Windowsの音です。',
    'windowsを使います。', 'NVDAの音声を聞きます。', 'heの音です。',
    'これはｺﾝﾋﾟｭｰﾀｰを使います。', 'ｳｨﾝﾄﾞｳｽﾞの音です。',
    'ｶﾞｷﾞｸﾞｹﾞｺﾞとﾊﾟﾋﾟﾌﾟﾍﾟﾎﾟ。', 'ｳﾞの音です。',
    '"hello"を使います。', 'a+bの音です。', '123と１２３。',
)


def engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x80000,
                           encoding='utf8', native_voice=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('release', 'candidate', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    cores = [engine(args.release), engine(args.candidate)]
    release, candidate = cores
    report = {'checks': {}, 'failures': []}

    def check(kind, label, passed, changed=False):
        stats = report['checks'].setdefault(kind, {'total': 0, 'changed': 0})
        stats['total'] += 1
        stats['changed'] += changed
        if not passed:
            report['failures'].append([kind, label])

    def phones(text):
        return [extract(core._phonemes_for_probe(text)) for core in cores]

    def is_window(text):
        return 'window' in unicodedata.normalize('NFKC', text).lower()

    families = (('月見里', '山梨', 'ヤマナシ'), ('小鳥遊', '高梨', 'タカナシ'))
    try:
        for tags in (0, 1):
            for core in cores:
                core.set_parameter(PROCESS_TAGS, tags)
            for name, ordinary, kana in families:
                for phrase in ('{}', '{}さん', '{}です。', 'こんにちは、{}さん。',
                               '私の名前は{}です。', '{}さんに会いました。', '{}太郎さん'):
                    text = phrase.format(name)
                    old, new = phones(text)
                    expected = phones(phrase.format(kana))[1]
                    check('family_name', [tags, text, new, expected],
                          bool(new) and new == expected == phones(phrase.format(ordinary))[1],
                          old != new)
            for text in ('月見', '月見団子。', '山梨県', '高梨さん', '小鳥が遊ぶ。', '小鳥遊び',
                         '小鳥遊ぶ', '小鳥遊んだ。', '小鳥遊園地', '小鳥遊具'):
                old, new = phones(text)
                check('family_name_boundary', [tags, text], bool(new) and new == old, old != new)
            for text in TEXTS:
                old, new = phones(text)
                expected = old.replace('do.0u', 'dO') if is_window(text) else old
                check('phonemes', [tags, text, old, new], new == expected, old != new)
            for text, ending in [('hello', 'rO]'), ('Windows', 'dO.0zu]'), ('Window', 'dO]')]:
                check('required_ending', [tags, text], phones(text)[1].endswith(ending))

            for key, kana in JAPANESE_READINGS.items():
                for left, right in (('', ''), ('', 'の音です。'), ('これは', 'を使います。')):
                    expected = extract(release._phonemes_for_probe(left + kana + right))
                    for form in word_forms(key):
                        text = left + form + right
                        actual = extract(candidate._phonemes_for_probe(text))
                        check('japanese_reading', [tags, text, expected, actual],
                              bool(expected) and actual == expected)

        for word in ('Windows', 'window', 'snow', 'yellow', *JAPANESE_READINGS):
            old, new = phones(f'`ts2 {word} `ts0')
            check('spelling', word, bool(old) and old == new)

        inc = ROOT / 'vendor/openevv61/rom/jajp/reloq_english_ow.inc'
        keys = re.findall(r'"([a-z]+)"', inc.read_text(encoding='ascii'))
        check('keys', len(keys), len(keys) == 966 and keys == sorted(set(keys)))
        required = {'windows', 'window', 'yellow', 'snow', 'show', 'follow'}
        for suffix in ('', 'の音です。', 'を使います。'):
            for word in keys:
                text = word + suffix
                old, new = phones(text)
                if word in JAPANESE_READINGS:
                    expected = extract(release._phonemes_for_probe(JAPANESE_READINGS[word] + suffix))
                    check('corrected_ow', [text, old, new], new == expected and old != new, True)
                    continue
                # If the separate u carried the accent, the same mora now
                # belongs to the preceding O (wheelbarrow before a particle).
                expected = re.sub(r'\.0([^.\]]*)o\.1u', r'.1\1O', old, count=1)
                expected = expected.replace('o.0u', 'O', 1)
                # The native planner suppresses a final accent on a long vowel
                # at phrase end. Before particles the length retains its accent.
                if not suffix and expected != old:
                    expected, count = re.subn(r'\.1([^.\]]*O)\]$', r'.0\1]', expected)
                    if count:
                        check('final_long_o_accent', word, new == expected, old != new)
                if old == new:
                    valid = word not in required and expected == old
                    check('ow' + suffix, [text, old, new], valid)
                else:
                    check('ow' + suffix, [text, old, new], new == expected, True)

        for rate in (1, 3, 6):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
            for name, ordinary, kana in families:
                parts = [EciIndex(1), name[0], EciIndex(2), name[1], EciIndex(3),
                         name[2], EciIndex(4), 'さんです。', EciIndex(5)]
                audio, marks = render(candidate, parts)
                reference, _ = render(candidate, [ordinary + 'さんです。'])
                check('indexed_family_name', [rate, name], any(audio) and audio == reference
                      and [i for i, _ in marks] == [1, 2, 3, 4, 5]
                      and marks[0][1] == 0 and marks[-1][1] == len(audio))
            for text in AUDIO:
                for indexed in (False, True):
                    def sample(core, value):
                        parts = [EciIndex(1), value, EciIndex(2)] if indexed else [value]
                        return render(core, parts)

                    old, new = [sample(core, text) for core in cores]
                    if is_window(text):
                        other = text.lower() if text != text.lower() else text.capitalize()
                        valid = new[0] != old[0] and new == sample(candidate, other)
                    else:
                        valid = new == old
                    if indexed:
                        valid = valid and [i for i, _ in new[1]] == [1, 2]
                    check('indexed_pcm' if indexed else 'pcm', [rate, text],
                          valid and bool(new[0]), old != new)
    finally:
        for core in cores:
            core.close()
    output = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    args.report.write_text(output, encoding='utf8')
    print(output, end='')
    if report['failures']:
        raise SystemExit('Unexpected Japanese pronunciation or audio changes')


if __name__ == '__main__':
    main()
