#!/usr/bin/env python3
"""Study a source-trained selector between two experimental Kana candidates.

This research-only tool requires numpy and scikit-learn. It trains solely on a
partition of the independently sourced VOICEVOX readings; a second partition
is withheld from both model and selector training. The optional target engine
is only used for evaluation, never as a selector-training source. No decision
tree is compiled into, or used by, the active frontend.
"""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import sys

from sklearn.feature_extraction import DictVectorizer
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools'), str(ROOT / 'nvda')]
from audit_independent_general_latin import distance, sample
from audit_independent_source_kana import KanaCandidate, project_for_probe
from audit_japanese_orthographic_patterns import english_words
from compare_japanese_openevv import extract
from generate_independent_japanese_kana import groups, split_for_validation
from generate_independent_japanese_kana_voicevox import source_pairs
from test_independent_japanese_cmu import Index
from test_independent_japanese_oov import Model
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS

ENGLISH_VOWELS = {'AA': 'ao', 'AE': 'a', 'AH': 'auo', 'AO': 'o', 'AW': 'au',
                  'AY': 'ai', 'EH': 'e', 'ER': 'aue', 'EY': 'ei', 'IH': 'i',
                  'IY': 'i', 'OW': 'o', 'OY': 'oi', 'UH': 'u', 'UW': 'u'}
ROWS = ('アイウエオ', 'カキクケコ', 'ガギグゲゴ', 'サシスセソ', 'ザジズゼゾ',
        'タチツテト', 'ダヂヅデド', 'ナニヌネノ', 'ハヒフヘホ', 'バビブベボ',
        'パピプペポ', 'マミムメモ', 'ラリルレロ')
KANA_VOWELS = {char: 'aiueo'[i] for row in ROWS for i, char in enumerate(row)}
KANA_VOWELS.update({'ヤ': 'a', 'ユ': 'u', 'ヨ': 'o', 'ワ': 'a', 'ヲ': 'o', 'ヴ': 'u'})
SMALL_VOWELS = {'ァ': 'a', 'ィ': 'i', 'ゥ': 'u', 'ェ': 'e', 'ォ': 'o',
                'ャ': 'a', 'ュ': 'u', 'ョ': 'o', 'ヮ': 'a', 'ヵ': 'a', 'ヶ': 'e'}


def kana_nuclei(kana):
    out = []
    for char in kana:
        if char in SMALL_VOWELS:
            if out:
                out[-1] = SMALL_VOWELS[char]
        elif char in KANA_VOWELS:
            out.append(KANA_VOWELS[char])
    return out


def alignment_cost(phones, kana):
    source = [ENGLISH_VOWELS[p[:-1]] for p in phones
              if p[-1:] in '012' and p[:-1] in ENGLISH_VOWELS]
    target = kana_nuclei(kana)
    n, m = len(source), len(target)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n:
                dp[i][j] = (m - j) * 2
            elif j == m:
                dp[i][j] = (n - i) * 3
            else:
                dp[i][j] = min(dp[i+1][j+1] + (0 if target[j] in source[i] else 4),
                               dp[i][j+1] + 2, dp[i+1][j] + 3)
    return dp[0][0]


def feature(word, first, second, source, phones):
    a, b = list(groups(first)), list(groups(second))
    vowels = [p[:-1] for p in phones if p[-1:] in '012' and p[:-1] in ENGLISH_VOWELS]
    result = {'length': len(word), 'a_mora': len(a), 'b_mora': len(b),
              'difference': len(a) - len(b), 'mora_edit': distance(a, b),
              'a_align': alignment_cost(phones, first), 'b_align': alignment_cost(phones, second),
              'english_vowels': len(vowels), 'a_vowels': len(kana_nuclei(first)),
              'b_vowels': len(kana_nuclei(second)), 'fallback': int(source == 2),
              'english_chars': len(phones), 'last1=' + word[-1:]: 1,
              'last2=' + word[-2:]: 1, 'last3=' + word[-3:]: 1}
    for char in 'aeiouy':
        result['letter_' + char] = word.count(char)
    for phone in phones:
        name = phone.rstrip('012')
        result['phone_' + name] = result.get('phone_' + name, 0) + 1
    for char in ('ー', 'ン', 'ッ', 'イ', 'ウ', 'ア', 'エ', 'オ'):
        result['a_' + char] = first.count(char)
        result['b_' + char] = second.count(char)
    return result


def adapt(reading):
    return reading.replace('ウィ', 'ウイ').replace('ウェ', 'ウエ').replace('ウォ', 'ウオ')


