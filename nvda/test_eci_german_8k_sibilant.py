"""Compare the corrected 8-kHz German s/z route with the pre-change engine."""
import argparse
from array import array
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, EciIndex, GENDER, HEAD_SIZE,
    NATIVE_SPEED, NATIVE_VOLUME, ORIGINAL_ACOUSTIC_CLOCK, PROCESS_TAGS, SAMPLE_RATE)

GERMAN = 0x40000
TEXTS = {
    0x10000: 'Sue sees six ships.', 0x10001: 'Sue sees six ships.',
    0x20000: 'Susana ve seis casas.', 0x20001: 'Susana ve seis casas.',
    0x30000: 'Six chats chassent.', 0x30001: 'Six chats chassent.',
    0x50000: 'Sei gatti cercano casa.', 0x70000: 'Seis casas e sorrisos.',
    0x90000: 'Siiri seisoo sisällä.', 0x60000: '四十三个学生学习。',
    0x60001: '四十三個學生學習。', 0x80000: '寿司を食べます。',
    0xa0000: '새소리가 들립니다.', 0x120000: 'Σήμερα σε έξι σπίτια.',
    0x130000: 'Siete casas y seis niños.',
}


def render(engine, text):
    chunks, indices = [], []
    assert engine.speak([text, EciIndex(7)], chunks.append, indices.append)
    data = b''.join(chunks)
    assert data and len(data) % 2 == 0 and indices == [7]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    paths = (args.baseline.resolve(), args.library.resolve())
    checks = 0
    engines = [DirectEciEngine(p, dialect=GERMAN, encoding='utf8', native_voice=True) for p in paths]
    try:
        for e in engines:
            e.set_parameter(NATIVE_SPEED, 55)
            e.set_parameter(NATIVE_VOLUME, 30)
            e.set_parameter(PROCESS_TAGS, 1)
        for code in (0, 1, 3):
            for gender in (0, 1):
                for head in (0, 10, 20, 29, 30, 31, 40, 50):
                    for clock in (0, 1):
                        for e in engines:
                            for key, value in ((SAMPLE_RATE, code), (GENDER, gender),
                                               (HEAD_SIZE, head), (ORIGINAL_ACOUSTIC_CLOCK, clock)):
                                e.set_parameter(key, value)
                        for text in ('Wasser.', 'Susi.', '`[.1sA]', '`[.1zA]'):
                            before, after = (render(e, text) for e in engines)
                            assert len(before) == len(after), (text, code, gender, head, clock, 'timing')
                            changed = code == 0 and gender == 0 and head <= 30
                            assert (before != after) == changed, (text, code, gender, head, clock, 'scope')
                            old_pcm, new_pcm = array('h', before), array('h', after)
                            old_peak, new_peak = max(map(abs, old_pcm)), max(map(abs, new_pcm))
                            # This low-volume test reveals increased peaks before the
                            # ordinary 16-bit output protection can hide them.
                            assert new_peak <= old_peak + 200, (text, code, gender, head, clock,
                                                               'new peak', old_peak, new_peak)
                            if changed and text == '`[.1sA]':
                                # Isolated, unvoiced initial /s/: before the fix the
                                # first 50 ms are silent; now the frication is present.
                                assert max(map(abs, old_pcm[:400])) == 0
                                assert max(map(abs, new_pcm[:400])) > 20
                            checks += 1
                        for text in ('Mama.', 'Schaf.', '`[.1fA]', '`[.1SA]'):
                            before, after = (render(e, text) for e in engines)
                            assert before == after, (text, code, gender, head, clock, 'unrelated phone')
                            checks += 1
    finally:
        for e in engines:
            e.close()
    # Original behaviour of every other supported language stays byte-exact.
    for language, text in TEXTS.items():
        engines = [DirectEciEngine(p, dialect=language, encoding='utf8', native_voice=True) for p in paths]
        try:
            for e in engines:
                e.set_parameter(NATIVE_SPEED, 55)
                e.set_parameter(NATIVE_VOLUME, 30)
            for code in (0, 1, 3):
                for gender, head in ((0, 0), (0, 30), (1, 20), (1, 40)):
                    for e in engines:
                        for key, value in ((SAMPLE_RATE, code), (GENDER, gender), (HEAD_SIZE, head)):
                            e.set_parameter(key, value)
                    assert render(engines[0], text) == render(engines[1], text), (hex(language), code, gender, head)
                    checks += 1
        finally:
            for e in engines:
                e.close()
    print(f'German 8-kHz s/z: {checks} scope, clock, timing and baseline checks')


if __name__ == '__main__':
    main()
