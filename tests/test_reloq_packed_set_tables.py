#!/usr/bin/env python3
"""Check word group membership and optionally compare the complete 2.7.0 inputs."""

import argparse
import ctypes
import importlib.util
import sys
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from test_reloq_spelling_actions import alphabet
from test_word_actions import MODULES

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from generate_word_groups import OUTPUT, groups
from audit_issue81_payloads import arrays


ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ROOT / "vendor" / "openevv61" / "lang"


def read_sets(path):
    text = path.read_text(encoding="utf-8")

    def array(name):
        match = re.search(
            rf"static const uint8_t\s+{name}\[\]\s*=\s*\{{(.*?)\}};",
            text,
            re.S,
        )
        if not match:
            raise ValueError(f"{path}: missing {name}")
        values = re.sub(r"/\*.*?\*/", "", match[1], flags=re.S)
        return bytes(int(token) for token in re.findall(r"\b\d+\b", values))

    table, store = array("set_table"), array("setent_store")
    match = re.search(
        r"static const uint8_t \*const setent_all\[\]\s*=\s*\{(.*?)\};",
        text,
        re.S,
    )
    if not match:
        raise ValueError(f"{path}: missing set offsets")
    offsets = [int(value) for value in re.findall(r"setent_store\s*\+\s*(\d+)", match[1])]
    if len(table) != 36 * len(offsets):
        raise ValueError(f"{path}: unexpected set table layout")

    for index, offset in enumerate(offsets):
        # setdlookup only searches fields with kind -1, whose initialized
        # width is one byte. E_SETN is the byte span at offset 0x10.
        size = struct.unpack_from("<i", table, index * 36 + 16)[0]
        if size < 0 or offset + size > len(store):
            raise ValueError(f"{path}: invalid span for set {index}")
        # Preserve subsequent bytes: a few real sets have a final entry whose
        # terminator lies beyond the nominal span used for the search.
        yield index, store[offset:] + b"\0\0", size


def accepted_search(store, size, key):
    """The 2.4.1 algorithm, retained only as a regression-test oracle."""
    lower, upper, previous = 0, size - 1, -1
    while upper >= lower:
        middle = (upper + lower) >> 1
        while middle >= 0 and store[middle] != 0:
            middle -= 1
        middle += 1
        if middle == previous:
            return False
        previous = middle
        end = store.index(b"\0", middle)
        entry = store[middle:end]
        if key < entry:
            upper = middle - 1
        elif key == entry:
            return True
        else:
            lower = end + 1
    return False


def compile_groups(folder):
    source, library = folder / "test.c", folder / "groups.so"
    source.write_text("""
#include "reloq61_word_groups.h"
int identify(int lang, int slot) { return (int)word_group(lang, slot); }
int member(unsigned id, const uint8_t *key) { return word_group_contains(id, key); }
""", encoding="ascii")
    subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
                    "-fPIC", "-shared", f"-I{ROOT / 'include'}",
                    f"-I{LANGUAGES.parent / 'src'}", str(source), "-o", str(library)], check=True)
    lib = ctypes.CDLL(str(library))
    lib.identify.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.member.argtypes = [ctypes.c_uint, ctypes.c_char_p]
    return lib


def verify_adapter_sources():
    paths = sorted(LANGUAGES.glob("*/delta_sets_*.c"))
    if {p.parent.name for p in paths} != set(MODULES) or len(paths) != len(MODULES):
        raise AssertionError("Unexpected language coverage for provider tables")
    for path in paths:
        text = path.read_text(encoding="utf-8")
        if "d->nsets = 0;" not in text or any(
                n in text for n in ("setent_store", "setent_all", "set_table[]", "d->sets = EVV_REF(malloc")):
            raise AssertionError(f"{path}: legacy membership table")
    for rel in ("delta/delta.c", "eci/bridge/eci_deltadict.c", "eci/bridge/eci_deltamisc.c"):
        text = (LANGUAGES.parent / "src" / rel).read_text(encoding="utf-8")
        if any(n in text for n in ("reloq_packed_set", "setdlookup(", "->sets", "->set_store", "vdictinit(")):
            raise AssertionError(f"{rel}: packed lookup still active")


