"""Build dev25 update-test packages from the verified dev24 Windows build.

This developer-only packaging path preserves the user's approved dev24 engine,
dictionaries and translations. It is not a release build.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'addon'))
from pe_format import assert_x64_pe, assert_x86_64_elf, glibc_floor

BASELINE_SHA256 = 'f4d5f4d35058725a7136bc64b9295b7f135283425427e0b8189163e64b6c9c20'
BASELINE_COMMIT = '7f591a3283554891e272e074c5a04d79291797ae'
ENGINE = 'synthDrivers/reloqC/eci.dll'
LINUX_ENGINE = 'synthDrivers/reloqC/libreloq_eci.so'
PROBE = 'globalPlugins/reloqUpdateRestartProbe.py'
PLUGIN = 'globalPlugins/reloqCDictionaries/__init__.py'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--linux-library', type=Path)
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.source_commit):
        raise ValueError('Source commit must be a full Git SHA')
    if hashlib.sha256(args.baseline.read_bytes()).hexdigest() != BASELINE_SHA256:
        raise ValueError('The dev24 baseline does not match the verified build')
    manifest = (ROOT / 'addon/synth/manifest.ini').read_bytes()
    if b'version = "2.1.4-dev25"' not in manifest:
        raise ValueError('Unexpected candidate version')
    changes = {
        'manifest.ini': manifest,
        PLUGIN: (ROOT / 'addon/synth/globalPlugins/reloqCDictionaries/__init__.py').read_bytes(),
    }
    if args.probe:
        changes[PROBE] = (ROOT / 'tools/reloq_update_restart_probe.py').read_bytes()
    if args.linux_library:
        native = args.linux_library.read_bytes()
        assert_x86_64_elf(native)
        if glibc_floor(native) > (2, 35):
            raise ValueError(f'Linux library requires GLIBC {glibc_floor(native)}')
        changes[LINUX_ENGINE] = native
    source = {
        'source_commit': args.source_commit,
        'source_url': f'https://github.com/hozosch/Reloq-C/tree/{args.source_commit}',
        'build': ('Linux native build plus dev24 translations and dictionaries' if args.linux_library
                  else 'verified dev24 Windows engine plus updater changes'),
        'build_epoch': int(time.time()),
        'dev24_baseline_commit': BASELINE_COMMIT,
        'offline_update_test_helper': args.probe,
    }
    changes['doc/source.json'] = (json.dumps(source, indent=2) + '\n').encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.baseline) as old:
        if old.testzip() is not None or len(set(old.namelist())) != len(old.namelist()):
            raise ValueError('Baseline archive is corrupt or has duplicate names')
        old_source = json.loads(old.read('doc/source.json'))
        if old_source['source_commit'] != BASELINE_COMMIT:
            raise ValueError('Unexpected dev24 source commit')
        assert_x64_pe(old.read(ENGINE))
        if PROBE in old.namelist() or LINUX_ENGINE in old.namelist():
            raise ValueError('Unexpected baseline contents')
        with zipfile.ZipFile(args.output, 'w') as out:
            for info in old.infolist():
                if args.linux_library and info.filename == ENGINE:
                    continue
                out.writestr(info, changes.pop(info.filename, old.read(info)))
            for name, data in changes.items():
                compression = zipfile.ZIP_LZMA if name == LINUX_ENGINE else zipfile.ZIP_DEFLATED
                out.writestr(name, data, compress_type=compression)
    with zipfile.ZipFile(args.output) as package, zipfile.ZipFile(args.baseline) as old:
        if package.testzip() is not None or len(set(package.namelist())) != len(package.namelist()):
            raise ValueError('Candidate archive is corrupt or has duplicate names')
        for name in old.namelist():
            if name in ('manifest.ini', 'doc/source.json', PLUGIN) or (args.linux_library and name == ENGINE):
                continue
            if package.read(name) != old.read(name):
                raise ValueError(f'Unexpected change to {name}')
        if (PROBE in package.namelist()) != args.probe:
            raise ValueError('Unexpected test helper state')
    print(json.dumps({'path': str(args.output), 'bytes': args.output.stat().st_size,
                      'sha256': hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      'linux': bool(args.linux_library), 'offline_probe': args.probe}))


if __name__ == '__main__':
    main()
