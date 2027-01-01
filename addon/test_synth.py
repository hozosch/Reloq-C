"""Package and asynchronous NVDA driver checks without a Windows NVDA host."""

from __future__ import annotations

import builtins
import ctypes
import gettext
from dataclasses import replace
import importlib
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
import types
from unittest import mock
import zipfile

from pe_format import assert_x64_pe
from build_synth import build, linux_platform, PLATFORMS
from nvda_test_api import (
    configuration_manager, install as install_nvda_contract, load as load_nvda_api,
)


ROOT = Path(__file__).resolve().parents[1]


def fake_module(name, **attributes):
    result = types.ModuleType(name)
    vars(result).update(attributes)
    sys.modules[name] = result
    return result


def until(predicate, seconds=2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.002)
    raise AssertionError("NVDA driver worker did not finish")


class Player:
    def __init__(self, **kwargs):
        assert kwargs == dict(channels=1, samplesPerSec=kwargs["samplesPerSec"],
                              bitsPerSample=16, outputDevice="default")
        assert kwargs["samplesPerSec"] in (8000,11025,16000,22050,32000,44100,48000)
        self.sample_rate = kwargs["samplesPerSec"]
        self.buffers = []
        self.callbacks = []
        self.stops = 0
        self.closed = False
        self.paused = False
        self.cv = threading.Condition()

    def feed(self, pcm, onDone=None):
        with self.cv:
            self.buffers.append(pcm)
            self.callbacks.append(onDone)
            self.cv.notify_all()

    def play_one(self):
        with self.cv:
            callback = self.callbacks.pop(0)
            self.cv.notify_all()
        callback()

    def idle(self):
        with self.cv:
            assert self.cv.wait_for(lambda: not self.callbacks, 2)

    def stop(self):
        with self.cv:
            self.stops += 1
            self.callbacks.clear()
            self.cv.notify_all()

    def pause(self, switch):
        self.paused = switch

    def close(self):
        self.closed = True


class Engine:
    instances = []

    def __init__(self, path, *, native_voice=False, lexicon_path=None,
                 dialect=0x40000, encoding="cp1252"):
        assert Path(path).name == LIBRARY_NAME
        assert native_voice
        assert dialect in (0x40000, 0x10000, 0x10001, 0x20000, 0x20001, 0x30000, 0x30001, 0x50000, 0x70000, 0x90000, 0x60000, 0x60001, 0x80000, 0xa0000, 0x120000, 0x130000, 0x140000) and encoding == "utf-8"
        assert lexicon_path is None
        self.dialect = dialect
        self.parts = []
        self.closed = False
        self.cancelled = False
        self.parameters = []
        self.dictionary_paths = []
        self.dictionary_paths_at_speak = []
        self.__class__.instances.append(self)

    def speak(self, parts, on_pcm, on_index):
        self.parts.append(tuple(parts))
        self.dictionary_paths_at_speak.append(tuple(self.dictionary_paths))
        for part in parts:
            if type(part).__name__ == "EciText" and part.text:
                on_pcm(part.text.encode("utf8"))
            elif type(part).__name__ == "EciIndex":
                on_index(part.value)
        return True

    def cancel(self):
        self.cancelled = True

    def set_dictionary_path(self, path):
        self.dictionary_paths.append(path)

    def set_parameter(self, parameter, value):
        self.parameters.append((parameter, value))

    def close(self):
        self.closed = True


# The engine library the package under test carries: eci.dll or libreloq_eci.so.
LIBRARY_NAME = "eci.dll"


