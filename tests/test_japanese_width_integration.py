#!/usr/bin/env python3
"""Check release compatibility and the narrow Japanese OW exception."""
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

WORDS = (
    'Hello', 'HELLO', 'Ｈｅｌｌｏ', 'hello world', 'おう', 'きょう', 'とうきょう',
    'now', 'how', 'down', 'brown', 'bow', 'house', 'cloud', 'Tokyo',
    'WINDOW', 'WINDOWS', 'ＷＩＮＤＯＷＳ', 'Windows 11', 'window window',
    'Microsoft Windows', 'Microsoft windows', 'Windowsとhello',
    'he', 'He', 'hE', 'Windows', 'windows', 'Window', 'window', 'NVDA',
    'ＮＶＤＡ', 'Ｗｉｎｄｏｗｓ', 'computer', 'hello', 'screen reader',
    'ｺﾝﾋﾟｭｰﾀｰ', 'ｳｨﾝﾄﾞｳｽﾞ', 'ｶﾞｷﾞｸﾞｹﾞｺﾞ',
    'ｻﾞｼﾞｽﾞｾﾞｿﾞ', 'ﾀﾞﾁﾞﾂﾞﾃﾞﾄﾞ', 'ﾊﾞﾋﾞﾌﾞﾍﾞﾎﾞ', 'ﾊﾟﾋﾟﾌﾟﾍﾟﾎﾟ',
    'ｳﾞ', 'ｶﾅ', 'ｶ･ﾅ', '､ｶﾅ｡', 'ｶﾀｶﾅ', 'ｳｪﾌﾞ', 'ｱｲｳｴｵ',
    'コンピューター', 'ウィンドウズ', '日本語', 'これは日本語です。',
    '123', '１２３', '3.14', 'a+b', 'A-B', 'a/b', 'C++', 'x@y',
    'a=b', 'a_b', 'a*b', 'a|b', 'a~b', 'C:\\Windows',
    '"hello"', "'hello'", 'hello!', 'hello?', '（日本語）',
)
TEXTS = tuple(dict.fromkeys(
    text for word in WORDS
    for text in (word, word + 'の音です。', 'これは' + word + 'を使います。')
))
AUDIO = (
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

    try:
        for tags in (0, 1):
            for core in cores:
                core.set_parameter(PROCESS_TAGS, tags)
            for text in TEXTS:
                old, new = phones(text)
                expected = old.replace('do.0u', 'dO') if is_window(text) else old
                check('phonemes', [tags, text, old, new], new == expected, old != new)
            for text, ending in [('hello', 'rO]'), ('Windows', 'dO.0zu]'), ('Window', 'dO]')]:
                check('required_ending', [tags, text], phones(text)[1].endswith(ending))

        for word in ('Windows', 'window', 'snow', 'yellow'):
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
                # If the separate u carried the accent, the same mora now
                # belongs to the preceding O (wheelbarrow before a particle).
                expected = re.sub(r'\.0([^.\]]*)o\.1u', r'.1\1O', old, count=1)
                expected = expected.replace('o.0u', 'O', 1)
                # The native planner suppresses a final accent on a long vowel
                # at phrase end. Before particles the length retains its accent.
                if not suffix and expected != old:
                    expected, count = re.subn(r'\.1([^.\]]*O)\]
                if old == new:
                    valid = word not in required and expected == old
                    check('ow' + suffix, [text, old, new], valid)
                else:
                    check('ow' + suffix, [text, old, new], new == expected, True)

        for rate in (1, 3, 6):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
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
, r'.0\1]', expected)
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
