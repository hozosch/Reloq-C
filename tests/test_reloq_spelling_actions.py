#!/usr/bin/env python3
"""Compare every spelling decision to a separate, unmodified release checkout."""

import argparse
import ast
import ctypes
import importlib.util
import re
import subprocess
import tempfile
from pathlib import Path

from test_reloq_indexed_dict_tables import NOT_FOUND, accepted_search, read_actions

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = Path("vendor/openevv61")
MODULES = {
    "dede61": ["GERMAN"],
    "eses61": ["SPANISH_SPAIN", "CATALAN", "ARAGONESE", "GREEK"],
    "esmx61": ["SPANISH_MEXICO"],
    "fifi": ["FINNISH"],
    "frca61": ["FRENCH_CANADA"],
    "frfr61": ["FRENCH_FRANCE"],
    "itit61": ["ITALIAN"],
    "kokr61": ["KOREAN"],
    "ptbr": ["PORTUGUESE_BRAZIL"],
    "zhcn61": ["CHINESE_CHINA"],
    "zhtw61": ["CHINESE_TAIWAN"],
}


def alphabet(path):
    source = path.read_text(encoding="utf-8")
    fields = re.search(r'v1_0\[\] = \{(.*?)\};', source, re.S).group(1)
    names = dict(re.findall(r'^static const char (s\d+)\[\] = (".*");$', source, re.M))
    return [ast.literal_eval(names[k]).encode("latin1") for k in re.findall(r's\d+', fields)]


def compile_dispatch(tmp, languages):
    source, library = tmp / "dispatch.c", tmp / "dispatch.so"
    ids = ", ".join("RELOQ_ECI_" + lang for lang in languages)
    source.write_text(
        '#include "reloq61_spelling.h"\n'
        'int dispatch(unsigned lang, int slot, unsigned id, const char *name) {\n'
        f'    static const int32_t ids[] = {{ {ids} }};\n'
        '    const struct reloq_spelling *s = reloq_spelling_for(ids[lang], slot);\n'
        '    return s ? reloq_spelling_case(s, id, name) : -1;\n'
        '}\n', encoding="ascii")
    subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
                    "-fPIC", "-shared", f"-I{ROOT / 'include'}", f"-I{ROOT / PROVIDER / 'src'}",
                    str(source), "-o", str(library)], check=True)
    dispatch = ctypes.CDLL(str(library)).dispatch
    dispatch.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint, ctypes.c_char_p]
    dispatch.restype = ctypes.c_int
    return dispatch


def compare(reference, images, tmp):
    spec = importlib.util.spec_from_file_location("sets", ROOT / PROVIDER / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    others = ["ENGLISH", "ENGLISH_BRITAIN", "JAPANESE"]
    languages = [lang for group in MODULES.values() for lang in group] + others
    dispatch = compile_dispatch(tmp, languages)
    for lang in others:
        for slot in range(32):
            if dispatch(languages.index(lang), slot, 1, b"a") != -1:
                raise AssertionError(f"Unexpected spelling dispatch in {lang} slot {slot}")
    entries = probes = removed = 0
    for tag, aliases in MODULES.items():
        relative = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        old = reference / relative
        new = ROOT / relative
        original = sets.model_from_c(old)
        slots = [(i, off) for i, name, off in original["acts"]["at"]
                 if name.endswith("_char_name_actentries")]
        (slot, first), = slots
        actual = sets.model_from_c(new)
        expected = sets.native_sets(sets.native_actions(original, tag), tag)
        if expected != actual or sets.native_actions(actual, tag) != actual:
            raise AssertionError(f"{tag}: regeneration changed other actions or is unstable")
        if (actual["acts"]["at"][slot] != (slot, "vacant", 0) or
                actual["act_table"][40 * slot:40 * (slot + 1)] != bytes(40)):
            raise AssertionError(f"{tag}: character slot is not vacant")
        symbols = alphabet(new.with_name(f"delta_link_{tag}.c"))
        _, store, index, base, keys = list(read_actions(old))[slot]
        if index != first or not all(len(k) == 1 for k in keys):
            raise AssertionError(f"{tag}: unexpected reference keys")
        entries += len(keys)
        size = len(store) - len(sets.without_characters(original, tag)["acts"]["store"])
        removed += size
        if not 0 <= size - 8 * len(keys) < 16:
            raise AssertionError(f"{tag}: unexpected character block size")
        block = store[first:first + 8 * len(keys)]
        for path, data in [(new, actual["acts"]["store"]), *images]:
            if block in data:
                raise AssertionError(f"{tag}: retired block in {path}")
        for lang in aliases:
            locale = languages.index(lang)
            for other in range(32):
                if other != slot and dispatch(locale, other, 1, b"a") != -1:
                    raise AssertionError(f"{lang}: changed ordinary slot {other}")
            for code in range(256):
                key = bytes([code]) if code else b""
                offset = accepted_search(store, index, base, len(keys), key)
                expected = 0
                if offset != NOT_FOUND:
                    value = base + offset
                    if store[value:value+2] != b"\xff\xff":
                        raise AssertionError(f"{tag}: character action moved an endpoint")
                    expected = int.from_bytes(store[value+2:value+4], "little")
                name = symbols[code] if code < len(symbols) else None
                got = dispatch(locale, slot, code, name)
                if got != expected:
                    raise AssertionError(f"{lang} code {code} {name!r}: {got} != {expected}")
                probes += 1
    print(f"{probes} spelling decisions matched across {len(languages)-len(others)} locales, "
          f"{entries} entries removed ({removed} bytes including alignment)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-spelling-") as tmp:
        compare(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(tmp))


if __name__ == "__main__":
    main()
