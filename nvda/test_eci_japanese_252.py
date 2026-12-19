"""Compare the issue 81 development core before and after the 2.5.2 merge.

Both libraries must include the Japanese long-record fix. The released
2.5.2 core is NOT a valid baseline for this test.
"""
import argparse
import multiprocessing
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from compare_japanese_native import compare_phones, indexed, voices
from _reloq_eci_direct import EciIndex, REPEAT_COUNTS, SAMPLE_RATE
from test_eci_german_clock_native import render

IGNORE_SSML = 0x1037
WORDS = (
    'カヤバ パル ボニータ ホーネン ナカボーテック ポシェット フクシマフーズ '
    'サイバーエージェント アチーヴ リヴァプール オーヴン カヤバ工業 カワチ薬品 '
    'ミロク情報サービス ミロク製作所 伊藤忠エネクス 東京エネシス '
    'windows Window Windows Hello he NVDA Chicago Netherlands Switzerland '
    'CyberAgent achieve Liverpool 髙山 山﨑 塚崎'
).split()


def corpus(previous, candidate, jobs):
    from audit_japanese_native_sources import records
    words = sorted({word for word, _ in records()})
    if len(words) != 128587:
        raise AssertionError(len(words))
    sample = random.Random(81).sample(words, 1200)
    texts = words + [word + tail for word in sample for tail in ('の音です。', 'を使います。')]
    with multiprocessing.Pool(jobs) as pool:
        results = pool.starmap(compare_phones, [
            (previous, candidate, texts[i::jobs]) for i in range(jobs)
        ])
    silent = sum(map(len, results))
    print(f'{len(words)} spellings and {len(texts)-len(words)} contexts, '
          f'{len(texts)-silent} matching traces and {silent} confirmed silent', flush=True)


def check_options(core):
    def sound(text, ssml, repeats):
        if core._dll.eciSetParam(core._handle, IGNORE_SSML, ssml) < 0:
            raise AssertionError('SSML option unavailable')
        core.set_parameter(REPEAT_COUNTS, repeats)
        pcm, marks = render(core, [EciIndex(1), text, EciIndex(2)])
        if not pcm or marks != [(1, 0), (2, len(pcm))]:
            raise AssertionError((text, len(pcm), marks))
        return pcm, marks

    cases = (
        ('Windowsの設定です。', 'Windowsの設定です。'),
        ('これはアチーヴを使います。', 'これはアチーヴを使います。'),
        ('日本語!!! 次です。', '日本語!!! 次です。'),
        ('😀😀', '2 😀'),
    )
    for source, expected in cases:
        plain = sound(expected, 0, 0)
        if sound('<speak>' + source + '</speak>', 1, 3) != plain:
            raise AssertionError(source)
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--all-words', action='store_true')
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    if args.previous.samefile(args.candidate):
        parser.error('Supply two different libraries')
    if args.all_words:
        corpus(args.previous, args.candidate, args.jobs)
    total = options = 0
    with voices(args.previous, args.candidate) as cores:
        for rate in range(7):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
            for word in WORDS:
                for chunks in ([word], [word, 'の音です。'], ['これは', word, 'を使います。']):
                    indexed(cores, chunks)
                    total += 1
        for rate in range(7):
            cores[1].set_parameter(SAMPLE_RATE, rate)
            options += check_options(cores[1])
    print(f'{total} matching indexed audio comparisons and {options} SSML/repeat checks')


if __name__ == '__main__':
    main()