def held_for_selector(word):
    return hashlib.sha256(word.encode('ascii')).digest()[1] >= 192


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('library', 'model', 'voicevox-model', 'dataset', 'cmu-index', 'oov-model', 'cmudict', 'reference'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    first = KanaCandidate(args.library, args.voicevox_model, args.cmu_index, args.oov_model, model_origin='voicevox')
    second = KanaCandidate(args.library, args.model, args.cmu_index, args.oov_model, method='english')
    getphones = second.lib.rjp_english_word_arpabet
    getphones.argtypes = [C.POINTER(Index), C.POINTER(Model), C.c_char_p, C.c_size_t,
                          C.c_char_p, C.c_size_t, C.POINTER(C.c_size_t), C.POINTER(C.c_int)]

    def candidates(word):
        ka, origin, kind_a, stress_a = first.word(word)
        kb, _, kind_b, stress_b = second.word(word)
        if kind_a != 1 or kind_b != 1:
            return None
        raw, output, written, src = word.encode('ascii'), C.create_string_buffer(8192), C.c_size_t(), C.c_int()
        if getphones(C.byref(second.cmu), C.byref(second.oov), raw, len(raw),
                     output, len(output), C.byref(written), C.byref(src)) != 1:
            return None
        phones = output.value.decode('ascii').split()
        if not phones:
            return None
        return ka, kb, stress_a, stress_b, feature(word, ka, kb, origin, phones)

    source = list(source_pairs(args.dataset))
    source_words = {word for word, _ in source}
    with args.dataset.open('rt', encoding='utf8') as stream:
        source_words.update(record.get('word') for record in map(json.loads, stream)
                            if isinstance(record.get('word'), str))
    train, validation, held_words = [], [], []
    for word, kana in source:
        if not split_for_validation(word):
            continue
        held = held_for_selector(word)
        if held:
            held_words.append(word)
        item = candidates(word)
        if not item or item[0] == item[1]:
            continue
        target = groups(adapt(''.join(kana)))
        da, db = distance(groups(item[0]), target), distance(groups(item[1]), target)
        if da != db:
            (validation if held else train).append((da, db, item[-1]))
    vec = DictVectorizer(sparse=True)
    classifier = DecisionTreeClassifier(max_depth=5, min_samples_leaf=30, random_state=81161412)
    classifier.fit(vec.fit_transform([row[2] for row in train]), [int(a > b) for a, b, _ in train])
    source_score = Counter()
    for a, b, features in validation:
        choose_english = int(classifier.predict(vec.transform([features]))[0])
        source_score.update({'n': 1, 'prefer_voicevox': a < b, 'prefer_english': b < a,
                             'selected_english': choose_english,
                             'selected_better': (choose_english and b < a) or (not choose_english and a < b)})
    english = english_words(args.cmudict)
    prior1 = sample(args.cmudict, 512, 81161210)
    prior2 = sample(args.cmudict, 512, 81161211, prior1)
    prior3 = sample(args.cmudict, 64, 81161212, prior1)
    excluded = set(prior1['known']) | set(prior2['known']) | set(prior3['known'])
    population = sorted(word for word in held_words if word in english and 3 <= len(word) <= 16 and word not in excluded)
    known = sorted(random.Random(8121219).sample(population, 512))
    excluded_novel = set(prior1['unfamiliar']) | set(prior2['unfamiliar']) | set(prior3['unfamiliar'])
    pool = sample(args.cmudict, 1024, 8121220, {'unfamiliar': excluded_novel})['unfamiliar']
    novel = sorted(word for word in pool if word not in source_words)[:256]
    if len(novel) != 256:
        raise ValueError('Not enough source-excluded novel spellings')
    report = {'source_training': len(train), 'source_validation': dict(source_score),
              'tree_nodes': int(classifier.tree_.node_count), 'features': len(vec.feature_names_),
              'limitations': 'Training uses source readings only; selection rules and thresholds were explored previously. Samples are not frequency-weighted; injected phonemes are not native graph integration or listening tests.',
              'target': {}}
    engine = DirectEciEngine(args.reference.resolve(), dialect=0x80000, encoding='utf8', native_voice=True)
    engine.set_parameter(PROCESS_TAGS, 1)
    try:
        for name, words in (('held_validation', known), ('unfamiliar', novel)):
            counts = Counter()
            for word in words:
                item = candidates(word)
                if not item:
                    continue
                ka, kb, stress_a, stress_b, features = item
                choose_english = int(classifier.predict(vec.transform([features]))[0])
                before = extract(engine._phonemes_for_probe(word))

                def evaluate(kana, stress):
                    raw = extract(engine._phonemes_for_probe(kana))
                    annotation, _ = project_for_probe(kana, 1, stress, raw)
                    return extract(engine._phonemes_for_probe(annotation))

                a, b = before == evaluate(ka, stress_a), before == evaluate(kb, stress_b)
                selected = b if choose_english else a
                counts.update({'n': 1, 'voicevox_exact': a, 'english_exact': b,
                               'union_exact': a or b, 'selected_exact': selected,
                               'pick_english': choose_english,
                               'regress_from_voicevox': a and not selected,
                               'improve_over_voicevox': not a and selected})
            report['target'][name] = dict(counts)
    finally:
        engine.close()
    result = json.dumps(report, ensure_ascii=True, indent=2) + '\n'
    if args.report:
        args.report.write_text(result, encoding='utf8')
    print(result, end='')


if __name__ == '__main__':
    main()
