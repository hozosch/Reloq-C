"""Probe NVDA say-all in LibreOffice Writer with actual paragraph navigation."""
import json
import os
from pathlib import Path
import subprocess
import traceback
import threading
import time
import zipfile
import globalPluginHandler
import wx

RESULT = Path(os.environ['RELOQ_SEGMENTATION_PROBE_RESULT'])
PARAS = ('Erster Satz. Zweiter Satz. Dritter Satz.', 'Vierter Satz. Fünfter Satz. Letzter Satz.')

class Player:
    def __init__(self, rate=22050):
        self.data=bytearray();self.rate=rate;self.cv=threading.Condition();self.queue=[];self.until=0.;self.closed=False
        threading.Thread(target=self.worker,daemon=True).start()
    def feed(self,data,size=None,onDone=None):
        if callable(size) and onDone is None: onDone=size
        with self.cv:
            self.data.extend(data);self.until=max(time.monotonic(),self.until)+len(data)/(2*self.rate)
            self.queue.append((self.until,onDone));self.cv.notify_all()
    def worker(self):
        while True:
            with self.cv:
                while not self.queue and not self.closed:self.cv.wait()
                if self.closed:return
                delay=self.queue[0][0]-time.monotonic()
                if delay>0:self.cv.wait(delay);continue
                _,callback=self.queue.pop(0);self.cv.notify_all()
            if callback:callback()
    def idle(self):
        with self.cv:
            while self.queue and not self.closed:self.cv.wait()
    def sync(self):self.idle()
    def stop(self):
        with self.cv:self.queue.clear();self.until=0.;self.cv.notify_all()
    def pause(self,switch):pass
    def close(self):
        with self.cv:self.closed=True;self.cv.notify_all()

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__();self.players=[];self.records=[];self.indexes=[];self.results=[];self.mode=0;self.tries=0
        wx.CallLater(1600,self.setup)
    def fail(self):
        RESULT.write_text(json.dumps({'ok':False,'error':traceback.format_exc(),
                                      'cases':self.results},ensure_ascii=False),encoding='utf8')
    def player(self,*args,**kwargs):
        p=Player(args[0] if args and isinstance(args[0],int) and args[0]>1000 else kwargs.get('samplesPerSec',22050));self.players.append(p);return p
    def setup(self):
        try:
            import api,config,nvwave,speech,synthDriverHandler
            import synthDrivers.reloqC as reloq
            from config.featureFlag import FeatureFlag
            from config.featureFlagEnums import SayAllReadingUnitFlag
            from speech.sayAll import CURSOR,SayAllHandler
            self.api,self.speech,self.handler,self.cursor=api,speech,SayAllHandler,CURSOR
            config.conf['speech']['sayAllReadingUnit']=FeatureFlag(SayAllReadingUnitFlag.PARAGRAPH,
                                                                   SayAllReadingUnitFlag.SENTENCE)
            config.conf['speech']['autoLanguageSwitching']=True
            nvwave.WavePlayer=self.player;reloq.SynthDriver._make_player=staticmethod(self.player)
            speech.cancelSpeech()
            if not synthDriverHandler.setSynth('reloqC'):raise RuntimeError('synth selection failed')
            self.synth=synthDriverHandler.getSynth();self.synth.language='de_DE'
            original=self.synth._transport.submit
            def submit(parts,**kwargs):
                row=[{'type':type(p).__name__,'text':getattr(p,'text',p if isinstance(p,str) else None),
                      'language':getattr(p,'language',None),'index':getattr(p,'value',None)} for p in parts]
                if any(p['text'] for p in row):self.records.append(row)
                return original(parts,**kwargs)
            self.synth._transport.submit=submit
            notify=self.synth._transport._notify_index
            def index(value):
                self.indexes.append((value,sum(len(p.data) for p in self.players)))
                notify(value)
            self.synth._transport._notify_index=index
            doc=RESULT.parent/'paragraph-sample.odt'
            content=('<?xml version="1.0" encoding="UTF-8"?>'
                '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.2">'
                '<office:body><office:text>'+''.join('<text:p>'+p+'</text:p>' for p in PARAS)+
                '</office:text></office:body></office:document-content>')
            manifest=('<?xml version="1.0" encoding="UTF-8"?>'
                '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                '</manifest:manifest>')
            with zipfile.ZipFile(doc,'w') as archive:
                archive.writestr('mimetype','application/vnd.oasis.opendocument.text',compress_type=zipfile.ZIP_STORED)
                archive.writestr('content.xml',content)
                archive.writestr('META-INF/manifest.xml',manifest)
            executable=Path(os.environ['PROGRAMFILES'])/'LibreOffice/program/soffice.exe'
            if not executable.is_file():raise RuntimeError('LibreOffice executable missing')
            profile=(RESULT.parent/'lo-profile').resolve().as_uri()
            self.office=subprocess.Popen([str(executable),'-env:UserInstallation='+profile,
                                          '--norestore','--nologo','--nodefault',str(doc)])
            wx.CallLater(5000,self.wait_for_office)
        except BaseException:self.fail()
    def wait_for_office(self):
        try:
            focus=self.api.getFocusObject()
            app=getattr(getattr(focus,'appModule',None),'appName','')
            if 'soffice' not in app.casefold() or 'SymphonyParagraphEditableText' not in repr(focus):
                self.tries+=1
                if self.tries>=12:raise RuntimeError('LibreOffice document did not receive focus: '+repr(focus)+' role='+repr(getattr(focus,'role',None)))
                wx.CallLater(3000,self.wait_for_office);return
            self.focus=repr(focus);self.begin()
        except BaseException:self.fail()
    def begin(self):
        try:
            from keyboardHandler import KeyboardInputGesture
            self.speech.cancelSpeech();self.handler.stop()
            KeyboardInputGesture.fromName('control+home').send()
            self.records=[];self.indexes=[]
            for p in self.players:p.data.clear()
            self.synth.pauseMode=str(self.mode)
            wx.CallLater(400,self.start_sayall)
        except BaseException:self.fail()
    def start_sayall(self):
        try:
            self.handler.readText(self.cursor.CARET,startedFromScript=True)
            wx.CallLater(16000,self.finish_case)
        except BaseException:self.fail()
    def finish_case(self):
        try:
            audio=b''.join(bytes(p.data) for p in self.players)
            self.results.append({'mode':self.mode,'focus':self.focus,'jobs':self.records,
                                 'audio_bytes':len(audio),'indices':self.indexes[:100],
                                 'running':self.handler.isRunning()})
            if not self.records:raise AssertionError('no LibreOffice say-all speech reached the driver')
            self.handler.stop();self.speech.cancelSpeech()
            if self.mode==0:
                self.mode=1;wx.CallLater(1000,self.begin)
            else:
                RESULT.write_text(json.dumps({'ok':True,'cases':self.results},ensure_ascii=False),encoding='utf8')
                self.office.terminate()
        except BaseException:self.fail()
