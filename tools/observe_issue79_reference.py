"""Capture short matched observations; reference binaries stay outside artifacts."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from observe_high_speed_reference import capture
from observe_syn_times import load, observe

GERMAN = {
    'edited_1_file': 'edited 1 file',
    'edited_eins_file': 'edited eins file',
    'hat_1_file': 'hat 1 file',
    'siehe_1_file': 'siehe 1 file',
    'aus_1_file': 'aus 1 file',
    'ein_file': '1 file',
    'eins': '1',
    'datei': 'geändert 1 Datei',
    'test_datei': 'Test 1 Datei',
    'text_wort': 'Text 1 Wort',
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
    for speed in (75, 98):
        path = output / f'{name}-{speed}.wav'
        row = capture(library, args.engine == 'original', text, speed, path,
                      buffer_samples=110, want_phones=True, dialect=0x40000,
                      sample_rate=11025, gender=0)
        row.update(file=path.name, engine=args.engine, label=name)
        records.append(row)
        print(args.engine, name, speed, row['samples'], len(row['events']), flush=True)

if args.engine == 'original':
    directory = os.add_dll_directory(str(library.parent))
    old = Path.cwd()
    os.chdir(library.parent)
    try:
        dll = load(library)
        for dialect in (0x10000, 0x10001, 0x40000):
            texts = ENGLISH if dialect != 0x40000 else GERMAN.values()
            for text in texts:
                result = observe(dll, dialect, text, phonemes=True)
                records.append({'kind': 'phonemes', 'dialect': dialect,
                                'text': text, **result})
                print('phonemes', hex(dialect), repr(text), repr(result), flush=True)
    finally:
        os.chdir(old)
        directory.close()
(output / 'observations.json').write_text(json.dumps(records, indent=2)+'\n', encoding='utf8')
