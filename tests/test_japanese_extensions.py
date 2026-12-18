"""Verify text previously lost at the CP932 boundary through the public ECI."""
import argparse
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from audit_japanese_native_sources import records
from generate_japanese_extensions import extensions
from test_japanese_width_integration import EciIndex, PROCESS_TAGS, engine, extract, render


def extension_words():
    characters = set(extensions()) | {'￠', '￡'}
    return sorted({word for word, _ in records() if not characters.isdisjoint(word)})


def check(previous, candidate):
    old, new = engine(previous), engine(candidate)
    try:
        for c in (old, new):
            c.set_parameter(PROCESS_TAGS, 1)
        single = compound = 0
        for word in extension_words():
            parts = [EciIndex(1), word, EciIndex(2)]
            first, last = [render(c, parts) for c in (old, new)]
            pcm, marks = last
            if not pcm or not any(pcm) or marks != [(1, 0), (2, len(pcm))] or first == last:
                raise AssertionError((word, first[1], marks))
            if len(word) == 1:
                if first[0]:
                    raise AssertionError(f'Unexpected prior speech for {word}')
                single += 1
            else:
                compound += 1
            if not extract(new._phonemes_for_probe(word)):
                raise AssertionError(word)
        if (single, compound) != (283, 45):
            raise AssertionError((single, compound))
        for word, reading in (('髙山', 'タカヤマ'), ('山﨑', 'ヤマサキ'),
                              ('塚崎', 'ツカザキ'), ('￠', 'セント'), ('￡', 'パウンド')):
            def sounds(text):
                return re.sub(r'\.[0-9]', '.', extract(new._phonemes_for_probe(text)))
            if sounds(word) != sounds(reading):
                raise AssertionError((word, sounds(word), sounds(reading)))
        for text in ('高山', '山崎', '日本語', '学校﨨です。', '学校☃です。'):
            chunks = [EciIndex(1), text, EciIndex(2)]
            if render(old, chunks) != render(new, chunks):
                raise AssertionError(text)
        print(f'{single} isolated inputs restored, {compound} compound readings checked')
    finally:
        old.close()
        new.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    check(args.previous, args.candidate)
