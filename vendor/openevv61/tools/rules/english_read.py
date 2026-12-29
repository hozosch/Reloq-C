"""Keep contextual vowel selection in the two English homograph readers."""
import re


def bind(tag, body):
    if tag not in ("enus61", "engb61") or "reloq61_english_read_long_vowel(" in body:
        return body
    # In both adapters the auxiliary test (6) and the modal test (17)
    # share the same word-subcategory comparison. Resolve its local label
    # from that pair and fail regeneration if the choice changes.
    test = re.compile(
        r"AT\(int32_t, -40\) = \(6\);\n    goto (L\d+);"
        r"[^{}]{0,400}?AT\(int32_t, -40\) = \(17\);\n\1:;\n"
        r"    r0 = reloq61_typed_testFldeq\(DELTA_ENTRY_testFldeq, state,[^\n]+;\n")
    matches = list(test.finditer(body))
    if len(matches) != 1:
        raise ValueError(f"{tag}: expected one English do/modal choice")
    at = matches[0].end()
    return ('#include "reloq61_english_read.h"\n' + body[:at] +
            '    if (r0 && AT(int32_t, -40) == 6 &&\n'
            '        reloq61_english_read_long_vowel(state, STATE(int32_t, w44), STATE(int32_t, w45)))\n'
            '        r0 = 0;\n' + body[at:])


def convert_bodies(tag, bodies):
    return [(name, bind(tag, body) if name == "homog_roots" else body)
            for name, body in bodies]
