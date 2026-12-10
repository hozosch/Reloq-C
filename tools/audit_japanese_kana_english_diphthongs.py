#!/usr/bin/env python3
"""Evaluate, without installing it, a general English AY-to-Kana hypothesis.

The tested source class is defined by CMUdict phones and English spelling,
not by a legacy lexicon. Reference phones are used for aggregate evaluation
only. This prototype is intentionally outside the active word candidate: its
observed improvements also include regressions. It is not a listening test.
"""
import argparse
import collections
import ctypes as C
import hashlib
import json
from pathlib import Path
import re

from audit_independent_source_kana import KanaCandidate, project_for_probe
from compare_japanese_openevv import CMUDICT_SHA256, extract, without_marks
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model as OovModel
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS

ENGLISH_VOWELS = {'AA': 'ao', 'AE': 'a', 'AH': 'auo', 'AO': 'o', 'AW': 'au',
                  'AY': 'ai', 'EH': 'e', 'ER': 'aue', 'EY': 'ei', 'IH': 'i',
                  'IY': 'i', 'OW': 'o', 'OY': 'oi', 'UH': 'u', 'UW': 'u'}
ROWS = ('アイウエオ', 'カキクケコ', 'ガギグゲゴ', 'サシスセソ', 'ザジズゼゾ',
        'タチツテト', 'ダヂヅデド', 'ナニヌネノ', 'ハヒフヘホ', 'バビブベボ',
        'パピプペポ', 'マミムメモ', 'ラリルレロ')
VOWELS = {char: 'aiueo'[i] for row in ROWS for i, char in enumerate(row)}
VOWELS.update({'ヤ': 'a', 'ユ': 'u', 'ヨ': 'o', 'ワ': 'a', 'ヲ': 'o', 'ヴ': 'u'})
SMALL = {'ァ': 'a', 'ィ': 'i', 'ゥ': 'u', 'ェ': 'e', 'ォ': 'o', 'ャ': 'a',
         'ュ': 'u', 'ョ': 'o', 'ヮ': 'a', 'ヵ': 'a', 'ヶ': 'e'}
INITIAL_A = {row[1]: row[0] for row in ROWS if row[1] not in 'チヂ'}


def hypothesis(phones, kana):
    english = [(p[:-1], phones[i + 1] if i + 1 < len(phones) else '')
               for i, p in enumerate(phones) if p[-1:] in '012' and p[:-1] in ENGLISH_VOWELS]
    nuclei = []
    for i, char in enumerate(kana):
        if char in SMALL:
            if nuclei:
                nuclei[-1][1:] = [SMALL[char], i + 1]
        elif char in VOWELS:
            nuclei.append([i, VOWELS[char], i + 1])
    n, m = len(english), len(nuclei)
    cost = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n:
                cost[i][j] = (m - j) * 2
            elif j == m:
                cost[i][j] = (n - i) * 3
            else:
                match = cost[i + 1][j + 1] + (0 if nuclei[j][1] in ENGLISH_VOWELS[english[i][0]] else 4)
                cost[i][j] = min(match, cost[i][j + 1] + 2, cost[i + 1][j] + 3)
    changes, i, j = [], 0, 0
    while i < n and j < m:
        match = cost[i + 1][j + 1] + (0 if nuclei[j][1] in ENGLISH_VOWELS[english[i][0]] else 4)
        if cost[i][j] == match:
            at, vowel, end = nuclei[j]
            if (english[i][0] == 'AY' and english[i][1] != 'R' and vowel == 'i'
                    and end == at + 1 and kana[at] != 'イ' and kana[at] in INITIAL_A):
                changes.append(at)
            i, j = i + 1, j + 1
        elif cost[i][j] == cost[i][j + 1] + 2:
            j += 1
        else:
            i += 1
    for at in reversed(changes):
        kana = kana[:at] + INITIAL_A[kana[at]] + ('' if kana[at + 1:at + 2] == 'イ' else 'イ') + kana[at + 1:]
    return kana


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--cmudict', type=Path, required=True)
    p.add_argument('--cmu-index', type=Path, required=True)
    p.add_argument('--oov-model', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    data = args.cmudict.read_bytes()
    if hashlib.sha256(data).hexdigest() != CMUDICT_SHA256:
        raise ValueError('CMUdict snapshot hash changed')
    words = set()
    for line in data.decode('utf8').splitlines():
        m = re.fullmatch(r'([a-z]+) +([A-Z0-9 ]+)\s*', line)
        if m and re.search(r'i[b-df-hj-np-tv-z](?:e|ing)', m[1]) and re.search(r'\bAY[012]\b', m[2]):
            words.add(m[1])
    candidate = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model)
    get_phones = candidate.lib.rjp_english_word_arpabet
    get_phones.argtypes = [C.POINTER(Index), C.POINTER(OovModel), C.c_char_p, C.c_size_t,
                           C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_int)]
    get_stress = candidate.lib.rjp_kana_word_stress
    get_stress.argtypes = [C.POINTER(Index), C.POINTER(OovModel), C.c_char_p, C.c_size_t,
                           C.c_char_p, C.c_size_t, C.POINTER(C.c_size_t)]
    engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
    engine.set_parameter(PROCESS_TAGS, 1)
    scores = collections.Counter()
    try:
        for word in sorted(words):
            old, _, kind, old_stress = candidate.word(word)
            if not old or kind != 1:
                continue
            raw, phonebuf, n, source = word.encode('ascii'), C.create_string_buffer(8192), C.c_size_t(), C.c_int()
            if get_phones(C.byref(candidate.cmu), C.byref(candidate.oov), raw, len(raw),
                          phonebuf, len(phonebuf), C.byref(n), C.byref(source)) != 1:
                continue
            new = hypothesis(phonebuf.value.decode('ascii').split(), old)
            if old == new:
                continue
            new_raw, new_stress = new.encode('utf8'), C.c_size_t()
            get_stress(C.byref(candidate.cmu), C.byref(candidate.oov), raw, len(raw),
                       new_raw, len(new_raw), C.byref(new_stress))
            ref = extract(engine._phonemes_for_probe(word))
            old_phones = extract(engine._phonemes_for_probe(old))
            new_phones = extract(engine._phonemes_for_probe(new))
            old_annotation, _ = project_for_probe(old, kind, old_stress, old_phones)
            new_annotation, _ = project_for_probe(new, kind, new_stress.value, new_phones)
            old_result = extract(engine._phonemes_for_probe(old_annotation))
            new_result = extract(engine._phonemes_for_probe(new_annotation))
            a, b = bool(ref and old_result == ref), bool(ref and new_result == ref)
            aa = bool(ref and without_marks(old_result) == without_marks(ref))
            bb = bool(ref and without_marks(new_result) == without_marks(ref))
            scores.update({'changed': 1, 'improved': not a and b, 'worsened': a and not b,
                           'improved_without_accent': not aa and bb,
                           'worsened_without_accent': aa and not bb})
    finally:
        engine.close()
    report = {'source_words': len(words), 'scores': dict(scores),
              'limitations': 'Selected CMUdict spelling class, not frequency-weighted; standalone phoneme captures through the accepted ReLoq frontend, not OpenEVV or an integration/listening test.'}
    text = json.dumps(report, indent=2) + '\n'
    args.report.write_text(text, encoding='utf8')
    print(text, end='')


if __name__ == '__main__':
    main()
