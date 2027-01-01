"""Group complete indexed dictionary blocks for the issue 81 source review.

This counts stored entries. A matching descriptor and payload can still
call different rules, and the same spelling can occur in several tables.
"""
from collections import defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

from generate_word_actions import FORMS, SLOTS, families
from generate_word_groups import groups as word_groups

PROVIDER = Path(__file__).resolve().parents[1] / "vendor/openevv61"


def blocks(model):
    table = model["act_table"]
    offsets, store = model["acts"]["at"], model["acts"]["store"]
    if len(table) != 40 * len(offsets):
        raise ValueError("Missing or unexpected action descriptor")
    # Retired slots may point back at zero. Use physical offsets, never
    # the next descriptor in logical order, to delimit the stored bytes.
    starts = sorted({offset for _, _, offset in offsets} | {len(store)})
    ends = dict(zip(starts, starts[1:]))
    for slot, name, first in offsets:
        descriptor = table[slot * 40:(slot + 1) * 40]
        count, = struct.unpack_from("<i", descriptor, 12)
        if count == 0:
            continue
        if count < 0 or first not in ends or first + count * 2 > ends[first]:
            raise ValueError(f"Invalid action range at {slot} ({name})")
        yield slot, name, count, descriptor, store[first:ends[first]]


def inventory():
    spec = importlib.util.spec_from_file_location("sets", PROVIDER / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    groups = defaultdict(list)
    totals = {}
    for path in sorted((PROVIDER / "lang").glob("*/delta_sets_*.c")):
        language = path.parent.name
        totals[language] = 0
        for slot, name, count, desc, payload in blocks(sets.model_from_c(path)):
            groups[name, count, desc, payload].append({"language": language, "slot": slot})
            totals[language] += count
    if set(totals) != set(sets.CHARACTER_ACTIONS):
        raise ValueError("Incomplete language inventory")
    rows = [{"name": name, "entries": count, "bytes": len(payload),
             "sha256": hashlib.sha256(desc + payload).hexdigest(), "uses": uses}
            for (name, count, desc, payload), uses in groups.items()]
    rows.sort(key=lambda row: (-row["entries"], row["name"], row["sha256"]))
    # Keep visible the choices that moved out of the generic tables.
    # A branch is counted once per family, including identical spellings
    # requested in different contexts. Dialects share several families.
    native = {}
    for language in SLOTS:
        words = families(language)
        generated = sum(1 for _ in FORMS[language]()) if language in FORMS else 0
        native[language] = {
            "generated_forms": generated,
            "choices": sum(map(len, words)),
            "distinct_keys": len({key for group in words for key in group}),
            "by_slot": {i: len(group) for i, group in enumerate(words) if group},
        }
    requests = word_groups()
    membership = {
        "requests": len(requests),
        "distinct_lists": len({terms for _, terms in requests.values()}),
        "distinct_spellings": len({term for _, terms in requests.values() for term in terms}),
        "memberships": sum(len(terms) for _, terms in requests.values()),
        "requests_by_module": {tag: sum(t == tag for t, _ in requests) for tag in totals},
    }
    return {"by_language": totals, "stored_entries": sum(totals.values()),
            "native_word_groups": membership,
            "native_word_choices": native,
            "entries_counting_each_block_once": sum(row["entries"] for row in rows),
            "blocks": rows}


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
