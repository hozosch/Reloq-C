"""Ducking follows actual playback without delaying shortened-pause handoff."""
import threading

from _reloq_eci_direct import EciIndex, PAUSE_MODE
from _reloq_eci_transport import EciTextTransport
from test_eci_transport import Engine, Player, until


class DuckingPlayer(Player):
    def __init__(self):
        super().__init__()
        self.ducked = False
        self.idle_done = threading.Event()

    def feed(self, pcm, onDone=None):
        self.ducked = True
        super().feed(pcm, onDone)

    def idle(self):
        super().idle()
        self.ducked = False
        self.idle_done.set()

    def stop(self):
        super().stop()
        # NVDA's WavePlayer.stop() also clears its paused state.
        self.pause_state = False
        self.ducked = False

    def pause(self, switch):
        super().pause(switch)
        self.ducked = not switch

    def close(self):
        self.stop()
        super().close()


def tail_releases_ducking(mode):
    player, events, errors = DuckingPlayer(), [], []
    transport = EciTextTransport(Engine, player,
        lambda value: events.append(('index', value)),
        lambda value: events.append(('done', value)), errors.append)
    try:
        transport.set_parameter(PAUSE_MODE, mode)
        first = transport.submit(['A', EciIndex(1)])
        until(lambda: ('done', first) in events)
        assert player.wait_for_pcm(2) and player.ducked
        assert player.idle_calls == 0, 'handoff waited for the player'
        second = transport.submit(['B', EciIndex(2)])
        until(lambda: ('done', second) in events)
        assert player.wait_for_pcm(4)
        player.finish_next()
        player.finish_next()
        assert player.ducked and player.idle_calls == 0, 'first tail unducked queued speech'
        player.finish_next()
        player.finish_next()
        assert player.idle_done.wait(2), 'completed speech did not release ducking'
        assert not player.ducked and player.idle_calls == 1 and player.stops == 0
        assert events == [('index', 1), ('done', first), ('index', 2), ('done', second)]
        assert not errors
    finally:
        assert transport.shutdown()


def missing_callback_falls_back_to_drain():
    class LostFinal(DuckingPlayer):
        def feed(self, pcm, onDone=None):
            if pcm == b'A-b':
                self.ducked = True
                with self.cv:
                    self.pcm.append(pcm)
                    self.cv.notify_all()
                return
            super().feed(pcm, onDone)

    player, done, errors = LostFinal(), [], []
    transport = EciTextTransport(Engine, player, lambda value: None, done.append,
                                 errors.append, idle_fallback_slack=.03)
    try:
        transport.set_parameter(PAUSE_MODE, 1)
        job = transport.submit(['A', EciIndex(1)])
        until(lambda: job in done)
        assert player.wait_for_pcm(2) and player.ducked
        player.finish_next()
        assert player.idle_done.wait(2), 'lost callback left audio ducked'
        assert not player.ducked and player.stops == 0 and not errors
    finally:
        assert transport.shutdown()


def stale_callbacks_do_not_unduck_new_speech():
    player, done, errors = DuckingPlayer(), [], []
    transport = EciTextTransport(Engine, player, lambda value: None, done.append, errors.append)
    try:
        transport.set_parameter(PAUSE_MODE, 2)
        old = transport.submit(['A', EciIndex(1)])
        until(lambda: old in done)
        stale = list(player.callbacks)
        transport.cancel()
        fresh = transport.submit(['B', EciIndex(2)])
        until(lambda: fresh in done)
        assert player.wait_for_pcm(4) and player.ducked
        for callback in stale:
            callback()
        assert player.idle_calls == 0 and player.ducked
        player.finish_next()
        player.finish_next()
        assert player.idle_done.wait(2) and not player.ducked
        assert player.stops == 1 and not errors
    finally:
        assert transport.shutdown()


def silent_job_keeps_previous_drain_request():
    player, done, errors = DuckingPlayer(), [], []
    transport = EciTextTransport(Engine, player, lambda value: None, done.append, errors.append)
    try:
        transport.set_parameter(PAUSE_MODE, 1)
        first = transport.submit(['A', EciIndex(1)])
        until(lambda: first in done)
        silent = transport.submit(['silent'])
        until(lambda: silent in done)
        assert player.wait_for_pcm(2) and player.ducked
        player.finish_next()
        player.finish_next()
        assert player.idle_done.wait(1.5), 'silent job cancelled the pending audio drain'
        assert not player.ducked and not errors
    finally:
        assert transport.shutdown()


def earlier_missing_callback_uses_final_callback():
    class LostFirst(DuckingPlayer):
        def feed(self, pcm, onDone=None):
            if pcm == b'A-a':
                self.ducked = True
                with self.cv:
                    self.pcm.append(pcm)
                    self.cv.notify_all()
                return
            super().feed(pcm, onDone)

    player, done, errors = LostFirst(), [], []
    transport = EciTextTransport(Engine, player, lambda value: None, done.append,
                                 errors.append, idle_fallback_slack=5)
    try:
        transport.set_parameter(PAUSE_MODE, 1)
        job = transport.submit(['A', EciIndex(1)])
        until(lambda: job in done)
        player.finish_next()
        assert player.idle_done.wait(.5), 'final callback did not release an earlier gap'
        assert not player.ducked and player.stops == 0 and not errors
    finally:
        assert transport.shutdown()


