"""English dates, adjacent clocks and headline uses of the modal may (#107)."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from _reloq_eci_direct import (DICTIONARY, PUNCTUATION, PUNCTUATION_BASE,
                               DirectEciEngine, EciIndex)
from test_eci_german_clock_native import render


def check(library, dialect, dictionary=None):
    engine = DirectEciEngine(library, dialect=dialect, encoding="utf8", native_voice=True)

    def phones(text, disabled=False):
        engine.set_parameter(DICTIONARY, int(disabled))
        result = engine._phonemes_for_probe(text)
        assert result, (dialect, text)
        return result

    try:
        if dictionary:
            engine.set_dictionary_path(dictionary)
        headline = "iPhone 20 May Be Thinner With Bigger Battery and Redesigned MagSafe."
        for disabled in (False, True):
            for text in (headline, "Model 1 May Not Be Available", "Article 25 May Have Changed",
                         "Up to 15 May also have access", "Version 9 May Soon Get an Update",
                         "Model 20 May Be Tested on 12 May 2026."):
                ordinary = text.replace(" May ", " may ", 1)
                assert phones(text, disabled) == phones(ordinary, disabled), (dialect, text)
            assert phones(headline, disabled) == phones(headline.replace("20 May", "twenty may"), disabled)
            for text in ("20 May", "20 May 2026", "20 May Meeting", "20 May Before Lunch",
                         "On 20 May Be Ready", "By 20 May Have Everything Ready",
                         "20 May\nBe Ready", "20 May Believe", "20 May Supporters"):
                assert phones(text, disabled) != phones(text.replace("May", "may"), disabled), text

            def title(word):
                left, right = headline.split("May")
                return render(engine, [EciIndex(1), left, EciIndex(2), word,
                                       EciIndex(3), right, EciIndex(4)])

            pcm, indices = title("May")
            assert any(pcm) and (pcm, indices) == title("may")
            assert [i for i, _ in indices] == [1, 2, 3, 4]
            assert 0 < indices[1][1] < indices[2][1] < len(pcm)

        # Keep the expanded month and ordinal on the left. The right side
        # must sound like an ordinary clock, even for a fully spelled month
        # (which triggers day recognition with either dictionary setting).
        date = phones("December 23,").partition(",")[0]
        assert date != phones("Dec 23,", True).partition(",")[0]
        clocks = ("3:58 AM GMT+3:30", "3:58 AM GMT+3:30.", "03:05", "3:00 pm",
                  "1:15 PM", "12:30", "23:59", "3:58:43", "8 PM", "3 p.m.", "11 am")
        for clock in clocks:
            expected = phones("Dec 23, " + clock, True).partition(",")[2]
            assert expected and expected == phones("Time, " + clock, True).partition(",")[2]
            for prefix in ("Dec 23, ", "Dec 23,  ", "December 23, "):
                text = prefix + clock
                actual = phones(text)
                assert actual == date + "," + expected, (hex(dialect), text, actual, expected)

            # No intervening space was already handled as a clock.
            def speech(gap):
                return render(engine, [EciIndex(1), "Dec 23," + gap + clock, EciIndex(3)])

            audio, marks = speech(" ")
            assert audio and (audio, marks) == speech(""), (dialect, clock)
            split, indices = render(engine, [EciIndex(1), "Dec 23,", EciIndex(2),
                                             " " + clock, EciIndex(3)])
            assert audio == split and [i for i, _ in indices] == [1, 2, 3]
            assert 0 < indices[1][1] < len(audio)

        # A following day can still be an ordinal. Avoid matching the
        # beginning of a longer word as an AM/PM designator.
        for suffix in ("24 and 25", "3 amendments", "3: notes", "3:1995"):
            text = "Dec 23, " + suffix
            assert phones(text).partition(",")[2] != phones(text, True).partition(",")[2], text
        text = "Dec 23, 3:58 PM, Nov 12"
        assert phones(text).rsplit(",", 1)[1] == phones("Dec 23, 3:58 PM, November 12").rsplit(",", 1)[1]
        assert phones(text).rsplit(",", 1)[1] != phones(text, True).rsplit(",", 1)[1]

        # A spoken colon can arrive as either an inline character reading
        # or a spelling command. Compare with the same punctuation setting
        # and a non-date prefix so the clock and its marks have an oracle.
        for level, symbols in ((1, ""), (2, ""), (3, ""), (4, ""), (5, ":"),
                               (5, ",:"), (5, "."), (5, ",")):
            for i, code in enumerate([*map(ord, symbols), 0]):
                engine.set_parameter(PUNCTUATION_BASE + i, code)
            engine.set_parameter(PUNCTUATION, level)
            assert phones(headline) == phones(headline.replace("May", "may"))
            prefix = phones("December 23,").partition(",")[0]
            for clock in ("3:58 AM GMT+3:30", "08:05", "12:30", "3 p.m."):
                text = "Dec 23, " + clock
                expected = phones("Time, " + clock, True).partition(",")[2]
                assert expected == phones(text, True).partition(",")[2]
                actual = phones(text)
                assert actual == prefix + "," + expected, (hex(dialect), level, symbols, text, actual)
            if level >= 4:
                text = "Dec 23, 3:58 AM GMT+3:30"
                audio, _ = render(engine, [text])
                split, indices = render(engine, ["Dec 23, ", EciIndex(2), "3:58 AM GMT+3:30"])
                assert audio == split and len(indices) == 1 and 0 < indices[0][1] < len(audio)
        print(f"{hex(dialect)}: {len(clocks)} clocks, modal may, punctuation, indices and date lists OK")
    finally:
        engine.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--addon", type=Path, help="Also test with the packaged dictionaries")
    args = parser.parse_args()
    for language in (0x10000, 0x10001):
        check(args.library.resolve(), language)
    if args.addon:
        with TemporaryDirectory() as tmp, ZipFile(args.addon) as package:
            root = Path(tmp)
            for name in package.namelist():
                path = Path(name)
                if path.parent.name == "communityDictionaries" and path.suffix == ".dic":
                    (root / path.name).write_bytes(package.read(name))
            assert (root / "ENUabbr.dic").is_file()
            check(args.library.resolve(), 0x10000, root)
            check(args.library.resolve(), 0x10001, root)
