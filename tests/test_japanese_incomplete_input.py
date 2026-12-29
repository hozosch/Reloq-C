"""Partial readings must not affect later Japanese utterances."""
import argparse
from pathlib import Path

from test_japanese_width_integration import EciIndex, PROCESS_TAGS, engine, extract, render
from test_eci_decimal_ranges import render_limited
from _reloq_eci_direct import SAMPLE_RATE


STEMS = (('扨置', 'く'), ('舐め尽く', 'す'))
HISTORY = tuple(word + suffix
                for word in ('打ちつづけ', '打ち付けれ', '打ち捨てれ', '打橋')
                for suffix in ('', 'の音です。', 'を使います。'))
BEFORE_COLLECTION = (
    '全速力 全選択 全部門 全都銀 全金 全銀連 全限月 全集 全面安 全項目 全駅 兪 '
    '八ツ山 八丁ノ湯 八丈支庁 八事'
).split()


def speak(core, *chunks):
    audio, marks = render(core, [EciIndex(1), *chunks, EciIndex(2)])
    assert marks == [(1, 0), (2, len(audio))], (chunks, len(audio), marks)
    return audio


def check_empty_lookahead(library):
    """A second length mark must not revive an earlier word candidate."""
    core = engine(library)
    try:
        core.set_parameter(PROCESS_TAGS, 1)
        core.set_parameter(SAMPLE_RATE, 3)

        def indexed(text):
            return render_limited(core, [EciIndex(1), text, EciIndex(2)], 3)

        for kana in ('い', 'か'):
            for read in (core._phonemes_for_probe, indexed):
                expected = read(kana + 'ー')
                if read(kana + 'ンー') == expected:
                    raise AssertionError('The previous nasal should be audible')
                for text in (kana + 'ー', kana + 'ーー', kana + 'ーー', kana + 'ー'):
                    if read(text) != expected:
                        raise AssertionError(('Stale Japanese phrase', text, read.__name__))
    finally:
        core.close()


def check_history(library):
    """Exercise both word banks without assuming the same pitch accents."""
    expected = None
    for history in ([], BEFORE_COLLECTION[-2:], BEFORE_COLLECTION, BEFORE_COLLECTION[::-1]):
        core = engine(library)
        try:
            core.set_parameter(PROCESS_TAGS, 1)
            for word in history:
                speak(core, word)
            audio = speak(core, '八代集')
            if expected is None:
                expected = audio
            assert audio and audio == expected == speak(core, '八代集'), history
            sound = extract(core._phonemes_for_probe('八代集'))
            assert 'da.' in sound and sound.endswith('SU]'), sound
        finally:
            core.close()
    core = engine(library)
    try:
        core.set_parameter(PROCESS_TAGS, 1)
        normal = speak(core, 'Windows')
        years = speak(core, '十年')
        spelled = speak(core, '`ts2 Windows `ts0')
        assert normal and years and spelled and spelled != normal
        # A silent stem can leave its closing speech tag unconsumed.
        # Single characters also get a pair of automatic spelling tags.
        for text in ('`ts2 扨置 `ts0', '`ts2 舐め尽く `ts0', '十', '百', '何'):
            speak(core, text)
            assert speak(core, 'Windows') == normal, text
            assert speak(core, '十年') == years, text
        # An intentionally open mode stays in force until the caller closes it.
        speak(core, '`ts2 扨置')
        ongoing = speak(core, 'Windows')
        assert ongoing and ongoing != normal and speak(core, 'Windows') == ongoing
        assert speak(core, '`ts0 Windows') == normal
        assert speak(core, '`ts2 Windows `ts0') == spelled
    finally:
        core.close()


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
    check_history(lib)
    check_empty_lookahead(lib)
    for stem, ending in STEMS:
        expected = check(lib, stem, ending, ())
        assert expected == check(lib, stem, ending, HISTORY)
    print('Japanese phrase history, spelling, incomplete stems, complete verbs and ECI marks passed')