def pause_resume_and_empty_resume_release_ducking():
    player, done, errors = DuckingPlayer(), [], []
    transport = EciTextTransport(Engine, player, lambda value: None, done.append, errors.append)
    try:
        transport.set_parameter(PAUSE_MODE, 1)
        job = transport.submit(['A', EciIndex(1)])
        until(lambda: job in done)
        transport.pause(True)
        assert not player.ducked
        player.finish_next()
        player.finish_next()
        assert not player.idle_done.wait(.05)
        transport.pause(False)
        assert player.idle_done.wait(1) and not player.ducked
        player.idle_done.clear()
        transport.pause(True)
        transport.pause(False)
        assert player.idle_done.wait(1) and not player.ducked
        assert player.idle_calls == 2 and not errors
    finally:
        assert transport.shutdown()


def cancelled_pause_does_not_keep_later_speech_ducked():
    player, done, errors = DuckingPlayer(), [], []
    transport = EciTextTransport(Engine, player, lambda value: None, done.append, errors.append)
    try:
        transport.set_parameter(PAUSE_MODE, 2)
        transport.pause(True)
        assert player.pause_state is True
        transport.cancel()
        assert player.pause_state is False
        job = transport.submit(['A', EciIndex(1)])
        until(lambda: job in done)
        assert player.ducked
        player.finish_next()
        player.finish_next()
        assert player.idle_done.wait(1.5), 'cancel left transport paused and audio ducked'
        assert not player.ducked and not errors
    finally:
        assert transport.shutdown()


def cancelled_pause_and_missing_callbacks_still_drain():
    class LostCallbacks(DuckingPlayer):
        def feed(self, pcm, onDone=None):
            self.ducked = True
            with self.cv:
                self.pcm.append(pcm)
                self.cv.notify_all()

    player, done, errors = LostCallbacks(), [], []
    transport = EciTextTransport(Engine, player, lambda value: None, done.append,
                                 errors.append, idle_fallback_slack=.03)
    try:
        transport.set_parameter(PAUSE_MODE, 2)
        transport.pause(True)
        transport.cancel()
        job = transport.submit(['A', EciIndex(1)])
        until(lambda: job in done)
        assert player.wait_for_pcm(2) and player.ducked
        assert player.idle_done.wait(1), 'lost callbacks left the resumed player ducked'
        assert not player.ducked and not errors
    finally:
        assert transport.shutdown()


def pause_after_cancel_waits_for_player_stop():
    class SlowStop(DuckingPlayer):
        def __init__(self):
            super().__init__()
            self.stop_started = threading.Event()
            self.release_stop = threading.Event()

        def stop(self):
            if self.stops == 0:
                self.stop_started.set()
                assert self.release_stop.wait(2)
            super().stop()

    player, failures = SlowStop(), []
    transport = EciTextTransport(Engine, player, lambda value: None, lambda value: None)
    cancel_done, pause_done, pause_started = threading.Event(), threading.Event(), threading.Event()
    def invoke(action, finished):
        try:
            action()
        except Exception as error:
            failures.append(error)
        finally:
            finished.set()
    def pause_again():
        pause_started.set()
        transport.pause(True)
    cancel_thread = threading.Thread(target=invoke, args=(transport.cancel, cancel_done))
    pause_thread = threading.Thread(target=invoke, args=(pause_again, pause_done))
    try:
        transport.pause(True)
        cancel_thread.start()
        assert player.stop_started.wait(1)
        pause_thread.start()
        assert pause_started.wait(1)
        assert not pause_done.wait(.05), 'pause raced with an unfinished player stop'
        player.release_stop.set()
        assert cancel_done.wait(1) and pause_done.wait(1)
        assert not failures and transport._paused and player.pause_state is True
        transport.pause(False)
        assert player.idle_done.wait(1) and not player.ducked
    finally:
        player.release_stop.set()
        if cancel_thread.ident is not None:
            cancel_thread.join(2)
        if pause_thread.ident is not None:
            pause_thread.join(2)
        assert transport.shutdown()


def replacing_player_does_not_leave_ducking_or_old_callbacks():
    old, done, errors, changed, players = DuckingPlayer(), [], [], [], []
    transport = EciTextTransport(Engine, old, lambda value: None, done.append, errors.append)
    def factory(hz):
        player = DuckingPlayer()
        players.append(player)
        return player
    try:
        transport.set_parameter(PAUSE_MODE, 2)
        job = transport.submit(['A', EciIndex(1)])
        until(lambda: job in done)
        callbacks = list(old.callbacks)
        transport.set_sample_rate(3, factory, changed.append)
        until(lambda: changed)
        new = players[0]
        assert old.closed and not old.ducked and not new.ducked
        next_job = transport.submit(['B', EciIndex(2)])
        until(lambda: next_job in done)
        for callback in callbacks:
            callback()
        assert new.ducked and new.idle_calls == 0
        new.finish_next()
        new.finish_next()
        assert new.idle_done.wait(.5) and not new.ducked and not errors
    finally:
        assert transport.shutdown()


if __name__ == '__main__':
    tail_releases_ducking(1)
    tail_releases_ducking(2)
    missing_callback_falls_back_to_drain()
    stale_callbacks_do_not_unduck_new_speech()
    silent_job_keeps_previous_drain_request()
    earlier_missing_callback_uses_final_callback()
    pause_resume_and_empty_resume_release_ducking()
    cancelled_pause_does_not_keep_later_speech_ducked()
    cancelled_pause_and_missing_callbacks_still_drain()
    pause_after_cancel_waits_for_player_stop()
    replacing_player_does_not_leave_ducking_or_old_callbacks()
    print('Ducking: early handoff, overlap, silent jobs, lost callbacks, cancel/pause races and rate changes passed')
