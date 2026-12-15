#!/usr/bin/env python3
"""Compare the active width paths against both 2.4.2 and the branch parent.

Candidate changes versus the branch parent fail the gate. Pre-existing
differences from 2.4.2 are reported separately, not silently approved.
"""
import argparse
import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, EciIndex, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import render


def extract(text):
    return " ".join(re.findall(r"`\[[^]]+\]", text))

WORDS = (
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
    for name in ('release', 'parent', 'candidate', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    cores = [engine(getattr(args, name)) for name in ('release', 'parent', 'candidate')]
    report = {'checks': {}, 'new_differences': [], 'preexisting_release_differences': []}

    def check(kind, label, values):
        release, parent, candidate = values
        stats = report['checks'].setdefault(kind, {'total': 0, 'vs_release': 0,
                                                  'vs_parent': 0})
        stats['total'] += 1
        stats['vs_release'] += candidate != release
        stats['vs_parent'] += candidate != parent
        if candidate != parent:
            report['new_differences'].append([kind, label])
        elif candidate != release:
            report['preexisting_release_differences'].append([kind, label])

    try:
        for tags in (0, 1):
            for core in cores:
                core.set_parameter(PROCESS_TAGS, tags)
            for text in TEXTS:
                values = [extract(core._phonemes_for_probe(text)) for core in cores]
                check('phonemes', [tags, text], values)
        for rate in (1, 3, 6):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
            for text in AUDIO:
                values = [render(core, [text])[0] for core in cores]
                check('pcm', [rate, text], values)
                parts = [EciIndex(1), text, EciIndex(2)]
                check('indexed_pcm', [rate, text], [render(core, parts) for core in cores])
    finally:
        for core in cores:
            core.close()
    output = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    args.report.write_text(output, encoding='utf8')
    print(output, end='')
    if report['new_differences']:
        raise SystemExit('Width normalization introduced changes versus the branch parent')


if __name__ == '__main__':
    main()
