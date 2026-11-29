"""Check the low 8-kHz vowel resonance independently of frication."""
import argparse
from array import array
import math
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, GENDER, HEAD_SIZE,
    NATIVE_INFLECTION, NATIVE_SPEED, NATIVE_VOLUME, PROCESS_TAGS, SAMPLE_RATE)


def engine(path):
    e = DirectEciEngine(path.resolve(), dialect=0x40000, encoding='utf8', native_voice=True)
    for key, value in ((NATIVE_SPEED, 55), (NATIVE_VOLUME, 30),
                       (NATIVE_INFLECTION, 0), (PROCESS_TAGS, 1),
                       (SAMPLE_RATE, 0), (GENDER, 0)):
        e.set_parameter(key, value)
    return e


def render(e, head, phone):
    e.set_parameter(HEAD_SIZE, head)
    chunks = []
    assert e.speak(['`vf0 `[.1' + phone + ']'], chunks.append, lambda _: None)
    return b''.join(chunks)


def low_band(data):
    samples = array('h', data)[400:1424]
    n = 1024
    assert len(samples) == n
    window = [x * (.5 - .5 * math.cos(2 * math.pi * i / (n - 1)))
              for i, x in enumerate(samples)]
    energy = 0.0
    for k in range(math.ceil(220 * n / 8000), math.ceil(280 * n / 8000)):
        angle = -2 * math.pi * k / n
        step = complex(math.cos(angle), math.sin(angle))
        phase = 1 + 0j
        total = 0j
        for sample in window:
            total += sample * phase
            phase *= step
        energy += total.real * total.real + total.imag * total.imag
    return math.sqrt(energy)


def db(a, b):
    return 20 * math.log10(max(a, 1e-12) / max(b, 1e-12))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--previous', type=Path, required=True)
    p.add_argument('--baseline', type=Path, required=True)
    args = p.parse_args()
    old, candidate, baseline = (engine(path) for path in
                                (args.previous, args.library, args.baseline))
    try:
        for vowel in 'aeiou':
            old30 = render(old, 30, vowel)
            old31 = render(old, 31, vowel)
            new30 = render(candidate, 30, vowel)
            new31 = render(candidate, 31, vowel)
            assert old31 == new31, (vowel, 'upper endpoint')
            before = abs(db(low_band(old30), low_band(old31)))
            after = abs(db(low_band(new30), low_band(new31)))
            assert after < 2.0 and after + 3.0 < before, (vowel, before, after)
        # A 31/30 fix must also approach the 25 endpoint gradually.
        anchor = low_band(render(candidate, 31, 'a'))
        deltas = [db(low_band(render(candidate, head, 'a')), anchor)
                  for head in range(25, 32)]
        assert all(-0.5 <= b-a <= 2.5 for a,b in zip(deltas,deltas[1:])), deltas
        # The first unvoiced portion still uses the pre-smoothing 8-kHz
        # noise plan, including the short stop burst as well as s/sh/f.
        for head in (25, 26, 27, 28, 29, 30, 31):
            for phone in ('sA', 'SA', 'fA', 'tA'):
                old_pcm = render(baseline, head, phone)
                new_pcm = render(candidate, head, phone)
                stop = 288 if phone == 'tA' else 640
                assert old_pcm[:stop] == new_pcm[:stop], (head, phone, 'noise onset')
    finally:
        for e in (old, candidate, baseline):
            e.close()
    print('8-kHz low resonance: five vowels, seven transition points and 28 consonant onsets')


if __name__ == '__main__':
    main()
