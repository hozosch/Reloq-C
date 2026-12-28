"""Compare speech and ECI source boundaries for the shared decimal rules."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nvda"), str(ROOT / "tools")]
from _reloq_eci_direct import (DirectEciEngine, EciIndex, NATIVE_SPEED, NUMBER_READING,
                               PROCESS_TAGS, SAMPLE_RATE, SAMPLE_RATES)
from compare_eci_builds import COMPARISON_LANGUAGES

# Keep real words around numbers and put indices inside some of the tokens.
COMMON = (
    ("1 01 007 010 ", "10 100 101 1001."),
    ("0 32767 ", "32768."),
    ("65535 ", "65536."),
    ("12345", "67890."),
    ("12:", "05 03:31 13:15."),
    ("29/02/", "2024."),
    ("12/24/", "1999."),
    ("-12.5 +1,01 ", "25% A1 3-4."),
    ("07 `p150 15 ", "`vs80 23 `vs50 58."),
)
FRENCH = (
    ("un, une, ", "un ami, une amie."),
    ("1, 21, ", "31 et 101."),
    ("Il est 13:15. ", "Le train part à 9 h 30."),
    ("À 01:05, ", "il reste une minute."),
    ("J’ai 1 euro ", "et 1 centime."),
)
ENGLISH = (
    ("On 02/29/2024 ", "at 1:05 PM."),
    ("January 1, ", "2001. February 29, 2024."),
    ("The pronunciation ", "of internationalization."),
)
CONTEXTS = {
    0x30000: FRENCH, 0x30001: FRENCH,
    0x10000: ENGLISH, 0x10001: ENGLISH,
    0x40000: (("Um 01:05 Uhr ", "und um 08:05:03 Uhr."),
              ("Am 1. Januar ", "2026 um 21:15 Uhr."),
              ("Zwischen 3,", "14 und 0,05."),
              ("0,00 bis 0,0", "7 und 0,003."),
              ("Temperatur: -17,4", "2 Grad."),
              ("1,10 € und 3,14", " Euro."),
              ("1,90 EUR und ", "1.234,56 Euro."),
              ("2,12 Europa ", "und 2,12 Euro."),
              ("Version 3.14 ", "und 3.04."),
              ("A 20,99 ", "B 20,999.")),
    0x60000: (("2026年12月21日", "13时28分。"),),
    0x60001: (("2026年12月21日", "13時28分。"),),
    0x80000: (("1本、3本、6本。", "3回、3階。"),),
    0xA0000: (("2026년 12월 21일 ", "오후 1시 5분."),),
}


def render_limited(core, parts, rate):
    """Stop runaway speech before buffering more than a minute of PCM."""
    pcm = bytearray()
    marks = []

    def audio(data):
        pcm.extend(data)
        if len(pcm) > 2 * SAMPLE_RATES[rate] * 60:
            core.cancel()

    if not core.speak(parts, audio, lambda i: marks.append((i, len(pcm)))):
        raise AssertionError(("Speech exceeded the test limit", parts, rate))
    return pcm, marks


def compare(release, candidate):
    if release.samefile(candidate):
        raise ValueError("Supply two different ECI builds")
    count = 0
    for language in COMPARISON_LANGUAGES:
        with ExitStack() as stack:
            engines = []
            for library in (release, candidate):
                core = DirectEciEngine(library.resolve(), dialect=language.id,
                                       encoding="utf8", native_voice=True)
                stack.callback(core.close)
                engines.append(core)
                core.set_parameter(PROCESS_TAGS, 1)
                core.set_parameter(NATIVE_SPEED, 95)
            if language.id == 0x40000:
                # The signed-number fixture speaks a plus sign. Supply the
                # requested short vowel to 2.7.0 only, as its community
                # dictionary did. The candidate must do this on its own.
                directory = Path(stack.enter_context(TemporaryDirectory()))
                (directory / "DEURoot.dic").write_bytes(b"plus\t`[.1plUs]\n")
                engines[0].set_dictionary_path(directory)
            for rate in (1, 6):
                for mode in range(3):
                    for core in engines:
                        core.set_parameter(SAMPLE_RATE, rate)
                        core.set_parameter(NUMBER_READING, mode)
                    for left, right in COMMON + CONTEXTS.get(language.id, ()):
                        parts = [EciIndex(1), left, EciIndex(2), right, EciIndex(3)]
                        # 2.7.0 spells its internal phonetic annotations in
                        # Catalan 3-4. Give only the reference the boundary
                        # it needs before the minus sign. Compare the entire
                        # waveform and all original indices as usual.
                        reference = parts
                        if language.id == 0x140000 and right == "25% A1 3-4.":
                            reference = [*parts]
                            reference[3] = "25% A1 3 -4."
                        a = render_limited(engines[0], reference, rate)
                        b = render_limited(engines[1], parts, rate)
                        audio, marks = a
                        if (not audio or [i for i, _ in marks] != [1, 2, 3]
                                or marks[0][1] or not 0 < marks[1][1] <= len(audio)
                                or marks[2][1] != len(audio) or a != b):
                            raise AssertionError((language.locale, rate, mode, left, right,
                                                  len(audio), marks, len(b[0]), b[1]))
                        count += 1
    print(f"{count} identical PCM and index comparisons across "
          f"{len(COMPARISON_LANGUAGES)} dialects in three number modes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    args = parser.parse_args()
    compare(args.release, args.candidate)
