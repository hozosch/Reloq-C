"""Generate the Japanese loan index and CMUdict and HISS pronunciations.

The converter does not read the release lexicon or English exception list.
The choice of keys and adaptation rules depends on release compatibility.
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


SHORT = ('AA', 'AE', 'AH', 'AO', 'EH', 'IH', 'UH')
DOUBLED = {'K': 'ck', 'G': 'gg', 'P': 'pp', 'B': 'bb', 'T': 'tt', 'D': 'dd'}


def vowel_spellings(word, units):
    """Align vowel groups one-to-one, allowing a silent final e."""
    groups = re.findall('[aeiouy]+', word)
    indices = [i for i, unit in enumerate(units) if unit in VOWEL]
    if len(groups) == len(indices) + 1 and word.endswith('e') and groups[-1] == 'e':
        groups.pop()
    return dict(zip(indices, groups)) if len(groups) == len(indices) else {}


def written_vowel(vowel, phone, spelling, after, word):
    # Recover vowels obscured by reduction or the American LOT vowel.
    unit = phone.rstrip('012')
    if unit in ('AH', 'AA') and spelling == 'o' and vowel == 'a':
        return 'o'
    if phone == 'AH0' and spelling in ('e', 'i') and vowel == 'a':
        return spelling
    if unit == 'AO' and (after == 'L' or spelling in ('aw', 'au')):
        return 'o-'
    if unit == 'EY' and spelling in ('ei', 'ey'):
        return 'ei'
    if unit == 'ER' and after in VOWEL:
        return 'ar'
    if unit == 'OW':
        # The dictionary interface precedes the existing OW length rule.
        # Leave explicit annotations and normal text to that same caller.
        if word.endswith(('ow', 'ows')) and after in (None, 'Z'):
            return 'ou'
        if spelling == 'o' and (after is None or after in VOWEL):
            return 'o'
    return vowel


def adapt(phones, word=None, *, written=False):
    sounds = ''
    accent = -1
    units = [symbol.rstrip('012') for symbol in phones]
    nuclei = vowel_spellings(word, units) if written else {}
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
            coda_r = after == 'R' and following not in VOWEL
            if coda_r:
                vowel = {'EH': 'ea', 'IH': 'ia', 'UH': 'ua'}.get(unit, vowel[0] + '-')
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
            if written:
                vowel = written_vowel(vowel, phones[i], nuclei.get(i), after, word)
                if unit == 'AW' and after == 'ER':
                    vowel = 'aw'
                if unit == 'AH' and i and units[i-1] == 'Y' and after == 'L':
                    vowel = 'u'
            if coda_r:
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
            if written:
                if unit in ('K', 'G') and after == 'AE':
                    onset += 'y'
                # A doubled stop following a stressed short vowel.
                if (i and units[i-1] in SHORT and phones[i-1].endswith('1')
                        and unit in DOUBLED and DOUBLED[unit] in word):
                    sounds += 'Q'
            sounds += onset
        else:
            # Close nasals as a single mora and supply a vowel to stops.
            c = ONSET[unit]
            if c == 'n' or (c == 'm' and after in ('B', 'P', 'M')):
                sounds += 'N'
            else:
                if (after is None and unit in ('K', 'P', 'T', 'D', 'G', 'CH')
                        and i and units[i-1] in SHORT
                        and (phones[i-1].endswith('1') or word and unit in ('T', 'K', 'P'))):
                    sounds += 'Q'
                elif (written and after and after not in VOWEL and i
                       and unit in ('K', 'G', 'T', 'D', 'P', 'B', 'CH')
                       and units[i-1] in SHORT and phones[i-1].endswith('1')
                       and after not in ('R', 'W', 'Y')):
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


KEYS = Path(__file__).with_name('japanese_loan_keys.txt')


HISS = Path(__file__).resolve().parents[1] / 'data/hiss/japanese-loans.csv'


def hiss_readings(source=None):
    """Read the selected HISS rows. Optionally compare to pinned upstream main.csv."""
    data = HISS.read_bytes().replace(b'\r\n', b'\n')
    digest = 'a4ef1bf16d429fc764bc31b1fc4ac0334b9a96a15c2d0a7c4085c622c211ca85'
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected HISS subset')
    lines = data.decode('utf-8').splitlines()
    if source is not None:
        raw = source.read_bytes()
        if hashlib.sha256(raw).hexdigest() != '6862e8c837914a5d5c966ac78d3b18f02410902f66065c82e186472f5173d71d':
            raise ValueError('Use the HISS main.csv revision in NOTICE with original line endings')
        if not set(lines) <= set(raw.decode('utf-8').splitlines()):
            raise ValueError('Selected rows differ from HISS')
    readings = {}
    for line in lines[1:]:
        key, kana, kind = line.split(',')
        if (key in readings or not re.fullmatch('[a-z]{2,13}', key)
                or not re.fullmatch('[ァ-ヶー’]{1,15}', kana) or kana.count('’') > 1
                or kind not in ('1', '4')):
            raise ValueError('Invalid HISS row')
        readings[key] = kana
    return readings


def selection(path):
    """Read compatibility choices separately from the generated table."""
    entries = {}
    for line in path.read_text(encoding='ascii').splitlines():
        fields = line.partition('#')[0].split()
        if not fields:
            continue
        key, *options = fields
        if not re.fullmatch('[a-z]{2,13}', key):
            raise ValueError(f'Unsupported loan spelling: {key}')
        allowed = ['rules'] if 'rules' in options else ['written', 'native-accent']
        if 'native-accent' not in options:
            allowed.append('adapted-accent')
        allowed.append('prefix')
        if 'hiss' in options:
            allowed = ['hiss']
        if key in entries or options != [flag for flag in allowed if flag in options]:
            raise ValueError(f'Invalid or repeated loan selection: {line}')
        entries[key] = options
    if not entries or list(entries) != sorted(entries):
        raise ValueError('Expected sorted spellings')
    return entries


def render_loans(lexicon, entries):
    """Store pronunciation data only for CMUdict and HISS keys."""
    hiss = hiss_readings()
    if {k for k, flags in entries.items() if 'hiss' in flags} != hiss.keys():
        raise ValueError('HISS selection differs from the checked subset')
    if len(entries) > 32767:
        raise ValueError('Loan index exceeds int16_t')
    lines = [
        '/* Generated with tools/japanese_loan_trial.py. See NOTICE for CMUdict and HISS.',
        ' * Compatibility choices in tools/japanese_loan_keys.txt (issue 81).',
        ' * Rule entries carry only their spelling and a shared dispatch marker. */',
        'static const struct jp_loan jp_loans[] = {',
    ]
    readings = []
    kana = []
    for key, options in entries.items():
        if 'hiss' in options:
            lines.append(f'    {{"{key}", JP_LOAN_HISS - {len(kana)}}},')
            escaped = hiss[key].encode('unicode_escape').decode('ascii')
            kana.append(f'    u"{escaped}", /* {key} */')
            continue
        if 'rules' in options:
            marker = ('JP_LOAN_ADAPTED_LETTERS' if 'adapted-accent' in options
                      else 'JP_LOAN_FROM_LETTERS')
            lines.append(f'    {{"{key}", {marker}}},')
            continue
        sounds, stress = adapt(lexicon[key], key, written='written' in options)
        if len(sounds) > 15 or not 0 <= stress < len(sounds)-1:
            raise ValueError(f'Unsupported loan dimensions for {key}')
        accent = 'JP_LOAN_NATIVE_ACCENT' if 'native-accent' in options else stress
        if 'adapted-accent' in options:
            accent = 'JP_LOAN_ADAPTED_ACCENT'
        lines.append(f'    {{"{key}", {len(readings)}}},')
        readings.append(f'    {{"{sounds}", {accent}}},')
    lines.extend(['};', 'static const struct jp_loan_reading jp_cmu_readings[] = {'])
    lines.extend(readings or ['    {"", 0},'])
    lines.extend(['};', 'static const uint16_t jp_hiss[][16] = {', *kana])
    prefixes = [i for i, flags in enumerate(entries.values()) if 'prefix' in flags]
    # Prefix search returns a single candidate. A nested prefix would lose
    # an alternative and requires a different API.
    keys = list(entries)
    if any(keys[b].startswith(keys[a]) for a, b in zip(prefixes, prefixes[1:])):
        raise ValueError('Overlapping supplement prefixes')
    lines.extend(['};', 'static const struct jp_loan *const jp_prefix_loans[] = {'])
    lines.extend(f'    &jp_loans[{i}], /* {keys[i]} */' for i in prefixes)
    lines.append('    NULL,')
    return '\n'.join(lines + ['};', ''])


def check_loans(cmudict):
    path = JP / 'reloq_japanese_loans.inc'
    entries = selection(KEYS)
    if path.read_text(encoding='ascii') != render_loans(pronunciations(cmudict), entries):
        raise ValueError('Loan table differs from generated readings')
    return entries


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cmudict', type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--keys', type=Path, help='sorted keys and optional adaptation rules')
    parser.add_argument('--verify-hiss', type=Path, help='also verify the subset against HISS main.csv')
    args = parser.parse_args()
    if args.verify_hiss:
        hiss_readings(args.verify_hiss)
    if args.check:
        print(f'{len(check_loans(args.cmudict))} loan selections verified')
    else:
        words = selection(args.keys)
        print(render_loans(pronunciations(args.cmudict), words), end='')