def main(inspect_adapter=None, dll_path=None, inspect_only=False, package_path=None, persian_package=False,
         platform="windows"):
    global LIBRARY_NAME
    _tag, LIBRARY_NAME, check_library, _build = PLATFORMS[platform]
    library_entry = "synthDrivers/reloqC/" + LIBRARY_NAME
    if platform.startswith("linux") and not sys.platform.startswith("linux"):
        raise SystemExit("the Linux package is tested on Linux")
    # ctypes keeps a loaded Windows module mapped until process exit, even
    # after all ECI handles/threads are closed. The native fixture must not
    # turn that expected file lock into a failed behavioural test.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=inspect_only and sys.platform == "win32") as directory:
        path = Path(directory)
        package = package_path or path / "synth.nvda-addon"
        if package_path is None:
            build(package, dll_path or ROOT / "eci" / LIBRARY_NAME, refresh_dictionaries=False,
                  platform=platform)
            # A normal build re-resolves master even when all verified Git blobs
            # already match. Reuse avoids redundant downloads, never the head check.
            import build_synth as builder
            from test_dictionaries import Server
            from _reloq_dictionaries import fetch_master, validate_snapshot
            server = Server()
            server.commit = validate_snapshot(ROOT / "data/community")["commit"]
            with mock.patch.object(builder, "fetch_master", side_effect=lambda cache, **kwargs: fetch_master(cache, fetch=server)):
                build(package, dll_path or ROOT / "eci" / LIBRARY_NAME, platform=platform)
            assert len(server.calls) == 1 and server.calls[0].endswith("/branches/master")
        with zipfile.ZipFile(package) as archive:
            names = set(archive.namelist())
            assert "synthDrivers/reloqC/__init__.py" in names
            assert library_entry in names
            assert not any(name.endswith((".dll", ".so")) and name != library_entry for name in names)
            assert archive.getinfo(library_entry).compress_type == zipfile.ZIP_LZMA
            assert all(info.compress_type == zipfile.ZIP_DEFLATED for info in archive.infolist()
                       if info.filename != library_entry)
            wordseg = "synthDrivers/reloqC/wordseg-data/"
            american = (ROOT / "nvda/wordseg-data/enus-pieces").read_bytes()
            british = (ROOT / "nvda/wordseg-data/engb-pieces").read_bytes()
            assert archive.read(wordseg + "enus-pieces") == american
            assert (wordseg + "engb-pieces" in names) == (british != american)
            if british != american:
                assert archive.read(wordseg + "engb-pieces") == british
            assert not any(name.endswith(".rlex") for name in names)
            assert "synthDrivers/reloqC/_reloq_unicode.py" not in names
            assert "doc/licenses/Unicode-LICENSE.txt" in names
            assert "doc/licenses/FestCat-LICENSE.txt" in names
            licenses={"doc/licenses/OpenEVV-LICENSE.txt", "doc/licenses/OpenEVV-NOTICE.txt",
                      "doc/licenses/OpenEVV-wordseg-LICENSE.txt", "doc/licenses/OpenEVV-wordseg-NOTICE.txt"}
            assert licenses<=set(names)
            assert not any("openevv" in name.lower() for name in names if name not in licenses)
            assert "locale/de/LC_MESSAGES/nvda.mo" in names
            assert "locale/de/manifest.ini" in names
            if persian_package:
                assert b"Persian and Pinglish test" in archive.read("manifest.ini")
                assert "Persisch- und Pinglish-Test" in archive.read("locale/de/manifest.ini").decode("utf-8")
                assert "synthDrivers/reloqC/_persian/nvda_driver_probe.py" in names
            else:
                assert b'name = "reloqC"' in archive.read("manifest.ini"), "upgrade identity changed"
                assert b'summary = "ReLoq C"' in archive.read("manifest.ini"), "add-on name is inconsistent"
                assert b'Karl Eick and ReLoq C contributors' in archive.read("manifest.ini")
                assert 'summary = "ReLoq C"' in archive.read("locale/de/manifest.ini").decode("utf-8")
                assert b"sixteen language variants" in archive.read("manifest.ini")
                assert "Japanisch" in archive.read("locale/de/manifest.ini").decode("utf-8")
                assert "Griechisch" in archive.read("locale/de/manifest.ini").decode("utf-8")
            assert "globalPlugins/reloqCDictionaries/__init__.py" in names
            assert not any("__pycache__" in name or name.endswith(".pyc")
                           for name in names)
            # Linda warns about add-ons that do not list Linux.
            listed = [line for line in archive.read("manifest.ini").decode("utf-8").splitlines()
                      if line.startswith("platforms")]
            assert listed == (["platforms = linux"] if platform.startswith("linux") else []), listed
            check_library(archive.read(library_entry))
            archive.extractall(path)

        ui_language = sys.argv[1] if len(sys.argv) > 1 else "en"
        translation = gettext.translation("nvda", path / "locale", languages=[ui_language], fallback=True)

        def init_translation():
            # NVDA injects the add-on catalog into the CALLER's globals, not
            # into builtins. Exercise that boundary with the packaged MO file.
            sys._getframe(1).f_globals["_"] = translation.gettext

        fake_module("addonHandler", initTranslation=init_translation)

        class IndexCommand:
            def __init__(self, index):
                self.index = index

        class BreakCommand:
            def __init__(self, time):
                self.time = time

        class PhonemeCommand:
            def __init__(self, text):
                self.text = text

        class CharacterModeCommand:
            def __init__(self, state):
                self.state = state

        class PitchCommand:
            def __init__(self, multiplier=1.0):
                self.multiplier = multiplier

        class LangChangeCommand:
            def __init__(self, lang):
                self.lang = lang

        notifications = []
        ui_messages = []
        players = []
        fake_module("autoSettingsUtils", __path__=[])
        fake_module("autoSettingsUtils.driverSetting",
                    DriverSetting=lambda name, label, **kwargs: (name, label),
                    BooleanDriverSetting=lambda name, label, **kwargs: (name, label))
        fake_module("autoSettingsUtils.utils",
                    StringParameterInfo=lambda id, label: types.SimpleNamespace(id=id, displayName=label))
        fake_module("config", conf={"audio": {"outputDevice": "default"}})
        fake_module("ui", message=ui_messages.append)
        fake_module("logHandler", log=types.SimpleNamespace(
            info=lambda *args, **kw: None,
            error=lambda *args, **kw: notifications.append(("error", args)),
            warning=lambda *args, **kw: notifications.append(("warning", args))))
        fake_module("nvwave", WavePlayer=lambda **kw: players.append(Player(**kw)) or players[-1])
        fake_module("speech", __path__=[])
        class Filter:
            def __init__(self):
                self.handlers = []

            def register(self, handler):
                assert handler not in self.handlers
                self.handlers.append(handler)

            def unregister(self, handler):
                self.handlers.remove(handler)

            def apply(self, value):
                for handler in self.handlers[:]:
                    value = handler(value)
                return value

            def notify(self, **kwargs):
                for handler in self.handlers[:]:
                    handler(**kwargs)

        fake_module("speech.extensions", filter_speechSequence=Filter(), pre_speech=Filter())
        fake_module("speech.commands", IndexCommand=IndexCommand,
                    BreakCommand=BreakCommand, PhonemeCommand=PhonemeCommand,
                    CharacterModeCommand=CharacterModeCommand,
                    PitchCommand=PitchCommand, LangChangeCommand=LangChangeCommand)
        class Action:
            def __init__(self, name):
                self.name = name

            def notify(self, **kw):
                notifications.append((self.name, kw))

        fake_module("synthDriverHandler",
                    SynthDriver=type("BaseSynth", (), {
                        "VoiceSetting": classmethod(lambda cls: ("voice",)),
                        "RateSetting": classmethod(lambda cls: ("rate",)),
                        "RateBoostSetting": classmethod(lambda cls: ("rateBoost",)),
                        "PitchSetting": classmethod(lambda cls: ("pitch",)),
                        "InflectionSetting": classmethod(lambda cls: ("inflection",)),
                        "VolumeSetting": classmethod(lambda cls: ("volume",)),
                    }),
                    VoiceInfo=lambda *args: args,
                    synthDoneSpeaking=Action("done"),
                    synthIndexReached=Action("index"))
        original_translate = getattr(builtins, "_", None)
        builtins._ = lambda value: value
        real_settings, SettingsPanel = install_nvda_contract()
        active_driver = []
        sys.modules["synthDriverHandler"].getSynth = lambda: active_driver[0]
        commands = load_nvda_api("speech.commands", "speech/commands.py")
        IndexCommand, BreakCommand = commands.IndexCommand, commands.BreakCommand
        PhonemeCommand, PitchCommand = commands.PhonemeCommand, commands.PitchCommand
        CharacterModeCommand, LangChangeCommand = commands.CharacterModeCommand, commands.LangChangeCommand
        sys.path.insert(0, str(path))
        try:
            with (mock.patch.object(ctypes, "sizeof", return_value=8),
                  mock.patch.object(ctypes, "WinDLL", create=True,
                                    return_value=object())):
                driver_module = importlib.import_module("synthDrivers.reloqC")
                for percent in range(101):
                    assert driver_module._native_speed(percent) == round(float(percent) / 100 * 110 + 40)
                    previous = 40 + (116 * percent + 50) // 100
                    assert driver_module._native_speed(percent, True) == min(250, (8 * previous + 2) // 5)
                driver_module.DirectEciEngine = Engine
                # The driver selects the library its package carries; the
                # Linux check really loads the extracted shared object.
                assert driver_module.DLL.name == LIBRARY_NAME
                updates = importlib.import_module("synthDrivers.reloqC._reloq_updates")
                assert updates.installed_platform() == PLATFORMS[platform][0]
                assert updates.PACKAGE.fullmatch(f"reloq-c-synth-{PLATFORMS[platform][0]}-9.9.9.nvda-addon")
                assert driver_module.SynthDriver.check()
                with mock.patch.object(ctypes, "sizeof", return_value=4):
                    assert not driver_module.SynthDriver.check()

                fake_module("globalVars", appArgs=types.SimpleNamespace(configPath=str(path / "profile")))
                if inspect_only:
                    inspect_adapter(driver_module)
                    assert not sys.modules["speech.extensions"].filter_speechSequence.handlers
                    return
                driver = driver_module.SynthDriver()
                active_driver.append(driver)
                assert driver.name == "reloqC"
                assert driver._get_language() == "de_DE"
                assert driver.voice == "1"
                assert list(driver.availableVoices) == list(map(str, range(1, 9)))
                assert driver.description == "ReLoq C"
                assert driver.availableLanguages["de_DE"].displayName == "German"
                assert isinstance(driver.availableLanguages["de_DE"], sys.modules["synthDriverHandler"].LanguageInfo)
                assert [v.displayName for v in driver.availableVoices.values()] == [
                    "Reed", "Shelly", "Bobby", "Rocko", "Glen", "Sandy", "Grandma", "Grandpa"]
                assert driver.availablePausemodes["1"].displayName == translation.gettext("Only at text end")
                assert driver.availableSamplerates["1"].displayName == translation.gettext("11.025 kHz")
                head_setting = next(item for item in driver.supportedSettings if item.id == "headSize")
                assert head_setting.displayNameWithAccelerator == translation.gettext("&Head size")
                question_setting = next(item for item in driver.supportedSettings if item.id == "originalQuestions")
                assert question_setting.displayNameWithAccelerator == translation.gettext("Use original &question intonation")
                mellow_setting = next(item for item in driver.supportedSettings if item.id == "mellowMode")
                assert mellow_setting.displayNameWithAccelerator == translation.gettext("&Mellow mode (16 kHz and above)")
                clock_setting = next(item for item in driver.supportedSettings if item.id == "originalAcousticClock")
                assert clock_setting.displayNameWithAccelerator == translation.gettext("Use &original Eloquence acoustic timing (5 ms)")
                assert clock_setting.availableInSettingsRing and clock_setting.useConfig
                driver.voice = "deu_experimental"
                assert driver.voice == "1", "old voice IDs must migrate"
                driver.voice = "262144:1"
                assert driver.voice == "1"
                assert PitchCommand in driver.supportedCommands
                assert CharacterModeCommand in driver.supportedCommands
                assert [setting.id for setting in driver.supportedSettings] == [
                    "language", "voice", "rate", "rateBoost", "originalAcousticClock", "pitch", "inflection", "pitchDeclination", "volume", "volumeBoost", "headSize", "roughness", "breathiness", "abbreviationDictionary", "phrasePrediction", "originalQuestions", "voiceTags", "ignoreSSML", "smartSymbols", "readEmoji", "smartEmoji", "_dictionaryCommunity", "numberMode", "digitThreshold", *[k for k, _, _ in driver_module.CUSTOM_PAUSES], "_nativePauseDefaults", "sampleRate", "mellowMode", "_acousticClockMask", "_pitchHertz", "_pitchInHertz", "_rateWpm", "_rateInWpm", "_eqEnabled", "_eqPreset", "_eqCustomLow", "_eqCustomMid", "_eqCustomHigh", *[f"_eqFilter{i}{field}" for i in range(1,6) for field in ("Enabled","Frequency","Gain","Width")], "_wordSegmentation", "_camelCase", "_camelDictionaryPriority"]
                assert driver.supportedSettings[0].availableInSettingsRing
                decline_setting = next(item for item in driver.supportedSettings if item.id == "pitchDeclination")
                assert decline_setting.availableInSettingsRing
                assert (decline_setting.minVal, decline_setting.maxVal, decline_setting.minStep,
                        decline_setting.normalStep, decline_setting.defaultVal) == (0, 100, 1, 5, 100)
                assert not any(hasattr(driver, '_'+name) for name in
                               ('glideOpening', 'glideBackness', 'glideSoftness'))
                driver.initSettings()
                panel = SettingsPanel(driver)
                for setting in driver.supportedSettings:
                    value = getattr(driver, setting.id)
                    if type(setting) is real_settings.DriverSetting:
                        control = panel.make(setting, driver)
                        assert control.selection is not None, setting.id
                        choices = getattr(driver, f"available{setting.id.capitalize()}s")
                        assert value in choices and all(v.displayName for v in choices.values())
                # The optional setting applies a bundled native dictionary set
                # immediately; failed network refreshes cannot stall speech.
                from urllib.error import URLError
                fake_module("globalVars", appArgs=types.SimpleNamespace(configPath=str(path / "profile")))
                real_updater = driver_module.CommunityDictionaries
                def offline(*args, **kwargs):
                    raise URLError("offline test")
                def updater(*args, **kwargs):
                    return real_updater(*args, **kwargs, fetch=offline)
                driver._dictionary_updater.close()
                driver._dictionary_updater = None
                with mock.patch.object(driver_module, "CommunityDictionaries", side_effect=updater):
                    driver.communityDictionaries = True
                    until(lambda: any(instance.dictionary_paths and instance.dictionary_paths[-1] is not None for instance in Engine.instances))
                    worker = next(instance for instance in Engine.instances if instance.dictionary_paths and instance.dictionary_paths[-1] is not None)
                    manager = driver.dictionary_manager()
                    assert manager.bundled == driver_module.DLL.with_name("communityDictionaries")
                    assert manager.cache == manager.bundled / ".cache"
                    assert Path(worker.dictionary_paths[-1]).parent == manager.cache
                    assert manager.settings_path == path / "profile" / "reloqCDictionaries.json"
                    assert not (path / "profile" / "reloqCommunityDictionaries").exists()
                    until(lambda: any(item[0] == "warning" and item[1][0].startswith("Community dictionary refresh failed") for item in notifications))
                    notifications[:] = [item for item in notifications if not (
                        item[0] == "warning" and item[1][0].startswith("Community dictionary refresh failed"))]
                    driver.cancel()
                    driver.communityDictionaries = False
                    until(lambda: worker.dictionary_paths[-1] is None)
                assert driver.communityDictionaries is False
                # The same real NVDA GUI method rejects the shipped 0.2.54 getter.
                legacy_namespace = {"__file__": driver_module.__file__,
                    "__name__": "synthDrivers.reloqC.legacy", "__package__": "synthDrivers.reloqC"}
                # This historical GUI fixture imports the old normalizer;
                # load it only for the fixture, never into the new package.
                legacy_name = "synthDrivers.reloqC._reloq_unicode"
                spec = importlib.util.spec_from_file_location(legacy_name, ROOT / "nvda/_reloq_unicode.py")
                legacy_module = importlib.util.module_from_spec(spec)
                sys.modules[legacy_name] = legacy_module
                spec.loader.exec_module(legacy_module)
                exec((ROOT / "addon/testdata/reloq-0.2.54-driver.py").read_text(encoding="utf-8"), legacy_namespace)
                legacy = legacy_namespace["SynthDriver"].__new__(legacy_namespace["SynthDriver"])
                legacy._pauseMode = "0"
                setting = next(s for s in legacy.supportedSettings if s.id == "pauseMode")
                try:
                    SettingsPanel(legacy).make(setting, legacy)
                except AttributeError as error:
                    assert "availablePausemodes" in str(error)
                else:
                    raise AssertionError("test did not reproduce the reported 0.2.54 failure")
                assert set(driver.availableLanguages) == {"de_DE", "en_US", "en_GB", "es_ES", "es_MX", "fr_FR", "fr_CA", "it_IT", "pt_BR", "fi_FI", "ja_JP", "ko_KR", "zh_CN", "el_GR", "an_ES", "ca_ES"}
                assert list(driver.availableLanguages) == ["zh_CN", "de_DE", "en_GB", "en_US", "es_MX", "es_ES", "fi_FI", "fr_FR", "fr_CA", "it_IT", "ja_JP", "ko_KR", "pt_BR", "el_GR", "an_ES", "ca_ES"]
                assert driver_module.language_for("en", 0x40000) == 0x10000
                assert driver_module.language_for("zh-TW", 0x40000) == 0x60000
                assert driver_module.language_for("zh-HK", 0x40000) == 0x60000
                assert driver_module.language_for("zh-Hans", 0x40000) == 0x60000
                assert driver_module.language_for("zh-Hant", 0x40000) == 0x60000
                assert driver.languageIsSupported("de-AT")
                assert driver.languageIsSupported("en-US")
                assert driver.languageIsSupported("pt-BR")
                assert driver.languageIsSupported("fi-FI")
                assert driver.availableLanguages["pt_BR"].displayName == "Brazilian Portuguese"
                assert driver.availableLanguages["fi_FI"].displayName == "Finnish"
                assert LangChangeCommand in driver.supportedCommands
                assert driver_module._parts(["Ein", LangChangeCommand("de-AT"),
                    " Satz", LangChangeCommand("hu-HU"), " bleibt", LangChangeCommand(None),
                    " zusammen."]) == [driver_module.EciText("Ein Satz bleibt zusammen.")]
                assert driver.availableLanguages["en_US"].displayName == "American English"
                assert driver_module._parts(["Hello", LangChangeCommand("en-US"), "world",
                    LangChangeCommand(None), "Hallo"]) == [driver_module.EciText("Hello"), driver_module.EciLanguage(65536,"1"),
                    driver_module.EciText("world"), driver_module.EciLanguage(262144,"1"), driver_module.EciText("Hallo")]
                # The optional text adapter follows language and character
                # mode boundaries and must not split speech-dictionary output.
                keys = {0x10000: frozenset({"cgroup"}), 0x10001: frozenset()}
                transform = lambda text, lang: driver._segment_text(text, lang, keys)
                guarded = driver_module.SegmentationGuard
                result = driver_module._parts(["usrdct", LangChangeCommand("en-US"),
                    "usrdct cgroup", guarded(True), " fdopen", guarded(False), " tmpfiles",
                    CharacterModeCommand(True), "usrdct", CharacterModeCommand(False),
                    LangChangeCommand(None), " usrdct"], text_transform=transform)
                assert result == [driver_module.EciText("usrdct"), driver_module.EciLanguage(65536, "1"),
                    driver_module.EciText("U S R D C T cgroup"), driver_module.EciText(" fdopen", False, None, True),
                    driver_module.EciText(" T M P files "), driver_module.EciText("usrdct", True),
                    driver_module.EciLanguage(262144, "1"), driver_module.EciText(" usrdct")], result
                original_imports = driver._imported_dictionaries
                class Imported:
                    records = (object(),)
                    def matches(self, text, language, voice): return language == 0x40000 and text == "nvda"
                    def process(self, text, language, voice): return "custom" if self.matches(text, language, voice) else text
                driver._imported_dictionaries = Imported()
                driver._wordSegmentation = True
                fake_module("speechDictHandler", dictionaries={})
                saved_keys = driver._wordseg_keys
                driver._wordseg_keys = None
                result = driver._protect_tags(["nvda", LangChangeCommand("en-US"), "nvda"])
                assert isinstance(result[0], guarded) and result[1] == "custom" and isinstance(result[2], guarded)
                assert result[3].lang == "en-US" and result[4] == "nvda"
                # Keep mixed-case spelling intact until the shared C core sees it.
                builtin = [types.SimpleNamespace(pattern=pattern, compiled=re.compile(pattern), replacement=" ", type=1)
                           for pattern in (r"(?=[A-Z])(?<=[a-z])", r"(?=[A-Z][a-z])(?<=[A-Z])",
                                           r"(?=\d)(?<=[^\W\d])")]
                speech_dicts = fake_module("speechDictHandler", dictionaries={"builtin": builtin, "default": []})
                driver._wordseg_keys = {0x40000: frozenset({"meinwort"}), 0x10000: frozenset()}
                driver._camelCase = True
                result = driver._protect_tags(["MeinWort und meinTest"])
                assert isinstance(result[0], driver_module.NativeDictionaryWord) and result[0].text == "MeinWort"
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "meinTest" for item in result), result
                parts = driver_module._parts(result)
                assert "".join(part.text for part in parts if isinstance(part, driver_module.EciText)) == "MeinWort und meinTest  ", parts
                # Model NVDA's actual built-in substitutions between its
                # early filter and the synth driver's speak call.
                processed = []
                for item in result:
                    if isinstance(item, str):
                        for entry in builtin:
                            item = entry.compiled.sub(entry.replacement, item)
                    processed.append(item)
                assert driver_module._parts(processed) == parts
                # Recognized acronyms are protected across all switch
                # combinations, while other CamelCase requires its option.
                for lang, segment, camel in (("de-DE", False, False), ("de-DE", False, True),
                                             ("de-DE", True, True),
                                             ("en-US", False, False), ("en-US", False, True), ("en-US", True, False),
                                             ("en-US", True, True)):
                    driver._wordSegmentation, driver._camelCase = segment, camel
                    words = ("CDs", "DVDs", "IDs", "PDFs", "URLs", "PACs", "FAQs", "SMSs", "MP3", "CDs3")
                    if camel or (segment and lang == "en-US"):
                        words += ("BlindCDs",)
                    for word in words:
                        result = driver._protect_tags([LangChangeCommand(lang), word])
                        assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == word
                                   for item in result), (lang, word, result)
                        processed = []
                        for item in result:
                            if isinstance(item, str):
                                for entry in builtin:
                                    item = entry.compiled.sub(entry.replacement, item)
                            processed.append(item)
                        actual = "".join(part.text for part in driver_module._parts(processed)
                                         if isinstance(part, driver_module.EciText))
                        assert actual.strip() == word, (lang, word, actual)
                # Personal NVDA dictionaries retain precedence.
                entry = types.SimpleNamespace(pattern="CDs", replacement="Scheiben", type=0,
                                              compiled=re.compile("CDs"))
                speech_dicts.dictionaries["default"] = [entry]
                result = driver._protect_tags(["CDs"])
                assert any(isinstance(item, guarded) and item.enabled for item in result), result
                assert not any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "CDs"
                               for item in result), result
                driver._wordSegmentation = driver._camelCase = False
                assert driver._protect_tags(["CDs"]) == ["CDs"]
                speech_dicts.dictionaries["default"] = []
                saved_imports = driver._imported_dictionaries
                class EmptyImported:
                    records = ()
                    def matches(self, *_args): return False
                    def process(self, text, *_args): return text
                driver._imported_dictionaries = EmptyImported()
                driver._wordseg_keys = None
                driver._wordSegmentation = driver._camelCase = False
                result = driver._protect_tags(["CDs"])
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "CDs"
                           for item in result), result
                assert driver._protect_tags(["normal text"]) == ["normal text"]
                driver._wordseg_keys = {0x40000: frozenset({"meinwort"}), 0x10000: frozenset()}
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "CDs"
                           for item in driver._protect_tags(["CDs"]))
                assert builtin[1].compiled.sub(builtin[1].replacement, "CDs") == "C Ds"
                # The speech viewer receives original strings, and callers'
                # lists remain unchanged when late protection is applied.
                extensions = sys.modules["speech.extensions"]
                call = "Incoming voice call from <say-as interpret-as='telephone'>Rahul Tomar</say-as>"
                assert driver.ignoreSSML is False
                driver.ignoreSSML = True
                idx = IndexCommand(86)
                original = [call, idx, CharacterModeCommand(True), "<speak>X</speak>"]
                prepared = extensions.filter_speechSequence.apply(original)
                assert [x for x in prepared if isinstance(x, str)][0] == call
                extensions.pre_speech.notify(speechSequence=prepared, symbolLevel=100, priority=0)
                assert original[0] == call and prepared[0] == "Incoming voice call from Rahul Tomar"
                assert prepared[1] is idx and prepared[-1] == original[-1]
                driver.ignoreSSML = False
                # Exercise the late quote filter without changing global
                # symbol settings, the caller's list or the speech viewer.
                def quote_probe(sequence, level=100):
                    original = list(sequence)
                    prepared = extensions.filter_speechSequence.apply(sequence)
                    assert [s for s in prepared if isinstance(s, str)] == [s for s in sequence if isinstance(s, str)]
                    extensions.pre_speech.notify(speechSequence=prepared, symbolLevel=level, priority=0)
                    assert original == sequence
                    return [x.text for x in prepared if isinstance(x, driver_module.NativeDictionaryWord)]

                def ticks(locale, text, level):
                    if level == 300:
                        return text.replace("'", " tick ")
                    return re.sub(r"(?<!\w)'", " ", text)

                symbols = types.SimpleNamespace(SymbolLevel=types.SimpleNamespace(UNCHANGED=-1),
                                                processSpeechSymbols=ticks)
                with mock.patch.dict(sys.modules, {"characterProcessing": symbols}):
                    en = LangChangeCommand("en-US")
                    quoted = "'mystery illness'"
                    for tick in ("'", "’"):
                        assert quote_probe([en, "PMs" + tick + " passports"]) == ["PMs", tick + " "]
                    assert quote_probe([en, "PMs' passports"], 300) == ["PMs", " tick  "]
                    assert quote_probe([en, quoted]) == ["'"]
                    assert quote_probe([en, "'mystery ", IndexCommand(4), "illness'"]) == ["'"]
                    assert not quote_probe([en, quoted], 300)
                    assert not quote_probe([en, "Charles' car and Charles's car"])
                    assert not quote_probe([en, "Charles' car and 'more"])
                    assert not quote_probe([en, CharacterModeCommand(True), quoted])
                    assert not quote_probe([LangChangeCommand("de-DE"), quoted])
                    speech_dicts.dictionaries["default"] = [types.SimpleNamespace(type=0, compiled=re.compile(quoted))]
                    assert not quote_probe([en, quoted])
                    speech_dicts.dictionaries["default"] = []
                    symbols.processSpeechSymbols = lambda locale, text, level: text
                    assert not quote_probe([en, quoted])
                original_sequence = ["CDs und Text"]
                def copy_as_plain_list(sequence): return list(sequence)
                extensions.filter_speechSequence.register(copy_as_plain_list)
                prepared = extensions.filter_speechSequence.apply(original_sequence)
                assert prepared is not original_sequence
                viewer_text = ''.join(item for item in prepared if isinstance(item, str))
                extensions.pre_speech.notify(speechSequence=prepared, symbolLevel=None, priority=0)
                extensions.filter_speechSequence.unregister(copy_as_plain_list)
                assert original_sequence == ["CDs und Text"] and viewer_text == "CDs und Text"
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "CDs"
                           for item in prepared), prepared
                foreign = ["CDs"]
                extensions.pre_speech.notify(speechSequence=foreign, symbolLevel=None, priority=0)
                assert foreign == ["CDs"], foreign
                active_driver[0] = object()
                other_synth = ["CDs"]
                assert extensions.filter_speechSequence.apply(other_synth) is other_synth
                extensions.pre_speech.notify(speechSequence=other_synth, symbolLevel=None, priority=0)
                assert other_synth == ["CDs"], other_synth
                active_driver[0] = driver
                # ECI dictionary entries with a stock split are also kept
                # intact without enabling either segmentation option.
                driver._wordseg_keys = {0x40000: frozenset({"meinwort"}), 0x10000: frozenset()}
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "MeinWort"
                           for item in driver._protect_tags(["MeinWort"]))
                driver._camelCase = True
                speech_dicts.dictionaries["builtin"] = []
                assert not driver._nvda_builtin_splits_acronym("CDs")
                assert not any(isinstance(item, driver_module.NativeDictionaryWord)
                               for item in driver._protect_tags(["CDs"]))
                speech_dicts.dictionaries["builtin"] = builtin
                custom = types.SimpleNamespace(pattern="C Ds", replacement="Discs", type=0,
                                               compiled=re.compile("C Ds"))
                speech_dicts.dictionaries["builtin"] = builtin + [custom]
                assert not driver._nvda_builtin_splits_acronym("CDs")
                assert not any(isinstance(item, driver_module.NativeDictionaryWord)
                               for item in driver._protect_tags(["CDs"]))
                speech_dicts.dictionaries["builtin"] = builtin
                # An add-on speech dictionary after builtin must remain in
                # NVDA's pipeline even when it only matches the split form.
                after = types.SimpleNamespace(pattern="C Ds", replacement="Discs", type=0,
                                              compiled=re.compile("C Ds"))
                definitions = [types.SimpleNamespace(enabled=True, source=types.SimpleNamespace(value="builtin"), dictionary=builtin),
                               types.SimpleNamespace(enabled=True, source=types.SimpleNamespace(value="addon"), dictionary=[after])]
                speech_dicts.listAvailableSpeechDictDefinitions = lambda: definitions
                assert not driver._nvda_builtin_splits_acronym("CDs")
                assert not any(isinstance(item, driver_module.NativeDictionaryWord)
                               for item in driver._protect_tags(["CDs"]))
                del speech_dicts.listAvailableSpeechDictDefinitions
                driver._imported_dictionaries = saved_imports
                driver._wordSegmentation, driver._camelCase = True, True
                # NVDA gives object names and roles as separate text items.
                # It adds a separator to text items but not to SynthCommands.
                # Protecting a complete dictionary word must retain that
                # separator before the following role.
                result = driver._protect_tags(["MeinWort", "Fenster"])
                processed = []
                for item in result:
                    if isinstance(item, str):
                        for entry in builtin:
                            item = entry.compiled.sub(entry.replacement, item)
                        item += "  "
                    processed.append(item)
                assert "".join(part.text for part in driver_module._parts(processed)
                               if isinstance(part, driver_module.EciText)) == "MeinWort  Fenster  "
                result = driver._protect_tags([LangChangeCommand("en-US"), "UsRdCt TmpFiles"])
                assert [item.text for item in result if isinstance(item, driver_module.NativeDictionaryWord) and item.text.strip()][:2] == ["UsRdCt", "TmpFiles"], result
                driver._camelCase = False
                result = driver._protect_tags([LangChangeCommand("en-US"), "FdOpen"])
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "FdOpen" for item in result), result
                result = driver._protect_tags([LangChangeCommand("en-US"), "CGROUP TMPFILES"])
                assert result[1] == "CGROUP TMPFILES", result
                driver._camelCase = True
                result = driver._protect_tags([CharacterModeCommand(True), "meinTest", CharacterModeCommand(False)])
                assert result[1] == "meinTest", result
                for language in driver_module.LANGUAGES.values():
                    assert driver._segment_text("StraßenName HTTPServer", language, {}, False, True) == "Straßen Name HTTP Server"
                compound_dir = path / "native-compound-test"
                compound_dir.mkdir()
                (compound_dir / "DEUmain.dic").write_bytes(b"foo-BarBaz\tcustom pronunciation\n")
                driver._wordseg_keys = driver_module.dictionary_keys(compound_dir)
                result = driver._protect_tags(["vor foo-BarBaz und anderesWort"])
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "foo-BarBaz" for item in result), result
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "anderesWort" for item in result), result
                assert driver._segment_text("foo-BarBaz", driver_module.GERMAN, driver._wordseg_keys, False, True) == "foo-BarBaz"
                driver._wordseg_keys = {0x40000: frozenset({"meinwort"}), 0x10000: frozenset()}
                personal = types.SimpleNamespace(compiled=re.compile("meinTest"), type=0)
                speech_dicts.dictionaries["default"] = [personal]
                result = driver._protect_tags(["meinTest"])
                assert isinstance(result[0], guarded) and result[1] == "meinTest" and isinstance(result[2], guarded)
                result = driver._protect_tags(["meinTest und anderesWort"])
                assert isinstance(result[0], guarded) and result[1] == "meinTest und anderesWort", result
                assert driver_module._parts(result) == [driver_module.EciText("meinTest und anderesWort", False, None, True)]
                result = driver._protect_tags(["meinTest MeinWort und anderesWort"])
                assert isinstance(result[0], guarded) and result[1] == "meinTest MeinWort und anderesWort", result
                simple = types.SimpleNamespace(compiled=re.compile("meinTest"), type=0,
                                               pattern="meinTest", replacement="Ersatz")
                speech_dicts.dictionaries["default"] = [simple]
                result = driver._protect_tags(["meinTest anderesWort"])
                assert isinstance(result[0], guarded) and result[1] == "meinTest"
                assert any(isinstance(item, driver_module.NativeDictionaryWord) and item.text == "anderesWort" for item in result)
                processed = [simple.compiled.sub(simple.replacement, item) if isinstance(item, str) else item
                             for item in result]
                parts = driver_module._parts(processed)
                assert parts[0].text == "Ersatz" and parts[0].segmentation_guarded
                assert any(part.text == "anderesWort" and not part.segmentation_guarded for part in parts
                           if isinstance(part, driver_module.EciText))
                # With priority disabled an NVDA whole-word entry must not
                # replace the CamelCase source before the C core sees it.
                driver._camelDictionaryPriority = False
                result = driver._protect_tags(["meinTest anderesWort"])
                processed = [simple.compiled.sub(simple.replacement, item) if isinstance(item, str) else item
                             for item in result]
                parts = driver_module._parts(processed)
                assert any(part.text == "meinTest" and not part.segmentation_guarded for part in parts
                           if isinstance(part, driver_module.EciText)), parts
                assert not any(part.text == "Ersatz" for part in parts if isinstance(part, driver_module.EciText))
                class ImportedCamel:
                    records = (object(),)
                    def matches(self, text, language, voice): return "meinTest" in text
                    def process(self, text, language, voice): return text.replace("meinTest", "Importiert")
                driver._imported_dictionaries = ImportedCamel()
                result = driver._protect_tags(["vor meinTest danach"])
                parts = driver_module._parts(result)
                assert any(part.text == "meinTest" for part in parts if isinstance(part, driver_module.EciText)), parts
                assert not any("Importiert" in part.text for part in parts if isinstance(part, driver_module.EciText))
                driver._imported_dictionaries = saved_imports
                driver._camelDictionaryPriority = True
                phrase = types.SimpleNamespace(compiled=re.compile("meinTest und"), type=0)
                speech_dicts.dictionaries["default"] = [phrase]
                result = driver._protect_tags(["meinTest und anderesWort"])
                source = next(item for item in result if isinstance(item, str))
                assert source == "meinTest und anderesWort" and phrase.compiled.sub("eigene Aussprache", source) == "eigene Aussprache anderesWort"
                complex_entry = types.SimpleNamespace(compiled=re.compile(r"mein(?=Test)"), type=1)
                speech_dicts.dictionaries["default"] = [complex_entry]
                result = driver._protect_tags(["meinTest und anderesWort"])
                assert result[1] == "meinTest und anderesWort", result
                speech_dicts.dictionaries["default"] = [personal]
                definitions = [types.SimpleNamespace(enabled=True, source=types.SimpleNamespace(value="builtin"), dictionary=builtin),
                               types.SimpleNamespace(enabled=True, source=types.SimpleNamespace(value="default"), dictionary=[personal])]
                fake_module("speechDictHandler", listAvailableSpeechDictDefinitions=lambda:definitions)
                assert driver._matches_nvda_dictionary("meinTest")
                assert not driver._matches_nvda_dictionary("anderesWort")
                driver._camelCase = False
                driver._wordSegmentation = False
                driver._imported_dictionaries = original_imports
                driver._wordseg_keys = saved_keys
                german = driver_module.GERMAN
                english = replace(german, id=0x10000, locale="en_GB", name="Test only")
                catalog = {german.id: german, english.id: english}
                assert driver_module._parts(["Deutsch.", LangChangeCommand("en-US"),
                    "English.", LangChangeCommand(None), "Wieder deutsch."], languages=catalog) == [
                        driver_module.EciText("Deutsch."), driver_module.EciLanguage(0x10000, "1"), driver_module.EciText("English."),
                        driver_module.EciLanguage(0x40000, "1"), driver_module.EciText("Wieder deutsch.")]
                until(lambda: len(Engine.instances) == 1)
                until(lambda: len(Engine.instances[0].parameters) >= len(german.voices[0].parameters) + 11)
                assert Engine.instances[0].parameters == list(german.voices[0].parameters) + [(0x1007, 95), (0x1008, 65),
                                                          (0x1009, 30),
                                                          (0x100a, 100), (0x100d, 50), (0x100e, 0), (0x100f, 0), (0x1015, 0), (0x1036, 100), (0x1016, 0), (0x101b, 0)]
                driver._set_rate(70)
                driver._set_pitch(65)
                driver._set_inflection(75)
                driver._set_volume(85)

                class IgnoredCommand:
                    pass

                driver.speak(["Packte ", IndexCommand(12), IgnoredCommand(),
                              "Kippte.", IndexCommand(13)])
                until(lambda: len(players[0].buffers) == 2)
                worker = Engine.instances[0]
                assert worker.parameters == list(german.voices[0].parameters) + [(0x1007, 95), (0x1008, 65),
                                             (0x1009, 30), (0x100a, 100),
                                             (0x100d, 50), (0x100e, 0), (0x100f, 0), (0x1015, 0), (0x1036, 100), (0x1016, 0), (0x101b, 0),
                                             (0x1007, 117), (0x1008, 65),
                                             (0x1009, 75),
                                             (0x100a, 85)]
                assert driver._get_rate() == 70
                assert driver._get_pitch() == 65
                assert driver._get_inflection() == 75
                assert [tuple(type(x).__name__ for x in items)
                        for items in worker.parts] == [
                            ("EciText", "EciIndex", "EciText", "EciIndex")]
                assert [item.value for item in worker.parts[0]
                        if isinstance(item, driver_module.EciIndex)] == [12, 13]
                assert not notifications
                players[0].play_one()
                assert [(kind, data.get("index")) for kind, data in notifications] == [
                    ("index", 12)]
                players[0].play_one()
                until(lambda: notifications and notifications[-1][0] == "done")
                assert [(kind, data.get("index")) for kind, data in notifications] == [
                    ("index", 12), ("index", 13), ("done", None)]

                paragraph = "Dies ist ein längerer Absatz mit mehreren Wörtern."
                driver.speak([paragraph])
                until(lambda: len(worker.parts) == 2 and len(players[0].buffers) == 3)
                assert worker.parts[1] == (driver_module.EciText(paragraph),), "paragraph was fragmented"
                players[0].play_one()
                until(lambda: notifications and notifications[-1][0] == "done")
                assert notifications[-1][0] == "done"
                assert driver_module._parts(["zwei", BreakCommand(200),
                                             "Wörter", PhonemeCommand("", text=" Ende")]) == [
                                                 driver_module.EciText("zwei"), driver_module.EciBreak(200),
                                                 driver_module.EciText("Wörter Ende")]
                assert BreakCommand in driver.supportedCommands
                assert driver_module._parts([BreakCommand(1000), IndexCommand(4)]) == [
                    driver_module.EciBreak(1000), driver_module.EciIndex(4)]
                assert driver_module._parts(["A", BreakCommand(1000), "Alpha"])[1:] == [
                    driver_module.EciBreak(1000), driver_module.EciText("Alpha")]
                assert driver_module._parts(["Mäuse 😊漢字.", IndexCommand(99)]) == [
                    driver_module.EciText("Mäuse 😊漢字."), driver_module.EciIndex(99)]
                assert driver_module._parts(["`[.1bEt] im Code."]) == [
                    driver_module.EciText("`[.1bEt] im Code.")]
                assert driver_module._parts([IndexCommand(1), IndexCommand(2),
                                             "Text", IndexCommand(3)]) == [
                                                 driver_module.EciIndex(1),
                                                 driver_module.EciIndex(2),
                                                 driver_module.EciText("Text"), driver_module.EciIndex(3)]
                assert driver_module._parts([
                    PitchCommand(multiplier=1.4), CharacterModeCommand(True), "A",
                    CharacterModeCommand(False), PitchCommand(), "b",
                    IndexCommand(4)], base_pitch=65) == [
                        driver_module.EciPitch(91), driver_module.EciText("A", True),
                        driver_module.EciPitch(65), driver_module.EciText(" b"),
                        driver_module.EciIndex(4)]
                assert driver_module._parts([
                    CharacterModeCommand(True), "ABC123", "e\u0308ß",
                    CharacterModeCommand(False), "weiter"]) == [
                        driver_module.EciText("ABC123", True), driver_module.EciText(" "), driver_module.EciText("e\u0308ß", True), driver_module.EciText(" weiter")]
                assert driver_module._parts([
                    "Text", CharacterModeCommand(True), "A\u0308C",
                    IndexCommand(8), "FN", CharacterModeCommand(False),
                    "Ende"]) == [driver_module.EciText("Text "), driver_module.EciText("A\u0308C", True), driver_module.EciIndex(8),
                                driver_module.EciText(" "), driver_module.EciText("FN", True), driver_module.EciText(" Ende")]
                assert driver_module._parts([
                    CharacterModeCommand(True), "CD", PitchCommand(multiplier=1.4),
                    "LM", PitchCommand(), CharacterModeCommand(False),
                    " normal"]) == [driver_module.EciText("CD", True), driver_module.EciPitch(70),
                                   driver_module.EciText(" "), driver_module.EciText("LM", True), driver_module.EciPitch(50), driver_module.EciText(" normal")]
                assert driver_module._parts([PitchCommand(offset=30), "A"], base_pitch=0) == [
                    driver_module.EciPitch(30), driver_module.EciText("A", True)]
                driver.speak([PitchCommand(multiplier=1.4), CharacterModeCommand(True),
                              "A", CharacterModeCommand(False),
                              PitchCommand(), "b", IndexCommand(4)])
                until(lambda: len(worker.parts) == 3 and
                      len(players[0].buffers) == 4)
                assert worker.parts[2] == (
                    driver_module.EciPitch(91), driver_module.EciText("A", True),
                    driver_module.EciPitch(65), driver_module.EciText(" b"),
                    driver_module.EciIndex(4))
                players[0].play_one()
                until(lambda: notifications and notifications[-1][0] == "done")
                assert notifications[-2][1]["index"] == 4
                driver.speak(["normal", IndexCommand(5)])
                until(lambda: len(worker.parts) == 4 and
                      len(players[0].buffers) == 5)
                assert worker.parts[3] == (driver_module.EciText("normal"), driver_module.EciIndex(5)), (
                    "temporary spelling pitch escaped into later speech")
                players[0].play_one()
                until(lambda: notifications and notifications[-1][0] == "done")
                driver.pause(True)
                assert players[0].paused
                driver.cancel()
                assert players[0].stops and worker.cancelled
                driver._set_rate(60)
                until(lambda: worker.parameters[-1:] == [(0x1007, 106)])
                driver._set_rateBoost(True)
                until(lambda: worker.parameters[-1:] == [(0x1007, 176)])
                assert driver._get_rate() == 60 and driver._get_rateBoost()
                driver._set_rateBoost(False)
                until(lambda: worker.parameters[-1:] == [(0x1007, 106)])
                assert not driver._get_rateBoost()
                entered, release = threading.Event(), threading.Event()
                assert driver_module._parts(["Hallo `vb80 Welt."], voice_tags=True) == [
                    driver_module.EciText("Hallo `vb80 Welt.")]
                protected = driver_module.protect_sequence(['سلام `vb80 دنیا `p250'])
                tagged = driver_module._parts(protected, voice_tags=True)
                controls = [item for item in tagged if isinstance(item, driver_module.EciText)
                            and item.tag_control]
                assert [item.tag_control for item in controls] == ['`vb80', '`p250']
                literal = driver_module._parts(protected, voice_tags=False)
                assert all(not item.tag_control for item in literal
                           if isinstance(item, driver_module.EciText))
                assert driver_module._parts([CharacterModeCommand(True), "\uf6ecЖΩ`"],
                    voice_tags=True) == [driver_module.EciText("\uf6ecЖΩ`", True)]
                assert driver_module._parts(["Hallo `vb80 Welt."])[0].text == "Hallo `vb80 Welt."
                driver._set_voiceTags(True)
                until(lambda: Engine.instances[0].parameters[-1] == (0x100b, 1))
                assert driver._get_voiceTags() is True
                driver._set_voiceTags(False)
                until(lambda: Engine.instances[0].parameters[-1] == (0x100b, 0))
                assert driver.abbreviationDictionary is True and driver.phrasePrediction is False
                driver.abbreviationDictionary = False
                until(lambda: Engine.instances[0].parameters[-1] == (3, 1))
                driver.phrasePrediction = True
                until(lambda: Engine.instances[0].parameters[-1] == (11, 1))
                driver.abbreviationDictionary = True
                until(lambda: Engine.instances[0].parameters[-1] == (3, 0))
                driver.phrasePrediction = False
                until(lambda: Engine.instances[0].parameters[-1] == (11, 0))
                assert driver.originalQuestions is False
                assert driver.pitchDeclination == 100
                assert not driver.smartSymbols and not driver.smartEmoji
                driver.smartSymbols = True
                until(lambda: worker.parameters[-1] == (0x1038, 1))
                driver.smartEmoji = True
                until(lambda: worker.parameters[-1] == (0x1038, 3))
                driver.smartSymbols = False
                until(lambda: worker.parameters[-1] == (0x1038, 2))
                driver.smartEmoji = False
                until(lambda: worker.parameters[-1] == (0x1038, 0))
                driver.pitchDeclination = 4
                until(lambda: Engine.instances[0].parameters[-1] == (0x1036, 4))
                assert driver.pitchDeclination == 4
                driver.pitchDeclination = 100
                until(lambda: Engine.instances[0].parameters[-1] == (0x1036, 100))
                driver.originalQuestions = True
                until(lambda: Engine.instances[0].parameters[-1] == (0x1015, 1))
                assert driver.originalQuestions is True
                driver.originalQuestions = False
                until(lambda: Engine.instances[0].parameters[-1] == (0x1015, 0))
                assert driver.mellowMode is False
                driver.mellowMode = True
                until(lambda: Engine.instances[0].parameters[-1] == (0x1016, 1))
                assert driver.mellowMode is True
                driver.mellowMode = False
                until(lambda: Engine.instances[0].parameters[-1] == (0x1016, 0))
                assert driver.originalAcousticClock is False
                driver.originalAcousticClock = True
                until(lambda: Engine.instances[0].parameters[-1] == (0x101b, 1))
                assert driver.originalAcousticClock is True
                driver.originalAcousticClock = False
                until(lambda: Engine.instances[0].parameters[-1] == (0x101b, 0))
                assert list(driver.availableNumbermodes) == ["0", "1", "2"]
                assert driver.punctuation == (False, 0, "")
                driver.configure_punctuation(True, 0, "")
                until(lambda: worker.parameters[-1] == (0x103d, 1))
                driver.configure_punctuation(True, 4, "?!…")
                until(lambda: worker.parameters[-1] == (0x103d, 5))
                assert worker.parameters[-5:-1] == [(0x1100, 63), (0x1101, 33), (0x1102, 8230), (0x1103, 0)]
                driver.configure_punctuation(False, 4, "?!…")
                until(lambda: worker.parameters[-1] == (0x103d, 0))
                assert driver.volumeBoost == "0"
                assert list(driver.availableVolumeBoosts) == ["0", "3", "6", "9", "12", "16"]
                assert list(driver.availableVolumeboosts) == list(driver.availableVolumeBoosts)
                for db in ("3", "6", "9", "12", "16", "0"):
                    driver.volumeBoost = db
                    until(lambda: worker.parameters[-1] == (0x103c, int(db)))
                driver.volumeBoost = "15"
                assert driver.volumeBoost == "0"
                assert driver.numberMode == "0" and driver.digitThreshold == 5
                for mode in ("1", "2", "0"):
                    driver.numberMode = mode
                    until(lambda: worker.parameters[-1] == (0x1039, int(mode)))
                for length in (1, 20, 5):
                    driver.digitThreshold = length
                    until(lambda: worker.parameters[-1] == (0x103A, length))
                assert list(driver.availablePausemodes) == ["0", "1", "2", "3"]
                assert list(driver.availablePauseModes) == ["0", "1", "2", "3"]
                assert all(s.id != "pauseMode" for s in driver.supportedSettings)
                assert driver.getConfigSpec()["pauseMode"] == "string(default=0)"
                assert driver.pauseMode == "0"
                assert driver.readEmoji
                driver.readEmoji = False
                until(lambda: worker.parameters[-1] == (0x103b, 0))
                driver.readEmoji = True
                defaults = list(driver_module.pause_defaults(driver._selectedLanguage))
                assert list(driver_module.pause_defaults(0x40000)) == [400]*4+[150,250,150,150,150,400]
                assert driver_module.pause_defaults(0x80000)[0] == 700
                assert driver_module.pause_defaults(0xa0000)[4] == 110
                assert driver_module.pause_defaults(0x60000)[6] == 25
                assert driver_module.pause_defaults(0x120000)[5] == 400
                assert [v for _, v in driver.custom_pauses()] == defaults
                driver.configure_pauses(defaults)
                driver.pauseMode = "3"
                until(lambda: worker.parameters[-1] == (0x100c, 0))
                custom = defaults[:4] + [200] + defaults[5:]
                driver.configure_pauses(custom, preview=True)
                until(lambda: worker.parameters[-1] == (0x100c, 3))
                assert (0x1044, 200) in worker.parameters and driver.custom_pauses()[4][1] == 200
                assert driver._pauseComma == -1, "preview changed the profile"
                driver.discard_pause_preview()
                until(lambda: worker.parameters[-1] == (0x100c, 0))
                assert driver.custom_pauses()[4][1] == defaults[4]
                driver.configure_pauses(custom)
                until(lambda: worker.parameters[-1] == (0x100c, 3))
                driver.configure_pauses(defaults, reset=True, preview=True)
                until(lambda: worker.parameters[-1] == (0x100c, 0))
                assert driver._pauseComma == 200 and driver._applied_pauses == (-1,) * 10
                driver.discard_pause_preview()
                until(lambda: worker.parameters[-1] == (0x100c, 3))
                assert driver.custom_pauses()[4][1] == 200
                driver.configure_pauses(defaults)
                until(lambda: worker.parameters[-1] == (0x100c, 0))
                # A legacy profile can contain an explicit value equal to
                # the nominal time. Reset must restore native timing too.
                driver._pauseComma = defaults[4]
                driver._sync_custom_pauses()
                until(lambda: worker.parameters[-1] == (0x100c, 3))
                driver.configure_pauses(defaults, reset=True)
                until(lambda: worker.parameters[-1] == (0x100c, 0))
                assert driver.pauseMode == "3" and driver._applied_pauses == (-1,) * 10
                assert (0x1044, 0xffff) in worker.parameters
                driver.pauseMode = "0"
                driver.configure_pauses([0, 1, 2, 3, 4, 5, 6, 7, 8, 5000])
                until(lambda: (0x1049, 5000) in worker.parameters)
                for mode in ("1", "2", "3", "0"):
                    driver.pauseMode = mode
                    until(lambda: Engine.instances[0].parameters[-1] == (0x100c, int(mode)))
                    assert driver.pauseMode == mode
                # Existing profile from before these settings were added.
                speech_config = sys.modules["config"].conf["speech"]
                assert type(speech_config).__name__ == "AggregatedSection"
                assert not hasattr(speech_config, "pop")
                assert not hasattr(type(speech_config), "__delitem__")
                speech_config[driver.name] = {"voice": "deu_experimental", "rate": 60,
                    "rateBoost": False, "pitch": 65, "inflection": 75, "volume": 85}
                driver.initSettings()
                assert driver.language == "de_DE" and driver.voice == "1"
                assert driver.pauseMode == "0" and driver.voiceTags is False
                driver.saveSettings()
                assert speech_config[driver.name]["voice"] == "1"
                assert "engineLanguage" not in speech_config[driver.name]
                driver.pauseMode = "2"
                driver.voiceTags = True
                driver.saveSettings()
                assert speech_config[driver.name]["pauseMode"] == "2"
                driver.pauseMode = "0"
                driver.voiceTags = False
                driver.loadSettings(onlyChanged=True)
                assert driver.pauseMode == "2" and driver.voiceTags is True
                until(lambda: worker.parameters[-2:] == [(0x100b, 1), (0x100c, 2)])
                driver.pauseMode = None
                assert driver.pauseMode == "0"
                driver.language = "unsupported"
                assert driver.language == "de_DE"
                normal_parts = driver_module._parts

                def delayed_parts(sequence, **kwargs):
                    entered.set()
                    assert release.wait(2)
                    return normal_parts(sequence, **kwargs)

                driver_module._parts = delayed_parts
                stale = threading.Thread(target=driver.speak, args=(["stale text"],))
                stale.start()
                assert entered.wait(2)
                driver.cancel()
                release.set()
                stale.join(2)
                assert not stale.is_alive() and len(worker.parts) == 4, (
                    "a cancelled old speech sequence re-entered the queue")
                driver_module._parts = normal_parts
                # The current, possibly unsaved volume must survive selecting
                # any voice, including queued selections interrupted by NVDA.
                for volume in (0, 1, 37, 85, 100):
                    driver.volume = volume
                    until(lambda: dict(worker.parameters).get(driver_module.NATIVE_VOLUME) == volume)
                    first_change = len(worker.parameters)
                    for voice_id in ("2", "8", "3", "1"):
                        driver.voice = voice_id
                        driver.cancel()
                        until(lambda: driver._transport._engine._home == (german.id, voice_id))
                        assert driver.volume == volume
                        assert dict(worker.parameters).get(driver_module.NATIVE_VOLUME) == volume
                    assert not any(parameter == driver_module.NATIVE_VOLUME and value != volume
                                   for parameter, value in worker.parameters[first_change:])
                    driver.saveSettings()
                    driver.volume = 100 if volume != 100 else 37
                    driver.loadSettings()
                    assert driver.volume == volume
                driver.volume = 85
                driver.voice = "2"
                assert driver.headSize == 50 and driver.breathiness == 50
                assert driver.pitch == 81 and driver.inflection == 30
                female_worker = worker
                until(lambda: dict(female_worker.parameters).get(0x1010) == 1)
                assert len(Engine.instances) == 1, "voice preset duplicated the language core"
                driver.headSize = 22
                driver.roughness = 27
                driver.breathiness = 61
                until(lambda: dict(female_worker.parameters).get(0x100f) == 61)
                driver.saveSettings()
                driver.headSize = 50
                driver.roughness = 0
                driver.breathiness = 0
                driver.loadSettings()
                assert (driver.headSize, driver.roughness, driver.breathiness) == (22, 27, 61)
                driver.voice = "1"
                assert driver.pitch == 65 and driver.headSize == 50 and driver.breathiness == 0
                until(lambda: dict(worker.parameters).get(0x1010) == 0)
                driver.pitch = 43
                driver.inflection = 71
                driver.volume = 78
                driver.headSize = 54
                driver.roughness = 12
                driver.breathiness = 17
                snapshot = ((0x1008,43),(0x1009,71),(0x100a,78),
                            (0x100d,54),(0x100e,12),(0x100f,17))
                for locale, language in (("en_US",65536),("pt_BR",458752),("fi_FI",589824),("de_DE",262144),("en_US",65536),("de_DE",262144)):
                    driver.language = locale
                    driver.cancel()
                    until(lambda: driver._transport._engine._home == (int(language), "1") and
                                  all(all(dict(e.parameters).get(k)==v for k,v in snapshot)
                                      for e in Engine.instances if not e.closed))
                    assert (driver.pitch,driver.inflection,driver.volume,
                            driver.headSize,driver.roughness,driver.breathiness)==(43,71,78,54,12,17)
                driver.language = "el_GR"
                assert driver.language == "el_GR"
                driver.language = "en-US"
                assert driver.language == "en_US", "explicit selection must leave Greek's automatic English scope"
                driver.language = "zh_TW"
                assert driver.language == "zh_CN", "one Chinese selection also accepts old Taiwan locales"
                driver.language = "de_DE"
                assert list(driver.availableSamplerates) == ["0","1","3","2","4","5","6"]
                assert list(driver.availableSampleRates) == list(driver.availableSamplerates)
                for code,hz in (("3",16000),("5",44100),("6",48000),("1",11025)):
                    previous_player=driver._transport._player
                    driver.sampleRate=code
                    until(lambda: dict(worker.parameters).get(5)==int(code) and previous_player.closed)
                    assert driver._transport._player.sample_rate==hz
                driver.sampleRate="5"
                driver.saveSettings()
                driver.sampleRate="1"
                driver.loadSettings(onlyChanged=True)
                until(lambda: driver._transport._player.sample_rate==44100)
                assert driver.sampleRate=="5"
                driver.terminate()
                assert worker.closed and players[0].closed
                # A test-only second module proves profile restoration selects
                # language before validating a voice unavailable in German.
                language_api = importlib.import_module("synthDrivers.reloqC._reloq_languages")
                english = replace(english, voices=(language_api.Voice("9", "Test voice"),))
                with mock.patch.object(driver_module, "LANGUAGES", {german.id: german, english.id: english}):
                    engines_before_profile = len(Engine.instances)
                    speech_config[driver.name] = {"engineLanguage": str(english.id),
                        "voice": "9", "rate": 60, "pitch": 65, "inflection": 75, "volume": 85,
                        "rateBoost": False, "voiceTags": True, "pauseMode": "2"}
                    multilingual = driver_module.SynthDriver()
                    multilingual.initSettings()
                    assert multilingual.pauseMode == "2", "existing pauseMode key was lost"
                    assert multilingual.language == english.locale
                    assert speech_config[driver.name]["engineLanguage"] == str(english.id)
                    assert speech_config[driver.name]["language"] == english.locale
                    assert multilingual.voice == "9" and multilingual.language == "en_GB"
                    speech_config[driver.name]["engineLanguage"] = str(german.id)
                    multilingual.loadSettings(onlyChanged=True)
                    assert multilingual.language == "en_GB", "standard setting must win over a stale legacy selector"
                    assert speech_config[driver.name]["engineLanguage"] == str(german.id)
                    assert list(multilingual.availableVoices) == ["9"]
                    assert set(multilingual.availableLanguages) == {"de_DE", "en_GB"}
                    until(lambda: len(Engine.instances) == engines_before_profile + 1 and
                        Engine.instances[-1].parameters[-1:] == [(0x100c, 2)])
                    assert Engine.instances[-1].dialect == english.id
                    multilingual.language = german.locale
                    assert multilingual.voice == "1" and multilingual.language == "de_DE"
                    multilingual.loadSettings(onlyChanged=True)
                    assert multilingual.voice == "9" and multilingual.language == "en_GB"
                    # Loading/saving an active profile must not erase an
                    # inherited legacy entry or rewrite the base profile.
                    config_api = sys.modules["config"]
                    original_conf = config_api.conf
                    base_profile = {"speech": {driver.name: {
                        "language": "en_GB", "engineLanguage": str(english.id), "voice": "9",
                        "communityDictionaries": True}}}
                    active_profile = {"speech": {driver.name: {"language": "de_DE", "voice": "1"}}}
                    manager = configuration_manager(base_profile, active_profile)
                    try:
                        config_api.conf = manager.rootSection
                        multilingual.dictionary_manager().fetch = offline
                        multilingual.initSettings()
                        assert multilingual.language == "de_DE" and multilingual.voice == "1"
                        assert multilingual.communityDictionaries and multilingual._dictionaryCommunity
                        multilingual.saveSettings()
                        assert base_profile["speech"][driver.name] == {
                            "language": "en_GB", "engineLanguage": str(english.id), "voice": "9",
                            "communityDictionaries": True}
                        assert active_profile["speech"][driver.name]["_dictionaryCommunity"] is True
                        multilingual._dictionaryCommunity = False
                        multilingual.saveSettings()
                        multilingual.loadSettings(onlyChanged=True)
                        assert not multilingual.communityDictionaries, "private setting must win over stale legacy data"
                        assert "engineLanguage" not in active_profile["speech"][driver.name]
                    finally:
                        config_api.conf = original_conf
                    multilingual.terminate()
                    assert all(instance.closed for instance in Engine.instances)
                # First initialization uses NVDA's resolved language; saved
                # selectors and inherited profiles remain authoritative.
                config_api = sys.modules["config"]
                original_conf = config_api.conf
                first_language_cases = [(language.locale, {}, language.locale)
                    for language in driver_module.LANGUAGES.values()]
                first_language_cases += [
                    ("en-AU", {}, "en_US"), ("zh-TW", {}, "zh_CN"),
                    ("pt_PT", {}, "pt_BR"), ("ru_RU", {}, "de_DE"),
                    (None, {}, "de_DE"),
                    ("en_US", {"rate": 38}, "en_US"),
                    ("de_DE", {"language": "en_GB"}, "en_GB"),
                    ("en_US", {"language": "de_DE", "engineLanguage": "65536"}, "de_DE"),
                    ("de_DE", {"engineLanguage": "0x60001"}, "zh_CN"),
                    ("en_US", {"language": ""}, "en_US"),
                ]
                try:
                    for nvda_language, saved, expected in first_language_cases:
                        profile = {"speech": {}, "audio": {"outputDevice": "default"},
                                   "general": {"language": "Windows"}}
                        if saved:
                            profile["speech"][driver.name] = dict(saved)
                        manager = configuration_manager(profile)
                        config_api.conf = manager.rootSection
                        if saved == {"rate": 38}:
                            section = config_api.conf["speech"][driver.name]
                            section.spec["language"] = "string(default=de_DE)"
                            assert section["language"] == "de_DE" and not section.isSet("language")
                        before = len(Engine.instances)
                        with mock.patch.object(driver_module.languageHandler, "getLanguage", return_value=nvda_language):
                            fresh = driver_module.SynthDriver()
                            try:
                                assert fresh.language == expected, (nvda_language, saved, fresh.language)
                                assert fresh.voice == "1" and fresh.pitch == 65
                                fresh.initSettings()
                                assert fresh.language == expected
                                assert fresh.originalAcousticClock == (expected in ("es_ES", "el_GR", "an_ES", "ca_ES")), (expected, saved)
                                assert config_api.conf["speech"][fresh.name]["language"] == expected
                                if not saved:
                                    assert fresh.pitch == 65
                                    assert config_api.conf["speech"][fresh.name]["pitch"] == 65
                                until(lambda: len(Engine.instances) == before + 1)
                                assert Engine.instances[-1].dialect == fresh._selectedLanguage
                            finally:
                                fresh.terminate()
                    print(f"NVDA initial language: {len(first_language_cases)} fresh/saved/schema/region cases passed")
                    for saved, expected in (({}, driver_module.ACOUSTIC_CLOCK_DEFAULT),
                                            ({"originalAcousticClock": False}, driver_module.ACOUSTIC_CLOCK_DEFAULT),
                                            ({"originalAcousticClock": True}, driver_module.ACOUSTIC_CLOCK_MAX),
                                            ({"originalAcousticClock": "True"}, driver_module.ACOUSTIC_CLOCK_MAX),
                                            ({"originalAcousticClock": True, "_acousticClockMask": 0}, 0)):
                        profile = {"speech": {driver.name: dict(saved)}, "audio": {"outputDevice": "default"}}
                        config_api.conf = configuration_manager(profile).rootSection
                        fresh = driver_module.SynthDriver()
                        try:
                            fresh.initSettings()
                            assert fresh._acousticClockMask == expected, saved
                            fresh.saveSettings()
                            fresh._acousticClockMask = 0 if expected else driver_module.ACOUSTIC_CLOCK_DEFAULT
                            fresh.loadSettings()
                            assert fresh._acousticClockMask == expected, saved
                        finally:
                            fresh.terminate()
                    print("NVDA acoustic timing: defaults, legacy migration and save/reload passed")
                    for saved, expected in (({}, 100),
                            ({"reducedPitchDeclination": True}, 4),
                            ({"reducedPitchDeclination": "False"}, 100),
                            ({"reducedPitchDeclination": True, "pitchDeclination": 0}, 0),
                            ({"reducedPitchDeclination": False, "pitchDeclination": 37}, 37)):
                        profile = {"speech": {driver.name: dict(saved)}, "audio": {"outputDevice": "default"}}
                        config_api.conf = configuration_manager(profile).rootSection
                        fresh = driver_module.SynthDriver()
                        try:
                            fresh.initSettings()
                            assert fresh.pitchDeclination == expected, saved
                            fresh.saveSettings()
                            fresh.pitchDeclination = 100 if expected != 100 else 4
                            fresh.loadSettings()
                            assert fresh.pitchDeclination == expected, saved
                        finally:
                            fresh.terminate()
                    print("NVDA pitch decline: defaults, legacy migration and save/reload passed")
                    # NVDA may restore a non-default saved clock mask before
                    # wx.App exists. wx.CallAfter would raise at that point;
                    # loading the synthesizer must still succeed.
                    no_app = types.ModuleType("wx")
                    no_app.GetTopLevelWindows = lambda: []
                    no_app.GetApp = lambda: None
                    def unexpected_call_after(*_args, **_kwargs):
                        raise AssertionError("wx.CallAfter requires an active app")
                    no_app.CallAfter = unexpected_call_after
                    early_profile = {"speech": {driver.name: {"language": "de_DE",
                                      "voice": "1", "_acousticClockMask": 0}},
                                     "audio": {"outputDevice": "default"}}
                    config_api.conf = configuration_manager(early_profile).rootSection
                    with mock.patch.dict(sys.modules, {"wx": no_app}):
                        fresh = driver_module.SynthDriver()
                        try:
                            fresh.initSettings()
                            assert fresh._acousticClockMask == 0
                            assert fresh.language == "de_DE"
                        finally:
                            fresh.terminate()
                    print("NVDA startup: saved timing mask works before wx.App exists")
                    profile = {"speech": {}, "audio": {"outputDevice": "default"}}
                    config_api.conf = configuration_manager(profile).rootSection
                    with mock.patch.object(driver_module.languageHandler, "getLanguage", return_value="de_DE"):
                        fresh = driver_module.SynthDriver()
                    try:
                        fresh.initSettings()
                        section=config_api.conf["speech"][fresh.name]
                        with mock.patch.object(fresh, "_voice_settings_panels", return_value=[object()]):
                            fresh.originalAcousticClock=True
                            assert section["_acousticClockMask"]==driver_module.ACOUSTIC_CLOCK_DEFAULT
                            fresh.loadSettings()
                            assert not fresh.originalAcousticClock, "Cancel did not discard clock preview"
                        fresh.originalAcousticClock=True
                        assert section["_acousticClockMask"]==fresh._acousticClockMask, "ring setting was not saved"
                        fresh.language="es_ES"
                        assert fresh.originalAcousticClock
                        fresh.originalAcousticClock=False
                        fresh.language="el_GR"
                        assert fresh.originalAcousticClock
                        fresh.language="de_DE"
                        assert fresh.originalAcousticClock
                        fresh.loadSettings()
                        assert fresh.originalAcousticClock
                        fresh.language="es_ES"
                        assert not fresh.originalAcousticClock
                    finally:
                        fresh.terminate()
                    print("NVDA acoustic timing: per-language choices, ring save and dialog discard passed")
                    # First install starts at Reed's native pitch; explicit
                    # values in existing profiles must remain unchanged.
                    pitch_cases = [({}, "1", 65),
                                   ({"pitch": 0}, "1", 0),
                                   ({"pitch": 50}, "1", 50),
                                   ({"pitch": 65}, "1", 65),
                                   ({"pitch": 100}, "1", 100),
                                   ({"voice": "2", "pitch": 50}, "2", 50),
                                   ({"voice": "2", "pitch": 81}, "2", 81),
                                   ({"rate": 38}, "1", 50)]
                    for saved, expected_voice, expected_pitch in pitch_cases:
                        profile = {"speech": {}, "audio": {"outputDevice": "default"}}
                        if saved:
                            profile["speech"][driver.name] = dict(saved)
                        config_api.conf = configuration_manager(profile).rootSection
                        before = len(Engine.instances)
                        fresh = driver_module.SynthDriver()
                        try:
                            fresh.initSettings()
                            assert fresh.voice == expected_voice and fresh.pitch == expected_pitch, saved
                            fresh.speak(["Pitch test"])
                            until(lambda: len(Engine.instances) > before and Engine.instances[-1].parts)
                            assert dict(Engine.instances[-1].parameters)[driver_module.NATIVE_PITCH] == expected_pitch, saved
                            if not saved:
                                assert profile["speech"][fresh.name]["pitch"] == 65
                                fresh.terminate()
                                before = len(Engine.instances)
                                fresh = driver_module.SynthDriver()
                                fresh.initSettings()
                                assert fresh.voice == "1" and fresh.pitch == 65
                                fresh.speak(["Restart test"])
                                until(lambda: len(Engine.instances) > before and Engine.instances[-1].parts)
                                assert dict(Engine.instances[-1].parameters)[driver_module.NATIVE_PITCH] == 65
                            elif "pitch" in saved:
                                assert profile["speech"][fresh.name]["pitch"] == saved["pitch"]
                        finally:
                            fresh.terminate()
                    base = {"speech": {driver.name: {"voice": "1", "pitch": 65}},
                            "audio": {"outputDevice": "default"}}
                    active = {"speech": {driver.name: {"pitch": 50}}}
                    config_api.conf = configuration_manager(base, active).rootSection
                    before = len(Engine.instances)
                    fresh = driver_module.SynthDriver()
                    try:
                        fresh.initSettings()
                        assert fresh.voice == "1" and fresh.pitch == 50
                        config_api.conf["speech"][fresh.name]["pitch"] = 100
                        fresh.loadSettings(onlyChanged=True)
                        assert fresh.pitch == 100
                        fresh.speak(["Profile test"])
                        until(lambda: len(Engine.instances) > before and Engine.instances[-1].parts)
                        assert dict(Engine.instances[-1].parameters)[driver_module.NATIVE_PITCH] == 100
                        assert base["speech"][fresh.name]["pitch"] == 65
                        assert active["speech"][fresh.name]["pitch"] == 100
                    finally:
                        fresh.terminate()
                    print("NVDA initial pitch: fresh, saved, and voice-specific profiles passed")
                    # The independent Hertz value survives configuration
                    # reload, language and voice selection. Moving the normal
                    # 0..100 slider explicitly returns to the ECI scale.
                    profile = {"speech": {driver.name: {"voice": "1", "pitch": 65}},
                               "audio": {"outputDevice": "default"}}
                    config_api.conf = configuration_manager(profile).rootSection
                    fresh = driver_module.SynthDriver()
                    try:
                        fresh.initSettings()
                        assert not hasattr(fresh, '_f0GlideMs'), 'F0 glide is controlled only by its tag'
                        assert not fresh._pitchInHertz and fresh.pitch == 65
                        assert not fresh._wordSegmentation and not fresh._camelCase
                        assert fresh._camelDictionaryPriority
                        fresh._wordSegmentation = fresh._camelCase = True
                        fresh._camelDictionaryPriority = False
                        fresh.saveSettings()
                        assert profile["speech"][fresh.name]["_wordSegmentation"] is True
                        assert profile["speech"][fresh.name]["_camelCase"] is True
                        assert profile["speech"][fresh.name]["_camelDictionaryPriority"] is False
                        fresh.configure_punctuation(True, 4, "#,?!…")
                        fresh.configure_pitch_hertz(True, 151)
                        fresh.configure_rate_wpm(True, 151)
                        fresh.configure_equalizer(True, 4, 6, -2, 3)
                        filters=list(fresh.equalizer_filters());filters[0]=(True,777,6,50)
                        filters[4]=(True,22000,-4,150);fresh.configure_equalizer_filters(filters)
                        fresh.saveSettings()
                        assert profile["speech"][fresh.name]["_pitchHertz"] == 151
                        assert profile["speech"][fresh.name]["_pitchInHertz"] is True
                        assert profile["speech"][fresh.name]["_rateInWpm"] is True
                        assert profile["speech"][fresh.name]["_rateWpm"] == 151
                        assert profile["speech"][fresh.name]["_eqEnabled"] is True
                        assert profile["speech"][fresh.name]["_eqPreset"] == 4
                        assert profile["speech"][fresh.name]["_eqCustomMid"] == -2
                        assert profile["speech"][fresh.name]["_eqFilter1Frequency"] == 777
                        parts = driver_module._parts([PitchCommand(multiplier=2), "A", PitchCommand(), "a"],
                            base_pitch=65, base_pitch_hz=151)
                        marks = [p.value for p in parts if isinstance(p, driver_module.EciPitchHz)]
                        assert len(marks)==2 and marks[0]>151 and marks[1]==151
                        parts = driver_module._parts([commands.RateCommand(multiplier=2), "A", commands.RateCommand(), "B"],
                                                     base_rate=50, base_wpm=150)
                        assert [(p.parameter,p.value) for p in parts if isinstance(p,driver_module.EciProsody)] == [(8,300),(8,150)]
                        config_api.conf["speech"][fresh.name]["_pitchHertz"] = 152
                        fresh.loadSettings(onlyChanged=True)
                        assert fresh._pitchInHertz and fresh._pitchHertz == 152
                        fresh.configure_pitch_hertz(True,151)
                        fresh.saveSettings()
                    finally:
                        fresh.terminate()
                    before = len(Engine.instances)
                    fresh = driver_module.SynthDriver()
                    try:
                        fresh.initSettings()
                        assert fresh._pitchInHertz and fresh._pitchHertz==151 and fresh.pitch==65
                        assert fresh._rateInWpm and fresh._rateWpm==151
                        assert (fresh._eqEnabled,fresh._eqPreset,fresh._eqCustomLow,
                                fresh._eqCustomMid,fresh._eqCustomHigh)==(True,4,6,-2,3)
                        assert fresh.equalizer_filters()[0]==(True,777,6,50)
                        assert fresh.equalizer_filters()[4]==(True,22000,-4,150)
                        assert fresh.punctuation == (True, 4, "#,?!…")
                        assert fresh._wordSegmentation and fresh._camelCase
                        assert not fresh._camelDictionaryPriority
                        fresh.voice = "2"
                        fresh.language = "en_US"
                        fresh.speak([PitchCommand(), "Test"])
                        until(lambda: any(instance.dialect==0x10000 and instance.parts
                                          for instance in Engine.instances[before:]))
                        worker = next(instance for instance in reversed(Engine.instances[before:])
                                      if instance.dialect==0x10000 and instance.parts)
                        assert dict(worker.parameters)[driver_module.PITCH_HZ] == 151
                        assert dict(worker.parameters)[driver_module.NATIVE_WPM] == 151
                        assert [dict(worker.parameters)[p] for p in
                                (driver_module.EQ_LOW,driver_module.EQ_MID,driver_module.EQ_HIGH)] == [18,10,15]
                        assert [dict(worker.parameters)[driver_module.EQ_FILTER_BASE+i] for i in range(4)]==[1,777,18,50]
                        assert any(isinstance(p,driver_module.EciPitchHz) and p.value==151
                                   for p in worker.parts[-1])
                        fresh.pitch = 44
                        assert not fresh._pitchInHertz and fresh.pitch == 44
                        assert ui_messages[-1] == translation.gettext("Hertz pitch off; using the ECI pitch scale.")
                        fresh.saveSettings()
                        assert profile["speech"][fresh.name]["_pitchInHertz"] is False
                        fresh.cancel()
                        fresh.speak(["VB"])
                        until(lambda: worker.parts and worker.parts[-1][-1].text=="VB")
                        assert dict(worker.parameters)[driver_module.NATIVE_PITCH] == 44
                        assert dict(worker.parameters)[driver_module.PITCH_HZ] == 0
                        fresh.rate = 60
                        assert not fresh._rateInWpm
                        assert ui_messages[-1] == translation.gettext("WPM rate off; using the normal rate scale.")
                        fresh.cancel()
                        fresh.speak(["VS"])
                        until(lambda: worker.parts and worker.parts[-1][-1].text == "VS")
                        assert dict(worker.parameters)[driver_module.NATIVE_WPM] == 0
                    finally:
                        fresh.terminate()
                    print("NVDA Hertz mode: save/reload, voice/language, capital marks and VB switch passed")
                    # Even a speech request immediately after construction,
                    # before NVDA's later initSettings call, must use the
                    # dictionary enabled in the active or legacy profile.
                    cases = [({"_dictionaryCommunity": True}, True, False),
                             ({"_dictionaryCommunity": False}, False, False),
                             ({"_dictionaryCommunity": "True"}, True, False),
                             ({"_dictionaryCommunity": "False"}, False, False),
                             ({"_dictionaryCommunity": "yes"}, True, False),
                             ({"_dictionaryCommunity": "0"}, False, False),
                             ({"_dictionaryCommunity": "True"}, True, True),
                             ({"_dictionaryCommunity": "False"}, False, True),
                             ({"communityDictionaries": "True"}, True, False),
                             ({"communityDictionaries": "False"}, False, False),
                             ({"_dictionaryCommunity": "False", "communityDictionaries": "True"}, False, False)]
                    for saved, expected, precache in cases:
                        profile = {"speech": {driver.name: saved},
                                   "audio": {"outputDevice": "default"},
                                   "general": {"language": "Windows"}}
                        config_api.conf = configuration_manager(profile).rootSection
                        if precache:
                            # A prior reader can have cached the unvalidated
                            # string even before the driver is constructed.
                            section = config_api.conf["speech"][driver.name]
                            assert isinstance(section["_dictionaryCommunity"], str)
                        before = len(Engine.instances)
                        with mock.patch.object(driver_module, "CommunityDictionaries", side_effect=updater):
                            fresh = driver_module.SynthDriver()
                            try:
                                enabled_at_construction = fresh.communityDictionaries
                                fresh.speak(["Unigram"])
                                until(lambda: len(Engine.instances) > before and Engine.instances[-1].parts)
                                actual = Engine.instances[-1].dictionary_paths_at_speak[0]
                                # NVDA calls this after the driver's early
                                # settings lookup. ConfigObj reads saved booleans
                                # from disk as strings until validated.
                                fresh.initSettings()
                                assert enabled_at_construction is expected, (saved, enabled_at_construction)
                                assert fresh.communityDictionaries is expected
                                assert bool(actual and actual[-1]) is expected, (saved, actual)
                            finally:
                                fresh.terminate()
                    print("NVDA initial dictionary: saved and legacy settings precede first speech")
                finally:
                    config_api.conf = original_conf
                if inspect_adapter is not None:
                    inspect_adapter(driver_module)
                assert not sys.modules["speech.extensions"].filter_speechSequence.handlers
                assert not sys.modules["speech.extensions"].pre_speech.handlers
        finally:
            sys.path.remove(str(path))
            for name in tuple(sys.modules):
                if name.startswith("synthDrivers") or name in (
                    "config", "logHandler", "nvwave", "speech", "addonHandler", "ui",
                    "speech.commands", "speech.extensions", "synthDriverHandler", "languageHandler"):
                    del sys.modules[name]
            if original_translate is None:
                del builtins._
            else:
                builtins._ = original_translate
    print(f"NVDA synth package ({ui_language} UI): gettext, selectable, x64, FIFO, index/done, cancel/close OK")


if __name__ == "__main__":
    # --linux tests the Linda package, which carries libreloq_eci.so.
    linux = "--linux" in sys.argv
    sys.argv = [argument for argument in sys.argv if argument != "--linux"]
    main(platform=linux_platform() if linux else "windows")
