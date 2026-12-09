#!/usr/bin/env python3
"""Compare Japanese particles in previous and candidate ECI cores.

Each library runs in its own process. Pure Japanese is required to remain
identical; mixed text is reported separately because the Latin word readings
are intentionally experimental. PCM and phoneme data stay in memory.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from _reloq_eci_direct import DirectEciEngine, GENDER, HEAD_SIZE, NATIVE_SPEED, SAMPLE_RATE
from test_eci_german_clock_native import render

PURE = (
    'の', 'を', '日本語の文章です。', '私の本を読みます。',
    'これは日本語の文章です。', '私はお茶を飲みます。',
    'この本を読みました。', '彼の本です。', '母の名前を教えてください。',
    '東京の店を訪ねます。', '私の車を使ってください。',
    '音楽の音を聞きます。', 'あなたの名前を教えてください。',
    '桜の花を見ました。', 'いちごのお菓子を食べます。',
    'えんぴつを一本ください。', '今日は日曜日のお昼です。',
    'この音を聞いてください。', '明日の天気を知りたいです。',
    '鳥の声を聞きます。', 'この道を通って駅へ行きます。',
)
MIXED = (
    'これはWindowsのテストをします。', 'これはsushiの話をします。',
    'Microsoftのアプリを使います。', 'computerの名前を読みます。',
    'nihongo no tesuto', 'watashi no hon o yomimasu',
    'watashi to nihongo', 'no way', 'No, thanks.',
)


def worker(library):
    cases = []
    for rate, gender, head in ((1, 0, 50), (3, 1, 29), (6, 0, 50)):
        engine = DirectEciEngine(library.resolve(), dialect=0x80000,
                                 encoding='utf8', native_voice=True)
        try:
            for param, value in ((SAMPLE_RATE, rate), (GENDER, gender),
                                 (HEAD_SIZE, head), (NATIVE_SPEED, 98)):
                engine.set_parameter(param, value)
            for text in PURE + MIXED:
                audio, _ = render(engine, [text])
                cases.append({'text': text, 'rate': rate, 'gender': gender, 'head': head,
                              'bytes': len(audio), 'sha256': hashlib.sha256(audio).hexdigest(),
                              'phones': engine._phonemes_for_probe(text)})
        finally:
            engine.close()
    sys.stdout.buffer.write((json.dumps(cases, ensure_ascii=True) + '\n').encode('utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker)
        return
    if not args.baseline or not args.candidate:
        parser.error('--baseline and --candidate are required')
    before, after = [json.loads(subprocess.check_output(
        [sys.executable, __file__, '--worker', str(path.resolve())]).decode('utf-8'))
        for path in (args.baseline, args.candidate)]
    assert len(before) == len(after)
    pure_diffs = []
    mixed = []
    for old, new in zip(before, after):
        assert all(old[k] == new[k] for k in ('text', 'rate', 'gender', 'head'))
        if old['text'] in PURE:
            if old != new:
                pure_diffs.append({'before': old, 'after': new})
        else:
            mixed.append({'text': old['text'], 'rate': old['rate'],
                          'same_audio': old['sha256'] == new['sha256'],
                          'before_phones': old['phones'], 'after_phones': new['phones']})
    result = {'pure_cases': len(PURE) * 3, 'pure_differences': pure_diffs, 'mixed': mixed}
    if args.report:
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    assert not pure_diffs, f'{len(pure_diffs)} pure Japanese output comparisons differed'
    print(f'Japanese particles: {len(PURE) * 3} pure Japanese PCM/phoneme comparisons match')
    print('Mixed Japanese/Latin and romaji comparisons reported separately')


if __name__ == '__main__':
    main()
