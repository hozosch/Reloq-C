"""Experimental loanword candidates from the pinned CMUdict pronunciation file.

No dependency on the release lexicon or the English exception list. Keep
the trial offline until word selection and sentence tests are satisfactory.
"""
from collections import defaultdict
import hashlib
from pathlib import Path
import re
import subprocess

from measure_japanese_english import CMU_SHA256, JP

VOWEL = {
    'AA': 'a', 'AE': 'a', 'AH': 'a', 'AO': 'o', 'AW': 'au', 'AY': 'ai',
    'EH': 'e', 'ER': 'a-', 'EY': 'e-', 'IH': 'i', 'IY': 'i-', 'OW': 'o-',
    'OY': 'oi', 'UH': 'u', 'UW': 'u-',
}
ONSET = {
    'B': 'b', 'CH': 'ch', 'D': 'd', 'DH': 'z', 'F': 'f', 'G': 'g', 'HH': 'h',
    'JH': 'j', 'K': 'k', 'L': 'r', 'M': 'm', 'N': 'n', 'P': 'p', 'R': 'r',
    'S': 's', 'SH': 'sh', 'T': 't', 'TH': 's', 'V': 'b', 'W': 'w', 'Y': 'y',
    'Z': 'z', 'ZH': 'j',
}


def pronunciations(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != CMU_SHA256:
        raise ValueError('Use the CMUdict revision pinned in japanese-release-encoding.yml')
    groups = defaultdict(list)
    for line in data.decode('utf-8').splitlines():
        spelling, *phones = line.partition('#')[0].split()
        key = spelling.partition('(')[0]
        if re.fullmatch('[a-z]{2,17}', key):
            groups[key].append(phones)
    # Favor a full vowel over reduced schwa, retaining file order on ties.
    return {key: min(options, key=lambda seq: seq.count('AH0'))
            for key, options in groups.items()}


def adapt(phones):
    sounds = ''
    accent = -1
    units = [symbol.rstrip('012') for symbol in phones]
    i = 0
    while i < len(units):
        unit = units[i]
        after = units[i+1] if i+1 < len(units) else None
        following = units[i+2] if i+2 < len(units) else None
        if unit in VOWEL:
            if phones[i].endswith('1') and accent < 0:
                accent = len(sounds)
            vowel = VOWEL[unit]
            if phones[i] == 'AH0':
                # Approximate unstressed initial con- and com- from the
                # sound sequence alone. No spelling lookup at this stage.
                if i == 1 and units[0] == 'K' and after in ('M', 'N') and following not in VOWEL:
                    vowel = 'o'
            if after == 'R' and following not in VOWEL:
                vowel = {'EH': 'ea', 'IH': 'ia', 'UH': 'ua'}.get(unit, vowel[0] + '-')
                i += 1
            sounds += vowel
        elif unit == 'NG':
            sounds += 'N' if after in ('G', 'K') else 'Ngu'
        elif after in VOWEL or (after == 'Y' and following in VOWEL):
            onset = ONSET[unit]
            if after in ('IH', 'IY'):
                onset = {'S': 'sh', 'Z': 'j'}.get(unit, onset)
            if unit == 'W' and after in ('IH', 'IY', 'EH'):
                onset = 'u'
            sounds += onset
        else:
            # Close nasals as a single mora and supply a vowel to stops.
            c = ONSET[unit]
            if c == 'n' or (c == 'm' and after in ('B', 'P', 'M')):
                sounds += 'N'
            else:
                if (after is None and unit in ('K', 'P', 'T', 'D', 'G', 'CH')
                        and i and units[i-1] in ('AA', 'AE', 'AH', 'AO', 'EH', 'IH', 'UH')
                        and phones[i-1].endswith('1')):
                    sounds += 'Q'
                support = 'o' if c in ('t', 'd') else 'i' if c in ('ch', 'j') else 'u'
                sounds += c + support
        i += 1
    return sounds + '#', accent


def candidates(folder, lexicon, keys):
    exe = folder / 'loans'
    source = Path(__file__).with_name('japanese_loan_probe.c')
    subprocess.run(['cc', '-std=c11', '-O2', '-I'+str(JP), source, '-o', exe], check=True)
    inputs = [adapt(lexicon[key]) for key in keys]
    if any(len(units) > 255 for units, _ in inputs):
        raise ValueError('Loan spelling too long for probe')
    data = ''.join(f'{units} {stress}\n' for units, stress in inputs)
    result = subprocess.run([exe], input=data.encode('ascii'), stdout=subprocess.PIPE,
                            check=True).stdout.splitlines()
    if len(result) != len(keys):
        raise ValueError('Incomplete loan probe')
    return result
