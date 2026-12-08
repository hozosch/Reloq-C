"""Build an offline updater preview over the listener-tested dev6 core."""
import argparse
import ast
import gettext
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = 'c219d266a8521d5e376b6beba49d4e6e2b13c2c83fa486fa5fab7660c846e108'


def compile_po(source):
    entries = {}
    key = value = None
    mode = None
    def finish():
        if key is not None:
            if key in entries:
                raise ValueError(f'duplicate message: {key!r}')
            if value or key == '':
                entries[key] = value
    for raw in source.read_text(encoding='utf8').splitlines():
        line = raw.strip()
        if line.startswith(('msgid_plural ', 'msgctxt ', 'msgstr[')) or (line.startswith('#,') and 'fuzzy' in line):
            raise ValueError('unsupported PO feature')
        if line.startswith('msgid '):
            finish(); key, value, mode = ast.literal_eval(line[6:]), '', 'key'
        elif line.startswith('msgstr '):
            value, mode = ast.literal_eval(line[7:]), 'value'
        elif line.startswith('"'):
            if mode == 'key': key += ast.literal_eval(line)
            elif mode == 'value': value += ast.literal_eval(line)
            else: raise ValueError('orphaned PO continuation')
    finish()
    items = sorted((k.encode('utf8'), v.encode('utf8')) for k, v in entries.items())
    count = len(items); offset = 28 + 16 * count
    ids = b''.join(k + b'\0' for k, _ in items)
    strings = b''.join(v + b'\0' for _, v in items)
    id_table, str_table = [], []
    id_pos, str_pos = offset, offset + len(ids)
    for key, value in items:
        id_table.append((len(key), id_pos)); id_pos += len(key) + 1
        str_table.append((len(value), str_pos)); str_pos += len(value) + 1
    return (struct.pack('<7I', 0x950412de, 0, count, 28, 28 + 8 * count, 0, 0) +
            b''.join(struct.pack('<2I', *row) for row in id_table + str_table) + ids + strings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.source_commit):
        raise ValueError('A full source commit is required')
    if hashlib.sha256(args.baseline.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError('The listening-tested dev6 package differs')
    manifest = (ROOT / 'addon/synth/manifest.ini').read_bytes()
    if manifest.count(b'version = "2.4.1"') != 1:
        raise ValueError('Unexpected source version')
    changes = {
        'manifest.ini': manifest.replace(b'version = "2.4.1"', b'version = "2.4.1-dev7"'),
        'globalPlugins/reloqCDictionaries/__init__.py': (ROOT / 'addon/synth/globalPlugins/reloqCDictionaries/__init__.py').read_bytes(),
        'globalPlugins/reloqUpdateOfferPreview.py': (ROOT / 'tools/reloq_update_offer_preview.py').read_bytes(),
        'synthDrivers/reloqC/_reloq_updates.py': (ROOT / 'nvda/_reloq_updates.py').read_bytes(),
        'doc/en/readme.html': (ROOT / 'addon/synth/doc/en/readme.html').read_bytes(),
        'doc/de/readme.html': (ROOT / 'addon/synth/doc/de/readme.html').read_bytes(),
        'doc/source.json': (json.dumps({'source_commit': args.source_commit,
            'source_url': f'https://github.com/hozosch/Reloq-C/tree/{args.source_commit}',
            'build': 'verified dev6 engine with update dialog preview', 'build_epoch': int(time.time()),
            'offline_update_dialog_preview': True}, indent=2) + '\n').encode('utf8'),
    }
    messages = set()
    for name in ('addon/synth/synthDrivers/reloqC/__init__.py',
                 'addon/synth/globalPlugins/reloqCDictionaries/__init__.py',
                 'nvda/_reloq_languages.py', 'addon/build_translations.py'):
        for node in ast.walk(ast.parse((ROOT / name).read_text(encoding='utf8'))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and
                    node.func.id in ('_', 'N_') and node.args and
                    isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                messages.add(node.args[0].value)
    for po in sorted((ROOT / 'addon/synth/locale').glob('*/LC_MESSAGES/nvda.po')):
        data = compile_po(po)
        catalog = gettext.GNUTranslations(io.BytesIO(data))
        for message in messages:
            if message not in catalog._catalog:
                raise ValueError(f'Missing {po.parent.parent.name} translation: {message!r}')
            if re.findall(r'(?<!%)%s', message) != re.findall(r'(?<!%)%s', catalog.gettext(message)):
                raise ValueError(f'Invalid translated placeholder: {message!r}')
        changes[f'locale/{po.parent.parent.name}/LC_MESSAGES/nvda.mo'] = data
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.baseline) as old:
        if old.testzip() is not None or len(set(old.namelist())) != len(old.namelist()):
            raise ValueError('Baseline is corrupt')
        if json.loads(old.read('synthDrivers/reloqC/communityDictionaries/manifest.json'))['commit'] != '4c8fcd904eaa810a1e57e4837b626262313c3d69':
            raise ValueError('Unexpected dictionary snapshot')
        with zipfile.ZipFile(args.output, 'w') as new:
            for entry in old.infolist():
                new.writestr(entry, changes.pop(entry.filename, old.read(entry)))
            for name, data in changes.items():
                new.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(args.output) as result, zipfile.ZipFile(args.baseline) as old:
        if result.testzip() is not None or len(set(result.namelist())) != len(result.namelist()):
            raise ValueError('Preview is corrupt')
        if result.read('synthDrivers/reloqC/eci.dll') != old.read('synthDrivers/reloqC/eci.dll'):
            raise ValueError('The listening-tested engine changed')
    print(args.output, hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
