"""Fail one native ECI callback between two NVDA chunks on the same handle.

Run after ``make -C eci test``:
    python3 -B nvda/test_eci_transport_native_error.py

WavePlayer is emulated so this can run outside Windows/NVDA. Native ECI,
callback PCM, the persistent transport, error completion and FIFO are real.
"""

from __future__ import annotations

from pathlib import Path
import sys
import threading
import time

from _reloq_eci_direct import (DATA_ABORT, WAVEFORM_BUFFER, DirectEciEngine,
                                EciIndex, EciSynthesisError)
from _reloq_eci_transport import EciTextTransport


class RejectOneBuffer(DirectEciEngine):
    """Report one real ECI callback failure before audio reaches the player."""
    reject_next = False

    def _receive(self, handle, message, value, context):
        if self.reject_next and message == WAVEFORM_BUFFER and value:
            self.reject_next = False
            return DATA_ABORT
        return super()._receive(handle, message, value, context)


class Player:
    def __init__(self):
        self.condition = threading.Condition()
        self.buffers: list[bytes] = []
        self.callbacks = []
        self.stops = 0
        self.closed = False

    def feed(self, pcm, onDone=None):
        with self.condition:
            self.buffers.append(pcm)
            self.callbacks.append(onDone)
            self.condition.notify_all()

    def play_one(self):
        with self.condition:
            callback = self.callbacks.pop(0)
            self.condition.notify_all()
        callback()

    def idle(self):
        with self.condition:
            assert self.condition.wait_for(lambda: not self.callbacks, 2)

    def stop(self):
        with self.condition:
            self.stops += 1
            self.callbacks.clear()
            self.condition.notify_all()

    def pause(self, switch):
        pass

    def close(self):
        self.closed = True


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    path = (Path(sys.argv[1]) if len(sys.argv) == 2 else
            root / "eci/libreloq_eci.so")
    if len(sys.argv) > 2 or not path.is_file():
        raise SystemExit("expected native ECI library; run make -C eci test")
    path = path.resolve()
    player = Player()
    created = []
    events = []
    errors = []
    jobs = {}
    bytes_at_done = {}
    transport = None

    def engine_factory():
        engine = RejectOneBuffer(path, native_voice=True, encoding="utf8")
        created.append(engine)
        return engine

    def done(number):
        bytes_at_done[number] = sum(map(len, player.buffers))
        events.append(("done", number))
        if number == jobs["A"]:
            created[0].reject_next = True
            jobs["B"] = transport.submit(["Diese Ausgabe wird abgebrochen.", EciIndex(2)])
        elif number == jobs["B"]:
            jobs["C"] = transport.submit(["Google Chrome.", EciIndex(3)])

    transport = EciTextTransport(engine_factory, player,
                                 lambda value: events.append(("index", value)),
                                 done, errors.append, complete_on_error=True)
    try:
        jobs["A"] = transport.submit(["Mett.", EciIndex(1)])
        deadline = time.monotonic() + 8
        while not ("C" in jobs and ("done", jobs["C"]) in events):
            with player.condition:
                ready = player.condition.wait_for(
                    lambda: bool(player.callbacks), .02)
            if ready:
                player.play_one()
            assert time.monotonic() < deadline, (events, errors, jobs)
        assert len(created) == 1, "transport recreated the native ECI handle"
        assert len(errors) == 1 and isinstance(errors[0], EciSynthesisError)
        assert not created[0].reject_next
        # RELOQ_ECI_CALLBACK at RELOQ_ECI_STAGE_ACOUSTIC
        assert errors[0].status == -5 and errors[0].stage == 3, errors
        assert errors[0].utf8_offset == -1
        assert events == [("index", 1), ("done", jobs["A"]),
                          ("done", jobs["B"]),
                          ("index", 3), ("done", jobs["C"])], events
        assert bytes_at_done[jobs["A"]] > 0
        assert bytes_at_done[jobs["B"]] == bytes_at_done[jobs["A"]]
        assert bytes_at_done[jobs["C"]] > bytes_at_done[jobs["B"]]
        assert any(b"".join(player.buffers)[bytes_at_done[jobs["B"]]:])
        assert player.stops == 0, "a failed native sentence reset WavePlayer"
        print("Native ECI resumed on the same handle after rejecting audio from job B")
    finally:
        assert transport.shutdown()
        assert player.closed


if __name__ == "__main__":
    main()
