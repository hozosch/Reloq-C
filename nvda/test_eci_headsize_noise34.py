"""Check the stronger noise reference without changing other language models."""
import argparse
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, GENDER, HEAD_SIZE,
    NATIVE_INFLECTION, NATIVE_SPEED, NATIVE_VOLUME, PROCESS_TAGS, SAMPLE_RATE,
    SAMPLE_RATES)
from test_eci_headsize_noise33 import delta, render, volume


def engine(path, dialect):
    e = DirectEciEngine(path.resolve(), dialect=dialect, encoding='utf8', native_voice=True)
    for key, value in ((NATIVE_SPEED, 55), (NATIVE_VOLUME, 30),
                       (NATIVE_INFLECTION, 0), (PROCESS_TAGS, 1)):
        e.set_parameter(key, value)
    return e


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('library', 'previous', 'dev30'):
        p.add_argument('--' + arg, type=Path, required=True)
    args = p.parse_args()
    paths = (args.previous, args.library, args.dev30)
    english = [engine(path, 0x10000) for path in paths]
    checks = 0
    try:
        for rate in (1, 3, 6):
            hz = SAMPLE_RATES[rate]
            for e in english:
                e.set_parameter(SAMPLE_RATE, rate)
                e.set_parameter(GENDER, 0)
            for phone in ('s', 't'):
                signals = {}
                for head in (30, 31):
                    for e in english:
                        e.set_parameter(HEAD_SIZE, head)
                    signals[head] = [render(e, '`vf0 `[.1' + phone + 'A]') for e in english]
                length = int(hz * (.075 if phone == 's' else .018))
                diff = [delta(volume(signals[30][i], 0, length),
                              volume(signals[31][i], 0, length)) for i in range(3)]
                assert abs(diff[1] - diff[2]) + .7 < abs(diff[0] - diff[2]), (hz, phone, diff)
                checks += 1
    finally:
        for e in english:
            e.close()
    # Finnish's native five-band s and t contours are different. The
    # generic two-band approximation must not make that transition worse.
    finnish = [engine(path, 0x90000) for path in paths[:2]]
    try:
        for rate in (1, 3, 2, 4, 5, 6):
            for gender, heads in ((0, (25, 26, 27, 28, 29, 30, 31)),
                                  (1, (35, 36, 37, 38, 39, 40, 41))):
                for e in finnish:
                    e.set_parameter(SAMPLE_RATE, rate)
                    e.set_parameter(GENDER, gender)
                for head in heads:
                    for e in finnish:
                        e.set_parameter(HEAD_SIZE, head)
                    for text in ('`vf0 `[.1sA]', '`vf0 `[.1tA]', 'Siiri seisoo sisällä.'):
                        old, new = (render(e, text) for e in finnish)
                        assert old == new, (SAMPLE_RATES[rate], gender, head, text)
                        checks += 1
    finally:
        for e in finnish:
            e.close()
    print(f'Head-size frication: {checks} English reference and Finnish continuity checks')


if __name__ == '__main__':
    main()
