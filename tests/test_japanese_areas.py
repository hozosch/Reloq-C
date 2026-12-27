"""Check the optional area index through actual Japanese speech requests."""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from compare_japanese_readings import EciIndex, SAMPLE_RATE, reading, render, voices

# Check the final spoken sequence independently of pitch and grouping.
# Readings with different geographical contexts need not agree with 2.7.0.
ENDINGS = {
    '大阪府三島郡': 'ミシマグン', '新潟県三島郡': 'サントーグン',
    '奈良県三宅町': 'ミヤケチョー', '山口県むつみ村': 'ムツミソン',
    '茨城県八千代町': 'ヤチヨマチ', '兵庫県八千代町': 'ヤチヨチョー',
    '茨城県結城郡八千代町': 'ヤチヨマチ', '兵庫県多可郡八千代町': 'ヤチヨチョー',
    '高知県大正町': 'タイショーチョー', '富山県立山町': 'タテヤママチ',
    '京都市立小学校': 'キョートシリツショーガッコー', '愛知県警': 'アイチケンケー',
    '埼玉県立': 'サイタマケンリツ', '愛知県立': 'アイチケンリツ',
    '茨城県立': 'イバラキケンリツ', '茨城県': 'イバラキケン',
}
PRESERVE = ('三島郡', '東京都三島郡', '三宅町', '八千代町', '大正町', '大磯町', 'むつみ村',
            'つくば市', '姫路市', '豊中市', '宮城野区', '早良区', '月見里', '小鳥遊')
RESTORE = ('えりも町', '江戸崎町', '七山村', '一宇村', '新潟県三島郡', '奈良県三宅町', '小野田市')


def sounds(plan):
    assert plan
    return re.sub(r"\.[01]|[\[\]`' ]", '', plan)


def speech(core, text):
    plan = reading(core, text)
    audio, marks = render(core, [EciIndex(1), text, EciIndex(2)])
    assert plan and audio.strip(b'\0') and marks == [(1, 0), (2, len(audio))], text
    return plan, audio, marks


def check(release, previous, trial):
    with voices(release, previous, trial) as (reference, before, current):
        for rate in (1, 3, 6):
            for core in (reference, before, current):
                core.set_parameter(SAMPLE_RATE, rate)
            # Switch between regions and then request the bare names in
            # the same session. A previous region must have no effect.
            for word, kana in ENDINGS.items():
                actual = sounds(speech(current, word)[0])
                assert actual.endswith(sounds(reading(current, kana))), (word, kana, actual)
            for word in PRESERVE:
                assert speech(current, word) == speech(before, word), word
            for word in RESTORE:
                expected = speech(reference, word)
                assert speech(before, word) != expected, word
                assert speech(current, word) == expected, word
            print(f'Rate {rate}: {len(ENDINGS)} readings, {len(PRESERVE)} unchanged, '
                  f'{len(RESTORE)} restored with identical PCM and indices')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path, help='Linux x64 2.7.0 library')
    parser.add_argument('previous', type=Path, help='UniDic + Japan Post trial')
    parser.add_argument('trial', type=Path, help='Same sources plus e-Stat')
    args = parser.parse_args()
    check(args.release, args.previous, args.trial)
