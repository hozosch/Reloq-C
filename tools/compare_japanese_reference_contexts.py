#!/usr/bin/env python3
"""Compare selected mixed Japanese sentences with a separate OpenEVV probe.

This program reads a test oracle for scoring only, never for generating
replacement data. The selected sentences are not a population-wide measure.
The requested Window(s) exception is scored separately from other words.
Phoneme-group equality does not establish subjective or acoustic equality.
"""
import argparse
import json
from pathlib import Path
import re

from compare_japanese_openevv import openevv_phonemes, phonemes, scores


ORDINARY = (
    'helloの音を聞きます。', 'computerを使います。',
    'screenreaderの声を確認します。', 'NVDAを使います。',
    'nvdaの設定を開きます。', 'nVDAの声を聞きます。',
    'GoogleとMicrosoftのアプリです。', 'これはPythonのコードです。',
    'ブラウザでgithubを開きます。', 'softwareを更新します。',
    'appleとmusicの話です。', 'androidの声を使います。',
    'Linuxの設定を変更します。', 'internetのテストです。',
    'keyboardを使います。', '音声のspeechを聞きます。',
    'japanの地図を見ます。', 'japaneseの勉強をします。',
    '東京でtokyoと書きます。', '日本語のromajiを読みます。',
    'niwatoriの話です。', 'sushiを食べます。',
    'konnichiwaの言葉です。', 'textとvoiceを比べます。',
    'これはtestの文章です。', 'zoomで話します。',
    'hello worldの例です。', 'OpenEVVの音を聞きます。',
    'LinuxとAndroidを使います。',
)
FOCUS = [(prefix, form, suffix) for prefix in ('', 'これは')
         for form in ('Windows', 'windows', 'WINDOWS',
                      'Window', 'window', 'WINDOW')
         for suffix in ('', 'の音', 'を使います。')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--openevv-probe', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    reference = openevv_phonemes(args.openevv_probe, list(ORDINARY))
    candidate = phonemes(args.candidate, list(ORDINARY))
    result = {'ordinary': scores(reference, candidate), 'ordinary_differences': []}
    for text, expected, actual in zip(ORDINARY, reference, candidate):
        if expected != actual:
            result['ordinary_differences'].append({'text': text, 'reference': expected,
                                                   'candidate': actual})
    if args.baseline:
        baseline = phonemes(args.baseline, list(ORDINARY))
        result['baseline_vs_openevv'] = scores(reference, baseline)
    focus_text = [prefix + form + suffix for prefix, form, suffix in FOCUS]
    actual = phonemes(args.candidate, focus_text)
    # OpenEVV's capital Windows is the requested plural target for every
    # case. For Window, remove the final /zu/ of that stem + suffix reading.
    expected = []
    for prefix, form, suffix in FOCUS:
        target = openevv_phonemes(args.openevv_probe, [prefix + 'Windows' + suffix])[0]
        if len(form) == 6:
            target, changed = re.subn(r'\.0zu', '', target, count=1)
            if changed != 1:
                raise ValueError('Reference plural suffix was not recognized')
        expected.append(target)
    result['requested_family'] = scores(expected, actual)
    result['family_differences'] = [
        {'text': text, 'target': want, 'candidate': have}
        for text, want, have in zip(focus_text, expected, actual) if want != have
    ]
    if args.report:
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
