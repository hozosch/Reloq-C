"""Generate Japanese loanword readings from pinned CMUdict pronunciations.

The converter does not read the release lexicon or English exception list.
The subset selected for use in ReLoq is compatibility-dependent.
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


def adapt(phones, word=None):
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
            if word:
                # Supply the spelling of unstressed vowels in final closed
                # syllables. A syllabic l reuses the preceding stop's
                # Japanese support vowel.
                if phones[i] == 'AH0' and after == 'L' and following is None and word.endswith('le'):
                    if i and units[i-1] in ('T', 'D'):
                        vowel = 'o'
                    elif i and units[i-1] in ('B', 'K', 'P', 'G', 'S', 'F', 'Z'):
                        vowel = 'u'
                if i and phones[i] == 'AH0' and after == 'N':
                    if word.endswith(('on', 'ons')) and following in (None, 'Z'):
                        vowel = 'o'
                    elif word.endswith(('en', 'ens')) and following in (None, 'Z'):
                        vowel = 'u' if units[i-1] in ('K', 'Z', 'S') else 'e'
                    elif word.endswith(('ence', 'ent')) and following in ('S', 'T'):
                        vowel = 'e'
                if i == 1 and phones[i] == 'IH0' and word.startswith('de'):
                    vowel = 'e'
                if i == 0 and phones[i] == 'IH0' and word.startswith('e') and after != 'G':
                    vowel = 'e'
                if unit in ('IY', 'UW') and after in VOWEL and after != 'IH':
                    vowel = vowel[0]
                if unit == 'EY' and ('ai' in word or word.endswith('ay')):
                    vowel = 'ei'
                if unit == 'OW' and after is None and phones[i] == 'OW1':
                    # Two-syllable loans ending in a heavy o can move
                    # the accent to the preceding short syllable.
                    if len(phones) == 4 and phones[1].endswith('0') and len(sounds) == 3:
                        accent = 1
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
                        and (phones[i-1].endswith('1') or word and unit in ('T', 'K', 'P'))):
                    sounds += 'Q'
                support = 'o' if c in ('t', 'd') else 'i' if c in ('ch', 'j') else 'u'
                sounds += c + support
        i += 1
    return sounds + '#', accent


def candidates(folder, lexicon, keys, *, spelling=False):
    exe = folder / 'loans'
    source = Path(__file__).with_name('japanese_loan_probe.c')
    subprocess.run(['cc', '-std=c11', '-O2', '-I'+str(JP), source, '-o', exe], check=True)
    inputs = [adapt(lexicon[key], key if spelling else None) for key in keys]
    if any(len(units) > 255 for units, _ in inputs):
        raise ValueError('Loan spelling too long for probe')
    data = ''.join(f'{units} {stress}\n' for units, stress in inputs)
    result = subprocess.run([exe], input=data.encode('ascii'), stdout=subprocess.PIPE,
                            check=True).stdout.splitlines()
    if len(result) != len(keys):
        raise ValueError('Incomplete loan probe')
    return result


def render_loans(lexicon, keys):
    """Produce the C table from plain spelling keys and CMUdict only."""
    if not keys or keys != sorted(set(keys)):
        raise ValueError('Expected distinct sorted spellings')
    lines = [
        '/* Generated with tools/japanese_loan_trial.py from CMUdict. See NOTICE.',
        ' * Key selection is based on compatibility with 2.4.2 (issue 81).',
        ' * Each row contains an ASCII key, romanized sounds and a stress offset. */',
        'static const struct jp_loan jp_loans[] = {',
    ]
    for key in keys:
        sounds, stress = adapt(lexicon[key], key)
        if len(key) > 12 or len(sounds) > 15 or not 0 <= stress < len(sounds)-1:
            raise ValueError(f'Unsupported loan dimensions for {key}')
        lines.append(f'    {{"{key}", "{sounds}", {stress}}},')
    return '\n'.join(lines + ['};', ''])


def check_loans(cmudict):
    path = JP / 'reloq_japanese_loans.inc'
    source = path.read_text(encoding='ascii')
    keys = re.findall(r'^    \{"([a-z]+)",', source, re.M)
    if source != render_loans(pronunciations(cmudict), keys):
        raise ValueError('Loan table differs from CMUdict generation')
    return keys


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cmudict', type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--keys', type=Path, help='sorted spelling keys, one per line')
    args = parser.parse_args()
    if args.check:
        print(f'{len(check_loans(args.cmudict))} CMUdict readings verified')
    else:
        words = args.keys.read_text(encoding='ascii').splitlines()
        print(render_loans(pronunciations(args.cmudict), words), end='')
