"""Listening-test fixtures for the 3.0 transition. No stored speech or reference phoneme data."""
import argparse
from contextlib import ExitStack
from pathlib import Path

from test_eci_decimal_ranges import (DirectEciEngine, EciIndex, NATIVE_SPEED,
                                     PROCESS_TAGS, SAMPLE_RATE, render_limited)
from test_eci_german_clock_native import phonemes

GERMAN = (
    ("Schieberegler für die ", "Leserichtung."),
    ("Das Gras wächst, ", "bis es hoch genug ist."),
    ("Die Braillezeile zeigt ", "„iPhone“ und „Windows“ an."),
    ("Die Aussprache des ", "Abkürzungswörterbuchs."),
    ("Fünfundachtzig, sechsundachtzig ", "und zweiundneunzig."),
    ("Heute um 08:05:03 Uhr ", "geht es weiter."),
    ("Der Bildschirmleser liest ", "den nächsten Absatz vor."),
    ("Satzende. ", "Komma, Doppelpunkt: Frage?"),
    ("Überprüfen Sie die ", "Sprachausgabeeinstellungen."),
    ("Ich wechsle die Sprache ", "und lese weiter."),
)
ENGLISH = (
    ("Windows 11 ", "is ready."),
    ("December 23, ", "24 and 25."),
    ("Boston, ", "MA 02108."),
    ("The updated record ", "is on the desk."),
    ("They helped record ", "the conversation."),
    ("It has 120 Cal. ", "per serving."),
    ("The first of May ", "is a Friday."),
    ("On 20 May ", "Be Ready for Rain."),
    ("20 May ", "2026 at noon."),
    ("On 20 March ", "we started testing."),
)
FRENCH = (
    ("Il y a un ", "livre sur la table."),
    ("Il y a 1 ", "livre sur la table."),
    ("Un ami, une amie, ", "un autre ami."),
    ("J’ai 1 euro ", "et 1 centime."),
    ("Le numéro 1 ", "est disponible."),
)
JAPANESE = (
    ("hello ", "と hello。"),
    ("NVDA ", "を使います。"),
    ("CyberAgent ", "と Liverpool。"),
    ("日本語の文章を", "続けて読みます。"),
    ("一人と二人、", "一本と三本。"),
)
REVIEWED = (
    ("Windows ", "と windows。"),
    ("Window ", "と hello。"),
    ("Tokyo ", "と Chicago。"),
)


def compare(release, candidate, development):
    if release.samefile(candidate):
        raise ValueError("Supply two different ECI builds")
    analyses = waveforms = 0
    for language, cases in ((0x40000, GERMAN), (0x10000, ENGLISH), (0x10001, ENGLISH),
                            (0x30000, FRENCH), (0x30001, FRENCH), (0x80000, JAPANESE)):
        with ExitStack() as stack:
            engines = []
            for library in (release, candidate):
                core = DirectEciEngine(library.resolve(), dialect=language, encoding="utf8", native_voice=True)
                stack.callback(core.close)
                engines.append(core)
                core.set_parameter(PROCESS_TAGS, 1)
            if language == 0x80000:
                # The older release speaks an extra vowel in Windows and
                # drops the first syllable in Chicago. Use approved kana.
                for word, kana in (("Window", "ウインドー"), ("Chicago", "シカゴ")):
                    if phonemes(engines[1], word) != phonemes(engines[1], kana):
                        raise AssertionError((word, kana))
                single = phonemes(engines[1], "Window")
                plural = phonemes(engines[1], "Windows")
                if plural != phonemes(engines[1], "windows") or not plural.startswith(single.split("]")[0]):
                    raise AssertionError(("Window", "Windows", single, plural))
                if development:
                    cases += REVIEWED
            for left, right in cases:
                text = left + right
                original, actual = [phonemes(core, text) for core in engines]
                if not original or original != actual:
                    raise AssertionError((hex(language), text, "phonemes", original, actual))
                analyses += 1
            for rate, speed in ((0, 95), (3, 95), (6, 160)):
                for core in engines:
                    core.set_parameter(SAMPLE_RATE, rate)
                    core.set_parameter(NATIVE_SPEED, speed)
                for left, right in cases:
                    parts = [EciIndex(1), left, EciIndex(2), right, EciIndex(3)]
                    original, actual = [render_limited(core, parts, rate) for core in engines]
                    audio, marks = original
                    # The Japanese analyzer can release indices together at
                    # the phrase boundary. Compare their exact sample positions.
                    if (not any(audio) or actual != original or [i for i, _ in marks] != [1, 2, 3]
                            or marks[0][1] != 0 or marks[-1][1] != len(audio)
                            or (language != 0x80000 and not 0 < marks[1][1] < len(audio))):
                        raise AssertionError((hex(language), left, right, rate, speed, len(audio),
                                              marks, len(actual[0]), actual[1]))
                    waveforms += 1
    print(f"Pronunciation compatibility: {analyses} analyses and {waveforms} indexed PCM comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--development", action="store_true", help="reference already has the approved Latin readings")
    args = parser.parse_args()
    compare(args.release, args.candidate, args.development)