def check(source, images, tmp):
    verify_adapter_sources()
    spec = importlib.util.spec_from_file_location("sets", LANGUAGES.parent / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    catalog = groups()
    lib = compile_groups(tmp)
    cases = entries = 0
    used = {}
    for tag, (aliases, _) in MODULES.items():
        relative = Path("vendor/openevv61/lang") / tag / f"delta_sets_{tag}.c"
        candidate = sets.model_from_c(ROOT / relative)
        if candidate["sets"] != dict(at=[], store=b"") or candidate["set_table"]:
            raise AssertionError((tag, "legacy sets still present"))
        reference = {}
        if source:
            original = sets.model_from_c(source / relative)
            earlier = sets.remaining_sets(sets.native_actions(original, tag), tag)
            if sets.native_sets(earlier, tag) != candidate or sets.native_sets(candidate, tag) != candidate:
                raise AssertionError((tag, "adapter regeneration"))
            for table in (original, earlier):
                for block in (table["set_table"], table["sets"]["store"]):
                    if len(block) >= 64 and any(block) and any(block in blob for blob in images):
                        raise AssertionError((tag, len(block), "packed table still linked"))
            # Use the release slots and search behavior, before any conversions.
            glyphs = alphabet((ROOT / relative).with_name(f"delta_link_{tag}.c"))
            records = earlier["sets"]["at"]
            for i, data, size in read_sets(source / relative):
                _, name, _ = records[i]
                if name == "vacant":
                    continue
                if not size or data[size - 1]:
                    raise AssertionError((tag, i, "unexpected final term"))
                raw = data[:size].split(b"\0")[:-1]
                for word in set(raw):
                    if (not word or not accepted_search(data, size, word) or
                            any(len(glyphs[x]) != 1 or glyphs.count(glyphs[x]) != 1 for x in word)):
                        raise AssertionError((tag, i, word, "ambiguous or unreachable"))
                terms = {b"".join(glyphs[x] for x in word) for word in raw}
                expected = name.removesuffix("_setentries"), tuple(sorted(terms))
                reference[tag, i] = expected
                entries += len(raw)
            if reference != {k: v for k, v in catalog.items() if k[0] == tag}:
                raise AssertionError((tag, "reference membership changed"))
        for slot in range(-1, 580):
            group = lib.identify(aliases[0], slot)
            if any(group != lib.identify(lang, slot) for lang in aliases):
                raise AssertionError((tag, slot, "dialect dispatch"))
            if not group:
                if (tag, slot) in catalog:
                    raise AssertionError((tag, slot, "missing group"))
                continue
            terms = catalog[tag, slot][1]
            if used.setdefault(group, terms) != terms:
                raise AssertionError((tag, slot, "alias with different members"))
            expected = set(terms)
            probes = {b"", b" ", b"\xff", b"x" * 24}
            for term in terms:
                probes.update((term, term[:-1], term[1:], term.upper(), term.lower(),
                               term + b"x", b"x" + term, term + b"."))
            for key in probes:
                if bool(lib.member(group, key)) != (key in expected):
                    raise AssertionError((tag, slot, key, "wrong decision"))
                cases += 1
    if any(lib.identify(0x80000, slot) for slot in range(-1, 580)):
        raise AssertionError("Japanese has a separate dictionary")
    if len(catalog) != 2184 or len(used) != 1399 or (source and entries != 152242):
        raise AssertionError((len(catalog), len(used), entries))
    if images:
        payload = dict(arrays(OUTPUT, r"group_(text|offsets|starts)"))
        if len(payload) != 3 or any(block not in blob for blob in images for block in payload.values()):
            raise AssertionError("Missing native membership data")
    print(f"Native groups: {len(catalog)} requests, {len(used)} lists, {entries} reference entries, "
          f"{cases} decisions passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-membership-") as directory:
        check(args.reference_source, [p.read_bytes() for p in args.image], Path(directory))

