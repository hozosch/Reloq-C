#!/usr/bin/env python3
"""Compare the active Japanese frontend with a separately built accepted core.

The OpenEVV Latin goal is assessed separately. Pure Japanese speech here is
compared with the user's previously accepted ReLoq core, not with OpenEVV or
an unavailable original Eloquence build. The generated inputs come from
independent romaji patterns and a pinned public spelling corpus.
"""
import argparse
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine, EciIndex, EciPitch, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import render
from compare_japanese_openevv import extract
from audit_japanese_orthographic_patterns import CONTEXTS, samples
from audit_japanese_orthographic_u import sample as u_samples

JAPANESE = (
    'これは日本語です。', '日本語の文章を読み上げます。', '東京に行きます。',
    '雨が降ります。', '今日の天気は晴れです。', '本を読みます。',
    '猫の名前を教えてください。', '私の友達の本を借りました。',
    '昨日、駅の前で会いました。', '明日は何をしますか？',
    'ありがとうございます。', 'ひらがなを読みます。', 'カタカナの練習です。',
    'あいうえお、かきくけこ。', '一、二、三、四、五。',
    'これは一つの長い文章です。次の文章も読みます。',
    '青い空の下を歩きます。', '音の高さを変えます。', '学校へ行く。',
    'その言葉の意味を知っていますか。', '猫と犬が遊んでいます。',
    '日本のニュースを聞きます。', 'おはようございます！', '小さな声で話します。',
)
FIXED = ('he', 'He', 'HE', 'windows', 'Windows', 'WINDOWS', 'window', 'Window',
         'NVDA', 'nVDA', 'konnichiwa', 'hello', 'motorota',
         'nabuna', 'nabuba', 'sumika', 'kamusu', 'kumape', 'KAMUPAKI',
         # This known word exposes why the general known-word guard matters.
         'manu', 'manuの音です。', 'これはmanuを使います。',
         'これはWindowsの話です。', 'windowを使います。', '日本語のNVDAを使う。',
         '`ts2 sushi `ts0', '`ts2 NVDA `ts0')


def open_engine(path):
    return DirectEciEngine(path.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)


def phones(engine, text):
    return extract(engine._phonemes_for_probe(text))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--cmudict', type=Path, required=True)
    parser.add_argument('--count', type=int, default=4000)
    args = parser.parse_args()
    if not 1 <= args.count <= 20000:
        parser.error('Invalid sample count')
    words = samples(args.cmudict, args.count)
    u_words = u_samples(args.cmudict, args.count)
    reference, candidate = open_engine(args.reference), open_engine(args.candidate)
    checks = {'synthetic_phoneme': 0, 'u_phoneme': 0, 'japanese_phoneme': 0,
              'fixed_phoneme': 0, 'pcm': 0, 'indices_and_pitch': 0, 'dictionary': 0}
    try:
        for engine in (reference, candidate):
            engine.set_parameter(PROCESS_TAGS, 1)
        for _, prefix, suffix in CONTEXTS:
            for label, inputs in (('synthetic_phoneme', words), ('u_phoneme', u_words)):
                for word in inputs:
                    text = prefix + word + suffix
                    assert phones(reference, text) == phones(candidate, text), repr(text)
                    checks[label] += 1
        for tags in (0, 1):
            for engine in (reference, candidate):
                engine.set_parameter(PROCESS_TAGS, tags)
            for text in JAPANESE:
                assert phones(reference, text) == phones(candidate, text), (tags, text)
                checks['japanese_phoneme'] += 1
            extras = FIXED + tuple(prefix + word + suffix
                                   for _, prefix, suffix in CONTEXTS
                                   for word in words[:20] + u_words[:20])
            for text in extras:
                assert phones(reference, text) == phones(candidate, text), (tags, text)
                checks['fixed_phoneme'] += 1
        for engine in (reference, candidate):
            engine.set_parameter(PROCESS_TAGS, 1)
        for rate in (1, 3, 6):
            for engine in (reference, candidate):
                engine.set_parameter(SAMPLE_RATE, rate)
            examples = JAPANESE + FIXED + tuple(
                prefix + word + suffix for _, prefix, suffix in CONTEXTS
                for word in words[:8] + u_words[:8])
            for text in examples:
                assert render(reference, [text]) == render(candidate, [text]), (rate, text)
                checks['pcm'] += 1
            for text in (words[0], u_words[0], 'これは' + words[0] + 'の音です。',
                         'これは' + u_words[0] + 'を使います。',
                         '日本語の文章を読みます。', 'NVDAを使う。'):
                parts = [EciIndex(100)]
                for i, character in enumerate(text):
                    parts.extend((character, EciIndex(101 + i)))
                assert render(reference, parts) == render(candidate, parts), (rate, text, 'indices')
                checks['indices_and_pitch'] += 1
            parts = [EciIndex(1), 'これは', words[0][:2], EciPitch(80),
                     words[0][2:], 'の音です。', EciIndex(2)]
            assert render(reference, parts) == render(candidate, parts), (rate, 'pitch')
            checks['indices_and_pitch'] += 1
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / 'JPNmain.dic').write_text(
                words[0] + '\tbanana\n' + u_words[0] + '\tbanana\n', encoding='ascii')
            plain = open_engine(args.candidate)
            try:
                for engine in (reference, candidate):
                    engine.set_dictionary_path(folder)
                for _, prefix, suffix in CONTEXTS:
                    for word in (words[0], u_words[0]):
                        text = prefix + word + suffix
                        assert phones(reference, text) == phones(candidate, text), (text, 'dictionary')
                        assert phones(candidate, text) == phones(plain, prefix + 'banana' + suffix), text
                        checks['dictionary'] += 1
            finally:
                plain.close()
    finally:
        reference.close()
        candidate.close()
    print('Japanese orthographic integration:', ', '.join(f'{k}={v}' for k, v in checks.items()))


if __name__ == '__main__':
    main()
