"""Measure Spanish or German speech onset and full generation on the direct ECI adapter.

Run with --library candidate.so [--reference baseline.so]. The first
callback measures engine delivery, excluding audio drivers and playback.
"""
import argparse
from contextlib import ExitStack
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'nvda'))
from test_eci_f0_tag import LONG_GERMAN, LONG_SPANISH
from _reloq_eci_direct import (DirectEciEngine, F0_CONTOUR, NATIVE_INFLECTION,
                               NATIVE_PITCH, NATIVE_SPEED, SAMPLE_RATE)


def measure(engine, text):
    first = None
    size = 0

    def capture(data):
        nonlocal first, size
        if first is None and data:
            first = perf_counter_ns()
        size += len(data)

    start = perf_counter_ns()
    complete = engine.speak([text], capture, lambda index: None)
    end = perf_counter_ns()
    if not complete or first is None:
        raise RuntimeError('No complete utterance')
    return (first - start) / 1e6, (end - start) / 1e6, size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--pairs', type=int, default=5)
    parser.add_argument('--speed', type=int, default=82)
    parser.add_argument('--pitch', type=int, default=65)
    parser.add_argument('--words', type=int, nargs='+', default=[4, 16, 40, 64, 96])
    parser.add_argument('--language', choices=('es', 'de'), default='es',
                        help='Language of the text and reader. German tests both Spanish contours.')
    args = parser.parse_args()
    if args.language == 'de':
        words, dialect, warmup = LONG_GERMAN, 0x40000, 'Die erste Seite.'
        contours = [('German', 0), ('Spanish-ES', 0x20000), ('Spanish-MX', 0x20001)]
    else:
        words, dialect, warmup = LONG_SPANISH, 0x20000, 'La primera página.'
        contours = [('Spanish', 0), ('German', 0x40000)]
    if args.pairs <= 0 or any(not 1 <= n <= len(words) for n in args.words):
        parser.error('Use positive pairs and a length within the selected sentence.')
    with ExitStack() as stack:
        engines = {}
        for label, path in [('reference', args.reference), ('candidate', args.library)]:
            if not path:
                continue
            for contour, code in contours:
                e = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8',
                                    native_voice=True)
                stack.callback(e.close)
                for k, v in ((SAMPLE_RATE, 3), (NATIVE_PITCH, args.pitch), (NATIVE_SPEED, args.speed),
                             (NATIVE_INFLECTION, 47), (F0_CONTOUR, code)):
                    e.set_parameter(k, v)
                engines[label, contour] = e
                measure(e, warmup)
        print('words version contour median_first_ms median_total_ms samples')
        for n in args.words:
            text = ' '.join(words[:n]) + '.'
            results = {key: [] for key in engines}
            for run in range(2 * args.pairs):
                for key in (reversed(engines) if run % 2 else engines):
                    results[key].append(measure(engines[key], text))
            sizes = {size for cases in results.values() for _, _, size in cases}
            if len(sizes) != 1:
                raise RuntimeError(f'Audio length mismatch for {n} words: {sizes}')
            for key, cases in results.items():
                first, total, size = map(median, zip(*cases))
                print(n, *key, f'{first:.3f}', f'{total:.3f}', int(size) // 2, flush=True)


if __name__ == '__main__':
    main()
