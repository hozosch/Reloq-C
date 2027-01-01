#!/usr/bin/env python3
"""Reject old indexed actions in current modules. Read prior tables only in tests."""

import ctypes
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ROOT / "vendor" / "openevv61" / "lang"
NOT_FOUND = -(1 << (ctypes.sizeof(ctypes.c_void_p) * 8 - 1))


def read_actions(path):
    text = path.read_text(encoding="utf-8")

    def array(name):
        match = re.search(rf"static const uint8_t\s+{name}\[\]\s*=\s*\{{(.*?)\}};", text, re.S)
        if not match:
            raise ValueError(f"{path}: missing {name}")
        values = re.sub(r"/\*.*?\*/", "", match[1], flags=re.S)
        return bytes(int(token) for token in re.findall(r"\b\d+\b", values))

    table, store = array("act_table"), array("actent_store")
    match = re.search(r"static const uint8_t \*const actent_all\[\]\s*=\s*\{(.*?)\};", text, re.S)
    if not match:
        raise ValueError(f"{path}: missing action offsets")
    offsets = [int(value) for value in re.findall(r"actent_store\s*\+\s*(\d+)", match[1])]
    if len(table) != 40 * len(offsets):
        raise ValueError(f"{path}: unexpected action table layout")
    for action, offset in enumerate(offsets):
        count = struct.unpack_from("<i", table, action * 40 + 12)[0]
        base = offset + count * 2
        if count < 0 or base > len(store):
            raise ValueError(f"{path}: invalid action {action}")
        entries = []
        for i in range(count):
            entry = base + struct.unpack_from("<h", store, offset + i * 2)[0]
            if not 0 <= entry < len(store):
                raise ValueError(f"{path}: invalid key offset in action {action}")
            end = store.index(b"\0", entry)
            entries.append(store[entry:end])
        yield action, store, offset, base, entries


def accepted_search(store, index, base, count, key):
    """The 2.4.1 binary search, retained only as a regression-test oracle."""
    lower, upper = 0, count - 1
    while upper >= lower:
        middle = (upper + lower) >> 1
        start = base + struct.unpack_from("<h", store, index + middle * 2)[0]
        end = store.index(b"\0", start)
        entry = store[start:end]
        if key < entry:
            upper = middle - 1
        elif key > entry:
            lower = middle + 1
        else:
            # The old routine steps once before searching the terminator;
            # this is observable for an empty key.
            value = store.index(b"\0", start + 1) + 1
            return value - base
    return NOT_FOUND


def main():
    tags = {"dede61", "engb61", "enus61", "eses61", "esmx61", "fifi", "frca61",
            "frfr61", "itit61", "kokr61", "ptbr", "zhcn61", "zhtw61"}
    files = sorted(LANGUAGES.glob("*/delta_sets_*.c"))
    if {p.parent.name for p in files} != tags or len(files) != len(tags):
        raise AssertionError("Unexpected language coverage for provider tables")
    for path in files:
        text = path.read_text(encoding="utf-8")
        if ("d->nactions = 0;" not in text or "actent_" in text or "act_table[]" in text
                or "d->act_table = EVV_REF(malloc" in text):
            raise AssertionError(f"{path}: legacy word actions or allocation")
    src = LANGUAGES.parent / "src"
    for rel in ("delta/delta.c", "eci/bridge/eci_deltadict.c", "eci/bridge/eci_deltamisc.c"):
        text = (src / rel).read_text(encoding="utf-8")
        if any(name in text for name in ("reloq_indexed_dict", "actdlookup(", "->act_table",
                                          "->act_store", "->nactions")):
            raise AssertionError(f"{rel}: indexed lookup still in use")
    print(f"Indexed actions retired in {len(files)} modules and the runtime")


if __name__ == "__main__":
    main()
