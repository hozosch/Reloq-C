"""Issue 91. Check the native phoneme and indexed audio paths in both dialects."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from test_eci_quoted_abbreviations import EciIndex, PROCESS_TAGS, open_engine, render


EXAMPLES = (
    "UN Sec. Gen. Guterres warns {impunity is contagious} as his term nears its end.",
    "US states sue OpenAI, Anthropic and Google to stop {ultrahazardous} AI.",
    "Why is everyone sick? High rates of COVID, flu and a {mystery illness} have been reported.",
    "The {mystery illness}, they say, is gone.",
    "They say {it's contagious}.", "They say {it’s contagious}.",
    "He said {don't touch this} twice.", "I read {today’s news} yesterday.",
    "The {mystery illness} and Charles' car.",
    "The {mystery illness} and {other symptoms} are gone.",
)
CONTROLS = (
    "Charles' car", "charles' car", "Charles' book", "Charles's car",
    "Charles’ car", "Charles’s car", "It's Charles' car.", "That’s James’ car.",
    "They don't know Charles' address.", "'one' and Charles' car",
    "He said 'I saw Charles' car' yesterday.", "‘I like Charles’ car’",
    "Frances' bag", "frances’ bag", "Thomas' coat", "Chris' computer",
    "The boss' office", "The witness’ account", "The princess' crown",
    "'Tis Charles' car.", "In the '90s Chris' car was red.", "Give 'em Charles' book.",
    "The students' books", "the PM's passport", "illness' alone", "US' policy",
    "The 'files/test_illness' are here.", "https://example.org/PMs' test",
    "The 'question? Charles' car", "`ts2 'mystery illness' PMs' `ts0 done",
)


def check(library, previous, dialect):
    new = open_engine(library, dialect)
    old = open_engine(previous, dialect)
    count = 0

    def compare(source, expected):
        nonlocal count
        key = hex(dialect), source, expected
        assert new._phonemes_for_probe(source) == old._phonemes_for_probe(expected), ('phones', key)
        def marked(text):
            return [EciIndex(1), text, EciIndex(2), ' Next.', EciIndex(3)]
        pcm, marks = render(new, marked(source))
        assert pcm and [i for i, _ in marks] == [1, 2, 3], ('indices', key)
        assert (pcm, marks) == render(old, marked(expected)), ('audio', key)
        count += 1

    try:
        for engine in (new, old):
            engine.set_parameter(PROCESS_TAGS, 1)
        for left, right in (("'", "'"), ('‘', '’'), ('‚', '‘')):
            for text in EXAMPLES:
                opened = text.replace('{', left)
                compare(opened.replace('}', right), text.replace('{', '').replace('}', '') if "Charles'" in text else opened.replace('}', ''))
        for left, right in (("“", "”"), ("„", "“"), ("«", "»"), ("»", "«")):
            compare(left + "'impunity is contagious'" + right, left + "'impunity is contagious" + right)
        for apostrophe in ("'", "’"):
            for text in ("Government investigating breach appearing to expose royals and ex-PMs{} passports.",
                         "The CDs{} labels", "PMs{} passports"):
                compare(text.format(apostrophe), text.format(''))
        for text in CONTROLS:
            compare(text, text)
        for apostrophe in ("'", "’"):
            compare("Charles" + apostrophe + " car", "Charles's car")
        if dialect == 0x10000:
            with TemporaryDirectory() as temp:
                folder = Path(temp)
                (folder / 'ENUmain.dic').write_bytes(b"PMs'\t`[.1tEst]\n")
                for engine in (new, old):
                    engine.set_dictionary_path(folder)
                compare("PMs' passports", "PMs' passports")
    finally:
        new.close()
        old.close()
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--previous', type=Path, required=True)
    args = parser.parse_args()
    checks = sum(check(args.library, args.previous, lang) for lang in (0x10000, 0x10001))
    print(f'{checks} English quotation and possessive comparisons passed (phones, PCM, indices)')
