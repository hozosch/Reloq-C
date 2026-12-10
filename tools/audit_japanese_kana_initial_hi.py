#!/usr/bin/env python3
"""Compare a source-defined /h i:/ spelling class with a separate oracle.

This compares the general pre-refinement and refined Kana candidates. The
oracle is used only for aggregate evaluation, never as training data. The
captured phones and stress annotations do not exercise native graph insertion
or constitute a listening test. Inputs are selected from pinned CMUdict, not
from an original-derived word bank.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import re

from audit_independent_source_kana import KanaCandidate, project_for_probe
from audit_japanese_orthographic_patterns import CONTEXTS
from compare_japanese_openevv import CMUDICT_SHA256, openevv_phonemes
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model as OovModel


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--cmu-index', type=Path, required=True)
    p.add_argument('--oov-model', type=Path, required=True)
    p.add_argument('--openevv-probe', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    data = args.cmudict.read_bytes()
    if hashlib.sha256(data).hexdigest() != CMUDICT_SHA256:
        raise ValueError('CMUdict snapshot hash changed')
    words = set()
    for line in data.decode('utf8').splitlines():
        m = re.fullmatch(r'([a-z]+) +(HH IY[012](?: [A-Z0-9]+)*)\s*', line)
        if m and (m[1] == 'he' or (m[1].startswith(('hea', 'hee')) and len(m[1]) <= 17)):
            words.add(m[1])
    words = sorted(words)
    before = KanaCandidate(args.library, args.model)
    after = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model)
    after.lib.rjp_kana_word_stress.argtypes = [C.POINTER(Index), C.POINTER(OovModel),
        C.c_char_p, C.c_size_t, C.c_char_p, C.c_size_t, C.POINTER(C.c_size_t)]
    changed = []
    for word in words:
        old, _, old_kind, _ = before.word(word)
        new, _, new_kind, new_stress = after.word(word)
        if not old or not new:
            raise ValueError('No candidate for source word')
        if old == new:
            continue
        raw, old_kana = word.encode('ascii'), old.encode('utf8')
        old_stress = C.c_size_t()
        after.lib.rjp_kana_word_stress(C.byref(after.cmu), C.byref(after.oov),
            raw, len(raw), old_kana, len(old_kana), C.byref(old_stress))
        changed.append((word, old, old_kind, old_stress.value, new, new_kind, new_stress))
    old_phones = openevv_phonemes(args.openevv_probe, [item[1] for item in changed])
    new_phones = openevv_phonemes(args.openevv_probe, [item[4] for item in changed])
    old_candidates, new_candidates, projectable = [], [], 0
    for item, old_phone, new_phone in zip(changed, old_phones, new_phones):
        old, old_ok = project_for_probe(item[1], item[2], item[3], old_phone)
        new, new_ok = project_for_probe(item[4], item[5], item[6], new_phone)
        old_candidates.append(old)
        new_candidates.append(new)
        projectable += old_ok and new_ok
    report = {'source_words': len(words), 'changed': len(changed),
              'projectable_both': projectable, 'contexts': {}, 'he': {},
              'limitations': 'Selected source class; exact captured phones include accent and do not assess native graph integration or acoustic parity.'}
    for name, prefix, suffix in CONTEXTS:
        originals = openevv_phonemes(args.openevv_probe,
            [prefix + item[0] + suffix for item in changed], 'pa')
        older = openevv_phonemes(args.openevv_probe,
            [prefix + v + suffix for v in old_candidates], 'pa')
        newer = openevv_phonemes(args.openevv_probe,
            [prefix + v + suffix for v in new_candidates], 'pa')
        score = {'exact_before': 0, 'exact_after': 0, 'improved': 0, 'worsened': 0}
        for item, ref, old, new in zip(changed, originals, older, newer):
            a, b = bool(ref and old == ref), bool(ref and new == ref)
            score['exact_before'] += a
            score['exact_after'] += b
            score['improved'] += not a and b
            score['worsened'] += a and not b
            if item[0] == 'he':
                report['he'][name] = {'before': a, 'after': b}
        report['contexts'][name] = score
    text = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
