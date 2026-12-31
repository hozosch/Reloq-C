"""Keep contextual vowel selection in the two English homograph readers."""
import re


def bind_read(tag, body):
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


def bind_lead(tag, body):
    """Reuse the two dialect-specific vowel insertions and their continuations."""
    if "reloq61_english_lead_vowel(" in body:
        return body
    # The first switch dispatches homograph roots. Case 21 handles lead.
    # Start after its frame setup, before any lookaround has saved a cursor.
    entry = re.search(r"case 21: r0 = 0; goto (L\d+);", body)
    if not entry:
        raise ValueError(f"{tag}: missing lead case")
    begin = body.index("\n" + entry[1] + ":;")
    start = re.search(r"\nL\d+:;\n    AT\(int32_t, -32\) = \(\d+\);\n"
                      r"    r0 = reloq61_typed_starttest\(", body[begin:])
    if not start or start.start() > 350:
        raise ValueError(f"{tag}: lead frame changed")
    at = begin + start.start() + 1
    branches = []
    for slot, sense in ((201, "LEAD_FRONT"), (202, "LEAD_METAL")):
        site = re.compile(
            rf"    AT\(int32_t, -36\) = \({slot}\);\n"
            r"    r0 = reloq61_typed_setd_lookup\([^\n]*;\n"
            r"(?=    AT\(int32_t, -\d+\) = \(r0\);\n\n"
            r"    if [^\n]* == \(uint32_t\)\(0\)\) goto (L\d+);\n"
            r"    goto L\d+;\n\1:;\n"
            r"    AT\(int32_t, -32\) = \(STATE_AT\(w13, -4\)\);\n"
            r"    AT\(int32_t, -36\) = \(STATE_AT\(w14, -4\)\);\n"
            r"[^{}]{0,650}?reloq61_typed_insert_2pt_s\()")
        matches = list(site.finditer(body, at))
        if len(matches) != 1:
            raise ValueError(f"{tag}: expected one {sense} pronunciation")
        m = matches[0]
        branches.append(f"    case {sense}: goto {m[1]};\n")
        body = (body[:m.start()] +
                f"    r0 = reloq61_english_lead_test(state, {sense});\n" + body[m.end():])
    dispatch = ("    switch (reloq61_english_lead_vowel(state, STATE(int32_t, w44), "
                "STATE(int32_t, w45))) {\n" + "".join(branches) +
                "    case LEAD_UNRESOLVED: break;\n    }\n")
    return ('#include "reloq61_english_lead.h"\n' + body[:at] + dispatch + body[at:])


def bind(tag, body):
    if tag not in ("enus61", "engb61"):
        return body
    return bind_lead(tag, bind_read(tag, body))


def bind_noun_verb(tag, body):
    """Apply context once on success, including the early morphology exit."""
    if tag not in ("enus61", "engb61") or "reloq61_english_role(" in body:
        return body
    target = "    r0 = reloq61_typed_succeed(DELTA_ENTRY_succeed, state);"
    if body.count(target) != 1 or "STATE(int16_t, s370)" not in body or "STATE(uint16_t, s77)" not in body:
        raise ValueError(f"{tag}: expected one noun/verb decision")
    decision = ("    switch(reloq61_english_role(state, STATE(int32_t, w44), STATE(int32_t, w45))) {\n"
                "    case EN_ROLE_NOUN: STATE(int16_t, s370) = STATE(int16_t, s76); break;\n"
                "    case EN_ROLE_VERB: STATE(int16_t, s370) = STATE(int16_t, s77); break;\n"
                "    default: break;\n"
                "    }\n")
    return '#include "reloq61_english_roles.h"\n' + body.replace(target, decision + target)


def convert_bodies(tag, bodies):
    handlers = {"homog_roots": bind, "test_noun_verb": bind_noun_verb}
    return [(name, handlers[name](tag, body) if name in handlers else body)
            for name, body in bodies]
