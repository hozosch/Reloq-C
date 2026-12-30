"""Carry controls and selected literal text through NVDA as synth commands.

Normal text still passes through NVDA's speech dictionaries, symbol
pronunciation and Unicode normalization. Protect only explicit controls,
dictionary keys and isolated characters with no configured replacement.
"""
import re

from speech.commands import CharacterModeCommand, SynthCommand
import importlib


# NVDA and Linda run dictionaries and punctuation processing before they
# call the driver. Filter a private sequence here, before those substitutions.
# tests/test_literal_ssml.py checks parity with include/reloq_ssml.h.
_SSML = frozenset("speak break say-as phoneme prosody voice emphasis mark lang lexicon lookup".split())
_CONTEXTUAL = frozenset("p s w sub audio desc token".split())
_SPACE = " \t\r\n"
_TAG = re.compile(r"<(/?)([A-Za-z0-9_:.-]+)")
_ATTRIBUTE = re.compile(r"""[A-Za-z_][A-Za-z0-9_:.-]*[ \t\r\n]*=[ \t\r\n]*(?:"[^"<]*"|'[^'<]*')""")


def filter_ssml(text):
    """Keep inner text, never interpret SSML or guess at malformed tags."""
    if "<" not in text or "<!" in text or "<?" in text:
        return text
    parts, stack = [], []
    at = kept = speaks = 0
    gap = False
    while (match := _TAG.search(text, at)):
        at = match.end()
        closing, name = match.groups()
        local = name.removeprefix("ssml:")
        if local not in _SSML and not (local in _CONTEXTUAL and (speaks or local != name)):
            continue
        while True:
            start = at
            while at < len(text) and text[at] in _SPACE:
                at += 1
            if text.startswith(">", at):
                at += 1
                if closing:
                    if not stack or stack.pop() != name:
                        return text
                    speaks -= local == "speak"
                else:
                    if len(stack) == 64:
                        return text
                    stack.append(name)
                    speaks += local == "speak"
                break
            if closing:
                return text
            if text.startswith("/>", at):
                at += 2
                break
            attr = _ATTRIBUTE.match(text, at)
            if start == at or not attr:
                return text
            at = attr.end()
        if kept < match.start():
            if gap and parts and parts[-1][-1] not in _SPACE and text[kept] not in _SPACE:
                parts.append(" ")
            parts.append(text[kept:match.start()])
            gap = False
        gap |= local in ("break", "p", "s")
        kept = at
    if stack or not kept:
        return text
    if gap and parts and kept < len(text) and parts[-1][-1] not in _SPACE and text[kept] not in _SPACE:
        parts.append(" ")
    parts.append(text[kept:])
    return "".join(parts)


def without_ssml(sequence):
    spelling = False
    result = []
    for item in sequence:
        if isinstance(item, CharacterModeCommand):
            spelling = bool(item.state)
        elif isinstance(item, str) and not spelling and "<" in item:
            item = filter_ssml(item)
            if not item:
                continue
        result.append(item)
    return result


class EciTagCommand(SynthCommand):
    def __init__(self, text):
        self.text = text

    def __repr__(self):
        return f"EciTagCommand({self.text!r})"


class SegmentationGuard(SynthCommand):
    """Protect a text run matched by an NVDA speech dictionary."""
    def __init__(self, enabled):
        self.enabled = bool(enabled)

    def __repr__(self):
        return f"SegmentationGuard({self.enabled!r})"


class NativeDictionaryWord(SynthCommand):
    """Pass a selected literal through NVDA's text processing intact."""
    def __init__(self, text):
        self.text = text

    def __repr__(self):
        return f"NativeDictionaryWord({self.text!r})"


class CapitalWordCommand(SynthCommand):
    """Carry both spellings to the worker that owns the native ECI voice."""
    def __init__(self, original, segmented):
        self.original, self.segmented = original, segmented

    def __repr__(self):
        return f"CapitalWordCommand({self.original!r}, {self.segmented!r})"


class SayAllContinuation(SynthCommand):
    """The current NVDA reading chunk is followed by more document text."""


def say_all_continues(sequence):
    """Check the reading cursor while NVDA is preparing this exact chunk.

    NVDA converts its callbacks into indexes before the synth sees them.
    Examine the original callback and a copy of the reading cursor here;
    never move the user's caret or retain any document text.
    """
    if not any(getattr(item, "_name", None) == "say-all:lineReached" for item in sequence):
        return False
    try:
        import textInfos
        from speech.sayAll import SayAllHandler
        if SayAllHandler is None or not SayAllHandler.isRunning():
            return False
        active = SayAllHandler._getActiveSayAll()
        reader = getattr(active, "reader", None)
        if reader is None:
            return False
        pending = SayAllHandler.speechWithoutPausesInstance._pendingSpeechSequence
        if any(isinstance(item, str) and item.strip() for item in pending):
            return True
        cursor = reader.copy()
        cursor.collapse(end=True)
        # Some text controls report a movable final paragraph mark forever.
        # Compare with the real document end as well when the control offers
        # it, rather than mistaking that phantom mark for further content.
        try:
            document_end = reader.obj.makeTextInfo(textInfos.POSITION_ALL)
            document_end.collapse(end=True)
        except (AttributeError, LookupError, NotImplementedError, RuntimeError, TypeError, ValueError):
            document_end = None
        # Skip trailing whitespace so the real final sentence can still use
        # the user's requested shortened tail. Bound work on the UI thread.
        for _ in range(256):
            if document_end is not None:
                try:
                    if cursor.compareEndPoints(document_end, "endToEnd") >= 0:
                        return False
                except (AttributeError, LookupError, NotImplementedError, RuntimeError, TypeError, ValueError):
                    document_end = None
            before = cursor.copy()
            if cursor.move(textInfos.UNIT_CHARACTER, 1, endPoint="end") <= 0:
                return False
            try:
                if cursor.compareEndPoints(before, "endToEnd") <= 0:
                    return False
            except (AttributeError, NotImplementedError):
                pass
            text = cursor.text
            if text and not text.isspace():
                return True
            cursor.collapse(end=True)
        # Unusually long whitespace is not enough evidence of text ending.
        return True
    except Exception:
        # A third-party TextInfo may not support lookahead; keep existing
        # behavior rather than interrupting reading.
        return False


