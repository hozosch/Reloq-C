"""Exercise pause, cancel and subsequent speech inside NVDA's real driver."""
import json
import os
from pathlib import Path
import traceback

import globalPluginHandler
import wx

RESULT = Path(os.environ['RELOQ_SEGMENTATION_PROBE_RESULT'])


class Player:
    def __init__(self):
        self.ducked = False
        self.paused = False
        self.idles = 0
        self.bytes = 0

    def feed(self, data, size=None, onDone=None):
        if callable(size) and onDone is None:
            onDone = size
        self.bytes += len(data)
        self.ducked = True
        if onDone:
            onDone()

    def idle(self):
        self.idles += 1
        self.ducked = False

    def stop(self):
        # This matches NVDA's WavePlayer.stop(): both states are cleared.
        self.paused = False
        self.ducked = False

    def pause(self, switch):
        self.paused = switch
        self.ducked = not switch

    def sync(self):
        pass

    def close(self):
        self.stop()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        wx.CallLater(1600, self.setup)

    def fail(self):
        RESULT.write_text(json.dumps({'ok': False, 'error': traceback.format_exc()},
                                     ensure_ascii=False), encoding='utf8')

    def player(self, *args, **kwargs):
        return Player()

    def setup(self):
        try:
            import nvwave
            import speech
            import synthDriverHandler
            import synthDrivers.reloqC as reloq
            nvwave.WavePlayer = self.player
            reloq.SynthDriver._make_player = staticmethod(self.player)
            speech.cancelSpeech()
            if not synthDriverHandler.setSynth('reloqC'):
                raise RuntimeError('synth selection failed')
            self.synth = synthDriverHandler.getSynth()
            self.synth.pauseMode = '2'
            wx.CallLater(1000, self.begin)
        except BaseException:
            self.fail()

    def begin(self):
        try:
            self.synth.pause(True)
            self.synth.cancel()
            self.transport = self.synth._transport
            self.target = self.transport._player
            if self.transport._paused or self.target.paused:
                raise AssertionError('cancel left the player paused')
            self.before_bytes, self.before_idles = self.target.bytes, self.target.idles
            self.synth.speak(['Dies ist ein Test.'])
            wx.CallLater(5000, self.check)
        except BaseException:
            self.fail()

    def check(self):
        try:
            if self.target.bytes <= self.before_bytes:
                raise AssertionError('the following utterance had no audio')
            if self.target.idles <= self.before_idles or self.target.ducked:
                raise AssertionError('the following utterance did not release ducking')
            RESULT.write_text(json.dumps({'ok': True, 'bytes': self.target.bytes,
                                          'idles': self.target.idles}), encoding='utf8')
        except BaseException:
            self.fail()
