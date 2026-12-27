"""Check productive noun readings through the Japanese ECI interface."""
import argparse
from pathlib import Path

from test_japanese_areas import SAMPLE_RATE, speech, voices

RESTORE = (
    '注射器', '変換器', '管理者', '申請者', '視聴率', '参加費', '坂出港', '取引所',
    'お米', 'お水', 'お肉', 'お薬', 'お米が', '接着剤があります。', '安定剤があります。',
    'ご指導', 'お名前', 'お電話', 'お言いつけ', 'お言い付け', 'お触れ書き',
    'お茶碗', 'お茶碗がある。', '各会場', '現会長', '未公開', '諸外国', '主原料',
    '上限値', '先進国', '専門店', '給料日', '理解力', '組合員', '予備室', '研究社',
    '鉄道橋', '浦安橋', '道路橋', '風邪薬', '参考人', '宇宙人', '申立人', '介添人',
    '皇太子家', '警備員', '申立人です。', '風邪薬を', '鉄道橋がある。',
    '質問者です。', '利用者の名前を入力します。', '表示をお読みください。', 'お言い付けを守る。',
    '免許証', '保険証', '学生証', '投票箱', '貯金箱', '化合物', '国産物', '郵便物',
    '作業着', '食事時', '検索中', '身体中', '本年中', '明日頃', '明後日頃', '翌朝頃',
    '入魂式', '前頭部', '上座部', '出入庫', '来年末', '社会学', '人類学',
    'この内容物の', 'この前頭部の', 'この先月末の', '明後日頃です。',
    'この投票箱の', 'この貯金箱の', 'どの投票箱の', 'どの事務室の', 'その検索中の',
    '投票箱を確認します。', '免許証を見せてください。', '入力中の文字を読み上げます。',
)
PRESERVE = (
    '洋食器', '吹奏楽器', '言い付ける', '土俵下', '措置費の', '拠出量を', '寄与度が',
    '最高値', '攻玉社', '小間物店', '与那国', '御内室', '各契約', '春物語',
    'お側が', 'お茶', 'お金', 'お助け', '小鳥遊', '月見里', '所', '器', '物', '港', '著書', 'ご用件',
    'この先', 'この前', 'この内入額の', '動力学', '当日着', '前身頃',
    '明日', '明後日', '身体', '前頭', '上座', '入魂', '出入', '機械油',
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
