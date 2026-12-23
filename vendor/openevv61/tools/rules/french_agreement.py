"""Bind French numeral agreement to the live token immediately after un."""
import re


def bind(tag, body):
    if tag not in ("frfr61", "frca61") or "reloq61_french_agree_one(" in body:
        return body
    # The first branch uses the end of the input range. The second saves a
    # boundary before inserting the second word of a fraction. The old inline
    # node loads pointed at unused workspace slots instead of these tokens.
    def token_before(operation, text):
        pattern = (r"AT\(int32_t, -56\) = \(RELOQ61_WORKSPACE_REF\(frame, "
                   r"reloq_workspace_ref, (\d+)\)\);\n    r0 = " + operation + r"\(")
        hits = re.findall(pattern, text)
        if not hits or len(set(hits)) != 1:
            raise ValueError(f"{tag}: ambiguous token for {operation}: {hits}")
        return int(hits[0])

    end = token_before(f"reloq_call_{tag}_assign_fren_gender_to_number", body)
    half = token_before("reloq61_typed_lpta_storep", body[body.index("L15005:;"):body.index("L15450:;")])
    start = body.index("L15450:;")
    stop = body.index("    goto L15675;", start)
    old = body[start:stop]
    suffix, = re.findall(r"delta_sym_ref\[(\d+)\]", old)
    if (body.count("goto L15471;") != 1 or body.count("goto L15506;") != 1
            or "STATE(int16_t, s231)" not in old or "STATE(uint16_t, s233)" not in old
            or "reloq61_typed_insert_l(" not in old or end == half):
        raise ValueError(f"{tag}: unexpected feminine numeral branch")

    def agreement(label, anchor):
        return (f"{label}:;\n"
                f"    reloq61_french_agree_one(state, (const delta_token *)(frame + {anchor}),\n"
                f"        STATE(int16_t, s231), STATE(int16_t, s233),\n"
                f"        EVV_AT(const uint8_t *, delta_sym_ref[{suffix}]));\n"
                f"    goto L16010;\n")

    body = body[:start] + agreement("L15450", half) + body[stop:]
    start = body.index("L3658:;")
    stop = body.index("    goto L3729;", start)
    return ('#include "reloq61_french_agreement.h"\n' + body[:start]
            + agreement("L3658", end) + body[stop:])


def convert_bodies(tag, bodies):
    return [(name, bind(tag, body) if name == "fren_char_name" else body)
            for name, body in bodies]
