"""Incomplete Japanese stems must never replay a previous utterance."""
import argparse
from pathlib import Path

from test_japanese_width_integration import EciIndex, PROCESS_TAGS, engine, render


STEMS = (('扨置', 'く'), ('舐め尽く', 'す'))
HISTORY = tuple(word + suffix
                for word in ('打ちつづけ', '打ち付けれ', '打ち捨てれ', '打橋')
                for suffix in ('', 'の音です。', 'を使います。'))


def speak(core, *chunks):
    audio, marks = render(core, [EciIndex(1), *chunks, EciIndex(2)])
    assert marks == [(1, 0), (2, len(audio))], (chunks, len(audio), marks)
    return audio


def check(library, stem, ending, history):
    core = engine(library)
    try:
        core.set_parameter(PROCESS_TAGS, 1)
        for word in history:
            assert speak(core, word), word
        audio = speak(core, stem)
        assert not audio, (stem, len(history), len(audio))
        complete = speak(core, stem + ending)
        assert complete and complete == speak(core, stem, ending)
        sentence = speak(core, '学校。')
        assert sentence and sentence == speak(core, '学校。' + stem)
        assert sentence == speak(core, stem + '。学校。')
        assert not speak(core, stem)
        assert speak(core, stem + ending) == complete
        return complete
    finally:
        core.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    lib = parser.parse_args().library
    for stem, ending in STEMS:
        expected = check(lib, stem, ending, ())
        assert expected == check(lib, stem, ending, HISTORY)
    print('Japanese incomplete stems, complete verbs, surrounding sentences and ECI marks passed')
