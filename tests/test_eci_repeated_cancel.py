"""Stop consecutive utterances at first audio and check the next complete one."""
import argparse
from pathlib import Path

from test_eci_decimal_ranges import (COMPARISON_LANGUAGES, DirectEciEngine,
                                     EciIndex, NATIVE_SPEED, SAMPLE_RATE, render_limited)
from compare_eci_builds import TEXTS


def check(library, rounds):
    total = 0
    for language in COMPARISON_LANGUAGES:
        core = DirectEciEngine(library.resolve(), dialect=language.id, encoding="utf8",
                               native_voice=True, buffer_samples=1100)
        try:
            core.set_parameter(NATIVE_SPEED, 75)
            core.set_parameter(SAMPLE_RATE, 1)
            text = TEXTS[language.id]
            parts = [EciIndex(1), text, EciIndex(2)]
            expected, marks = render_limited(core, parts, 1)
            if not any(expected) or marks != [(1, 0), (2, len(expected))]:
                raise AssertionError((language.locale, len(expected), marks))

            # Leave the same machine live through all the stops. Finishing
            # an utterance, changing voices or reopening it between attempts
            # can hide an accumulation of abandoned rule records.
            def first_block(data):
                if not initial:
                    initial.extend(data)
                    core.cancel()

            first = None
            for n in range(rounds):
                initial = bytearray()
                complete = core.speak([text], first_block, lambda index: None)
                if first is None:
                    first = bytes(initial)
                if complete or not initial or first != initial:
                    raise AssertionError((language.locale, n, complete, len(initial)))
                total += 1
            if render_limited(core, parts, 1) != (expected, marks):
                raise AssertionError((language.locale, 'speech or indices changed after stops'))
        finally:
            core.close()
    print(f'{total} first-audio cancellations and {len(COMPARISON_LANGUAGES)} '
          'exact PCM and index recoveries')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--rounds', type=int, default=160)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error('Supply a positive number of rounds')
    check(args.library, args.rounds)
