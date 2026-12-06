from pathlib import Path
import json
import sys
import wave
import zipfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'nvda'))
from _reloq_eci_direct import DirectEciEngine, SAMPLE_RATE

addon = root / 'original/reloq-c-synth-x64-2.3.2.nvda-addon'
work = root / 'probe-output'
work.mkdir(exist_ok=True)
with zipfile.ZipFile(addon) as z:
    dll = work / 'eci.dll'
    dll.write_bytes(z.read('synthDrivers/reloqC/eci.dll'))
cases = json.loads((root / 'tools/issue81_japanese_cases.json').read_text(encoding='utf-8'))
engine = DirectEciEngine(dll, dialect=0x80000, encoding='utf8', native_voice=True)
try:
    engine.set_parameter(SAMPLE_RATE, 2)
    for case in cases:
        chunks = []
        if not engine.speak([case['text']], chunks.append, lambda index: None):
            raise RuntimeError(f"Synthesis failed for {case['id']}")
        data = b''.join(chunks)
        if not data:
            raise RuntimeError(f"No PCM for {case['id']}")
        with wave.open(str(work / f"reloq-{case['id']}.wav"), 'wb') as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(22050)
            out.writeframes(data)
finally:
    engine.close()
    dll.unlink(missing_ok=True)
