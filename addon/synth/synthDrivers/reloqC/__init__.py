"""OpenEVV-style NVDA settings and speech interface for the C-only engine.

The packaged ECI DLL is loaded in-process on the transport's persistent
worker. Speech and playback are queued without blocking NVDA's UI thread.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import OrderedDict, deque
import ctypes
import inspect
import json
import math
from pathlib import Path
import sys
import threading
import re

import addonHandler
addonHandler.initTranslation()

from autoSettingsUtils.driverSetting import BooleanDriverSetting, DriverSetting, NumericDriverSetting
from autoSettingsUtils.utils import StringParameterInfo

import config
import languageHandler
from logHandler import log
import nvwave
from speech.commands import (BreakCommand, CharacterModeCommand, IndexCommand, LangChangeCommand,
                             PhonemeCommand, PitchCommand, RateCommand, SynthCommand, VolumeCommand)
from speech.extensions import filter_speechSequence
from synthDriverHandler import (SynthDriver as BaseSynthDriver, VoiceInfo, LanguageInfo,
                                synthDoneSpeaking, synthIndexReached)

from ._reloq_eci_direct import (DirectEciEngine, EciBreak, PUNCTUATION, PUNCTUATION_BASE, PUNCTUATION_LIMIT, VOLUME_BOOST, READ_EMOJI, PAUSE_NATIVE, PAUSE_PERIOD, EciIndex, EciPitch, EciPitchHz, EciProsody, EciLanguage, EciText, EciCapitalWord, NATIVE_VOLUME,
                                NATIVE_SPEED, NATIVE_WPM, NATIVE_PITCH, NATIVE_INFLECTION, PROCESS_TAGS,
                                PAUSE_MODE, HEAD_SIZE, ROUGHNESS, BREATHINESS, GENDER, SAMPLE_RATES,
                                DICTIONARY, PHRASE_PREDICTION, ORIGINAL_QUESTIONS, MELLOW_MODE, ORIGINAL_ACOUSTIC_CLOCK, PITCH_DECLINATION, REPEAT_COUNTS, NUMBER_READING, DIGIT_THRESHOLD, WORD_SEGMENTATION, CAMEL_CASE, CAMEL_IGNORE_DICTIONARY,
                                EQ_LOW, EQ_MID, EQ_HIGH, EQ_FILTER_BASE, EQ_FILTER_COUNT, EQ_FILTER_STRIDE, PITCH_HZ)
from ._reloq_eci_transport import DictionaryStartupError, EciTextTransport
from ._reloq_dictionary_manager import DictionaryManager as CommunityDictionaries, DictionarySource
from ._reloq_nvda_dicts import ImportedDictionaries, migrate_nvda_sources
from ._reloq_wordseg import (WordSegmenter, dictionary_keys, split_camel, protected_native_spans,
                             transform_unmatched, native_compound_spans, uppercase_candidates, word_runs, camel_word,
                             builtin_acronym, plural_acronym)
from ._reloq_languages import (GERMAN, LANGUAGES, LANGUAGE_ALIASES, LANGUAGE_DISPLAY_ORDER, LanguageEngine, language_for,
                               ACOUSTIC_CLOCK_BITS, ACOUSTIC_CLOCK_DEFAULT, ACOUSTIC_CLOCK_MAX)
from ._speech_tags import (EciTagCommand, SegmentationGuard, NativeDictionaryWord, CapitalWordCommand,
                           SayAllContinuation, say_all_continues, protect_sequence, register_remote_commands, without_ssml)


# The Windows package carries eci.dll; the Linux package for Linda carries the
# same engine as libreloq_eci.so. Each package contains only its own library.
LINUX_LIBRARY = Path(__file__).with_name("libreloq_eci.so")
DLL = (LINUX_LIBRARY if sys.platform.startswith("linux") and LINUX_LIBRARY.is_file()
       else Path(__file__).with_name("eci.dll"))
# The last preset uses the user's independent saved values.
EQ_PRESETS = ((0, 0, 0), (4, 0, -1), (-1, 0, 4), (0, -1, -4))
EQ_FILTER_FREQUENCIES = (125, 500, 1200, 3000, 6000)
# Fast precheck only. The actual expressions and whether it is safe to skip
# them are read from NVDA before any candidate is protected.
_BUILTIN_BOUNDARY = re.compile(r"(?=[A-Z])(?<=[a-z])|(?=[A-Z][a-z])(?<=[A-Z])|(?=\d)(?<=[^\W\d])")


# NVDA's English "in-word" rule also matches after a final s. The
# corresponding opener is a different symbol and can disappear before
# the native reader gets to distinguish quotes from possessives.
_S_TICK = re.compile(r"[sS]['’‘](?![A-Za-z0-9])")
_OPEN_TICK = re.compile(r"""(?:^|(?<=[\s([{“”„«»"=:;]))['‘‚](?=[A-Za-z0-9])""")


class _SpeechPreparationMarker(SynthCommand):
    """Identify our private sequence even if a later filter copies it."""


class _EarconsPaddingMarker(SynthCommand):
    """Identify a trailing space inserted by Earcons and Speech Rules."""


_earcons_padding_code = {}
_EARCONS_ADDON = 'globalPlugins.phoneticPunctuation.phoneticPunctuation'
_EARCONS_PADDING = re.compile(r"\bnewSequence\s*=\s*newSequence\s*\+\s*\[\s*['\"] ['\"]\s*\]")


def _earcons_appended_space(sequence):
    """Recognize the add-on's unconditional padding, not a user's space.

    Earcons passes a fresh list to NVDA while its preSpeak frame is active.
    Check both that frame and the known padding expression: an unrelated
    one-character utterance is indistinguishable once this context is lost.
    """
    if not sequence or sequence[-1] != ' ':
        return False
    plugin = sys.modules.get(_EARCONS_ADDON)
    pre_speak = getattr(plugin, 'preSpeak', None)
    code = getattr(pre_speak, '__code__', None)
    if code is None:
        return False
    verified = _earcons_padding_code.get(code)
    if verified is None:
        try:
            verified = bool(_EARCONS_PADDING.search(inspect.getsource(pre_speak)))
        except (OSError, TypeError):
            verified = False
        _earcons_padding_code[code] = verified
    frame = None
    try:
        frame = sys._getframe(1)
        while frame is not None:
            if frame.f_code is code:
                produced = frame.f_locals.get('newSequence')
                if produced is not sequence and produced != sequence:
                    return False
                if verified:
                    return True
                # If the add-on was installed without readable source, a
                # direct input plus exactly one trailing space is still an
                # unambiguous case. Leave transformed sequences untouched.
                incoming = frame.f_locals.get('speechSequence')
                return (isinstance(incoming, (list, tuple)) and
                        len(produced) == len(incoming) + 1 and
                        list(produced[:-1]) == list(incoming))
            frame = frame.f_back
    except (AttributeError, RuntimeError, TypeError, ValueError):
        return False
    finally:
        del frame
    return False


def _is_isolated_unicode(sequence):
    """A single Unicode character, apart from speech control commands.

    An index or a language change is not text, but a protected text command
    or another fragment means the scalar is part of a larger utterance.
    """
    found = False
    for item in sequence:
        if isinstance(item, SegmentationGuard) and item.enabled:
            return False
        if isinstance(item, str):
            if not item:
                continue
            if found or len(item) != 1:
                return False
            found = True
        elif (isinstance(getattr(item, 'text', None), str) and item.text or
              isinstance(getattr(item, 'original', None), str) and item.original):
            return False
    return found


def _native_speed(percent, boost=False):
    """Match the reference NVDA driver's ECI 40..150 normal range.

    Rate boost is an independent extension and retains its existing range.
    """
    if not isinstance(percent, int) or isinstance(percent, bool) or not 0 <= percent <= 100:
        raise ValueError("rate must be from 0 to 100")
    if boost:
        value = 40 + (116 * percent + 50) // 100
        return min(250, (8 * value + 2) // 5)
    return round(float(percent) / 100 * 110 + 40)


def _command_pitch(command, base_pitch):
    """NVDA's spelling pitch is relative to the configured native pitch."""
    if getattr(command, "isDefault", False):
        value = base_pitch
    elif getattr(command, "_offset", 0):
        # NVDA's multiplier accessor divides by the saved default for an
        # offset command. At pitch zero that would divide by zero. Apply the
        # original offset to this job's configured pitch snapshot instead.
        value = base_pitch + command.offset
    elif hasattr(command, "multiplier"):
        value = base_pitch * command.multiplier
    elif command.isDefault:
        value = base_pitch
    else:
        value = command.newValue
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return base_pitch
    return max(0, min(100, int(round(value))))


def _parts(speech_sequence, *, base_pitch=50, base_pitch_hz=0, base_rate=50, base_wpm=0, base_volume=100, rate_boost=False, voice_tags=False,
           language=GERMAN, voice="1", languages=LANGUAGES, text_transform=None):
    """Keep NVDA's text and indices together in one native utterance.

    ECI accepts interior index marks at word boundaries. Consecutive text
    runs are joined before Unicode admission so a mark neither ends a
    sentence nor starts an additional synthesis job. No length cap is used.
    """
    pieces = []
    parts = []
    spelling = False
    needs_letter_boundary = False
    raised = False
    segmentation_guarded = False
    last_text_alnum = False
    home_language = language.id
    isolated_unicode = _is_isolated_unicode(speech_sequence)

    def flush():
        if pieces:
            runs = []
            for text, character_mode in pieces:
                if runs and runs[-1][1] == character_mode:
                    runs[-1] = (runs[-1][0] + text, character_mode)
                else:
                    runs.append((text, character_mode))
            parts.extend(EciText(text_transform(text, language) if text_transform and not mode and not segmentation_guarded else text,
                                 mode, None, segmentation_guarded)
                         for text, mode in runs)
            pieces.clear()

    for item in speech_sequence:
        if isinstance(item, str):
            said = item
            item_spelling = spelling or isolated_unicode
            # Character mode is a sequence of letter tokens. Preserve their
            # boundaries in the one native utterance so an inline pitch mark
            # cannot accidentally change a later letter of the same word.
            if needs_letter_boundary and said and said[0].isalnum():
                # This boundary is metadata between letter tokens, not a
                # character supplied by NVDA. Spelling it would announce the
                # space name in languages such as Finnish and Korean.
                pieces.append((" ", False))
            if said:
                needs_letter_boundary = item_spelling or (raised and
                    len(said) == 1 and said.isalpha())
                last_text_alnum = said[-1].isalnum()
            pieces.append((said, item_spelling))
        elif isinstance(item, IndexCommand):
            flush()
            parts.append(EciIndex(item.index))
        elif isinstance(item, PitchCommand):
            flush()
            value = _command_pitch(item, base_pitch)
            if base_pitch_hz:
                # Preserve NVDA's relative capital-pitch behavior around the
                # explicitly selected physical baseline.
                hz_for = lambda v: 35.11023877 + 4.889761232 * 2 ** (.06306456 * v)
                frequency = round(base_pitch_hz * hz_for(value) / hz_for(base_pitch))
                parts.append(EciPitchHz(max(1, min(24000, frequency))))
            else:
                parts.append(EciPitch(value))
            raised = value != base_pitch
        elif isinstance(item, (RateCommand, VolumeCommand)):
            flush()
            rate = isinstance(item, RateCommand)
            value = _command_pitch(item, base_rate if rate else base_volume)
            if rate and base_wpm:
                if getattr(item, "isDefault", False):
                    wpm = base_wpm
                elif getattr(item, "_offset", 0):
                    wpm = round(base_wpm * value / max(1, base_rate))
                else:
                    multiplier = getattr(item, "multiplier", None)
                    wpm = round(base_wpm * multiplier) if isinstance(multiplier, (int, float)) and math.isfinite(multiplier) else round(base_wpm * value / max(1, base_rate))
                parts.append(EciProsody(8, max(1, min(6000, wpm))))
            else:
                parts.append(EciProsody(6 if rate else 7,
                    _native_speed(value, rate_boost) if rate else value))
        elif isinstance(item, EciTagCommand):
            # A setting can change after the early NVDA filter. Keep its
            # original text even then; native tag/character-mode admission
            # decides whether it is a control or ordinary spoken text.
            speed = None
            if voice_tags and not spelling:
                if re.fullmatch(r"`(?:vwpm|vs)\d+", item.text):
                    speed = item.text
                elif re.fullmatch(r"`v[1-9]", item.text):
                    preset_speeds = (50, 50, 50, 50, 70, 70, 50, 50, 50)
                    speed = f"`vs{preset_speeds[int(item.text[-1]) - 1]}"
            if not voice_tags or spelling:
                pieces.append((item.text, spelling))
            else:
                flush()
                parts.append(EciText(item.text, False, speed, tag_control=item.text))
        elif isinstance(item, CharacterModeCommand):
            next_spelling = bool(item.state)
            if next_spelling != spelling and last_text_alnum:
                needs_letter_boundary = True
            spelling = next_spelling
        elif isinstance(item, SegmentationGuard):
            flush()
            segmentation_guarded = item.enabled
        elif isinstance(item, NativeDictionaryWord):
            flush()
            parts.append(EciText(item.text, spelling, None, segmentation_guarded))
        elif isinstance(item, CapitalWordCommand):
            flush()
            parts.append(EciCapitalWord(item.original, item.segmented))
        elif isinstance(item, LangChangeCommand):
            selected = language_for(item.lang, home_language, languages)
            if selected is not None and selected != language.id:
                flush()
                language = languages[selected]
                try:
                    selected_voice = language.voice(voice).id
                except ValueError:
                    selected_voice = language.voice(None).id
                parts.append(EciLanguage(selected, selected_voice))
        elif isinstance(item, BreakCommand):
            if item.time > 0:
                flush()
                parts.append(EciBreak(int(item.time)))
                last_text_alnum = needs_letter_boundary = False
        elif isinstance(item, PhonemeCommand) and item.text:
            # Preserve the plain-text fallback; IPA is not understood by ECI.
            pieces.append((item.text, spelling))
    flush()
    if not parts:
        parts.append("")
    return parts


PAUSE_MODES = (_("Never"), _("Only at text end"), _("Always"), _("Custom"))
CUSTOM_PAUSES = (
    ("_pausePeriod", _("Period (ms)"), -1),
    ("_pauseColon", _("Colon (ms)"), -1),
    ("_pauseExclamation", _("Exclamation mark (ms)"), -1),
    ("_pauseQuestion", _("Question mark (ms)"), -1),
    ("_pauseComma", _("Comma (ms)"), -1),
    ("_pauseSemicolon", _("Semicolon (ms)"), -1),
    ("_pauseOpenParen", _("Opening parenthesis (ms)"), -1),
    ("_pauseCloseParen", _("Closing parenthesis (ms)"), -1),
    ("_pauseDash", _("Dash (ms)"), -1),
    ("_pauseOther", _("Other pauses (ms)"), -1),
)


def pause_defaults(language):
    # Nominal speech-rule durations at ECI speed 50. Unedited fields keep
    # actual "Never" timing, including shorter pauses in running text.
    if language == 0x60000:
        return (500, 500, 500, 500, 300, 250, 25, 25, 300, 500)
    if language == 0x80000:
        return (700, 300, 300, 700, 300, 300, 300, 300, 300, 300)
    if language == 0xa0000:
        return (600, 600, 600, 600, 110, 250, 110, 110, 110, 600)
    if language == 0x120000:
        return (400, 400, 400, 400, 150, 400, 150, 150, 150, 400)
    return (400, 400, 400, 400, 150, 250, 150, 150, 150, 400)


class SynthDriver(BaseSynthDriver):
    name = "reloqC"
    # Translators: Name in NVDA's synthesizer selection dialog.
    description = _("ReLoq C")
    supportedCommands = {BreakCommand, IndexCommand, CharacterModeCommand, PitchCommand, RateCommand,
                         VolumeCommand, LangChangeCommand, EciTagCommand, SegmentationGuard, NativeDictionaryWord, CapitalWordCommand, SayAllContinuation}
    supportedNotifications = {synthIndexReached, synthDoneSpeaking}
    supportedSettings = (
        BaseSynthDriver.LanguageSetting(),
        BaseSynthDriver.VoiceSetting(),
        BaseSynthDriver.RateSetting(),
        BaseSynthDriver.RateBoostSetting(),
        BooleanDriverSetting("originalAcousticClock", _("Use &original Eloquence acoustic timing (5 ms)"),
                             availableInSettingsRing=True, defaultVal=False),
        BaseSynthDriver.PitchSetting(),
        BaseSynthDriver.InflectionSetting(),
        NumericDriverSetting("pitchDeclination", _("Pitch decline (%)"),
                             availableInSettingsRing=True, defaultVal=100, normalStep=5),
        BaseSynthDriver.VolumeSetting(),
        DriverSetting("volumeBoost", _("Volume boost"), availableInSettingsRing=False, defaultVal="0"),
        NumericDriverSetting("headSize", _("&Head size"), False, defaultVal=50),
        NumericDriverSetting("roughness", _("Rou&ghness"), False, defaultVal=0),
        NumericDriverSetting("breathiness", _("&Breathiness"), False, defaultVal=0),
        BooleanDriverSetting("abbreviationDictionary", _("Use &abbreviation dictionary"), defaultVal=True),
        BooleanDriverSetting("phrasePrediction", _("Phrase &prediction"), defaultVal=False),
        BooleanDriverSetting("originalQuestions", _("Use original &question intonation"), defaultVal=False),
        BooleanDriverSetting("voiceTags", _("Process &ECI tags"), defaultVal=False),
        BooleanDriverSetting("ignoreSSML", _("Ignore SSML tags in text"), defaultVal=False),
        BooleanDriverSetting("smartSymbols", _("Summarize repeated symbols"), defaultVal=False),
        BooleanDriverSetting("readEmoji", _("Read emoji"), defaultVal=True),
        BooleanDriverSetting("smartEmoji", _("Summarize repeated emoji"), defaultVal=False),
        BooleanDriverSetting("_dictionaryCommunity", _("Use &community pronunciation dictionaries"), defaultVal=False),
        DriverSetting("numberMode", _("Number reading"), defaultVal="0"),
        NumericDriverSetting("digitThreshold", _("Read individual digits from this many digits"), False,
                             defaultVal=5, minVal=1, maxVal=20, minStep=1, normalStep=1, largeStep=5),
        *(NumericDriverSetting(key, label, defaultVal=value, minVal=-1, maxVal=5000)
          for key, label, value in CUSTOM_PAUSES),
        BooleanDriverSetting("_nativePauseDefaults", _("Never"), defaultVal=True),
        DriverSetting("sampleRate", _("&Sample rate"), defaultVal="1"),
        BooleanDriverSetting("mellowMode", _("&Mellow mode (16 kHz and above)"), defaultVal=False),
        NumericDriverSetting("_acousticClockMask", _("Per-language acoustic timing"),
                             defaultVal=ACOUSTIC_CLOCK_DEFAULT, minVal=0, maxVal=ACOUSTIC_CLOCK_MAX),
        # Hidden from NVDA's automatic slider panel. The dedicated Eloquence
        # panel uses a numeric input, while the standard pitch stays 0..100.
        NumericDriverSetting("_pitchHertz", _("Pitch in hertz"), defaultVal=150, minVal=1, maxVal=24000),
        BooleanDriverSetting("_pitchInHertz", _("Use pitch in hertz"), defaultVal=False),
        NumericDriverSetting("_rateWpm", _("Rate in words per minute"), defaultVal=150, minVal=1, maxVal=6000),
        BooleanDriverSetting("_rateInWpm", _("Use rate in words per minute"), defaultVal=False),
        BooleanDriverSetting("_eqEnabled", _("Enable equalizer"), defaultVal=False),
        NumericDriverSetting("_eqPreset", _("Equalizer preset"), defaultVal=0, minVal=0, maxVal=4),
        NumericDriverSetting("_eqCustomLow", _("Equalizer bass"), defaultVal=0, minVal=-12, maxVal=12),
        NumericDriverSetting("_eqCustomMid", _("Equalizer midrange"), defaultVal=0, minVal=-12, maxVal=12),
        NumericDriverSetting("_eqCustomHigh", _("Equalizer treble"), defaultVal=0, minVal=-12, maxVal=12),
        *(setting for i, frequency in enumerate(EQ_FILTER_FREQUENCIES, 1) for setting in (
            BooleanDriverSetting(f"_eqFilter{i}Enabled", _("Equalizer filter enabled"), defaultVal=False),
            NumericDriverSetting(f"_eqFilter{i}Frequency", _("Equalizer filter frequency"), defaultVal=frequency, minVal=1, maxVal=24000),
            NumericDriverSetting(f"_eqFilter{i}Gain", _("Equalizer filter gain"), defaultVal=0, minVal=-12, maxVal=12),
            NumericDriverSetting(f"_eqFilter{i}Width", _("Equalizer filter bandwidth"), defaultVal=100, minVal=10, maxVal=400),
        )),
        BooleanDriverSetting("_wordSegmentation", _("Split unfamiliar English words"), defaultVal=False),
        BooleanDriverSetting("_camelCase", _("Split camel case"), defaultVal=False),
        BooleanDriverSetting("_camelDictionaryPriority", _("Give dictionaries priority over camel case"), defaultVal=True),
    )

    @classmethod
    def check(cls):
        # ARM64EC can load x64 code although the native host is ARM64. The
        # Windows loader, not IsWow64Process2, decides compatibility.
        if ctypes.sizeof(ctypes.c_void_p) != 8 or not DLL.is_file():
            return False
        try:
            if DLL == LINUX_LIBRARY:
                ctypes.CDLL(str(DLL))
            else:
                ctypes.WinDLL(str(DLL))
        except (AttributeError, OSError):
            return False
        return True

    def __init__(self):
        if not self.check():
            raise RuntimeError(f"The 64-bit ECI library {DLL.name} cannot load in this process")
        register_remote_commands()
        self._terminating = False
        self._submit_lock = threading.RLock()
        self._request_epoch = 0
        self._rate = 50
        self._rateBoost = False
        self._rateWpm = 150
        self._rateInWpm = False
        self._applied_wpm = 0
        self._pitch = 50
        self._pitchHertz = 150
        self._pitchInHertz = False
        self._applied_pitch_hz = 0
        self._loading_voice_settings = False
        self._inflection = 30
        self._volume = 100
        self._headSize = 50
        self._roughness = 0
        self._breathiness = 0
        self._abbreviationDictionary = True
        self._phrasePrediction = False
        self._originalQuestions = False
        self._pitchDeclination = 100
        self._mellowMode = False
        self._acoustic_clocks = ACOUSTIC_CLOCK_DEFAULT
        self._eqEnabled = False
        self._eqPreset = 0
        self._eqCustomLow = self._eqCustomMid = self._eqCustomHigh = 0
        for i, frequency in enumerate(EQ_FILTER_FREQUENCIES, 1):
            setattr(self, f"_eqFilter{i}Enabled", False)
            setattr(self, f"_eqFilter{i}Frequency", frequency)
            setattr(self, f"_eqFilter{i}Gain", 0)
            setattr(self, f"_eqFilter{i}Width", 100)
        self._applied_eq = (12, 12, 12) + tuple(v for frequency in EQ_FILTER_FREQUENCIES for v in (0,frequency,12,100))
        self._voiceTags = False
        self._ignoreSSML = False
        self._smartSymbols = False
        self._smartEmoji = False
        self._readEmoji = True
        self._nativePauseDefaults = True
        self._applied_pauses = tuple(value for _, _, value in CUSTOM_PAUSES)
        for key, _, value in CUSTOM_PAUSES:
            setattr(self, key, value)
        self._wordSegmentation = False
        self._camelCase = False
        self._camelDictionaryPriority = True
        self._applied_segmentation = (False, False, False)
        self._wordseg_keys = None
        self._speech_preparation_marker = _SpeechPreparationMarker()
        self._earcons_padding_marker = _EarconsPaddingMarker()
        self._word_segmenters = {}
        import globalVars
        self._imported_dictionaries = ImportedDictionaries(globalVars.appArgs.configPath)
        self._communityDictionaries = self._initial_dictionary_setting()
        self._dictionary_updater = None
        self._volumeBoost = "0"
        self._numberMode = "0"
        self._digitThreshold = 5
        self._pauseMode = "0"
        self.punctuation = (False, 0, "")
        self._sampleRate = "1"
        self._sample_rate_revision = 0
        self._languages = dict(LANGUAGES)
        self._selectedLanguage = self._initial_language()
        default_voice = self._languages[self._selectedLanguage].voice(None)
        self._voice = default_voice.id
        # On the first NVDA initialization, match the selected voice's ECI
        # preset. NVDA subsequently restores any existing saved pitch.
        self._pitch = dict(default_voice.parameters).get(NATIVE_PITCH, self._pitch)
        initial_language, initial_voice = self._selectedLanguage, self._voice
        player = self._make_player(11025)
        self._transport = EciTextTransport(
            lambda: LanguageEngine(DLL, languages=self._languages,
                language=initial_language, voice=initial_voice,
                engine_factory=DirectEciEngine),
            player,
            self._on_index,
            self._on_done,
            self._on_error,
            complete_on_error=True,
        )
        # Enqueue defaults before speech. NVDA may show a stored/default
        # setting without calling its setter on the first initialization.
        self._transport.set_parameter(NATIVE_SPEED, _native_speed(self._rate))
        self._transport.set_parameter(NATIVE_PITCH, self._pitch)
        self._transport.set_parameter(NATIVE_INFLECTION, self._inflection)
        self._transport.set_parameter(NATIVE_VOLUME, self._volume)
        self._transport.set_parameter(HEAD_SIZE, self._headSize)
        self._transport.set_parameter(ROUGHNESS, self._roughness)
        self._transport.set_parameter(BREATHINESS, self._breathiness)
        self._transport.set_parameter(ORIGINAL_QUESTIONS, 0)
        self._transport.set_parameter(PITCH_DECLINATION, 100)
        self._transport.set_parameter(MELLOW_MODE, 0)
        self._transport.set_acoustic_clocks(self._acoustic_clocks)
        manager = self.dictionary_manager()
        # Start monitoring the installed dictionaries and selected own files.
        sources, migrated = self._migrate_nvda_sources(manager.sources)
        if migrated:
            self._dictionary_request(lambda: manager.configure(
                sources, self._communityDictionaries, initial_update=True))
        else:
            self._dictionary_request(lambda: manager.set_enabled(self._communityDictionaries))
        filter_speechSequence.register(self._prepare_speech_sequence)
        from speech.extensions import pre_speech
        pre_speech.register(self._protect_before_speech)
        try:
            source = json.loads((DLL.parents[2] / "doc/source.json").read_text(encoding="utf-8"))
            revision = source["source_commit"]
        except (OSError, ValueError, KeyError, TypeError):
            revision = "local"
        log.info("ReLoq C loaded driver %s, source %s, DLL %s", __file__, revision, DLL)

    def _prepare_speech_sequence(self, sequence):
        if self._terminating:
            return sequence
        from synthDriverHandler import getSynth
        if getSynth() is not self:
            return sequence
        if self._pauseMode == "1" and say_all_continues(sequence):
            sequence = [SayAllContinuation(), *sequence]
        earcons_padding = _earcons_appended_space(sequence)
        needs_processing = (earcons_padding or self._voiceTags or self._wordSegmentation or self._camelCase or
                            (self._ignoreSSML and any(isinstance(x, str) and "<" in x for x in sequence)) or
                            self._imported_dictionaries.records or
                            self._has_spelled_unicode(sequence) or _is_isolated_unicode(sequence) or
                            any(isinstance(item, str) and (_BUILTIN_BOUNDARY.search(item) or _S_TICK.search(item))
                                for item in sequence))
        if not needs_processing:
            return sequence
        # A marker survives another filter's normal list copy, while keeping
        # the caller's own list separate from our later in-place edit.
        if earcons_padding:
            return [self._speech_preparation_marker, *sequence[:-1], self._earcons_padding_marker, sequence[-1]]
        return [self._speech_preparation_marker, *sequence]

    def _protect_before_speech(self, speechSequence, symbolLevel=None, **_kwargs):
        # NVDA shows the private copy in the speech viewer before this event.
        # Never modify a list supplied by an application or another filter.
        marker = self._speech_preparation_marker
        if not isinstance(speechSequence, list) or not any(item is marker for item in speechSequence):
            return
        prepared = [item for item in speechSequence if item is not marker]
        padding = (len(prepared) >= 2 and prepared[-2] is self._earcons_padding_marker and prepared[-1] == ' ')
        if padding:
            del prepared[-2:]
        if self._ignoreSSML:
            prepared = without_ssml(prepared)
        prepared = self._preserve_spelled_unicode(prepared, symbolLevel)
        prepared = self._protect_tags(prepared, symbolLevel=symbolLevel)
        prepared = self._preserve_english_openers(prepared, symbolLevel)
        if padding:
            # Retain a raw space for other NVDA listeners, while marking it as
            # context for this synthesizer. Explicit spelling mode must not
            # apply to the add-on's trailing space.
            spelling = False
            for item in prepared:
                if isinstance(item, CharacterModeCommand):
                    spelling = bool(item.state)
            if spelling:
                prepared.append(CharacterModeCommand(False))
            prepared.extend((SegmentationGuard(True), ' ', SegmentationGuard(False)))
            if spelling:
                prepared.append(CharacterModeCommand(True))
        speechSequence[:] = prepared

    def _preserve_english_openers(self, sequence, level):
        """Keep quote evidence for the C reader, even across NVDA indices.

        Leave the words, closing marks and spoken punctuation under NVDA
        control. Never infer a quote from a trailing apostrophe alone.
        """
        if not any(isinstance(x, str) and _OPEN_TICK.search(x) for x in sequence):
            return sequence
        # Closers may follow an IndexCommand. Keep only the last position
        # of each kind, so a preceding possessive cannot protect a later
        # unmatched opener. Actual pairing is done by the native core.
        endings = {m[0][-1]: (i, m.start()) for i, x in enumerate(sequence)
                   if isinstance(x, str) for m in _S_TICK.finditer(x)}
        if not endings:
            return sequence
        try:
            import characterProcessing as symbols
            if level is None or level == symbols.SymbolLevel.UNCHANGED:
                level = symbols.SymbolLevel(config.conf["speech"]["symbolLevel"])
        except (ImportError, AttributeError, KeyError, TypeError, ValueError):
            return sequence

        home = selected = self._selectedLanguage
        # NVDA can be configured to use its UI language's symbol rules.
        import speech
        default_locale = getattr(speech, "getCurrentLanguage", lambda: self._languages[home].locale)()
        locale = default_locale
        spelling = guarded = False
        result = []
        for index, item in enumerate(sequence):
            if isinstance(item, LangChangeCommand):
                selected = language_for(item.lang, home, self._languages) or selected
                locale = item.lang or default_locale
            elif isinstance(item, CharacterModeCommand):
                spelling = bool(item.state)
            elif isinstance(item, SegmentationGuard):
                guarded = item.enabled
            elif (isinstance(item, str) and not spelling and not guarded and
                  selected in (0x10000, 0x10001) and _OPEN_TICK.search(item)):
                spans = self._nvda_dictionary_matches(item)
                if spans is None:
                    result.append(item)
                    continue
                cursor = 0
                for match in _OPEN_TICK.finditer(item):
                    pos, opening = match.start(), match[0]
                    if any(left <= pos < right for left, right in spans):
                        continue
                    closing = {"'": "'", "‘": "’", "‚": "‘’"}[opening]
                    try:
                        if not any(c in endings and endings[c] > (index, pos) and
                                   symbols.processSpeechSymbols(locale, "s" + c, level) == "s" + c
                                   for c in closing):
                            continue
                        # Preserve spoken labels. A literal opener that NVDA
                        # already sends to the synth needs no intervention.
                        prefix = symbols.processSpeechSymbols(locale, opening + "a", level)
                    except (AttributeError, LookupError, TypeError, ValueError):
                        continue
                    if not prefix.endswith("a") or opening in prefix:
                        continue
                    if pos > cursor:
                        result.append(item[cursor:pos])
                    result.append(NativeDictionaryWord(prefix[:-1].lstrip() + opening))
                    cursor = match.end()
                item = item[cursor:]
            result.append(item)
        return result

    @staticmethod
    def _has_spelled_unicode(sequence):
        # This command identifies NVDA character navigation and spelling even
        # when the synthesizer's spelling functionality is disabled.
        spelling = False
        for item in sequence:
            if type(item).__name__ == 'SuppressUnicodeNormalizationCommand':
                spelling = bool(item.state)
            elif spelling and isinstance(item, str) and len(item) == 1 and ord(item) > 127:
                return True
        return False

    def _preserve_spelled_unicode(self, sequence, symbol_level):
        isolated = _is_isolated_unicode(sequence)
        if not isolated and not self._has_spelled_unicode(sequence):
            return sequence
        # Explicit speech dictionaries remain authoritative. For a plain
        # isolated character, use the synth's stored name even if NVDA's
        # symbol processor would otherwise replace or suppress the literal.
        # For an explicit spelling sequence, retain NVDA's own replacement.
        try:
            import characterProcessing
            import globalVars
            import speechDictHandler
            level = symbol_level
            if level is None or level == characterProcessing.SymbolLevel.UNCHANGED:
                level = characterProcessing.SymbolLevel(config.conf['speech']['symbolLevel'])
            with self._submit_lock:
                home, voice = self._selectedLanguage, self._voice
            selected = home
            locale = self._languages[home].locale
        except (ImportError, AttributeError, KeyError, TypeError, ValueError):
            return sequence
        result, spelling, character_mode = [], False, False
        for item in sequence:
            if type(item).__name__ == 'SuppressUnicodeNormalizationCommand':
                spelling = bool(item.state)
            elif isinstance(item, CharacterModeCommand):
                character_mode = bool(item.state)
            elif isinstance(item, LangChangeCommand):
                locale = item.lang or self._languages[home].locale
                selected = language_for(item.lang, home, self._languages) or selected
            elif (spelling or isolated) and isinstance(item, str) and len(item) == 1 and (isolated or ord(item) > 127):
                try:
                    dictionaries_enabled = getattr(globalVars, 'speechDictionaryProcessing', True)
                    if dictionaries_enabled and self._imported_dictionaries.matches(item, selected, voice):
                        processed = None
                    else:
                        processed = speechDictHandler.processText(item) if dictionaries_enabled else item
                        if processed == item and not isolated:
                            processed = characterProcessing.processSpeechSymbols(locale, processed, level).strip()
                        elif processed != item:
                            # A dictionary is allowed to replace a character
                            # with an empty string as well as with a word.
                            processed = None
                except (AttributeError, KeyError, LookupError, TypeError, ValueError):
                    processed = None
                if processed == item or processed == '':
                    # NVDA's symbol processor still runs in character mode and
                    # can remove a raw character at the selected symbol level.
                    # A synth command protects it until the native name lookup.
                    if not character_mode:
                        result.append(CharacterModeCommand(True))
                    result.append(NativeDictionaryWord(item))
                    if not character_mode:
                        result.append(CharacterModeCommand(False))
                    continue
            result.append(item)
        return result

    @staticmethod
    def _native_word_runs(text, language):
        # word_runs includes apostrophes for contractions. Keep a plural
        # initialism intact for builtin.dic, but process the trailing mark
        # with its original neighbors and the user's punctuation level.
        for start, end in word_runs(text):
            if (language in (0x10000, 0x10001) and text[end - 1] in "'’"
                    and plural_acronym(text[start:end - 1])):
                end -= 1
            yield start, end

    @staticmethod
    def _native_following_boundary(text, start, end, words, starts, locale, symbol_level, normalize):
        """Process a protected word's trailing symbols in their original context.

        NVDA processes each string independently: an isolated suffix starting
        with a dot loses the lookbehind which marks a sentence ending. Process
        only the intervening symbols with both original neighboring words,
        then carry that result as a command. If NVDA's processor cannot safely
        delimit it, leave the word to NVDA instead of changing punctuation.
        """
        index = bisect_left(starts, end)
        following = words[index] if index < len(words) else None
        gap_end = following[0] if following else len(text)
        gap = text[end:gap_end]
        if not gap:
            return gap_end, "  " if gap_end == len(text) else ""
        left = text[start:end]
        right = text[following[0]:following[1]] if following else ""
        try:
            import characterProcessing
            level = symbol_level
            if level is None or level == characterProcessing.SymbolLevel.UNCHANGED:
                level = characterProcessing.SymbolLevel(config.conf["speech"]["symbolLevel"])
            processed = characterProcessing.processSpeechSymbols(locale, left + gap + right, level)
            if not processed.startswith(left) or (right and not processed.endswith(right)):
                return None
            boundary = processed[len(left):len(processed) - len(right) if right else None]
            boundary = re.sub(r"[\0\r\n]", " ", boundary)
            if normalize:
                from textUtils import unicodeNormalize
                boundary = unicodeNormalize(boundary)
            if not following:
                boundary = boundary.rstrip() + "  "
            return gap_end, boundary
        except (ImportError, AttributeError, KeyError, TypeError, ValueError):
            # Lightweight test hosts may not expose symbol processing. Only
            # ordinary whitespace is safe to reproduce without that API.
            if gap.isspace() and symbol_level in (None, 0) and not normalize:
                return gap_end, "  " if not following else " "
            return None

    def _protect_tags(self, sequence, *, symbolLevel=None):
        # The extension runs before NVDA replaces the grave accent by its
        # spoken symbol name (or a space). Keep this scoped to our active
        # synthesizer and its explicit tag setting.
        if self._terminating:
            return sequence
        from synthDriverHandler import getSynth
        if getSynth() is not self:
            return sequence
        sequence = protect_sequence(sequence) if self._voiceTags else sequence
        import globalVars
        if not getattr(globalVars, "speechDictionaryProcessing", True):
            return sequence
        with self._submit_lock:
            home, voice = self._selectedLanguage, self._voice
            word_segment, camel, priority, keys = (self._wordSegmentation, self._camelCase,
                                                    self._camelDictionaryPriority, self._wordseg_keys)
        segment = word_segment or camel
        try:
            initial_normalization = bool(config.conf["speech"]["unicodeNormalization"])
        except (KeyError, TypeError):
            initial_normalization = False
        selected, spelling, result = home, False, []
        normalization = initial_normalization
        pending = deque(sequence)
        while pending:
            item = pending.popleft()
            if isinstance(item, LangChangeCommand):
                chosen = language_for(item.lang, home, self._languages)
                if chosen is not None: selected = chosen
            elif type(item).__name__ == "SuppressUnicodeNormalizationCommand":
                normalization = initial_normalization and not item.state
            elif isinstance(item, CharacterModeCommand):
                spelling = bool(item.state)
            elif isinstance(item, str) and not spelling:
                if camel and not priority:
                    # Protect only the original CamelCase words from NVDA's
                    # earlier whole-word substitutions. The shared core then
                    # separates them and still consults native dictionaries
                    # for each resulting component.
                    language = self._languages[selected]
                    words = tuple(self._native_word_runs(item, selected))
                    starts = tuple(start for start, _end in words)
                    chunks, cursor = [], 0
                    for start, end in words:
                        word = item[start:end]
                        if camel_word(word) == word:
                            continue
                        boundary = self._native_following_boundary(item, start, end, words, starts,
                                                                   language.locale, symbolLevel, normalization)
                        if boundary is None:
                            continue
                        if start > cursor:
                            chunks.append(item[cursor:start])
                        chunks.append(NativeDictionaryWord(word))
                        cursor, following = boundary
                        if following:
                            chunks.append(NativeDictionaryWord(following))
                    if chunks:
                        if cursor < len(item):
                            chunks.append(item[cursor:])
                        pending.extendleft(reversed(chunks))
                        continue
                protected = segment and self._imported_dictionaries.matches(item, selected, voice)
                item = self._imported_dictionaries.process(item, selected, voice)
                # With both splitting options off, common text follows NVDA's
                # normal pipeline without inspecting its dictionaries.
                if not segment and not _BUILTIN_BOUNDARY.search(item):
                    result.append(item)
                    continue
                spans = self._nvda_dictionary_matches(item)
                personal = self._nvda_personal_word_ranges(item, spans) if spans else ()
                # Preserve the whole run for expressions or substitutions
                # whose context cannot safely be separated by word.
                protected = protected or spans is None or personal is None or (bool(spans) and keys is None)
                if protected:
                    if segment:
                        result.extend((SegmentationGuard(True), item, SegmentationGuard(False)))
                    else:
                        result.append(item)
                    continue
                if segment or _BUILTIN_BOUNDARY.search(item):
                    language = self._languages[selected]
                    native_keys = keys.get(selected, frozenset()) if keys is not None else frozenset()
                    words = tuple(self._native_word_runs(item, selected))
                    word_starts = tuple(start for start, _end in words)
                    # NVDA's builtin.dic runs after this filter. Protect the
                    # complete original CamelCase spelling so the shared C
                    # core can apply its own rules and native dictionaries.
                    ranges, cursor = ([(start, end, "personal") for start, end in personal] if segment else []), 0
                    for part, native in protected_native_spans(item, native_keys):
                        end = cursor + len(part)
                        if (native and (segment or self._nvda_builtin_splits_acronym(part)) and
                                not any(left < end and right > cursor for left, right in personal) and
                                not any(left < end and right > cursor for left, right, _ in ranges)):
                            ranges.append((cursor, end, "native"))
                        cursor = end
                    for start, end in words:
                        word = item[start:end]
                        case_enabled = (keys is not None and
                            (camel or (word_segment and language.locale in ("en_US", "en_GB"))))
                        protect = ((case_enabled and camel_word(word) != word) or
                                   (builtin_acronym(word) and self._nvda_builtin_splits_acronym(word)))
                        if protect and not any(left < end and right > start for left, right in personal) and not any(
                                left < end and right > start for left, right, _ in ranges):
                            ranges.append((start, end, "native"))
                    cursor = 0
                    for start, end, kind in sorted(ranges):
                        boundary = (self._native_following_boundary(item, start, end, words, word_starts,
                                    language.locale, symbolLevel, normalization) if kind != "personal" else None)
                        if kind != "personal" and boundary is None:
                            continue
                        if start > cursor:
                            result.append(item[cursor:start])
                        if kind == "personal":
                            result.extend((SegmentationGuard(True), item[start:end], SegmentationGuard(False)))
                            cursor = end
                        else:
                            result.append(NativeDictionaryWord(item[start:end]))
                            cursor, following = boundary
                            if following:
                                result.append(NativeDictionaryWord(following))
                    if cursor < len(item):
                        result.append(item[cursor:])
                    continue
            result.append(item)
        return result

    @staticmethod
    def _nvda_builtin_splits_acronym(word):
        """Recognize only NVDA's stock rules; never alter its global dictionary.

        Add-on dictionaries can run after NVDA's built-in dictionary. If one
        is active, leave processing to NVDA so it cannot be bypassed here.
        """
        try:
            import speechDictHandler
            if hasattr(speechDictHandler, "listAvailableSpeechDictDefinitions"):
                definitions = speechDictHandler.listAvailableSpeechDictDefinitions()
                builtin = None
                after_builtin = False
                for definition in definitions:
                    if not definition.enabled:
                        continue
                    if getattr(definition.source, "value", definition.source) == "builtin":
                        builtin = definition.dictionary
                        after_builtin = True
                    elif after_builtin and definition.dictionary:
                        return False
            else:
                dictionaries = speechDictHandler.dictionaries
                builtin = dictionaries.get("builtin")
                # Older APIs do not expose reliable application order for
                # add-on dictionaries; avoid hiding text when unsure.
                if any(name not in ("builtin", "default", "voice", "temp") and dictionary
                       for name, dictionary in dictionaries.items()):
                    return False
            if not builtin:
                return False
            # A customized built-in file can contain other rules that depend
            # on this word or its surrounding context. Bypass nothing unless
            # every entry is one of the stock case or digit separators.
            stock_rules = {r"(?=[A-Z])(?<=[a-z])", r"(?=[A-Z][a-z])(?<=[A-Z])",
                           r"(?=\d)(?<=[^\W\d])"}
            if any(getattr(entry, "pattern", None) not in stock_rules or
                   getattr(entry, "replacement", None) != " " or
                   getattr(entry, "type", None) != 1 or
                   not getattr(entry, "caseSensitive", True) for entry in builtin):
                return False
            return any(entry.compiled.search(word) is not None for entry in builtin)
        except (ImportError, AttributeError, TypeError, ValueError):
            return False

    @staticmethod
    def _nvda_dictionary_matches(text):
        """Return simple match ranges; None preserves a complex whole run."""
        try:
            import speechDictHandler
            if hasattr(speechDictHandler, "listAvailableSpeechDictDefinitions"):
                dictionaries = (d.dictionary for d in speechDictHandler.listAvailableSpeechDictDefinitions()
                                if d.enabled and getattr(d.source, "value", d.source) != "builtin")
            else:
                dictionaries = (dictionary for name, dictionary in speechDictHandler.dictionaries.items()
                                if name != "builtin")
            spans = []
            for dictionary in dictionaries:
                for entry in dictionary:
                    for match in entry.compiled.finditer(text):
                        # Arbitrary regexes may inspect any other part of the
                        # run; preserving it avoids changing their context.
                        if getattr(entry, "type", None) not in (0, 2) or match.start() == match.end():
                            return None
                        spans.append(match.span())
                        if len(spans) > 4096:
                            return None
            return tuple(spans)
        except (ImportError, AttributeError, ValueError):
            # Never alter a possible personal substitution we cannot inspect.
            return None

    @staticmethod
    def _nvda_personal_word_ranges(text, spans):
        """Split simple, independent personal entries at existing spaces.

        Arbitrary expressions, punctuation or cross-word replacements keep
        the full run unchanged so NVDA retains its dictionary semantics.
        """
        try:
            import speechDictHandler
            if hasattr(speechDictHandler, "listAvailableSpeechDictDefinitions"):
                dictionaries = (d.dictionary for d in speechDictHandler.listAvailableSpeechDictDefinitions()
                                if d.enabled and getattr(d.source, "value", d.source) != "builtin")
            else:
                dictionaries = (dictionary for name, dictionary in speechDictHandler.dictionaries.items()
                                if name != "builtin")
            def word_only(value):
                return all(char.isalnum() or char == "_" for char in value)
            for dictionary in dictionaries:
                for entry in dictionary:
                    pattern, replacement = entry.pattern, entry.replacement
                    if (getattr(entry, "type", None) not in (0, 2) or not pattern or
                            not word_only(pattern) or not word_only(replacement)):
                        return None
            words = tuple(word_runs(text))
            ranges = []
            for left, right in spans:
                overlapping = [(start, end) for start, end in words if start < right and end > left]
                if not overlapping:
                    return None
                start, end = overlapping[0][0], overlapping[-1][1]
                if (left < start or right > end or
                        (start and not text[start - 1].isspace()) or
                        (end < len(text) and not text[end].isspace())):
                    return None
                ranges.append((start, end))
            merged = []
            for start, end in sorted(ranges):
                if merged and start <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
                else:
                    merged.append((start, end))
            return tuple(merged)
        except (ImportError, AttributeError, TypeError, ValueError):
            return None

    @staticmethod
    def _matches_nvda_dictionary(text):
        matches = SynthDriver._nvda_dictionary_matches(text)
        return matches is None or bool(matches)

    def imported_dictionary_manager(self):
        return self._imported_dictionaries

    def _migrate_nvda_sources(self, sources):
        """Recover NVDA files previously selected as native dictionaries."""
        sources = tuple(source if isinstance(source, DictionarySource) else DictionarySource(**source)
                        for source in sources)
        if not sources:
            return sources, ()
        try:
            from NVDAState import shouldWriteToDisk
            if not shouldWriteToDisk():
                return sources, ()
        except ImportError:
            return sources, ()
        try:
            return migrate_nvda_sources(sources, self._imported_dictionaries)
        except (OSError, ValueError, UnicodeError):
            log.warning("Could not migrate an NVDA speech dictionary", exc_info=True)
            return sources, ()

    def _segment_text(self, text, language, keys, word_segment=True, camel=False):
        if keys is None:
            return text
        dictionary = keys.get(language.id, frozenset())
        tag = "enus" if language.locale == "en_US" else "engb" if language.locale == "en_GB" else None
        def transform(value):
            if word_segment and tag is not None:
                segmenter = self._word_segmenters.get(tag)
                if segmenter is None:
                    segmenter = WordSegmenter.from_files(DLL.with_name("wordseg-data"), tag)
                    self._word_segmenters[tag] = segmenter
                # All-capital candidates are handled on the native worker so
                # Eloquence's own letter-spelling decision can take priority.
                value = segmenter.text(value, dictionary, preserve_upper=True)
            return split_camel(value, dictionary) if camel else value
        compounds = native_compound_spans(text, dictionary)
        return transform_unmatched(text, compounds, transform) if compounds else transform(text)

    @staticmethod
    def _make_player(sample_rate):
        return nvwave.WavePlayer(channels=1, samplesPerSec=sample_rate,
            bitsPerSample=16, outputDevice=config.conf["audio"]["outputDevice"])

    def _get_availableSamplerates(self):
        # Translators: Audio sample rates; localize the decimal separator.
        labels = {0: _("8 kHz"), 1: _("11.025 kHz"), 3: _("16 kHz"), 2: _("22.05 kHz"),
                  4: _("32 kHz"), 5: _("44.1 kHz"), 6: _("48 kHz")}
        return OrderedDict((str(code), StringParameterInfo(str(code), labels[code]))
                           for code in SAMPLE_RATES)

    def _get_availableSampleRates(self):
        return self._get_availableSamplerates()

    def _get_sampleRate(self):
        return self._sampleRate

    def _set_sampleRate(self, value):
        value = str(value)
        if value not in self._get_availableSamplerates():
            raise ValueError("unsupported sample rate")
        with self._submit_lock:
            if self._terminating or self._sampleRate == value:
                return
            self._request_epoch += 1
            self._transport.cancel()
            self._sample_rate_revision += 1
            revision = self._sample_rate_revision
            def completed(actual_code):
                with self._submit_lock:
                    if revision == self._sample_rate_revision:
                        self._sampleRate = str(actual_code)
            self._sampleRate = value
            self._transport.set_sample_rate(int(value), self._make_player, completed)

    # The ReLoq panel owns the mode and the durations. Keep the existing
    # profile key without having NVDA generate a second selector in Speech.
    def getConfigSpec(self):
        spec = super().getConfigSpec()
        spec["pauseMode"] = "string(default=0)"
        spec["readPunctuation"] = "boolean(default=False)"
        spec["punctuationLevel"] = "integer(default=0,min=0,max=4)"
        spec["customPunctuation"] = "string(default=u)"
        return spec

    def saveSettings(self):
        super().saveSettings()
        section = config.conf[self._configSection][self.name]
        section["pauseMode"] = self.pauseMode
        enabled, level, marks = self.punctuation
        section["readPunctuation"] = enabled
        section["punctuationLevel"] = level
        # Quotation marks, commas and comment markers must survive INI parsing.
        section["customPunctuation"] = "u" + marks.encode("utf-8").hex()

    def configure_punctuation(self, enabled, level, marks):
        enabled = bool(enabled)
        level = max(0, min(4, int(level)))
        marks = "".join(c for c in marks if ord(c) > 32 and not 0xd800 <= ord(c) <= 0xdfff)[:PUNCTUATION_LIMIT]
        with self._submit_lock:
            if self._terminating or (enabled, level, marks) == self.punctuation:
                return
            if enabled and level == 4:
                for i, c in enumerate(marks):
                    self._transport.set_parameter(PUNCTUATION_BASE + i, ord(c))
                if len(marks) < PUNCTUATION_LIMIT:
                    self._transport.set_parameter(PUNCTUATION_BASE + len(marks), 0)
            self._transport.set_parameter(PUNCTUATION, 1 + level if enabled else 0)
            self.punctuation = (enabled, level, marks)

    def initSettings(self):
        # OpenEVV refreshes the schema before NVDA restores existing profiles.
        # This also covers NVDA releases whose base class did not do so yet.
        previous = self._loading_voice_settings
        self._loading_voice_settings = True
        try:
            section = config.conf[self._configSection]
            if section.isSet(self.name):
                section[self.name].spec.update(self.getConfigSpec())
            super().initSettings()
        finally:
            self._loading_voice_settings = previous
        if not previous:
            self._sync_pitch_hertz()
            self._sync_wpm()
            self._sync_custom_pauses()
            self._sync_equalizer()

    def _initial_language(self):
        # Schema defaults are not a saved choice. Use NVDA's resolved UI
        # language (also when General is set to "Windows") only if neither
        # the standard nor the legacy language selector has a valid value.
        speech = config.conf[self._configSection]
        if speech.isSet(self.name):
            section = speech[self.name]
            if section.isSet("language"):
                value = section["language"]
                selected = language_for(value, 0, self._languages) if isinstance(value, str) else None
                if selected in self._languages:
                    return selected
            if section.isSet("engineLanguage"):
                try:
                    selected = int(str(section["engineLanguage"]), 0)
                    selected = LANGUAGE_ALIASES.get(selected, selected)
                    if selected in self._languages:
                        return selected
                except (TypeError, ValueError):
                    pass
        value = languageHandler.getLanguage()
        selected = language_for(value, 0, self._languages) if isinstance(value, str) else None
        return selected if selected in self._languages else next(iter(self._languages))

    def _initial_dictionary_setting(self):
        # Read the active profile before starting the dictionary worker. NVDA
        # restores settings after constructing the driver; starting with the
        # default could otherwise briefly allow speech before a saved enabled
        # community dictionary has been installed.
        speech = config.conf[self._configSection]
        if speech.isSet(self.name):
            section = speech[self.name]
            for key in ("_dictionaryCommunity", "communityDictionaries"):
                if section.isSet(key):
                    # The driver schema has not yet been installed. Reading
                    # through [] here caches a raw ConfigObj string, and
                    # NVDA's later schema update does not invalidate it.
                    # Read without caching, then use NVDA's own validator.
                    value = section.__getitem__(key, checkValidity=False)
                    return self._dictionary_config_boolean(value, section)
        return False

    def _dictionary_config_boolean(self, value, section=None):
        if isinstance(value, bool):
            return value
        if section is None:
            section = config.conf[self._configSection][self.name]
        return section.manager.validator.check("boolean(default=False)", value)

    def loadSettings(self, onlyChanged=False):
        # NVDA restores voice before other settings. Select the module first
        # so a voice belonging to a non-default language can be validated.
        was_loading = self._loading_voice_settings
        self._loading_voice_settings = True
        try:
            section = config.conf[self._configSection][self.name]
            self._select_language(self._initial_language())
            section["language"] = self._get_language()
            if not section.isSet("_dictionaryCommunity") and section.isSet("communityDictionaries"):
                previous = section.__getitem__("communityDictionaries", checkValidity=False)
                section["_dictionaryCommunity"] = self._dictionary_config_boolean(previous, section)
            # The 2.2.1 checkbox was global too. Its German tuning maps
            # to 4%; an explicit new slider value always takes precedence.
            if not section.isSet("pitchDeclination") and section.isSet("reducedPitchDeclination"):
                previous = section.__getitem__("reducedPitchDeclination", checkValidity=False)
                section["pitchDeclination"] = 4 if self._dictionary_config_boolean(previous, section) else 100
            # dev1 saved the entire factory vector even if none of its
            # fields had been edited. Preserve any individually edited set.
            if not section.isSet("_nativePauseDefaults") and all(
                    section.isSet(key) and str(section[key]) == str(old)
                    for (key, _, _), old in zip(CUSTOM_PAUSES, (800,)*4 + (300,)*5 + (0,))):
                for key, _, default in CUSTOM_PAUSES:
                    section[key] = default
            # The dev6 checkbox was global. Preserve an explicitly enabled
            # 5-ms choice; its default false gets the new language defaults.
            if not section.isSet("_acousticClockMask") and section.isSet("originalAcousticClock"):
                previous = section.__getitem__("originalAcousticClock", checkValidity=False)
                if self._dictionary_config_boolean(previous, section):
                    section["_acousticClockMask"] = ACOUSTIC_CLOCK_MAX
            # AggregatedSection supports neither pop nor deletion. Leave any
            # legacy value intact; the canonical language now takes precedence.
            super().loadSettings(onlyChanged=onlyChanged)
            self.pauseMode = section.get("pauseMode", "0")
            encoded = section.get("customPunctuation", "u")
            try:
                marks = bytes.fromhex(encoded.removeprefix("u")).decode("utf-8")
            except (ValueError, AttributeError):
                marks = ""
            self.configure_punctuation(self._dictionary_config_boolean(section.get("readPunctuation", False)),
                                       section.get("punctuationLevel", 0), marks)
        finally:
            self._loading_voice_settings = was_loading
        if not was_loading:
            self._sync_pitch_hertz()
            self._sync_wpm()
            self._sync_custom_pauses()
            self._sync_equalizer()

    def _get_communityDictionaries(self):
        return self._communityDictionaries

    def _get__dictionaryCommunity(self):
        return self.communityDictionaries

    def _set__dictionaryCommunity(self, enabled):
        # A different caller may have cached a raw value before the schema
        # was installed. Normalize that cached setting as well.
        self.communityDictionaries = self._dictionary_config_boolean(enabled)

    def _apply_dictionary_snapshot(self, revision, path):
        try:
            keys = dictionary_keys(path)
        except (OSError, ValueError):
            # Do not split when the ECI overrides cannot be checked.
            log.warning("Could not read segmentation dictionary keys", exc_info=True)
            keys = None
        with self._submit_lock:
            if (not self._terminating and self._dictionary_updater is not None
                    and self._dictionary_updater.current(revision)):
                self._wordseg_keys = keys
                self._transport.set_dictionary_path(path)

    def _dictionary_snapshot_failed(self, revision):
        with self._submit_lock:
            if (not self._terminating and self._dictionary_updater is not None
                    and self._dictionary_updater.current(revision)):
                if not self._transport.fail_dictionary_load():
                    self._show_dictionary_startup_error()

    def _show_dictionary_startup_error(self):
        # The normal speech path is waiting, so expose the failure as an
        # accessible dialog too (for example on a braille display).
        import wx
        def show():
            with self._submit_lock:
                if self._terminating or not self._transport.dictionary_startup_blocked():
                    return
            import gui
            gui.messageBox(_("The selected pronunciation dictionaries could not be loaded. "
                             "Speech will resume when they are available. Check the dictionary "
                             "settings, or select another synthesizer."),
                           _("Pronunciation dictionaries"), wx.OK | wx.ICON_ERROR,
                           parent=getattr(gui, "mainFrame", None))
        wx.CallAfter(show)

    def _dictionary_request(self, start):
        # Speech jobs wait on their own worker until the complete local
        # snapshot has been selected and installed into the native engine.
        # The NVDA UI and background network update never wait on it.
        with self._submit_lock:
            if self._terminating:
                raise RuntimeError("synthesizer is terminating")
            self._transport.begin_dictionary_load()
            try:
                return start()
            except Exception:
                self._transport.fail_dictionary_load()
                raise

    def dictionary_manager(self):
        with self._submit_lock:
            if self._terminating:
                raise RuntimeError("synthesizer is terminating")
            if self._dictionary_updater is None:
                import globalVars
                profile = Path(globalVars.appArgs.configPath)
                dictionaries = DLL.with_name("communityDictionaries")
                self._dictionary_updater = CommunityDictionaries(
                    dictionaries, dictionaries / ".cache",
                    self._apply_dictionary_snapshot,
                    lambda error: log.warning("Community dictionary refresh failed: %s", error),
                    settings_path=profile / "reloqCDictionaries.json",
                    legacy_settings=profile / "reloqCommunityDictionaries" / "sources.json",
                    on_update=self._dictionary_update_notice,
                    on_load_error=self._dictionary_snapshot_failed)
            return self._dictionary_updater

    def _dictionary_update_notice(self, revision, details):
        import wx
        def show():
            with self._submit_lock:
                if (self._terminating or self._dictionary_updater is None or
                        not self._dictionary_updater.current(revision)):
                    return
            import ui
            from globalPlugins.reloqCDictionaries import dictionary_update_message
            ui.message(dictionary_update_message(details))
        wx.CallAfter(show)

    def refresh_dictionaries(self, completed=None):
        return self._dictionary_request(lambda: self.dictionary_manager().refresh(completed))

    def set_dictionary_sources(self, sources, completed=None):
        sources, _migrated = self._migrate_nvda_sources(sources)
        return self._dictionary_request(lambda: self.dictionary_manager().set_sources(sources, completed))

    def configure_dictionaries(self, sources, enabled, completed=None, repository=None):
        with self._submit_lock:
            sources, _migrated = self._migrate_nvda_sources(sources)
            revision = self._dictionary_request(lambda: self.dictionary_manager().configure(
                sources, enabled, completed, repository=repository))
            self._communityDictionaries = enabled
            return revision

    def _set_communityDictionaries(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("communityDictionaries must be boolean")
        with self._submit_lock:
            if self._terminating or self._communityDictionaries == enable:
                return
            self._dictionary_request(lambda: self.dictionary_manager().set_enabled(enable))
            self._communityDictionaries = enable

    def _get_abbreviationDictionary(self):
        return self._abbreviationDictionary

    def _set_abbreviationDictionary(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("abbreviationDictionary must be boolean")
        with self._submit_lock:
            if self._terminating or self._abbreviationDictionary == enable:
                return
            self._transport.set_parameter(DICTIONARY, int(not enable))
            self._abbreviationDictionary = enable

    def _get_phrasePrediction(self):
        return self._phrasePrediction

    def _set_phrasePrediction(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("phrasePrediction must be boolean")
        with self._submit_lock:
            if self._terminating or self._phrasePrediction == enable:
                return
            self._transport.set_parameter(PHRASE_PREDICTION, int(enable))
            self._phrasePrediction = enable

    def _get_originalQuestions(self):
        return self._originalQuestions

    def _set_originalQuestions(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("originalQuestions must be boolean")
        with self._submit_lock:
            if self._terminating or self._originalQuestions == enable:
                return
            self._transport.set_parameter(ORIGINAL_QUESTIONS, int(enable))
            self._originalQuestions = enable

    def _get_mellowMode(self):
        return self._mellowMode

    def _set_mellowMode(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("mellowMode must be boolean")
        with self._submit_lock:
            if self._terminating or self._mellowMode == enable:
                return
            self._transport.set_parameter(MELLOW_MODE, int(enable))
            self._mellowMode = enable

    def _get_pitchDeclination(self):
        return self._pitchDeclination

    def _set_pitchDeclination(self, value):
        self._set_setting("pitchDeclination", PITCH_DECLINATION, value)

    def _get_originalAcousticClock(self):
        return bool(self._acoustic_clocks & ACOUSTIC_CLOCK_BITS.get(self._selectedLanguage, 0))

    def _set_originalAcousticClock(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError("originalAcousticClock must be boolean")
        # The per-language map, not this legacy single value, is authoritative
        # while NVDA is restoring a profile or discarding a dialog preview.
        if self._loading_voice_settings:
            return
        bit = ACOUSTIC_CLOCK_BITS.get(self._selectedLanguage, 0)
        choices = self._acoustic_clocks | bit if enabled else self._acoustic_clocks & ~bit
        self._set__acousticClockMask(choices)
        # NVDA's settings ring saves only the visible boolean. Persist the
        # language map too unless a Voice dialog is previewing changes; that
        # dialog owns its Apply/Cancel transaction.
        if not self._voice_settings_panels():
            try:
                config.conf[self._configSection][self.name]["_acousticClockMask"] = choices
            except (KeyError, AttributeError):
                pass  # The driver may not have received its config section yet.

    def _get__acousticClockMask(self):
        return self._acoustic_clocks

    def _set__acousticClockMask(self, choices):
        if not isinstance(choices, int) or isinstance(choices, bool) or not 0 <= choices <= ACOUSTIC_CLOCK_MAX:
            raise ValueError("invalid per-language acoustic clock choices")
        with self._submit_lock:
            if self._terminating or self._acoustic_clocks == choices:
                return
            self._transport.set_acoustic_clocks(choices)
            self._acoustic_clocks = choices
        self._refresh_clock_checkbox()

    def _voice_settings_panels(self):
        try:
            import wx
            from gui.settingsDialogs import VoiceSettingsPanel
            pending = list(wx.GetTopLevelWindows())
            found = []
            while pending:
                window = pending.pop()
                if isinstance(window, VoiceSettingsPanel) and window.getSettings() is self:
                    if not window.IsBeingDeleted():
                        found.append(window)
                else:
                    pending.extend(window.GetChildren())
            return found
        except (ImportError, AttributeError, RuntimeError):
            return []

    def _refresh_clock_checkbox(self):
        # NVDA updates dependent controls for voice changes, but not for the
        # separate language choice. Keep the visible checkbox in sync when
        # the selected language changes or the ring changes this setting.
        try:
            import wx
            # NVDA can restore a saved mask while the synthesizer is being
            # initialized before its wx application exists. There can be no
            # settings panel to refresh at that point.
            if not hasattr(wx, "GetTopLevelWindows") or wx.GetApp() is None:
                return
        except (ImportError, AttributeError, RuntimeError):
            return

        def refresh():
            if self._terminating:
                return
            try:
                for window in self._voice_settings_panels():
                    checkbox = getattr(window, "originalAcousticClockCheckbox", None)
                    if checkbox and not checkbox.IsBeingDeleted():
                        checkbox.SetValue(self.originalAcousticClock)
            except (ImportError, RuntimeError):
                log.debugWarning("Could not refresh acoustic timing control", exc_info=True)
        try:
            wx.CallAfter(refresh)
        except (AttributeError, RuntimeError):
            # The application can also disappear between the check and the
            # call during shutdown. A UI refresh must not break synthesis.
            log.debugWarning("Could not schedule acoustic timing control refresh", exc_info=True)

    def _set_repeat_option(self, name, enable):
        if not isinstance(enable, bool):
            raise ValueError("repeat settings must be boolean")
        with self._submit_lock:
            if self._terminating or getattr(self, name) == enable:
                return
            setattr(self, name, enable)
            self._transport.set_parameter(REPEAT_COUNTS, int(self._smartSymbols) | (int(self._smartEmoji) << 1))

    def _get_smartSymbols(self):
        return self._smartSymbols

    def _set_smartSymbols(self, enable):
        self._set_repeat_option("_smartSymbols", enable)

    def _get_readEmoji(self):
        return self._readEmoji

    def _set_readEmoji(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError("readEmoji must be boolean")
        with self._submit_lock:
            if not self._terminating and enabled != self._readEmoji:
                self._transport.set_parameter(READ_EMOJI, int(enabled))
                self._readEmoji = enabled

    def _get_smartEmoji(self):
        return self._smartEmoji

    def _set_smartEmoji(self, enable):
        self._set_repeat_option("_smartEmoji", enable)

    def _get_ignoreSSML(self):
        return self._ignoreSSML

    def _set_ignoreSSML(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("ignoreSSML must be boolean")
        self._ignoreSSML = enable

    def _get_voiceTags(self):
        return self._voiceTags

    def _set_voiceTags(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("voiceTags must be boolean")
        with self._submit_lock:
            if self._terminating or self._voiceTags == enable:
                return
            self._transport.set_parameter(PROCESS_TAGS, int(enable))
            self._voiceTags = enable

    def _get_availableVolumeboosts(self):
        return OrderedDict((str(db), StringParameterInfo(str(db), f"+{db} dB" if db else _("Off")))
                           for db in (0, 3, 6, 9, 12, 16))

    _get_availableVolumeBoosts = _get_availableVolumeboosts

    def _get_volumeBoost(self):
        return self._volumeBoost

    def _set_volumeBoost(self, db):
        db = str(db)
        if db not in self._get_availableVolumeboosts():
            db = "0"
        with self._submit_lock:
            if self._terminating or db == self._volumeBoost:
                return
            self._transport.set_parameter(VOLUME_BOOST, int(db))
            self._volumeBoost = db

    def _get_availableNumbermodes(self):
        return OrderedDict((value, StringParameterInfo(value, label)) for value, label in (
            ("0", _("Value")), ("1", _("Digits")), ("2", _("Automatic"))))

    _get_availableNumberModes = _get_availableNumbermodes

    def _get_numberMode(self):
        return self._numberMode

    def _set_numberMode(self, mode):
        mode = str(mode)
        if mode not in ("0", "1", "2"):
            mode = "0"
        with self._submit_lock:
            if self._terminating or mode == self._numberMode:
                return
            self._transport.set_parameter(NUMBER_READING, int(mode))
            self._numberMode = mode

    def _get_digitThreshold(self):
        return self._digitThreshold

    def _set_digitThreshold(self, length):
        length = max(1, min(20, int(length)))
        with self._submit_lock:
            if self._terminating or length == self._digitThreshold:
                return
            self._transport.set_parameter(DIGIT_THRESHOLD, length)
            self._digitThreshold = length

    def _get_availablePausemodes(self):
        return OrderedDict((str(i), StringParameterInfo(str(i), label))
                           for i, label in enumerate(PAUSE_MODES))

    # NVDA uses setting.id.capitalize(), which lowercases the internal M.
    # Keep the old spelling as an alias for external callers.
    def _get_availablePauseModes(self):
        return self._get_availablePausemodes()

    def _get_pauseMode(self):
        return self._pauseMode

    def default_pauses(self):
        return pause_defaults(self._selectedLanguage)

    def custom_pauses(self):
        defaults = self.default_pauses()
        fields = []
        for i, (key, label, _) in enumerate(CUSTOM_PAUSES):
            value = self._applied_pauses[i]
            fields.append((label, value if value >= 0 else defaults[i]))
        return fields

    def _effective_pause_mode(self, mode):
        # Without overrides even the NVDA playback/idle policy stays native.
        return 0 if mode == "3" and all(v < 0 for v in self._applied_pauses) else int(mode)

    def _sync_custom_pauses(self, values=None):
        with self._submit_lock:
            if self._terminating:
                return
            old_mode = self._effective_pause_mode(self._pauseMode)
            if values is None:
                values = tuple(getattr(self, key) for key, _, _ in CUSTOM_PAUSES)
            for i, (old, value) in enumerate(zip(self._applied_pauses, values)):
                if old != value:
                    self._transport.set_parameter(PAUSE_PERIOD + i, PAUSE_NATIVE if value == -1 else value)
            self._applied_pauses = values
            mode = self._effective_pause_mode(self._pauseMode)
            if old_mode != mode:
                self._transport.set_parameter(PAUSE_MODE, mode)

    def configure_pauses(self, values, *, reset=False, preview=False):
        if len(values) != len(CUSTOM_PAUSES) or any(type(v) is not int or not 0 <= v <= 5000 for v in values):
            raise ValueError("custom pauses must be 0..5000 ms")
        with self._submit_lock:
            if self._terminating:
                return
            defaults = self.default_pauses()
            raw = []
            for i, ((key, _, _), value) in enumerate(zip(CUSTOM_PAUSES, values)):
                # An imported override can equal the displayed default.
                # Leave it alone until the field is edited or reset.
                if value == defaults[i] and (reset or value != self._applied_pauses[i]):
                    value = -1
                raw.append(value)
                # Other NVDA panels can save the synth during a preview.
                # Keep the profile attributes intact until Apply or OK.
                if not preview:
                    setattr(self, key, value)
            self._sync_custom_pauses(tuple(raw))

    def discard_pause_preview(self):
        self._sync_custom_pauses()

    def _set_pauseMode(self, mode):
        mode = str(mode)
        if mode not in ("0", "1", "2", "3"):
            mode = "0"
        with self._submit_lock:
            if self._terminating or self._pauseMode == mode:
                return
            self._transport.set_parameter(PAUSE_MODE, self._effective_pause_mode(mode))
            self._pauseMode = mode

    def _get_language(self):
        return self._languages[self._selectedLanguage].locale

    def _get_availableLanguages(self):
        result = OrderedDict()
        order = {ident: position for position, ident in enumerate(LANGUAGE_DISPLAY_ORDER)}
        for language in sorted(self._languages.values(), key=lambda item: order.get(item.id, len(order))):
            info = LanguageInfo(language.locale)
            info.displayName = language.name
            result[language.locale] = info
        return result

    def _set_language(self, value):
        if not isinstance(value, str) or not value:
            return
        # An explicit settings selection is independent of automatic speech
        # language commands, including Greek's deliberate English reading.
        selected = language_for(value, 0, self._languages)
        if selected is not None:
            self._select_language(selected)

    def _select_language(self, selected):
        with self._submit_lock:
            if self._terminating or selected not in self._languages or selected == self._selectedLanguage:
                return
            language = self._languages[selected]
            try:
                voice = language.voice(self._voice).id
            except ValueError:
                voice = language.voice(None).id
            self._transport.select_voice(selected, voice, parameters=(
                (NATIVE_SPEED, _native_speed(self._rate, self._rateBoost)),
                (NATIVE_PITCH, self._pitch), (NATIVE_INFLECTION, self._inflection),
                (NATIVE_VOLUME, self._volume), (HEAD_SIZE, self._headSize),
                (ROUGHNESS, self._roughness), (BREATHINESS, self._breathiness),
                (PROCESS_TAGS, int(self._voiceTags)), (PAUSE_MODE, self._effective_pause_mode(self._pauseMode)),
                (VOLUME_BOOST, int(self._volumeBoost)),
                (NUMBER_READING, int(self._numberMode)), (DIGIT_THRESHOLD, self._digitThreshold),
                (DICTIONARY, int(not self._abbreviationDictionary)),
                (PHRASE_PREDICTION, int(self._phrasePrediction)),
                (ORIGINAL_QUESTIONS, int(self._originalQuestions)),
                (PITCH_DECLINATION, self._pitchDeclination),
                (MELLOW_MODE, int(self._mellowMode)),
            ) + (((PITCH_HZ, self._pitchHertz),) if self._pitchInHertz else ()))
            self._selectedLanguage, self._voice = selected, voice
        self._refresh_clock_checkbox()

    def _get_voice(self):
        return self._voice

    def _set_voice(self, voice):
        with self._submit_lock:
            if self._terminating:
                return
            selected = self._languages[self._selectedLanguage].voice(voice)
            if selected.id == self._voice:
                return
            self._transport.select_voice(self._selectedLanguage, selected.id,
                parameters=((PITCH_HZ, self._pitchHertz),) if self._pitchInHertz else ())
            self._voice = selected.id
            # A module may define presets using the controls supported by C.
            for parameter, value in selected.parameters:
                name = {NATIVE_PITCH: "pitch", NATIVE_VOLUME: "volume",
                        NATIVE_INFLECTION: "inflection", HEAD_SIZE: "headSize",
                        ROUGHNESS: "roughness", BREATHINESS: "breathiness"}.get(parameter)
                if name is not None:
                    setattr(self, "_" + name, value)

    def _get_availableVoices(self):
        language = self._languages[self._selectedLanguage]
        return OrderedDict((voice.id, VoiceInfo(voice.id, voice.name, language.locale))
                           for voice in language.voices)

    def _set_setting(self, name, parameter, value, native_value=None):
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 100:
            raise ValueError(f"{name} must be from 0 to 100")
        with self._submit_lock:
            if self._terminating:
                return
            self._transport.set_parameter(
                parameter, value if native_value is None else native_value)
            setattr(self, "_" + name, value)

    def _get_rate(self):
        return self._rate

    def _set_rate(self, value):
        switched = False
        with self._submit_lock:
            self._set_setting("rate", NATIVE_SPEED, value,
                              _native_speed(value, self._rateBoost))
            if self._rateInWpm and not self._loading_voice_settings:
                self._rateInWpm = False
                self._sync_wpm()
                switched = True
        if switched:
            import ui
            ui.message(_("WPM rate off; using the normal rate scale."))

    def _get_rateBoost(self):
        return self._rateBoost

    def _set_rateBoost(self, enable):
        if not isinstance(enable, bool):
            raise ValueError("rateBoost must be boolean")
        switched = False
        with self._submit_lock:
            if self._terminating or self._rateBoost == enable:
                return
            self._rateBoost = enable
            self._transport.set_parameter(
                NATIVE_SPEED, _native_speed(self._rate, enable))
            if self._rateInWpm and not self._loading_voice_settings:
                self._rateInWpm = False
                self._sync_wpm()
                switched = True
        if switched:
            import ui
            ui.message(_("WPM rate off; using the normal rate scale."))

    def _sync_wpm(self):
        with self._submit_lock:
            if self._terminating:
                return
            wanted = self._rateWpm if self._rateInWpm else 0
            if wanted != self._applied_wpm:
                self._transport.set_parameter(NATIVE_WPM, wanted)
                self._applied_wpm = wanted

    def configure_rate_wpm(self, enabled, value):
        if type(enabled) is not bool or type(value) is not int or not 1 <= value <= 6000:
            raise ValueError("invalid WPM rate setting")
        with self._submit_lock:
            self._rateWpm, self._rateInWpm = value, enabled
            self._sync_wpm()

    def _get_pitch(self):
        return self._pitch

    def _set_pitch(self, value):
        switched = False
        with self._submit_lock:
            self._set_setting("pitch", NATIVE_PITCH, value)
            if self._applied_pitch_hz:
                self._transport.set_parameter(PITCH_HZ, 0)
                self._applied_pitch_hz = 0
            if self._pitchInHertz and not self._loading_voice_settings:
                self._pitchInHertz = False
                switched = True
        if switched:
            import ui
            ui.message(_("Hertz pitch off; using the ECI pitch scale."))

    def _sync_pitch_hertz(self):
        with self._submit_lock:
            if self._terminating:
                return
            wanted = self._pitchHertz if self._pitchInHertz else 0
            if wanted == self._applied_pitch_hz:
                return
            if wanted:
                self._transport.set_parameter(PITCH_HZ, wanted)
            else:
                self._transport.set_parameter(PITCH_HZ, 0)
                self._transport.set_parameter(NATIVE_PITCH, self._pitch)
            self._applied_pitch_hz = wanted

    def configure_pitch_hertz(self, enabled, value):
        if type(enabled) is not bool or type(value) is not int or not 1 <= value <= 24000:
            raise ValueError("invalid Hertz pitch setting")
        with self._submit_lock:
            self._pitchHertz, self._pitchInHertz = value, enabled
            self._sync_pitch_hertz()

    def _sync_equalizer(self):
        with self._submit_lock:
            if self._terminating:
                return
            values = ((self._eqCustomLow, self._eqCustomMid, self._eqCustomHigh)
                      if self._eqPreset == 4 else EQ_PRESETS[self._eqPreset])
            wanted = tuple(value + 12 for value in values) if self._eqEnabled else (12, 12, 12)
            for enabled, frequency, gain, width in self.equalizer_filters():
                wanted += (int(enabled and self._eqEnabled), frequency, gain + 12, width)
            parameters = (EQ_LOW, EQ_MID, EQ_HIGH) + tuple(range(EQ_FILTER_BASE,
                EQ_FILTER_BASE + EQ_FILTER_COUNT * EQ_FILTER_STRIDE))
            for parameter, old, value in zip(parameters, self._applied_eq, wanted):
                if value != old:
                    self._transport.set_parameter(parameter, value)
            self._applied_eq = wanted

    def configure_equalizer(self, enabled, preset, low, mid, high):
        if type(enabled) is not bool or type(preset) is not int or not 0 <= preset <= 4:
            raise ValueError("invalid equalizer preset")
        if any(type(value) is not int or not -12 <= value <= 12 for value in (low, mid, high)):
            raise ValueError("equalizer bands must be between -12 and 12 dB")
        with self._submit_lock:
            self._eqEnabled, self._eqPreset = enabled, preset
            self._eqCustomLow, self._eqCustomMid, self._eqCustomHigh = low, mid, high
            self._sync_equalizer()

    def equalizer_filters(self):
        return tuple(tuple(getattr(self, f"_eqFilter{i}{field}") for field in
                     ("Enabled", "Frequency", "Gain", "Width"))
                     for i in range(1, EQ_FILTER_COUNT + 1))

    def configure_equalizer_filters(self, filters):
        filters = tuple(tuple(values) for values in filters)
        if len(filters) != EQ_FILTER_COUNT or any(len(row) != 4 or type(row[0]) is not bool or
                any(type(value) is not int for value in row[1:]) or
                not 1 <= row[1] <= 24000 or not -12 <= row[2] <= 12 or
                not 10 <= row[3] <= 400 for row in filters):
            raise ValueError("invalid equalizer filter")
        with self._submit_lock:
            for i, values in enumerate(filters, 1):
                for field, value in zip(("Enabled", "Frequency", "Gain", "Width"), values):
                    setattr(self, f"_eqFilter{i}{field}", value)
            self._sync_equalizer()

    def _get_volume(self):
        return self._volume

    def _set_volume(self, value):
        self._set_setting("volume", NATIVE_VOLUME, value)

    def _get_inflection(self):
        return self._inflection

    def _set_inflection(self, value):
        self._set_setting("inflection", NATIVE_INFLECTION, value)

    def _get_headSize(self):
        return self._headSize

    def _set_headSize(self, value):
        self._set_setting("headSize", HEAD_SIZE, value)

    def _get_roughness(self):
        return self._roughness

    def _set_roughness(self, value):
        self._set_setting("roughness", ROUGHNESS, value)

    def _get_breathiness(self):
        return self._breathiness

    def _set_breathiness(self, value):
        self._set_setting("breathiness", BREATHINESS, value)

    def _on_index(self, value):
        if not self._terminating:
            synthIndexReached.notify(synth=self, index=value)

    def _on_done(self, _job_number):
        if not self._terminating:
            synthDoneSpeaking.notify(synth=self)

    def _on_error(self, error):
        log.error("ReLoq C synthesis failed", exc_info=(
            type(error), error, error.__traceback__))
        if isinstance(error, DictionaryStartupError):
            self._show_dictionary_startup_error()

    def speak(self, speechSequence):
        # Direct driver calls can bypass the speech extensions.
        if self._ignoreSSML:
            speechSequence = without_ssml(speechSequence)
        preserve_final_pause = any(isinstance(item, SayAllContinuation) for item in speechSequence)
        with self._submit_lock:
            if self._terminating:
                return
            epoch = self._request_epoch
            pitch = self._pitch
            pitch_hz = self._pitchHertz if self._pitchInHertz else 0
            tags = self._voiceTags
            language = self._selectedLanguage
            voice = self._voice
            rate, boost, volume = self._rate, self._rateBoost, self._volume
            wpm = self._rateWpm if self._rateInWpm else 0
            segment, camel, priority, segment_keys = (self._wordSegmentation, self._camelCase,
                                                       self._camelDictionaryPriority, self._wordseg_keys)
        def make_parts():
            return _parts(speechSequence, base_pitch=pitch, base_pitch_hz=pitch_hz, voice_tags=tags,
                          base_rate=rate, base_wpm=wpm, rate_boost=boost, base_volume=volume,
                          language=self._languages[language], voice=voice, languages=self._languages)
        parts = make_parts()
        with self._submit_lock:
            if self._terminating or epoch != self._request_epoch:
                return
            # A settings change can arrive while a long sequence is being
            # normalized. Keep its inline relative commands paired with the
            # base pitch which will precede this job in the native queue.
            if (self._pitch, self._pitchHertz if self._pitchInHertz else 0, self._voiceTags, self._selectedLanguage, self._voice,
                self._rate, self._rateBoost, self._volume, self._rateWpm if self._rateInWpm else 0, self._wordSegmentation, self._camelCase, self._camelDictionaryPriority, self._wordseg_keys) != (pitch, pitch_hz, tags, language, voice, rate, boost, volume, wpm, segment, camel, priority, segment_keys):
                pitch, tags, language, voice = self._pitch, self._voiceTags, self._selectedLanguage, self._voice
                pitch_hz = self._pitchHertz if self._pitchInHertz else 0
                rate, boost, volume = self._rate, self._rateBoost, self._volume
                wpm = self._rateWpm if self._rateInWpm else 0
                segment, camel, priority, segment_keys = (self._wordSegmentation, self._camelCase,
                                                           self._camelDictionaryPriority, self._wordseg_keys)
                parts = make_parts()
            characters = sum(len(p.text) if isinstance(p, EciText) else len(p.original) if isinstance(p, EciCapitalWord) else len(p) if isinstance(p, str) else 0 for p in parts)
            protected_tags = sum(isinstance(p, EciTagCommand) for p in speechSequence)
            if characters >= 1024 or protected_tags:
                log.info("ReLoq C queued speech: characters=%d, protected_tags=%d, rate=%d Hz, tags=%s",
                    characters, protected_tags, SAMPLE_RATES[int(self._sampleRate)], tags)
            wanted = (segment, camel, not priority)
            for parameter, old, value in zip((WORD_SEGMENTATION, CAMEL_CASE, CAMEL_IGNORE_DICTIONARY), self._applied_segmentation, wanted):
                if value != old:
                    self._transport.set_parameter(parameter, int(value))
            self._applied_segmentation = wanted
            self._transport.submit(parts, preserve_final_pause=preserve_final_pause)

    def cancel(self):
        with self._submit_lock:
            if not self._terminating:
                self._request_epoch += 1
                self._transport.cancel()

    def pause(self, switch):
        if not self._terminating:
            self._transport.pause(switch)

    def terminate(self):
        from speech.extensions import pre_speech
        pre_speech.unregister(self._protect_before_speech)
        filter_speechSequence.unregister(self._prepare_speech_sequence)
        with self._submit_lock:
            self._terminating = True
            if self._dictionary_updater is not None:
                self._dictionary_updater.close()
            transport, self._transport = self._transport, None
        if transport is not None and not transport.shutdown(timeout=1.5):
            # The worker still owns WavePlayer until native cancellation
            # completes. It must not be closed underneath a native callback.
            log.warning("ReLoq C worker did not stop within 1.5 seconds")

