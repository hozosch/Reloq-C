"""Leave slash-separated Korean numbers to the regular number and date rules."""


def retain_character_fraction(body):
    # The optional suffix has two alternatives. The character form consumes
    # one token. The multi-token form overwrites its numerator before reading
    # it and also matches the beginning of a second date. Decline that form
    # before any edit, preserving the caller's cursor and fallback handling.
    marker = "/* Process slash-separated numbers at the next input position. */"
    if marker in body:
        return body
    start = body.index("L481:;")
    character = body.index("L882:;", start)
    digits = body.index("L1215:;", character)
    commit = body.index("L3384:;", digits)
    retry = body.index("L3755:;", commit)
    dispatch = body.index("L3797:;", retry)
    end = body.index("L4076:;", dispatch)
    if (body[digits:commit].count("reloq_call_kokr61_convert_digits(") != 2
            or body[digits:commit].count("reloq61_typed_insert_2pt_s(") != 1
            or body[commit:retry].count("reloq_call_kokr61_kor_char_name(") != 1
            or body[dispatch:end].count("case ") != 27):
        raise ValueError("unexpected Korean fraction alternatives")
    # Keep continuations 1 through 7 for the character form. The other
    # continuations belong entirely to the removed numeric alternative.
    fallback = body.index("    default:", dispatch)
    return (body[:start] + "L481:;\n    " + marker + "\n    goto L4076;\n"
            + body[character:digits] + body[commit:retry]
            + body[dispatch:fallback].replace("goto L3755;", "goto L481;")
            + "    default: goto L4076;\n    }\n" + body[end:])


def convert_bodies(tag, bodies):
    if tag != "kokr61":
        return bodies
    return [(name, retain_character_fraction(body) if name == "convert_kor_fraction" else body)
            for name, body in bodies]
