#!/usr/bin/env python3
"""Produce research-only Japanese phone candidates from independent inputs.

The mappings and stress alignment come from the already source-based
canonical-family experiment. No reference synthesis or legacy table is read.
Results are alternatives, not selected pronunciations or Japanese pitch truth.
"""
import re
from generate_japanese_canonical_families import morae, aligned_stress, annotation
from generate_japanese_loanwords import adapt_kana

# Conservative, documented English-loan phonotactics: a consonant without
# a following vowel may receive a vowel, commonly /o/ after T/D and /u/
# elsewhere. See https://www.jstage.jst.go.jp/article/onseikenkyu/19/1/19_KJ00010049463/_pdf .
# This is a research approximation, not an OpenEVV-derived rule table.
VOWEL_KANA = {
    'AA': ('a',''), 'AE': ('a',''), 'AH': ('a',''), 'AO': ('o','ー'),
    'AW': ('a','ウ'), 'AY': ('a','イ'), 'EH': ('e',''), 'ER': ('a','ー'),
    'EY': ('e','イ'), 'IH': ('i',''), 'IY': ('i','ー'), 'OW': ('o','ー'),
    'OY': ('o','イ'), 'UH': ('u',''), 'UW': ('u','ー'),
}
BARE = dict(zip('aiueo',('ア','イ','ウ','エ','オ')))
ROWS = {
    'B':('バ','ビ','ブ','ベ','ボ'), 'P':('パ','ピ','プ','ペ','ポ'),
    'D':('ダ',None,None,'デ','ド'), 'T':('タ',None,None,'テ','ト'),
    'K':('カ','キ','ク','ケ','コ'), 'G':('ガ','ギ','グ','ゲ','ゴ'),
    'S':('サ','シ','ス','セ','ソ'), 'Z':('ザ',None,'ズ','ゼ','ゾ'),
    'HH':('ハ','ヒ','フ','ヘ','ホ'), 'M':('マ','ミ','ム','メ','モ'),
    'N':('ナ','ニ','ヌ','ネ','ノ'), 'L':('ラ','リ','ル','レ','ロ'),
    'R':('ラ','リ','ル','レ','ロ'), 'V':('バ','ビ','ブ','ベ','ボ'),
    'W':('ワ','ウイ','ウ','ウエ','ウオ'), 'Y':('ヤ','イ','ユ','イエ','ヨ'),
    'F':(None,None,'フ',None,None),
}
EPENTHETIC = {'B':'ブ','P':'プ','D':'ド','T':'ト','K':'ク','G':'グ',
              'S':'ス','Z':'ズ','M':'ム','L':'ル','R':'ル','V':'ブ',
              'W':'ウ','Y':'イ','F':'フ'}


def arpabet_candidate(pronunciation):
    """Return one unselected CMU-only phone candidate, or None if unsupported.

    The intermediate kana never replaces the caller's text. No results depend
    on an oracle or on spelling, and stress remains an approximation.
    """
    tokens = pronunciation.split()
    if not tokens or len(tokens) > 80: return None
    parts = []
    for token in tokens:
        match = re.fullmatch(r'([A-Z]{1,3})([012]?)', token)
        if not match: return None
        name, mark = match.groups()
        if (name in VOWEL_KANA) != bool(mark): return None
        parts.append((name, mark))
    reading = []
    i = 0
    while i < len(parts):
        name, mark = parts[i]
        if name in VOWEL_KANA:
            base, tail = VOWEL_KANA[name]
            reading.append(BARE[base] + tail)
            i += 1
            continue
        if name not in ROWS and name != 'NG': return None
        if i + 1 < len(parts) and parts[i+1][0] in VOWEL_KANA:
            if name == 'NG': return None
            base, tail = VOWEL_KANA[parts[i+1][0]]
            value = ROWS[name]['aiueo'.index(base)]
            if value is None: return None
            reading.append(value + tail)
            i += 2
        elif name in ('N','NG') and reading:
            reading.append('ン'); i += 1
        else:
            value = EPENTHETIC.get(name)
            if value is None: return None
            reading.append(value); i += 1
    groups = morae(''.join(reading))
    if not groups: return None
    stress = aligned_stress(tokens, groups)
    return annotation(groups, stress) if stress is not None else None


def candidates(entries):
    """Return distinct (annotation, original kana, original ARPAbet) triples.

    Entries have the 14 string fields of the experimental Latin index. Refuse
    overly ambiguous sets instead of truncating them or choosing by order.
    """
    readings = {e[3] for e in entries if e[0] == 'neologd' and e[2] == 'KANA'
                and re.fullmatch('[ァ-ヺー]{1,80}', e[3])}
    english = {e[3] for e in entries if e[0] == 'cmudict' and e[2] == 'ARPABET'
               and re.fullmatch(r'[A-Z0-9 ]{1,400}', e[3])}
    if len(readings) > 12 or len(english) > 12: return []
    output = set()
    for reading in sorted(readings):
        groups = morae(adapt_kana(reading))
        if not groups: continue
        for pronunciation in sorted(english):
            tokens = pronunciation.split()
            if not tokens or any(not re.fullmatch('[A-Z]{1,3}[012]?', t) for t in tokens): continue
            stress = aligned_stress(tokens, groups)
            if stress is not None:
                output.add((annotation(groups, stress), reading, pronunciation))
    return sorted(output)
