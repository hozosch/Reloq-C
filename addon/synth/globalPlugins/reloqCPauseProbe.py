"""Temporary 2.3.1-dev2 diagnostic; records no spoken text or audio."""
from collections import deque
import json
import threading

import api
import config
import globalPluginHandler
from scriptHandler import script
import synthDriverHandler
import ui
import versionInfo

from synthDrivers.reloqC._reloq_eci_direct import EciCapitalWord, EciIndex, EciLanguage, EciText
from synthDrivers.reloqC._reloq_eci_transport import EciTextTransport


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        self._records = deque(maxlen=50)
        self._lock = threading.Lock()
        self._previous_run_job = EciTextTransport._run_job
        previous = self._previous_run_job
        records, lock = self._records, self._lock

        def run_job(transport, engine, job):
            try:
                synth = synthDriverHandler.getSynth()
                if getattr(synth, '_transport', None) is transport:
                    spans = []
                    for part in job.parts:
                        if isinstance(part, (str, EciText, EciCapitalWord)):
                            source = (part if isinstance(part, str) else
                                      part.text if isinstance(part, EciText) else part.original)
                            if isinstance(part, EciText) and part.is_control:
                                spans.append({'type': 'control'})
                            elif source:
                                spans.append({'type': 'text', 'characters': len(source),
                                              'periods': source.count('.'),
                                              'questionMarks': source.count('?'),
                                              'exclamationMarks': source.count('!'),
                                              'endsWithSentenceMark': source.rstrip().endswith(('.', '?', '!'))})
                        elif isinstance(part, EciLanguage):
                            spans.append({'type': 'language'})
                        elif isinstance(part, EciIndex):
                            spans.append({'type': 'index'})
                        else:
                            spans.append({'type': type(part).__name__})
                    if any(span.get('type') == 'text' for span in spans):
                        record = {'job': job.number, 'pauseMode': transport._pause_mode,
                                  'setting': str(getattr(synth, '_pauseMode', 'unknown')),
                                  'parts': spans}
                        with lock:
                            records.append(record)
            except Exception:
                # A diagnostic must never prevent the original speech job.
                pass
            return previous(transport, engine, job)

        self._wrapper = run_job
        EciTextTransport._run_job = run_job

    @script(description='Pausendiagnose in die Zwischenablage kopieren',
            category='ReLoq C Diagnosetest', gesture='kb:NVDA+control+shift+p')
    def script_copyPauseDiagnostics(self, gesture):
        with self._lock:
            records = list(self._records)
        try:
            reading_unit = str(config.conf['speech']['sayAllReadingUnit'].calculated())
        except Exception:
            reading_unit = 'unavailable'
        data = {'probe': 'reloq-pause-dev2', 'nvda': str(versionInfo.version),
                'readingUnit': reading_unit, 'jobs': records}
        if api.copyToClip(json.dumps(data, ensure_ascii=False)):
            ui.message('Pausendiagnose in die Zwischenablage kopiert')
        else:
            ui.message('Pausendiagnose konnte nicht kopiert werden')

    def terminate(self):
        if EciTextTransport._run_job is self._wrapper:
            EciTextTransport._run_job = self._previous_run_job
        super().terminate()
