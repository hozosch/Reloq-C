"""Upgrade a real 2.3.0 Linux install and refresh its existing dictionaries."""
import argparse
import importlib.machinery
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from test_dictionaries import Server  # noqa: E402


def unpack(archive, directory):
    with tarfile.open(archive, 'r:gz') as source:
        names = {member.name.split('/', 1)[0] for member in source.getmembers()}
        assert len(names) == 1
        source.extractall(directory, filter='data')
    return directory / names.pop()


def install(source, environment):
    result = subprocess.run([str(source / 'install.sh'), '--user'], env=environment,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='reloq-previous-dictionaries-') as name:
        root = Path(name)
        old = unpack(args.previous, root / 'old')
        new = unpack(args.candidate, root / 'new')
        home = root / 'home'
        home.mkdir()
        config = home / '.config/speech-dispatcher'
        config.mkdir(parents=True)
        (config / 'speechd.conf').write_text('LogLevel 3\nDefaultModule espeak-ng\n')
        environment = {key: value for key, value in os.environ.items() if not key.startswith('XDG_')}
        environment['HOME'] = str(home)
        install(old, environment)
        dictionaries = home / '.local/share/reloq-c/dictionaries'
        legacy = (dictionaries / 'ENUmain.dic').read_bytes()
        own = dictionaries / 'DEURoot.dic'
        own.write_bytes(b'local word\tlocal pronunciation\n')
        install(new, environment)
        assert (dictionaries / 'ENUmain.dic').read_bytes() == legacy, 'upgrade overwrote the old volume'
        assert own.read_bytes() == b'local word\tlocal pronunciation\n', 'upgrade overwrote the local edit'
        program = home / '.local/bin/reloq-dictionaries-update'
        updater = importlib.machinery.SourceFileLoader('installed_upgrade_updater', str(program)).load_module()
        server = Server()
        server.data['ENUmain.dic'] += b'\nNewReleaseTest\t`[.1tEst]\n'
        result = updater.update(dictionaries, root / 'cache', fetch=server)
        assert 'ENUmain.dic' in result['updated'], result
        assert 'DEURoot.dic' in result['preserved'], result
        assert (dictionaries / 'ENUmain.dic').read_bytes() == server.data['ENUmain.dic']
        assert own.read_bytes() == b'local word\tlocal pronunciation\n'
    print('Linux 2.3.0 upgrade: old community data updated; local edits retained')


if __name__ == '__main__':
    main()
