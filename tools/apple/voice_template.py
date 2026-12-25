"""Append an uncompressed, fixed-size settings slot to a fresh unsigned ReLoq IPA."""
import json
import plistlib
from pathlib import Path
import sys
import zipfile

extension = "Payload/ReLoq C.app/PlugIns/ReLoqVoices.appex/"
slot = extension + "ReLoqVoiceSettings.json"
size = 65536


def prepare(path):
    with zipfile.ZipFile(path, "a") as archive:
        assert extension + "Info.plist" in archive.namelist()
        assert slot not in archive.namelist() and not archive.comment
        assert not any("/_CodeSignature/" in name for name in archive.namelist())
        # Keep this last, without extras, a data descriptor or compression.
        archive.writestr(zipfile.ZipInfo(slot), b" " * size)


def verify(original, personalized):
    with zipfile.ZipFile(original) as a, zipfile.ZipFile(personalized) as b:
        info = plistlib.loads(b.read("Payload/ReLoq C.app/Info.plist"))
        assert info.get("UIFileSharingEnabled") and info.get("LSSupportsOpeningDocumentsInPlace")
        assert a.namelist() == b.namelist() and a.namelist()[-1] == slot
        assert a.read(slot) == b" " * size
        for name in a.namelist():
            if name != slot:
                assert a.read(name) == b.read(name), name
        settings = json.loads(b.read(slot))
        assert settings["voices"]["Reed"]["headSize"] == 23
        assert settings["digitThreshold"] == 9 and settings["numberMode"] == 1
        assert settings["pauseMode"] == 2 and settings["sampleRateHertz"] == 22050
        print("Verified the personalized IPA, settings and all other entries")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        prepare(Path(sys.argv[1]))
    else:
        verify(Path(sys.argv[1]), Path(sys.argv[2]))
