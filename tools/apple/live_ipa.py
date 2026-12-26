"""Prepare the App Group request for iOS installers that inspect signatures.

The temporary ad-hoc signatures convey the requested entitlement. The user
still signs both targets with their own authorized group before installation.
Never edit the unsigned IPA used by the on-device settings exporter.
"""
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import zipfile

GROUPS = 'com.apple.security.application-groups'
EXTENSION = Path('PlugIns/ReLoqVoices.appex')


def requests(app):
    """Require one consistent group and limit this package to that entitlement."""
    groups = []
    for target in (app, app / EXTENSION):
        info = plistlib.loads((target / 'Info.plist').read_bytes())
        name = info.get('ReLoqAppGroup')
        if not isinstance(name, str) or not name.startswith('group.') or '$(' in name:
            raise ValueError(f'No resolved App Group for {target.name}')
        groups.append(name)
        if (target / 'embedded.mobileprovision').exists():
            raise ValueError(f'Unexpected provisioning profile in {target.name}')
    if groups[0] != groups[1]:
        raise ValueError('Different App Groups in app and extension')
    return {GROUPS: [groups[0]]}


def build(source, destination):
    entitlements = requests(source)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        app = root / 'Payload' / source.name
        app.parent.mkdir()
        subprocess.run(['ditto', str(source), str(app)], check=True)
        request = root / 'groups.plist'
        request.write_bytes(plistlib.dumps(entitlements))
        # Sign nested code first. Use neither a developer identity nor a profile.
        for bundle in (app / EXTENSION, app):
            subprocess.run(['codesign', '--force', '--sign', '-', '--timestamp=none',
                            '--generate-entitlement-der', '--entitlements', str(request),
                            str(bundle)], check=True)
        for bundle in (app / EXTENSION, app):
            subprocess.run(['codesign', '--verify', '--strict', str(bundle)], check=True)
            # The default display format on current macOS is human-readable.
            data = subprocess.check_output(['codesign', '-d', '--entitlements', '-', '--xml',
                                            str(bundle)])
            if plistlib.loads(data, fmt=plistlib.FMT_XML) != entitlements:
                raise ValueError(f'Unexpected App Group request for {bundle.name}')
        subprocess.run(['zip', '-qry', str(destination.resolve()), 'Payload'], cwd=root, check=True)
    with zipfile.ZipFile(destination) as ipa:
        for bundle in (app / EXTENSION, app):
            ipa.getinfo(str(bundle.relative_to(root) / '_CodeSignature/CodeResources'))
        if ipa.testzip() is not None or any(n.endswith(('embedded.mobileprovision', 'ReLoqVoiceSettings.json'))
                                            for n in ipa.namelist()):
            raise ValueError('Invalid live settings IPA')
    print('Verified both App Group requests and the separate live settings IPA')


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
