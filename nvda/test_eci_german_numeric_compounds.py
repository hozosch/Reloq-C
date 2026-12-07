"""The established German number onsets must also apply inside compounds."""
import argparse
from pathlib import Path

from _reloq_eci_direct import DirectEciEngine, EciIndex, GENDER, PROCESS_TAGS, SAMPLE_RATE, SAMPLE_RATES
from test_eci_german_clock_native import phonemes, render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    engine = DirectEciEngine(args.library.resolve(), dialect=0x40000, encoding='utf8', native_voice=True)
    baseline = (DirectEciEngine(args.baseline.resolve(), dialect=0x40000, encoding='utf8',
                                native_voice=True) if args.baseline else None)
    checks = 0
    try:
        engine.set_parameter(PROCESS_TAGS, 1)
        if baseline:
            baseline.set_parameter(PROCESS_TAGS, 1)
        for gender in (0, 1):
            engine.set_parameter(GENDER, gender)
            if baseline:
                baseline.set_parameter(GENDER, gender)
            for rate in SAMPLE_RATES:
                engine.set_parameter(SAMPLE_RATE, rate)
                if baseline:
                    baseline.set_parameter(SAMPLE_RATE, rate)
                for word in ('x64-Zweig', '64-Zweig', 'x62-Zweig', 'vierundsechzigzweig',
                             'zweiundvierzigzweig', 'x65-Zweig', 'x86-Zweig'):
                    p = phonemes(engine, word)
                    assert render(engine, [word, EciIndex(9)]) == render(engine, [p, EciIndex(9)]), (
                        gender, rate, word, p)
                    checks += 1
                if baseline:
                    for word in ('64', 'x64', 'x65-Zweig', 'x86-Zweig', 'vierund'):
                        assert render(engine, [word]) == render(baseline, [word]), (gender, rate, word)
                        checks += 1
                    assert render(engine, ['x64-Zweig']) != render(baseline, ['x64-Zweig'])
                    checks += 1
    finally:
        engine.close()
        if baseline:
            baseline.close()
    print(f'German numeric compounds: {checks} onset and unchanged-control comparisons')


if __name__ == '__main__':
    main()
