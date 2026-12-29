"""Language/voice interface shared by the NVDA driver and its worker.

Only implemented native modules belong in LANGUAGES. Adding a language requires
its native implementation, UTF-8 admission and character names; the
NVDA settings and language-command routing do not contain German special cases.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, replace
from pathlib import Path
import threading
from typing import Callable


def N_(message: str) -> str:
    """Mark English UI labels for extraction; the NVDA UI translates them.

    This shared worker module also runs without NVDA. Speech normalization,
    language IDs and saved voice IDs must never depend on the UI locale.
    """
    return message

if __package__:
    from ._reloq_eci_direct import DirectEciEngine, EciBreak, SAMPLE_RATE, SAMPLE_RATES, EciText, EciCapitalWord, EciLanguage, EciPitch, EciPitchHz, EciProsody, persistent_tag_control, GERMAN_DIALECT, ENGLISH_DIALECT, NATIVE_PITCH, NATIVE_INFLECTION, HEAD_SIZE, ROUGHNESS, BREATHINESS, GENDER, ORIGINAL_ACOUSTIC_CLOCK, INTONATION_TAGS, PAUSE_MODE
else:
    from _reloq_eci_direct import DirectEciEngine, EciBreak, SAMPLE_RATE, SAMPLE_RATES, EciText, EciCapitalWord, EciLanguage, EciPitch, EciPitchHz, EciProsody, persistent_tag_control, GERMAN_DIALECT, ENGLISH_DIALECT, NATIVE_PITCH, NATIVE_INFLECTION, HEAD_SIZE, ROUGHNESS, BREATHINESS, GENDER, ORIGINAL_ACOUSTIC_CLOCK, INTONATION_TAGS, PAUSE_MODE


def speech_has_context(parts):
    """Count source text before language or sentence boundaries split it."""
    count = 0
    for part in parts:
        if isinstance(part, EciText):
            if part.source_in_context:
                return True
            if part.is_control or part.internal_punctuation:
                continue
            count += len(part.text)
        elif isinstance(part, EciCapitalWord):
            count += len(part.original)
        elif isinstance(part, str):
            count += len(part)
        if count > 1:
            return True
    return False


def carry_speech_context(parts):
    """Retain the original utterance context through later text splits."""
    parts = tuple(parts)
    if not speech_has_context(parts):
        return parts
    return tuple(EciText(part, source_in_context=True) if isinstance(part, str) else
                 replace(part, source_in_context=True) if isinstance(part, EciText) and
                 not part.is_control and not part.internal_punctuation and not part.character_mode else part
                 for part in parts)


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    parameters: tuple[tuple[int, int], ...] = ()
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Language:
    id: int
    name: str
    locale: str
    encoding: str
    voices: tuple[Voice, ...]

    def voice(self, value: str | None) -> Voice:
        # Old ReLoq profiles used a language-specific voice ID. OpenEVV also
        # used language:preset IDs; the language now has its own setting.
        value = str(value).rsplit(":", 1)[-1] if value is not None else None
        # Older German profiles used a language-prefixed ID for the first preset.
        if self.locale == "de_DE" and value is not None and value.startswith("deu_"):
            value = "1"
        for voice in self.voices:
            if value == voice.id or value in voice.aliases:
                return voice
        if value is None:
            return self.voices[0]
        raise ValueError(f"voice {value!r} is unavailable for {self.locale}")


def _preset(ident, name, gender, head, pitch, inflection, roughness, breathiness):
    # Rate and volume belong to the user and survive voice preset changes.
    parameters = tuple(zip((GENDER, HEAD_SIZE, NATIVE_PITCH, NATIVE_INFLECTION,
                            ROUGHNESS, BREATHINESS),
                           (gender, head, pitch, inflection, roughness, breathiness)))
    return Voice(str(ident), name, parameters)


GERMAN = Language(
    GERMAN_DIALECT, N_("German"), "de_DE", "utf-8",
    (
        # Eloquence_64's preset names; IDs and anatomy settings are stable.
        _preset(1, "Reed", 0, 50, 65, 30, 0, 0),
        _preset(2, "Shelly", 1, 50, 81, 30, 0, 50),
        _preset(3, "Bobby", 1, 22, 93, 35, 0, 0),
        _preset(4, "Rocko", 0, 86, 56, 47, 0, 0),
        _preset(5, "Glen", 0, 50, 69, 34, 0, 0),
        _preset(6, "Sandy", 1, 56, 89, 35, 0, 40),
        _preset(7, "Grandma", 1, 45, 68, 30, 3, 40),
        _preset(8, "Grandpa", 0, 30, 61, 44, 18, 20),
    ),
)
# Anatomy presets are shared. Pronunciation and acoustic rules belong to
# the selected language; choosing a preset never switches language modules.
US_ENGLISH = Language(
    ENGLISH_DIALECT, N_("American English"), "en_US", "utf-8",
    tuple(Voice(v.id, v.name, v.parameters) for v in GERMAN.voices),
)
BRAZILIAN_PORTUGUESE = Language(
    0x70000, N_("Brazilian Portuguese"), "pt_BR", "utf-8",
    tuple(Voice(v.id, v.name, v.parameters) for v in GERMAN.voices),
)
FINNISH = Language(
    0x90000, N_("Finnish"), "fi_FI", "utf-8",
    tuple(Voice(v.id, v.name, v.parameters) for v in GERMAN.voices),
)
BRITISH_ENGLISH = Language(0x10001, N_("British English"), "en_GB", "utf-8", US_ENGLISH.voices)
SPANISH_SPAIN = Language(0x20000, N_("Castilian Spanish"), "es_ES", "utf-8", US_ENGLISH.voices)
SPANISH_MEXICO = Language(0x20001, N_("Latin American Spanish"), "es_MX", "utf-8", US_ENGLISH.voices)
FRENCH_FRANCE = Language(0x30000, N_("French"), "fr_FR", "utf-8", US_ENGLISH.voices)
FRENCH_CANADA = Language(0x30001, N_("French Canadian"), "fr_CA", "utf-8", US_ENGLISH.voices)
ITALIAN = Language(0x50000, N_("Italian"), "it_IT", "utf-8", US_ENGLISH.voices)
CHINESE_CHINA = Language(0x60000, N_("Mandarin Chinese"), "zh_CN", "utf-8", US_ENGLISH.voices)
# Both scripts use this native module. Accept saved Taiwan IDs without
# presenting a second language choice or opening a second worker.
LANGUAGE_ALIASES = {0x60001: 0x60000}
JAPANESE = Language(0x80000, N_("Japanese"), "ja_JP", "utf-8", US_ENGLISH.voices)
KOREAN = Language(0xa0000, N_("Korean"), "ko_KR", "utf-8", US_ENGLISH.voices)
GREEK = Language(0x120000, N_("Greek"), "el_GR", "utf-8", US_ENGLISH.voices)
ARAGONESE = Language(0x130000, N_("Aragonese"), "an_ES", "utf-8", US_ENGLISH.voices)
CATALAN = Language(0x140000, N_("Catalan (Central)"), "ca_ES", "utf-8", US_ENGLISH.voices)
LANGUAGES = {p.id: p for p in (GERMAN, US_ENGLISH, BRITISH_ENGLISH,
    SPANISH_SPAIN, SPANISH_MEXICO, FRENCH_FRANCE, FRENCH_CANADA, ITALIAN,
    BRAZILIAN_PORTUGUESE, FINNISH, CHINESE_CHINA, JAPANESE, KOREAN, GREEK, ARAGONESE, CATALAN)}
# Persistent bit positions: append new languages; never reorder existing ones.
ACOUSTIC_CLOCK_LANGUAGES = (0x40000, 0x10000, 0x10001, 0x20000, 0x20001,
    0x30000, 0x30001, 0x50000, 0x70000, 0x90000, 0x60000, 0x80000, 0xa0000, 0x120000, 0x130000, 0x140000)
ACOUSTIC_CLOCK_BITS = {language: 1 << i for i, language in enumerate(ACOUSTIC_CLOCK_LANGUAGES)}
ACOUSTIC_CLOCK_DEFAULT = ACOUSTIC_CLOCK_BITS[0x20000] | ACOUSTIC_CLOCK_BITS[0x120000] | ACOUSTIC_CLOCK_BITS[0x130000] | ACOUSTIC_CLOCK_BITS[0x140000]
ACOUSTIC_CLOCK_MAX = (1 << len(ACOUSTIC_CLOCK_LANGUAGES)) - 1
# Eloquence_64's shipped module order, with Greek at the end. Presentation
# does not change the preference for a bare language command such as "en".
LANGUAGE_DISPLAY_ORDER = (0x60000, 0x40000, 0x10001, 0x10000, 0x20001,
    0x20000, 0x90000, 0x30000, 0x30001, 0x50000, 0x80000, 0xa0000,
    0x70000, 0x120000, 0x130000, 0x140000)


def language_for(locale: str | None, home: int, languages=LANGUAGES) -> int | None:
    """NVDA None restores home; an unsupported locale leaves speech alone."""
    if not locale:
        return LANGUAGE_ALIASES.get(home, home)
    requested = locale.replace("-", "_").casefold()
    if home==GREEK.id and requested.split("_",1)[0]=="en":
        return home
    for language in languages.values():
        if requested == language.locale.replace("-", "_").casefold():
            return language.id
    root = requested.split("_", 1)[0]
    candidates = [language.id for language in languages.values()
                  if language.locale.replace("-", "_").casefold().split("_", 1)[0] == root]
    return home if home in candidates else candidates[0] if candidates else None


class LanguageEngine:
    """Worker-owned engines with home selection and scoped language changes.

    Persistent controls survive cancel in EciTextTransport. Temporary language
    switches stay inside one transport job, so only its final playback reports
    completion. Repeated or unsupported language marks never split a sentence.
    All native handles are created, configured and closed by the worker.
    """

    def __init__(self, dll: str | Path, *, language: int = GERMAN.id,
                 voice: str = "1", languages=None, engine_factory=DirectEciEngine):
        self._dll = Path(dll)
        self._languages = dict(LANGUAGES if languages is None else languages)
        self._factory = engine_factory
        self._owner = threading.get_ident()
        self._guard = threading.RLock()
        self._cancelled = threading.Event()
        self._engines = {}
        self._engine_keys = {}
        self._engine_parameters = {}
        self._parameters = {}
        self._acoustic_clocks = None
        self._uppercase_cache = OrderedDict()
        self._dictionary_path = None
        self._active = None
        self._closed = False
        self.select_voice(language, voice)

    def _assert_owner(self):
        if threading.get_ident() != self._owner:
            raise RuntimeError("language engine belongs to its creating worker")
        if self._closed:
            raise RuntimeError("language engine has been closed")

    def _key(self, language, voice):
        self._assert_owner()
        language = LANGUAGE_ALIASES.get(language, language)
        profile = self._languages[language]
        return language, profile.voice(voice).id

    def _parameter_for(self, key, parameter, value):
        # A scoped language change may fall back to a different available
        # preset. Restrict model controls only if that language's catalog
        # actually declares a limited model set. Keep the user's home
        # settings intact for the return to that language.
        profile = self._languages[key[0]]
        if parameter == GENDER:
            supported = {dict(v.parameters)[GENDER] for v in profile.voices
                         if GENDER in dict(v.parameters)}
            if supported and value not in supported:
                return dict(profile.voice(key[1]).parameters).get(GENDER, value)
        return value

    def _acoustic_clock_for(self, language):
        return int(bool(self._acoustic_clocks & ACOUSTIC_CLOCK_BITS.get(language, 0)))

    def _activate(self, key):
        self._assert_owner()
        profile = self._languages[key[0]]
        language = key[0]
        engine = self._engines.get(language)
        created = engine is None
        if created:
            engine = self._factory(
                self._dll, dialect=profile.id, encoding=profile.encoding,
                native_voice=True,
            )
            self._engines[language] = engine
            self._engine_parameters[language] = {}
        try:
            if created and self._dictionary_path is not None:
                engine.set_dictionary_path(self._dictionary_path)
            wanted = dict(profile.voice(key[1]).parameters)
            wanted.update((parameter, self._parameter_for(key, parameter, value))
                          for parameter, value in self._parameters.items())
            if self._acoustic_clocks is not None:
                wanted[ORIGINAL_ACOUSTIC_CLOCK] = self._acoustic_clock_for(language)
            current = self._engine_parameters[language]
            for parameter, value in wanted.items():
                if current.get(parameter) != value:
                    engine.set_parameter(parameter, value)
                    current[parameter] = value
            self._engine_keys[language] = key
        except BaseException:
            if created:
                del self._engines[language]
                del self._engine_parameters[language]
                engine.close()
            raise
        with self._guard:
            self._active = engine
        return engine

    def select_voice(self, language, voice):
        key = self._key(language, voice)
        if hasattr(self, "_home") and self._home != key:
            # One queued selection changes the complete preset atomically.
            # Cached engines must not reapply the previous voice's gender
            # or source controls when the user switches back to a voice.
            for parameter, value in self._languages[key[0]].voice(key[1]).parameters:
                self.set_parameter(parameter, value)
        self._activate(key)
        self._home = key

    def set_dictionary_path(self, path):
        self._assert_owner()
        # NVDA passes immutable, content-addressed dictionary snapshots.
        # Repeated settings/update notifications for the same snapshot do
        # not replace every already initialized language and its tables.
        path = str(path) if path is not None else None
        if path == self._dictionary_path:
            return
        changed = []
        try:
            for engine in self._engines.values():
                engine.set_dictionary_path(path)
                changed.append(engine)
        except BaseException:
            for engine in changed:
                engine.set_dictionary_path(self._dictionary_path)
            raise
        self._dictionary_path = path

    def set_acoustic_clocks(self, choices):
        """Apply a user's per-language clock choices on the owning worker."""
        self._assert_owner()
        if not isinstance(choices, int) or isinstance(choices, bool) or not 0 <= choices <= ACOUSTIC_CLOCK_MAX:
            raise ValueError("invalid acoustic clock choices")
        self._acoustic_clocks = choices
        for language, engine in self._engines.items():
            value = self._acoustic_clock_for(language)
            if self._engine_parameters[language].get(ORIGINAL_ACOUSTIC_CLOCK) != value:
                engine.set_parameter(ORIGINAL_ACOUSTIC_CLOCK, value)
                self._engine_parameters[language][ORIGINAL_ACOUSTIC_CLOCK] = value

    def set_parameter(self, parameter, value):
        self._assert_owner()
        for language, engine in self._engines.items():
            adapted = self._parameter_for(self._engine_keys[language], parameter, value)
            engine.set_parameter(parameter, adapted)
            self._engine_parameters[language][parameter] = adapted
        self._parameters[parameter] = value

    def speak(self, parts, on_pcm, on_index, *, reset_cancellation=True):
        self._assert_owner()
        parts = tuple(parts)
        in_context = speech_has_context(parts)
        # Validate all selections before any speech escapes this job.
        for part in parts:
            if isinstance(part, EciLanguage):
                self._key(part.language, part.voice)
        if reset_cancellation:
            self._cancelled.clear()
        key = self._home
        pending = []
        prosody = {}
        # Native handles render one language run at a time. An intermediate
        # run is not the end of the NVDA utterance, even when it ends in a
        # full stop. Remember whether a later run actually contains text.
        later_text = [False] * (len(parts) + 1)
        for i in range(len(parts) - 1, -1, -1):
            part = parts[i]
            source = (part if isinstance(part, str) else part.text if isinstance(part, EciText) and
                      not part.is_control else part.original if isinstance(part, EciCapitalWord) else '')
            later_text[i] = later_text[i + 1] or bool(source.strip())

        def flush(continuing=False):
            if self._cancelled.is_set():
                return False
            if not pending:
                return True
            engine = self._activate(key)
            if self._cancelled.is_set():
                return False
            chunk = tuple(pending)
            text_length = sum(len(part if isinstance(part, str) else part.text)
                              for part in chunk if isinstance(part, str) or
                              isinstance(part, EciText) and not part.is_control)
            if in_context and text_length == 1:
                chunk = tuple(EciText(part, source_in_context=True) if isinstance(part, str) and part else
                              replace(part, source_in_context=True) if isinstance(part, EciText) and
                              part.text and not part.is_control and not part.character_mode else part
                              for part in chunk)
            # Mode 1 belongs to the whole utterance, not each temporary
            # language handle. Restore it even on cancellation or failure.
            suppress_tail_cut = continuing and self._parameters.get(PAUSE_MODE, 0) == 1
            if suppress_tail_cut:
                engine.set_parameter(PAUSE_MODE, 0)
                self._engine_parameters[key[0]][PAUSE_MODE] = 0
            try:
                result = engine.speak(chunk, on_pcm, on_index)
            finally:
                if suppress_tail_cut:
                    engine.set_parameter(PAUSE_MODE, 1)
                    self._engine_parameters[key[0]][PAUSE_MODE] = 1
            # Carry only commands accepted by the engine to other and
            # future language handles, once the audio has been rendered.
            getter = getattr(engine, 'get_parameter', None)
            if getter is not None and any(
                    "`" in (part.text if isinstance(part, EciText) else part)
                    for part in chunk if isinstance(part, (str, EciText))):
                # A command may span adjacent text fragments. Query each
                # setting once, even if a command occurs several times.
                text = ''.join(part.text if isinstance(part, EciText) else part
                               for part in chunk if isinstance(part, (str, EciText)))
                for tag, parameter in INTONATION_TAGS.items():
                    if tag in text:
                        self.set_parameter(parameter, getter(parameter))
            pending.clear()
            return result and not self._cancelled.is_set()

        try:
            for position, part in enumerate(parts):
                if isinstance(part, EciBreak):
                    # BreakCommand can be the entire delayed description.
                    # Never synthesize a placeholder space. Feed mono PCM in
                    # bounded blocks so a cursor move can cancel immediately.
                    if not flush():
                        return False
                    hz = SAMPLE_RATES[self._parameters.get(SAMPLE_RATE, 1)]
                    remaining = (part.milliseconds * hz + 500) // 1000
                    while remaining > 0:
                        if self._cancelled.is_set():
                            return False
                        count = min(remaining, 1024)
                        on_pcm(bytes(count * 2))
                        remaining -= count
                    pending.extend(prosody.values())
                elif isinstance(part, EciLanguage):
                    next_key = self._key(part.language, part.voice)
                    if next_key == key:
                        continue
                    if not flush(continuing=later_text[position + 1]):
                        return False
                    key = next_key
                    # Capital/spelling pitch remains active across a real
                    # language boundary until NVDA sends its reset command.
                    pending.extend(prosody.values())
                elif isinstance(part, EciCapitalWord):
                    # Check the actual language, active dictionary and voice
                    # on the owning worker. Do not delay NVDA's main thread.
                    cache_key = (key, part.original, self._dictionary_path,
                                 tuple(sorted(self._parameters.items())))
                    if cache_key in self._uppercase_cache:
                        spelled = self._uppercase_cache[cache_key]
                        self._uppercase_cache.move_to_end(cache_key)
                    else:
                        engine = self._activate(key)
                        probe = getattr(engine, "spells_uppercase", None)
                        try:
                            spelled = probe(part.original) if probe else None
                        except Exception:
                            # Failed inspection must never prevent speech.
                            spelled = None
                        if spelled is not None:
                            self._uppercase_cache[cache_key] = spelled
                            if len(self._uppercase_cache) > 4096:
                                self._uppercase_cache.popitem(last=False)
                    if self._cancelled.is_set():
                        return False
                    # If the probe is unavailable, retain native behavior.
                    pending.append(EciText(part.segmented if spelled is False else part.original))
                else:
                    if isinstance(part, (EciPitch, EciPitchHz, EciProsody)):
                        slot = ("pitch" if isinstance(part, (EciPitch, EciPitchHz)) else
                                "speed" if part.parameter in (6, 8) else part.parameter)
                        # Keep the last source order between different controls.
                        prosody.pop(slot, None)
                        prosody[slot] = part
                    elif isinstance(part, EciText) and part.speed_control:
                        # The tag has already been validated by the NVDA
                        # filter. Keep its effective speed across real NVDA
                        # language switches without altering saved settings.
                        prosody.pop("speed", None)
                        prosody["speed"] = EciText(part.speed_control + " ",
                                                   speed_control=part.speed_control)
                    elif isinstance(part, EciText):
                        replay = persistent_tag_control(part)
                        if replay is not None:
                            slot, control = replay
                            prosody.pop(slot, None)
                            prosody[slot] = control
                    pending.append(part)
            return flush()
        finally:
            self._activate(self._home)

    def cancel(self):
        self._cancelled.set()
        with self._guard:
            if self._active is not None:
                self._active.cancel()

    def close(self):
        self._assert_owner()
        with self._guard:
            self._active = None
            self._closed = True
            engines, self._engines = tuple(self._engines.values()), {}
            self._engine_keys.clear()
            self._engine_parameters.clear()
        # Closing a native dictionary can be expensive. Cancel needs this
        # guard on NVDA's UI thread and must see the detached state at once.
        for engine in engines:
            engine.close()
