"""Check productive noun readings through the Japanese ECI interface."""
import argparse
from pathlib import Path

from test_japanese_areas import SAMPLE_RATE, speech, voices

RESTORE = (
    '注射器', '変換器', '管理者', '申請者', '視聴率', '参加費', '坂出港', '取引所',
    'お米', 'お水', 'お肉', 'お薬', 'お米が', '接着剤があります。', '安定剤があります。',
    'ご指導', 'お名前', 'お電話', 'お言いつけ', 'お言い付け', 'お触れ書き',
    '質問者です。', '利用者の名前を入力します。', '表示をお読みください。', 'お言い付けを守る。',
)
PRESERVE = (
    '洋食器', '吹奏楽器', '言い付ける', '土俵下', '措置費の', '拠出量を', '寄与度が',
    'お側が', 'お茶', 'お金', 'お助け', '小鳥遊', '月見里', '所', '器', '物', '港', '著書', 'ご用件',
)


def check(release, previous, trial):
    with voices(release, previous, trial) as (reference, before, current):
        for rate in (1, 3, 6):
            for core in (reference, before, current):
                core.set_parameter(SAMPLE_RATE, rate)
            for word in RESTORE:
                expected = speech(reference, word)
                assert speech(before, word) != expected, word
                assert speech(current, word) == expected, word
            # Reuse the same handles after the compounds. A preceding
            # request must not affect a standalone noun or a proper name.
            for word in PRESERVE:
                assert speech(current, word) == speech(before, word), word
            print(f'Rate {rate}: {len(RESTORE)} restored, {len(PRESERVE)} unchanged '
                  'with identical plans, PCM and indices')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path, help='Linux x64 2.7.0 library')
    parser.add_argument('previous', type=Path, help='Trial at 2f998db with all supplements')
    parser.add_argument('trial', type=Path, help='Full trial with noun compounds')
    args = parser.parse_args()
    check(args.release, args.previous, args.trial)
