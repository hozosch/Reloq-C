"""Probe real NVDA say-all using a real multi-paragraph text control."""
import json
import os
from pathlib import Path
import traceback
import globalPluginHandler
import wx

RESULT = Path(os.environ['RELOQ_SEGMENTATION_PROBE_RESULT'])
TEXT = 'Erster Satz. Zweiter Satz. Dritter Satz.\r\n\r\nVierter Satz. Fünfter Satz. Letzter Satz.'

class Player:
    def __init__(self): self.data = bytearray()
    def feed(self, data, size=None, onDone=None):
        if callable(size) and onDone is None: onDone = size
        self.data.extend(data)
        if onDone: onDone()
    def idle(self): pass
    def sync(self): pass
    def stop(self): pass
    def pause(self, switch): pass
    def close(self): pass

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        self.players=[]; self.records=[]; self.results=[]; self.boundaries=[]; self.mode=0
        wx.CallLater(1600, self.setup)

    def fail(self):
        RESULT.write_text(json.dumps({'ok':False,'error':traceback.format_exc(),
                                      'cases':self.results},ensure_ascii=False),encoding='utf8')

    def player(self,*args,**kwargs):
        p=Player();self.players.append(p);return p

    def setup(self):
        try:
            import api, config, nvwave, speech, synthDriverHandler
            import synthDrivers.reloqC as reloq
            from config.featureFlag import FeatureFlag
            from config.featureFlagEnums import SayAllReadingUnitFlag
            from speech.sayAll import CURSOR, SayAllHandler
            self.api,self.speech,self.handler,self.cursor=api,speech,SayAllHandler,CURSOR
            from speech.extensions import pre_speech
            pre_speech.register(self.observe_boundary)
            config.conf['speech']['sayAllReadingUnit']=FeatureFlag(SayAllReadingUnitFlag.SENTENCE,
                                                                   SayAllReadingUnitFlag.SENTENCE)
            nvwave.WavePlayer=self.player
            reloq.SynthDriver._make_player=staticmethod(self.player)
            speech.cancelSpeech()
            if not synthDriverHandler.setSynth('reloqC'): raise RuntimeError('synth selection failed')
            self.synth=synthDriverHandler.getSynth()
            self.synth.language='de_DE'
            original=self.synth._transport.submit
            def submit(parts,**kwargs):
                row=[{'type':type(p).__name__, 'text':getattr(p,'text',p if isinstance(p,str) else None),
                      'language':getattr(p,'language',None), 'index':getattr(p,'value',None)} for p in parts]
                if any(p['text'] for p in row): self.records.append(row)
                return original(parts,**kwargs)
            self.synth._transport.submit=submit
            self.frame=wx.Frame(None,title='ReLoq paragraph diagnostic')
            self.control=wx.TextCtrl(self.frame,value=TEXT,style=wx.TE_MULTILINE|wx.TE_RICH2)
            self.frame.Show();self.frame.Raise();self.control.SetFocus();self.control.SetInsertionPoint(0)
            wx.CallLater(2500,self.begin)
        except BaseException:self.fail()

    def observe_boundary(self, speechSequence, **kwargs):
        try:
            if not self.handler.isRunning(): return
            names = [getattr(x, '_name', '') for x in speechSequence if getattr(x, '_name', '')]
            if 'say-all:lineReached' not in names: return
            active = self.handler._getActiveSayAll()
            reader = active.reader
            probe = reader.copy(); probe.collapse(end=True)
            import textInfos
            moved = probe.move(textInfos.UNIT_CHARACTER, 1, endPoint='end')
            pending = self.handler.speechWithoutPausesInstance._pendingSpeechSequence
            self.boundaries.append({'callbacks': names, 'nextChar': probe.text if moved else None,
                                    'hasMore': bool(moved), 'pending': [x for x in pending if isinstance(x,str)]})
        except Exception as e: self.boundaries.append({'error':repr(e)})

    def begin(self):
        try:
            self.speech.cancelSpeech()
            self.control.SetFocus();self.control.SetInsertionPoint(0)
            self.records=[]; self.boundaries=[]
            for player in self.players: player.data.clear()
            self.synth.pauseMode=str(self.mode)
            focus=self.api.getCaretObject()
            self.focus=repr(focus)
            self.handler.readText(self.cursor.CARET,startedFromScript=True)
            wx.CallLater(5000,self.finish_case)
        except BaseException:self.fail()

    def finish_case(self):
        try:
            self.results.append({'mode':self.mode,'focus':self.focus,'jobs':self.records,
                                 'boundaries':self.boundaries[:10], 'audio_bytes':sum(len(p.data) for p in self.players),
                                 'running':self.handler.isRunning()})
            if not self.records: raise AssertionError('no say-all speech reached the driver')
            self.handler.stop();self.speech.cancelSpeech()
            if self.mode==0:
                self.mode=1;wx.CallLater(500,self.begin)
            else:
                RESULT.write_text(json.dumps({'ok':True,'cases':self.results},ensure_ascii=False),encoding='utf8')
                self.frame.Destroy()
        except BaseException:self.fail()
