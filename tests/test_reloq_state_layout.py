"""Check native variable offsets and resets against a separate release tree."""
import argparse
from collections import defaultdict
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REL = Path('vendor/openevv61')
PROVIDER = ROOT / REL
sys.path.insert(0, str(PROVIDER / 'tools'))
from evv import sibling

layout = sibling('module/state_layout')
old_tools = sibling('module/globals')
rules = sibling('rules/decompile')


def read_reference(source, tag):
    text = (source / REL / 'lang' / tag / f'delta_globals_{tag}.c').read_text()
    tags = re.findall(r'DG_(WORD|LONG|FIXED|SHORT|COMPOUND)', text)
    pairs = re.findall(r'\{\s*(\d+),\s*(\d+)\s*\}', text.split('_delta_compounds[]')[1])
    declared = int(re.search(r'_delta_state_bytes = (\w+)', text)[1], 0) - 0xb0
    expected = defaultdict(list)
    offset = 0
    for kind in tags:
        if kind == 'COMPOUND':
            init, width = map(int, pairs.pop(0))
            size = 4 + width + width % 2
            align = 4 if init == 6 else 2
            extra = (init, width)
        else:
            align = 2 if kind == 'SHORT' else 4
            size, extra = align * 2, ()
        offset += -offset % align
        name = {'SHORT': 'shrt', 'LONG': 'lng'}.get(kind, kind.lower())
        expected[name].append((offset, *extra))
        offset += size
    assert not pairs and offset == declared
    return expected, declared


def check_tools(tag, directory):
    subprocess.run([sys.executable, '-B', PROVIDER / 'tools/module/gather.py', tag, directory],
                   stdout=subprocess.DEVNULL, check=True)
    file = f'delta_lang_{tag}.c'
    assert (directory / file).read_bytes() == (PROVIDER / 'lang' / tag / file).read_bytes(), tag
    cells, size = old_tools.read_text(old_tools.text_path(tag))
    rules.census.LANG_TAG = tag
    offsets = rules.cells(0)
    assert [r[0] for r in offsets] == [r[0] - 0xb0 for r in cells]
    assert size == 0xb0 + layout.dimensions(tag)[0]


def check(source, directory, sanitize, images):
    assert layout.generate().encode('ascii') == layout.HEADER.read_bytes()
    assert not list((PROVIDER / 'lang').glob('*/delta_globals_*.c'))
    assert not list((PROVIDER / 'lang').glob('*/*.globals'))
    references = {}
    calls = []
    for tag, profile in layout.PROFILES.items():
        check_tools(tag, directory)
        references[tag] = read_reference(source, tag)
        calls.append(f'probe("{tag}", &reloq61_{profile}_layout);')
    (directory / 'check_adapters.inc').write_text('\n'.join(calls))
    includes = [directory, PROVIDER / 'include', ROOT / 'include', PROVIDER / 'src']
    includes.extend(p for p in (PROVIDER / 'src').rglob('*') if p.is_dir())
    opt = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie'] if sanitize else []
    exe = directory / 'probe'
    subprocess.run(['cc', '-std=gnu11', '-O2', '-fno-strict-aliasing', '-DEVV_ARENA=1',
                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections', *opt,
                    *(f'-I{x}' for x in includes), ROOT / 'tests/reloq_state_layout.c',
                    '-o', exe], check=True)
    lines = iter(subprocess.check_output([exe], text=True).splitlines())
    total = 0
    for tag, (fields, size) in references.items():
        assert next(lines) == f'{tag} {size}'
        for kind in ('word', 'shrt', 'lng', 'fixed', 'compound'):
            for entry in fields[kind]:
                assert next(lines).split() == [kind, *map(str, entry)], (tag, kind, entry)
                total += 1
    assert not list(lines) and total == 11094
    for path in images:
        image = path.read_bytes()
        for tag in layout.PROFILES:
            text = (source / REL / 'lang' / tag / f'delta_globals_{tag}.c').read_text()
            codes = dict(WORD=-6, SHORT=-4, LONG=-3, FIXED=-5, COMPOUND=-9)
            tags = re.findall(r'DG_(WORD|LONG|FIXED|SHORT|COMPOUND)', text)
            assert bytes(codes[k] & 255 for k in tags) not in image, (path, tag)
    print(f'{len(references)} adapters, {total} variable positions, both index halves, two resets')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--sanitize', action='store_true')
    parser.add_argument('--image', type=Path, action='append', default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(args.reference_source.resolve(), Path(tmp), args.sanitize, args.image)
