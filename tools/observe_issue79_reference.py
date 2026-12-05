"""Capture short matched observations; reference binaries stay outside artifacts."""
import argparse
import ctypes as C
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from observe_high_speed_reference import capture
from observe_syn_times import load


def reference_phonemes(dll, dialect, text):
    callback_type = C.WINFUNCTYPE(C.c_int, C.c_void_p, C.c_int, C.c_int, C.c_void_p)
    buffer = C.create_string_buffer(65536)
    chunks = []
    @callback_type
    def callback(_handle, message, count, _user):
        if message == 1 and 0 <= count <= len(buffer):
            chunks.append(buffer.raw[:count])
        return 1
    dll.eciRegisterCallback.argtypes = [C.c_void_p, callback_type, C.c_void_p]
    dll.eciRegisterCallback.restype = None
    handle = dll.eciNewEx(dialect)
    if not handle:
        raise RuntimeError(f'Cannot initialize reference {dialect:#x}')
    try:
        dll.eciRegisterCallback(handle, callback, None)
        dll.eciSetParam(handle, 0, 1)
        dll.eciSetParam(handle, 1, 1)
        if not dll.eciAddText(handle, text.encode('cp1252')):
            raise RuntimeError('Reference rejected input')
        status = dll.eciGeneratePhonemes(handle, len(buffer), buffer)
        dll.eciSynchronize(handle)
        data = b''.join(chunks) if chunks else buffer.value
        if not data:
            raise RuntimeError(f'Reference phonemes missing: {text!r}')
        return {'status': status, 'phonemes': data.decode('cp1252', errors='replace')}
    finally:
        dll.eciDelete(handle)

GERMAN = {
    '1_von_2': '1 von 2',
    'eins_von_zwei': 'eins von zwei',
    'eins_allein': 'eins',
    'eine_von_zwei': 'eine von zwei',
    'eins_zwei': 'eins zwei',
    'eins_ist': 'eins ist richtig',
    'eins_und': 'eins und zwei',
    'eine': 'eine',
    'ein_mann': 'ein Mann',
    'ein_test': 'ein Test',
    'einfach': 'einfach',
    'einst': 'einst',
    'einzug': 'Einzug',
    'einspruch': 'Einspruch',
    'einsame_insel': 'einsame Insel',
    'eisenbahn': 'Eisenbahn',
    'aus': 'aus',
    'aus_dem': 'aus dem Haus',
    'auf_dem': 'auf dem Tisch',
    'auch_wir': 'auch wir',
    'eigen': 'eigen',
    'einer_von_zwei': 'einer von zwei',
}
ENGLISH = (
    'unsaved project', 'unsaved project - reaper', 'untitled project',
    'unheard project', 'unseen project', 'unprecedented project',
    'The phrase unsaved project', 'finished project', 'edited project',
    'unsaved record', 'unseen object', 'I project the image',
    'They project losses', 'project the screen', 'a written record',
)

p = argparse.ArgumentParser()
p.add_argument('--library', type=Path, required=True)
p.add_argument('--engine', choices=('original', 'reloq'), required=True)
p.add_argument('--output', type=Path, required=True)
args = p.parse_args()
library = args.library.resolve()
output = args.output.resolve()
output.mkdir(parents=True, exist_ok=True)
records = []
for name, text in GERMAN.items():
    for rate in (8000, 11025):
        for gender in (0, 1):
            for speed in (75, 98, 150):
                for clock in ((0,) if args.engine == 'original' else (0, 1)):
                    path = output / f'{name}-{rate}-{gender}-{speed}-{clock}.wav'
                    row = capture(library, args.engine == 'original', text, speed, path,
                                  buffer_samples=80, want_phones=True, dialect=0x40000,
                                  sample_rate=rate, gender=gender, acoustic_clock=clock)
                    row.update(file=path.name, engine=args.engine, label=name, rate=rate,
                               gender=gender, clock=clock)
                    records.append(row)
                    print(args.engine, name, rate, gender, speed, clock, row['samples'], flush=True)

if args.engine == 'original':
    directory = os.add_dll_directory(str(library.parent))
    old = Path.cwd()
    os.chdir(library.parent)
    try:
        dll = load(library)
        for dialect in (0x10000, 0x10001, 0x40000):
            texts = ENGLISH if dialect != 0x40000 else GERMAN.values()
            for text in texts:
                result = reference_phonemes(dll, dialect, text)
                records.append({'kind': 'phonemes', 'dialect': dialect,
                                'text': text, **result})
                print('phonemes', hex(dialect), repr(text), repr(result), flush=True)
    finally:
        os.chdir(old)
        directory.close()
(output / 'observations.json').write_text(json.dumps(records, indent=2)+'\n', encoding='utf8')