def register_remote_commands():
    """Let NVDA Remote reconstruct our commands when ReLoq is on both ends.

    NVDA Remote resolves serialized command class names in speech.commands.
    Without these aliases it silently drops protected text, including whole
    dictionary words. Do not replace another add-on's registered class.
    """
    commands = importlib.import_module("speech.commands")
    for command in (EciTagCommand, SegmentationGuard, NativeDictionaryWord, CapitalWordCommand, SayAllContinuation):
        existing = getattr(commands, command.__name__, None)
        if existing is None:
            setattr(commands, command.__name__, command)


_NUMBER = re.compile(r"`(vbhz|vwpm|vfg|vfmin|vfmax|vfrange|vfc|v[bsvfghry]|ts|da|pp|l|p|v(?=[1-9])|(?=[0-9]))([0-9]+)")
_LIMITS = {"vs": 250, "vg": 1, "ts": 2, "da": 1, "pp": 1,
           "l": 32767, "p": 60000, "v": 9, "": 9, "vbhz": 24000, "vwpm": 6000, "vfg": 500,
           "vfmin": 24000, "vfmax": 24000, "vfrange": 200, "vfc": 9}
_WORD_CONTROLS = {"vb", "vbhz", "vs", "vwpm", "vv", "vf", "vfg", "vfmin", "vfmax", "vfrange", "vfc", "vg", "vh", "vr", "vy", "v"}


def _read(text, at):
    # Match the public bounded recognizer in reloq_inline_tags.h. A malformed
    # value must remain ordinary text, rather than accepting a valid prefix.
    if text.startswith("`[", at):
        end = text.find("]", at + 2)
        if end >= 0 and not any(c in text[at + 2:end] for c in "`[\0"):
            return end + 1, "spr"
        return None
    match = _NUMBER.match(text, at)
    if match is None:
        return None
    name, digits = match.groups()
    # Bound before int() as NVDA can be asked to speak arbitrarily long input.
    significant = digits.lstrip("0") or "0"
    limit = _LIMITS.get(name, 100)
    if len(significant) > 5 or int(significant) > limit:
        return None
    if name in ("vbhz", "vwpm") and int(significant) < 1:
        return None
    if name == "" and len(digits) > 1 and digits != "00":
        return None
    end = match.end()
    if name in ("l", "vfc"):
        for _ in range(2 if name == "l" else 1):
            suffix = re.match(r"\.([0-9]+)", text[end:])
            if suffix is None:
                break
            value = suffix[1].lstrip("0") or "0"
            if len(value) > 5 or int(value) > 65535:
                return None
            end += suffix.end()
    if name == "vfc" and not re.fullmatch(r"0*(?:[012345679](?:\.0+)?|[1236]\.0*1)", text[at + 4:end]):
        return None
    return end, name


def _letter(char):
    # Match the native Western/Greek word scope. CJK keeps its own acoustic
    # segmentation; a run of Han characters must not become one Latin word.
    cp = ord(char)
    return ("a" <= char <= "z" or "A" <= char <= "Z" or
            0xc0 <= cp <= 0x2af and cp not in (0xd7, 0xf7) or
            0x300 <= cp <= 0x3ff or 0x1f00 <= cp <= 0x1fff)


def protect_text(text):
    if "`" not in text:
        return [text]
    output, pending, word, controls = [], [], [], []

    def flush_text():
        if pending:
            output.append("".join(pending))
            pending.clear()

    def flush_word():
        if controls:
            flush_text()
            output.extend(EciTagCommand(tag) for tag in controls)
            controls.clear()
        pending.extend(word)
        word.clear()

    at = 0
    while at < len(text):
        tag = _read(text, at) if text[at] == "`" else None
        if tag is not None:
            end, name = tag
            after = end
            if word and name in _WORD_CONTROLS:
                while after < len(text):
                    following = _read(text, after)
                    if following is None or following[1] not in _WORD_CONTROLS:
                        break
                    after = following[0]
                if after < len(text) and _letter(text[after]):
                    # NVDA appends separators to each string. Hoist interior
                    # voice controls so it sees the intact lexical word.
                    controls.append(text[at:end])
                    at = end
                    continue
            flush_word()
            flush_text()
            output.append(EciTagCommand(text[at:end]))
            at = end
            continue
        char = text[at]
        if _letter(char):
            word.append(char)
        else:
            flush_word()
            pending.append(char)
        at += 1
    flush_word()
    flush_text()
    return output


def protect_sequence(sequence):
    output = []
    spelling = False
    for item in sequence:
        if isinstance(item, CharacterModeCommand):
            spelling = item.state
        if isinstance(item, str) and not spelling:
            output.extend(protect_text(item))
        else:
            output.append(item)
    return output
