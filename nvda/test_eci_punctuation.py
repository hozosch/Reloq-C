"""Opt-in punctuation selection on speech, phonemes and original ECI indices."""
import argparse
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, EciIndex, EciText, PUNCTUATION,
    PUNCTUATION_BASE, PUNCTUATION_LIMIT, PROCESS_TAGS, REPEAT_COUNTS, READ_EMOJI,
    PAUSE_PERIOD, PAUSE_MODE, SAMPLE_RATE, NATIVE_SPEED)
from _reloq_languages import LANGUAGES
from test_eci_german_clock_native import render


def check(e, dialect):
    def setting(mode, marks=""):
        if mode == 5:
            for i, value in enumerate([*map(ord, marks), 0][:PUNCTUATION_LIMIT]):
                e.set_parameter(PUNCTUATION_BASE + i, value)
        e.set_parameter(PUNCTUATION, mode)
    def audio(text):
        return render(e, [text])[0]

    assert e.get_parameter(PUNCTUATION) == e.get_parameter(PUNCTUATION_BASE) == 0
    original = audio("Test @ Test! Test, Test.")
    spelled = EciText("!?", character_mode=True)
    keyboard = audio(spelled)
    emoji = audio("Test 😀 Test")
    keycap = audio("Test #️⃣ Test")
    assert original and keyboard
    for level in range(1, 6):
        setting(level, "!?")
        assert audio(spelled) == keyboard, (dialect, level, "spelling")
        assert audio("Test 😀 Test") == emoji, (dialect, level, "emoji")
        assert audio("Test #️⃣ Test") == keycap, (dialect, level, "keycap")
    checks = 15

    def native(mark, prefix="Test ", suffix=" Test", boundary=True):
        # The reference is the engine's own character command in this dialect,
        # with punctuation handling off, including its original pronunciation.
        setting(0)
        trail = mark if boundary and mark in ".,:;?!()-—…？、。" else ""
        if mark in "？、。" and dialect in (0x60000, 0x60001, 0x80000, 0xa0000):
            # These analyzers consume the wide form as a boundary even
            # during spelling. Check the existing local labels instead.
            labels = {6: ("全角 问号", "顿号", "表意文字的句号"),
                      8: ("全角 疑問符", "読点", "句点"),
                      10: ("전각 물음표", "모점", "고리점")}
            label = labels[dialect >> 16]["？、。".index(mark)]
            return audio(prefix + " " + label + " " + trail + suffix)
        trail = {"？": "?", "、": ",", "。": "."}.get(trail, trail)
        return render(e, [prefix, EciText(mark, character_mode=True), trail + suffix])[0]

    for mark, first in (("@", 2), ("(", 3), ("!", 4), ("…", 4), ("？", 4)):
        text = f"Test {mark} Test"
        expected = native(mark)
        samples = []
        for level in range(1, 5):
            setting(level)
            samples.append(audio(text))
        assert samples[-1] == expected, (hex(dialect), mark, "native reading")
        assert samples[0] and samples[0] != samples[-1], (hex(dialect), mark, "levels")
        for level, sample in enumerate(samples, 1):
            assert sample == samples[-1 if level >= first else 0], (dialect, level, mark)
        setting(5, "a" + mark + mark)
        assert audio(text) == samples[-1]
        setting(5, "a")
        assert audio(text) == samples[0], (dialect, mark, "shorter custom list")
        checks += 7
    for mark in r"""#$%&+<=>.,:;?-_[]()'/\*"^|{}~`„“—€、。""":
        expected = native(mark)
        for level in (4, 5):
            setting(level, mark)
            assert audio(f"Test {mark} Test") == expected, (hex(dialect), mark, level, "character")
            checks += 1
    repeated = native("!", "Test 3 ")
    e.set_parameter(REPEAT_COUNTS, 1)
    setting(5, "!")
    assert audio("Test !!! Test") == repeated, (hex(dialect), "repeat")
    e.set_parameter(REPEAT_COUNTS, 0)
    checks += 1
    setting(5, "!?…")
    pcm, marks = render(e, [EciIndex(1), "Test ", EciIndex(2), "…", EciIndex(3), " Test", EciIndex(4)])
    assert pcm and [i for i, _ in marks] == [1, 2, 3, 4], (dialect, marks)
    assert [n for _, n in marks] == sorted(n for _, n in marks), (dialect, marks)
    assert audio("Test … Test") == pcm, (dialect, "fragmented")
    setting(0)
    assert audio("Test @ Test! Test, Test.") == original
    checks += 4
    if dialect in (0x10000, 0x40000):
        for text in ("3,14", "3.14", "10:45", "don't", "Test, Test?", "Test! Test."):
            setting(0)
            before = audio(text)
            setting(1)
            assert audio(text) == before, (dialect, text)
            checks += 1
        for mark in ".,:":
            expected = native(mark, "3", "14", boundary=False)
            setting(4)
            assert audio("3" + mark + "14") == expected, (hex(dialect), mark, "once")
            checks += 1
        setting(5, "!?")
        assert audio("Test @ Test") == audio("Test Test")
        e.set_parameter(READ_EMOJI, 0)
        assert audio("Test 😀 Test") == audio("Test Test")
        e.set_parameter(PROCESS_TAGS, 1)
        setting(0)
        text = "Test `p120 Test"
        baseline = audio(text)
        setting(4)
        assert audio(text) == baseline
        assert e._phonemes_for_probe("Test ! Test") != e._phonemes_for_probe("Test Test")
        checks += 4
    # Check actual PCM durations. At normal speed and 16 kHz, one
    # millisecond of silence occupies exactly 32 bytes of mono PCM.
    e.set_parameter(PAUSE_MODE, 3)
    e.set_parameter(SAMPLE_RATE, 3)
    e.set_parameter(NATIVE_SPEED, 50)
    for i in range(10):
        e.set_parameter(PAUSE_PERIOD + i, 0)
    prefix, suffix = {6: ("北京", "上海"), 8: ("東京", "大阪"),
                      10: ("서울", "부산"), 18: ("γειά", " σου")}.get(
                          dialect >> 16, ("Hallo", " Weiter"))
    for level in (4, 5):
        setting(level, ".,")
        for mark, index, tail in ((".", 0, ""), (".", 0, suffix), (",", 4, suffix)):
            text = prefix + mark + tail
            original = audio(text)
            e.set_parameter(PAUSE_PERIOD + index, 370)
            timed = audio(text)
            assert len(timed) - len(original) == 370 * 32, (hex(dialect), level, text)
            if not tail:
                assert timed == original + bytes(370 * 32), (hex(dialect), "pause after name")
            e.set_parameter(PAUSE_PERIOD + index, 0)
            checks += 1
    if dialect in (0x40000, 0x10000, 0x10001):
        phrase = "eins, zwei. drei! vier? fünf: sechs; sieben (acht) neun — zehn"
        for level in (1, 4, 5):
            setting(level, ".!,)—")
            base = audio(phrase)
            for i, ms in enumerate((521, 153, 87, 169, 231, 207, 123, 487, 330, 42)):
                e.set_parameter(PAUSE_PERIOD + i, ms)
                timed = audio(phrase)
                assert len(timed) - len(base) == ms * 32, (
                    hex(dialect), level, i, ms, (len(timed) - len(base)) / 32)
                e.set_parameter(PAUSE_PERIOD + i, 0)
                checks += 1
        for level in (4, 5):
            setting(level, ".")
            original = audio("3.14")
            e.set_parameter(PAUSE_PERIOD, 370)
            assert audio("3.14") == original, (hex(dialect), level, "decimal point")
            e.set_parameter(PAUSE_PERIOD, 0)
            checks += 1
    if dialect in (0x60000, 0x60001, 0x80000, 0xa0000):
        for mark, index in (("。", 0), ("、", 4), ("？", 3)):
            text = ("서울" + mark + "부산" if dialect == 0xa0000 else "東京" + mark + "大阪")
            setting(4)
            base = audio(text)
            e.set_parameter(PAUSE_PERIOD + index, 450)
            assert len(audio(text)) - len(base) == 450 * 32, (hex(dialect), mark, "one break")
            e.set_parameter(PAUSE_PERIOD + index, 0)
            checks += 1
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    library = parser.parse_args().library.resolve()
    dialects = sorted({lang.id for lang in LANGUAGES.values()} | {0x60001})
    count = 0
    for dialect in dialects:
        engine = DirectEciEngine(library, dialect=dialect, encoding="utf8", native_voice=True)
        try:
            count += check(engine, dialect)
        finally:
            engine.close()
    print(f"Punctuation: {count} checks in {len(dialects)} dialects")


if __name__ == "__main__":
    main()
