"""Korean Kannada retains both nasals without changing nearby English words."""
import argparse
from pathlib import Path
from _reloq_eci_direct import DirectEciEngine, EciIndex, NATIVE_SPEED, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render


def check(library, baseline):
    current = DirectEciEngine(library.resolve(), dialect=0xa0000, encoding="utf8", native_voice=True)
    old = None
    checks = 0
    try:
        if baseline:
            old = DirectEciEngine(baseline.resolve(), dialect=0xa0000, encoding="utf8", native_voice=True)
        target = phonemes(current, "칸나다")
        assert "an.na.da" in target and target != phonemes(current, "Canada"), target
        for word in ("Kannada", "kannada", "KANNADA", "Ｋａｎｎａｄａ"):
            for pattern in ("{}", "한국어 {} 언어", "{} (India)", "{}, Canada."):
                actual = phonemes(current, pattern.format(word))
                expected = phonemes(current, pattern.format("칸나다"))
                assert actual == expected, (word, pattern, actual, expected)
                checks += 1
        for text in ("Kannada어", "Kannada를 선택하세요.", "Kannada language"):
            actual = phonemes(current, text)
            assert "an.na.da" in actual, (text, actual)
            checks += 1
        if old:
            for word in ("Canada", "Canada (English)", "Canadian", "Kannadas",
                         "dinner", "tennis", "Windows", "Korea", "한국어 Canada 언어"):
                assert phonemes(current, word) == phonemes(old, word), word
                checks += 1
        for rate in (1, 3, 6):
            current.set_parameter(SAMPLE_RATE, rate)
            current.set_parameter(NATIVE_SPEED, 82)
            audio, end = render(current, ["Kannada", EciIndex(91)])
            assert audio and end == [(91, len(audio))]
            for cut in range(1, len("Kannada")):
                split, marks = render(current, ["Kannada"[:cut], EciIndex(2),
                                                 "Kannada"[cut:], EciIndex(91)])
                assert split == audio and [v for v, _ in marks] == [2, 91], (cut, rate, marks)
                checks += 1
    finally:
        if old:
            old.close()
        current.close()
    print(f"Korean Kannada: {checks} word, context, control and source-index comparisons passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    check(args.library, args.baseline)
