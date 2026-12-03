"""A non-final say-all chunk must retain its original native final pause."""
import argparse
from pathlib import Path
import threading

from _reloq_eci_direct import EciIndex, EciText, PAUSE_MODE, SAMPLE_RATE
from _reloq_eci_transport import EciTextTransport
from _reloq_languages import GERMAN, LanguageEngine


class Player:
    def __init__(self): self.audio = bytearray()
    def feed(self, pcm, onDone=None):
        self.audio.extend(pcm)
        if onDone: onDone()
    def idle(self): pass
    def pause(self, value): pass
    def stop(self): pass
    def close(self): pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    args = parser.parse_args()
    player, done, errors = Player(), threading.Event(), []
    transport = EciTextTransport(lambda: LanguageEngine(args.library.resolve(), language=GERMAN.id),
        player, lambda _index: None, lambda _job: done.set(),
        lambda error: (errors.append(error), done.set()))
    def render(mode, preserve):
        done.clear(); player.audio.clear()
        transport.set_parameter(PAUSE_MODE, mode)
        transport.submit([EciText('Dies ist ein Satz.'), EciIndex(1)], preserve_final_pause=preserve)
        assert done.wait(20), 'speech timed out'
        if errors: raise errors[-1]
        return bytes(player.audio)
    try:
        for rate in (0, 1, 3, 6):
            transport.set_parameter(SAMPLE_RATE, rate)
            original = render(0, False)
            continuing = render(1, True)
            final = render(1, False)
            repeated = render(1, False)
            always = render(2, False)
            always_with_marker = render(2, True)
            assert original == continuing, (rate, 'a continuing sentence was shortened')
            assert original.startswith(final) and len(final) < len(original), (rate, 'final text was not shortened')
            assert final == repeated, (rate, 'the saved pause setting was not restored')
            assert always == always_with_marker, (rate, 'always-shorten mode changed')
    finally:
        assert transport.shutdown()
    print('Say-all final-pause policy: 24 native PCM comparisons passed')


if __name__ == '__main__': main()
