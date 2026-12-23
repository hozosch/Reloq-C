"""Bound Japanese digit groups and preserve Korean slash-separated numbers."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import re

from test_eci_decimal_ranges import (DirectEciEngine, EciIndex, NATIVE_SPEED,
                                     NUMBER_READING, PROCESS_TAGS, SAMPLE_RATE,
                                     SAMPLE_RATES, render_limited)
from test_eci_german_clock_native import phonemes

JAPANESE = (
    ("0 32767 32768 65535 ", "65536 1234567890"),
    ("65536 ", "1234567890"),
    ("65536", "1234567890"),
)
KOREAN = (
    ("1", "2/3."),
    ("1", "1/2."),
    ("1", "2/3 4/5."),
    ("1/2/3", "1/2/3."),
    ("29/02/2024", "12/24/1999."),
    ("12/24/1999", "12/24/1999."),
    ("2024", "12/24/1999."),
    ("1", "2024/01/01."),
)
KOREAN_CONTROLS = (
    ("2024/01/01 ", "2024/02/01."),
    ("1/2/3. ", "1/2/3."),
    ("12/24/", "1999."),
    ("1 ", "234."),
    ("가 ", "2/3."),
)


def words(core, text):
    return re.findall(r"`\[([^\]]+)\]", phonemes(core, text))


def speak(core, left, right, rate):
    parts = [EciIndex(1), left, EciIndex(2), right, EciIndex(3)]
    audio, marks = render_limited(core, parts, rate)
    if (not any(audio) or [i for i, _ in marks] != [1, 2, 3]
            or marks[0][1] or not 0 < marks[1][1] <= len(audio)
            or marks[-1][1] != len(audio)):
        raise AssertionError((left, right, rate, len(audio), marks))
    return audio, marks


def japanese(old, new, rate):
    checked = 0
    for left, right in JAPANESE:
        # Never render the broken punctuated case on the baseline. Its
        # unterminated reading supplies the expected phones for each group.
        expected = words(old, left + right)
        if not expected or len(expected) > 64:
            raise AssertionError(("Japanese reference", left, right, len(expected)))
        for ending in (".", ",", "。"):
            actual = words(new, left + right + ending)
            if actual != expected:
                raise AssertionError((left, right, ending, len(expected), len(actual)))
            audio, _ = speak(new, left, right + ending, rate)
            if len(audio) > 20 * SAMPLE_RATES[rate] * 2:
                raise AssertionError(("Repeated number", left, right, ending, len(audio)))
            checked += 1
    return checked


def korean(old, new, rate):
    for left, right in KOREAN:
        # A second space avoided the faulty mixed-number branch in 2.7.0.
        # Compare PCM and source marks as well as the full phone sequence.
        baseline_right = " " + right.replace(" ", "  ")
        reference = words(old, left + " " + baseline_right)
        if not reference or words(new, left + " " + right) != reference:
            raise AssertionError(("Korean phones", left, right))
        if speak(old, left + " ", baseline_right, rate) != speak(new, left + " ", right, rate):
            raise AssertionError(("Korean speech", left, right, rate))
    for left, right in KOREAN_CONTROLS:
        if speak(old, left, right, rate) != speak(new, left, right, rate):
            raise AssertionError(("Korean control", left, right, rate))
    return len(KOREAN) + len(KOREAN_CONTROLS)


def check(release, candidate):
    if release.samefile(candidate):
        raise ValueError("Supply two different ECI builds")
    for dialect, test in ((0x80000, japanese), (0xA0000, korean)):
        count = 0
        with ExitStack() as stack:
            engines = []
            for library in (release, candidate):
                core = DirectEciEngine(library.resolve(), dialect=dialect,
                                       encoding="utf8", native_voice=True)
                stack.callback(core.close)
                engines.append(core)
                core.set_parameter(PROCESS_TAGS, 1)
                core.set_parameter(NATIVE_SPEED, 95)
            for rate in (1, 6):
                for mode in range(3):
                    for core in engines:
                        core.set_parameter(SAMPLE_RATE, rate)
                        core.set_parameter(NUMBER_READING, mode)
                    count += test(*engines, rate)
        print(f"{test.__name__}: {count} indexed number checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    args = parser.parse_args()
    check(args.release, args.candidate)
