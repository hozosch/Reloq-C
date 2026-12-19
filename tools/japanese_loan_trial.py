"""Generate the Japanese loan index and readings from CMUdict, HISS and project kana.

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


def pronunciations(path, alternate=()):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != CMU_SHA256:
        raise ValueError('Use the CMUdict revision pinned in japanese-release-encoding.yml')
    groups = defaultdict(list)
    for line in data.decode('utf-8').splitlines():
        spelling, *phones = line.partition('#')[0].split()
        key = spelling.partition('(')[0]
        if 2 <= len(key) <= 17 and re.fullmatch("[a-z]+('[a-z]+)?", key):
            groups[key].append(phones)
    # Favor a full vowel over reduced schwa, retaining file order on ties.
    lexicon = {key: min(options, key=lambda seq: seq.count('AH0'))
               for key, options in groups.items()}
    # A variant is the first distinct alternative in the pinned source.
    # Never infer phones from the release or insert an unlisted pronunciation.
    for key in alternate:
        if key not in lexicon:
            raise ValueError(f'No CMUdict entry for {key}')
        other = next((seq for seq in groups[key] if seq != lexicon[key]), None)
        if other is None:
            raise ValueError(f'No CMUdict alternative for {key}')
        lexicon[key] = other
    return lexicon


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


def adapt(phones, word=None, *, written=False, restore=False, compact=False,
          open_syllables=False, secondary=False, diphthong=False,
          reduced=False, glides=False, orthographic=False,
          clusters=False, hiatus=False, syllabic=False):
    sounds = ''
    accent = -1
    units = [symbol.rstrip('012') for symbol in phones]
    nuclei = vowel_spellings(word, units) if written or restore or orthographic else {}
    i = 0
    while i < len(units):
        unit = units[i]
        after = units[i+1] if i+1 < len(units) else None
        following = units[i+2] if i+2 < len(units) else None
        # Some loans merge consonants into one kana onset. Work in
        # phone space so that all later stress positions still count the
        # emitted units. Do not merge a stop into the next vowel onset.
        if clusters and (unit, after) in (('T', 'S'), ('D', 'Z')) and following not in VOWEL:
            sounds += 'tsu' if unit == 'T' else 'zu'
            i += 2
            continue
        if unit in VOWEL:
            if phones[i].endswith('2' if secondary else '1') and accent < 0:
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
                if not secondary and unit == 'OW' and after is None and phones[i] == 'OW1':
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
            # Restore reduced written vowels only where groups align.
            # Keep the existing treatment of a following coda r.
            if restore:
                group = nuclei.get(i)
                if phones[i] in ('AH0', 'IH0') and group in ('a', 'e', 'i', 'o') and not coda_r:
                    vowel = group
                if unit == 'EH' and group == 'a' and after == 'R':
                    vowel = 'a'
                if unit in ('AH', 'AA') and group == 'o' and not coda_r:
                    vowel = 'o'
                if unit == 'ER' and after in VOWEL:
                    vowel = 'ar'
                if unit in ('IY', 'UW') and group in ('i', 'u') and after:
                    vowel = group
                if unit == 'OW' and group == 'o' and after and not coda_r:
                    vowel = 'o'
                if unit == 'EY' and group in ('ay', 'ai', 'ey'):
                    vowel = 'ei'
            # Some established loans shorten medial long vowels.
            if compact and not coda_r:
                if unit in ('IY', 'UW') and after and vowel.endswith('-'):
                    vowel = vowel[0]
                if unit == 'EY' and vowel == 'e-':
                    vowel = 'e'
                if unit == 'OW' and after and vowel == 'o-':
                    vowel = 'o'
                if unit == 'ER' and after in VOWEL:
                    vowel = 'ar'
            # Keep two vowel positions in diphthongs and a long open o.
            if diphthong:
                if unit == 'EY':
                    vowel = 'ei'
                elif unit == 'OW' and not coda_r:
                    vowel = 'ou'
                elif after == 'R' and following in VOWEL and unit in ('EH', 'IH', 'UH'):
                    vowel = vowel[0] + 'a'
                elif unit == 'ER' and after in VOWEL:
                    vowel = 'ar'
                elif unit == 'AO' and not coda_r:
                    vowel = 'o-'
            # Shorten weak nuclei, including final vowels. For a syllabic
            # nasal or liquid, use the preceding consonant's support vowel.
            if reduced:
                if unit in ('IY', 'UW', 'ER', 'OW') and not coda_r:
                    vowel = vowel[0]
                if phones[i] == 'AH0' and after in ('N', 'L') and following not in VOWEL:
                    vowel = 'o' if i and units[i-1] in ('T', 'D') else 'u'
            if glides and phones[i] == 'AH0' and i and units[i-1] == 'Y':
                vowel = 'u'
            # Allow the spelling to supply even a stressed single vowel.
            # Intervocalic ER becomes a separate vowel and r onset.
            if orthographic:
                if unit == 'AA' and not coda_r and phones[i].endswith('1'):
                    vowel = 'a-'
                group = nuclei.get(i)
                if group == 'o' and unit in ('AO', 'AA', 'AH', 'OW') and not coda_r:
                    vowel = 'o'
                if group == 'u' and unit in ('AH', 'UH', 'UW'):
                    vowel = 'u'
                if group in ('a', 'i', 'e') and unit in ('IH', 'AH', 'EH', 'IY'):
                    vowel = group
                if unit == 'ER' and group in ('o', 'e') and after in VOWEL:
                    vowel = group + 'r'
            if hiatus:
                # A non-rhotic reading can give an independent vowel to
                # postvocalic r, or a glide to the ending in buyer.
                if unit == 'AO' and after == 'R':
                    vowel = 'oa'
                if unit == 'ER' and i and units[i-1] in ('AY', 'IY'):
                    vowel = 'ya-'
                if unit == 'ER' and i and units[i-1] in ('AW', 'UW'):
                    vowel = 'wa-'
            if syllabic:
                # Let the consonant carry a weak vowel, after sibilants.
                # Preserve the short vowel of an unstressed IH syllable.
                if phones[i] == 'AH0' and i and not coda_r:
                    if units[i-1] in ('S', 'Z', 'SH') and after in ('M', 'N', 'L'):
                        vowel = 'u'
                if phones[i] == 'IH0' and not coda_r:
                    vowel = 'i'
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
            if restore:
                if unit == 'W' and after not in ('AA', 'AO', 'AH', 'ER'):
                    onset = '' if after in ('UH', 'UW') else 'u'
                if unit == 'Z' and after in ('IH', 'IY') and 'si' in word:
                    onset = 'sh'
            if written:
                if unit in ('K', 'G') and after == 'AE':
                    onset += 'y'
                # A doubled stop following a stressed short vowel.
                if (i and units[i-1] in SHORT and phones[i-1].endswith('1')
                        and unit in DOUBLED and DOUBLED[unit] in word):
                    sounds += 'Q'
            # Fold /du:/ into zu and let ku/gu supply the glide in /kw, gw/.
            if glides:
                if unit == 'D' and after == 'UW':
                    onset = 'z'
                if unit == 'W' and i and units[i-1] in ('K', 'G'):
                    onset = ''
            if clusters:
                if unit == 'HH' and after in ('UH', 'UW'):
                    onset = 'f'
                if unit == 'W' and i and units[i-1] == 'S':
                    onset = ''
                if unit == 'Z' and after == 'AH' and following != 'M':
                    onset = 'j'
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
                if orthographic and unit == 'JH' and i and units[i-1] in SHORT:
                    sounds += 'Q'
                if clusters and unit == 'Z' and after is None:
                    c = 's'
                sounds += c + support
        i += 1
    if open_syllables:
        # Removing a closure before the stressed vowel shifts its byte offset.
        if accent >= 0:
            accent -= sounds[:accent].count('Q')
        sounds = sounds.replace('Q','')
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


WEIGHTS = ('close-stress', 'close-final', 'lengthen-stress', 'lengthen-final',
           'close-first', 'lengthen-first', 'shorten')
ACCENTS = ('native-accent', 'adapted-accent', 'stem-accent', 'head-accent',
           'flat-accent', 'penult-accent', 'heavy-accent', 'early-accent')


KANA_ACCENTS = frozenset(ACCENTS) - {'heavy-accent'}


def kana_choices(options):
    """Expand one project key to at most two ordered candidates."""
    if len(options) not in (3, 4, 6) or options[0] != 'kana':
        raise ValueError(f'Invalid project reading: {options}')
    choices = [tuple(options[1:3])]
    tail = options[3:]
    if tail == ['repeat']:
        choices *= 2
    elif len(tail) == 3 and tail[0] == 'also':
        choices.append(tuple(tail[1:]))
    elif tail and tail != ['attr03']:
        raise ValueError(f'Invalid project modifiers: {tail}')
    for spelling, policy in choices:
        if (not re.fullmatch('[ァ-ヶ][ァ-ヶー’]{0,14}', spelling)
                or spelling.count('’') != int(policy == 'marked')
                or (policy != 'marked' and policy not in KANA_ACCENTS)):
            raise ValueError(f'Invalid loan spelling or accent: {spelling} {policy}')
    return choices


def selection(path):
    """Normalize marked spellings, keeping the component boundary as the last option."""
    entries = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        fields = line.partition('#')[0].split()
        if not fields:
            continue
        spelling, *options = fields
        parts = spelling.split('+')
        if len(parts) > 2 or (len(parts) == 2 and min(map(len, parts)) < 3):
            raise ValueError(f'Invalid compound: {spelling}')
        key = ''.join(parts)
        project = options[:1] == ['kana']
        if "'" in key:
            # Only the normalized apostrophe within a single word is admitted.
            if (len(parts) != 1 or len(key) > 13 or not re.fullmatch("[a-z]+'[a-z]+", key)
                    or set(options).intersection(('hiss', 'rules', 'prefix'))):
                raise ValueError(f'Unsupported apostrophe spelling: {key}')
        elif not re.fullmatch('[a-z]{1,17}' if project else '[a-z]{2,13}', key):
            raise ValueError(f'Unsupported loan spelling: {key}')
        if project:
            if len(parts) != 1 or ('attr03' in options and key != 'fizz'):
                raise ValueError(f'Unsupported project key: {key}')
            kana_choices(options)
            allowed = options
        elif 'hiss' in options and len(parts) == 1:
            allowed = ['hiss']
        else:
            if 'rules' in options:
                if 'formation' in options and len(parts) == 1:
                    allowed = ['rules', 'formation']
                else:
                    allowed = ['rules', 'literal', 'joined']
            else:
                allowed = ['variant'] if len(parts) == 1 else []
                allowed.extend(['written', 'restore', 'compact', 'open'])
            if 'rules' not in options:
                if len(parts) == 1:
                    allowed.extend(['diphthong', 'reduced', 'glides', 'orthographic',
                                    'clusters', 'hiatus', 'syllabic'])
                allowed.append('left' if len(parts) == 2 else 'secondary')
            # Keep source stress until after a possible extra mora.
            # At most one weight and one accent policy may apply.
            weights = [w for w in WEIGHTS if w in options]
            accents = [a for a in ACCENTS if a in options]
            if len(weights) > 1 or len(accents) > 1:
                raise ValueError(f'Conflicting loan policies: {line}')
            if len(parts) == 1:
                allowed.extend(weights)
            # A heavy accent extends the selected source stress, including
            # secondary stress. Other contours would discard that choice.
            if 'left' not in options and ('secondary' not in options or accents == ['heavy-accent']):
                allowed.extend(accents)
            if len(parts) == 1:
                allowed.append('prefix')
        if key in entries or options != [flag for flag in allowed if flag in options]:
            raise ValueError(f'Invalid or repeated loan selection: {line}')
        if len(parts) == 2:
            options.append(spelling)
        entries[key] = options
    if not entries or list(entries) != sorted(entries):
        raise ValueError('Expected sorted spellings')
    return entries


def loan_parts(key, options):
    return options[-1].split('+') if options and '+' in options[-1] else [key]


def cmu_reading(lexicon, parts, options):
    """Adapt each component before joining so codas and support vowels survive."""
    sounds = ''
    accent = -1
    for part in parts:
        units, stress = adapt(lexicon[part], part, written='written' in options,
                              restore='restore' in options, compact='compact' in options,
                              open_syllables='open' in options, secondary='secondary' in options,
                              diphthong='diphthong' in options, reduced='reduced' in options,
                              glides='glides' in options, orthographic='orthographic' in options,
                              clusters='clusters' in options, hiatus='hiatus' in options,
                              syllabic='syllabic' in options)
        if stress < 0:
            raise ValueError(f'No requested stress in {part}')
        if not sounds or 'left' not in options:
            accent = len(sounds) + stress
        sounds += units[:-1]
    return sounds + '#', accent


def render_loans(cmudict, entries):
    """Store pronunciation data only for CMUdict and kana keys."""
    variants = [k for k, options in entries.items() if 'variant' in options]
    lexicon = pronunciations(cmudict, variants)
    hiss = hiss_readings()
    if {k for k, flags in entries.items() if 'hiss' in flags} != hiss.keys():
        raise ValueError('HISS selection differs from the checked subset')
    lines = [
        '/* Generated with tools/japanese_loan_trial.py. See NOTICE for CMUdict and HISS.',
        ' * Compatibility choices in tools/japanese_loan_keys.txt (issue 81).',
        ' * Rule entries carry only their spelling and a shared dispatch marker. */',
        'static const struct jp_loan jp_loans[] = {',
    ]
    readings = []
    kana = {}
    indices = {}
    cursor = 0
    for key, options in entries.items():
        indices[key] = cursor
        if 'hiss' in options or 'kana' in options:
            variants = [(hiss[key], 'marked')] if 'hiss' in options else kana_choices(options)
            attr = '0x03' if 'attr03' in options else '0x18'
            for spelling, policy in variants:
                index = kana.setdefault(spelling, len(kana))
                prosody = '0' if policy == 'marked' else 'JP_' + policy.upper().replace('-', '_')
                lines.append(f'    {{"{key}", JP_LOAN_KANA - {index}, {attr}, {prosody}}},')
            cursor += len(variants)
            continue
        cursor += 1
        prosody = ' | '.join('JP_' + flag.upper().replace('-', '_') for flag in options
                             if flag in WEIGHTS or flag in ACCENTS) or '0'
        parts = loan_parts(key, options)
        if 'rules' in options:
            split = len(parts[0]) if len(parts) == 2 else 0
            if 'formation' in options:
                if key not in lexicon:
                    raise ValueError(f'No independent spelling for {key}')
                marker = 'JP_LOAN_FORMATION'
            elif 'joined' in options:
                marker = 'JP_LOAN_JOINED_LITERAL' if 'literal' in options else 'JP_LOAN_JOINED'
            elif 'literal' in options:
                marker = 'JP_LOAN_LITERAL'
            else:
                marker = 'JP_LOAN_FROM_LETTERS'
            lines.append(f'    {{"{key}", {marker}, {split}, {prosody}}},')
            continue
        sounds, stress = cmu_reading(lexicon, parts, options)
        if len(sounds) > 15 or not 0 <= stress < len(sounds)-1:
            raise ValueError(f'Unsupported loan dimensions for {key}')
        lines.append(f'    {{"{key}", {len(readings)}, 0, {prosody}}},')
        readings.append(f'    {{"{sounds}", {stress}}},')
    if cursor > 32767 or len(kana) > 32763:
        raise ValueError('Loan index exceeds int16_t')
    lines.extend(['};', 'static const struct jp_loan_reading jp_cmu_readings[] = {'])
    lines.extend(readings or ['    {"", 0},'])
    lines.extend(['};', 'static const uint16_t jp_loan_kana[][16] = {'])
    for spelling in kana:
        escaped = spelling.encode('unicode_escape').decode('ascii')
        lines.append(f'    u"{escaped}",')
    lines.append('};')
    lines.extend(render_prefixes(entries, indices))
    return '\n'.join(lines + [''])


# Names and other spellings which take the same morae as an ordinary
# loan. Look these up only with the indicated capitalization.
ALIASES = {
    'CAFE': ('noun', None), 'COMPAQ': ('name', None), 'DELL': ('name', None),
    'GATEWAY': ('name', 'head'), 'LAN': ('noun', None), 'LINUX': ('name', 'flat'),
    'Lotus': ('name', None), 'MAC': ('name', None), 'MITSUBISHI': ('name', None),
    'Microsoft': ('name', None), 'NISSAN': ('name', None), 'Office': ('noun', None),
    'UNIX': ('noun', 'flat'),
}


# Conventional Japanese names and abbreviations. These project spellings
# are separate from HISS and CMUdict. Group identical readings and keep
# pronunciation independent of how the case-sensitive key is encoded.
# A marked vowel overrides the general accent patterns.
PREFIX_KANA = (
    ('AIWA', 'アイワ', 'penult'),
    ('ASEAN', 'アセアン', 'native'),
    ('Am/pm AmPm am/pm', 'エーエムピーエム', 'penult'),
    ('Aptiva', 'アプティバ', 'flat'),
    ('DENON', 'デンオン', 'flat'),
    ('END', 'エンド', 'native'),
    ('Explorer', 'エクスプローラー', 'native'),
    ('FUJITSU', 'フジツー', 'native'),
    ('J-PHONE', 'ジェーフォン', 'native'),
    ('JAF', 'ジャフ', 'native'),
    ('JOMO', 'ジョモ', 'native'),
    ('JSAT', 'ジェイサット', 'native'),
    ('NASA', 'ナサ', 'native'),
    ('NESCAFE', 'ネスカフェ', 'penult'),
    ('PIONEER', 'パイオニア', 'flat'),
    ('SANYO', 'サンヨー', 'flat'),
    ('SOTEC', 'ソーテック', 'stem'),
    ('TODO ToDo', 'トゥードゥー', 'penult'),
    ('TOSHIBA', 'トーシバ’', None),
    ('TOWA', 'トーワ', 'flat'),
    ('TUKA', 'ツーカー', 'native'),
    ('ViaVoice', 'ビアボイス', 'native'),
    ('WYSIWYG', 'ウィズィウィグ', 'head'),
    ('WebSphere', 'ウェ’ブスフィアー', None),
    ('Windows', 'ウインドーズ', 'stem'),
    ('W杯', 'ワールドカップ', 'native'),
    ('YANASE', 'ヤナセ', 'native'),
    ('e-business', 'イービジネス', 'stem'),
)
COMMON_NOUNS = {'END', 'TODO', 'ToDo', 'WYSIWYG', 'W杯'}


def render_prefixes(entries, indices):
    # Sort in analyzer byte order. The C lookup can then compare the
    # input directly, without changing its case, offsets, or punctuation.
    result = []
    rows = {}

    def add(key, index, name, stress):
        if not re.fullmatch('[A-Za-z][A-Za-z/杯-]{1,12}', key):
            raise ValueError(f'Invalid prefix {key}')
        wide = ''.join(chr(ord(c) + 0xfee0) if c.isascii() else c for c in key)
        data = wide.encode('cp932')
        if len(data) != 2 * len(key) or data in rows:
            raise ValueError(f'Invalid or repeated prefix {key}')
        if stress not in (None, 'head', 'native', 'flat', 'penult', 'stem'):
            raise ValueError(f'Unsupported prefix accent for {key}')
        accent = 'JP_' + stress.upper() + '_ACCENT' if stress else '0'
        values = ','.join(f'0x{x:02x}' for x in data)
        rows[data] = f'    {{{{{values}}}, {len(key)}, {index}, {int(name)}, {accent}}}, /* {key} */'

    for word, options in entries.items():
        if 'prefix' in options:
            add(word, indices[word], False, None)
    for word, (kind, stress) in ALIASES.items():
        add(word, indices[word.lower()], kind == 'name', stress)
    result.append('static const uint16_t jp_prefix_kana[][16] = {')
    for i, (words, kana, stress) in enumerate(PREFIX_KANA):
        if not re.fullmatch('[ァ-ヶー’]{1,15}', kana) or kana.count('’') != int(stress is None):
            raise ValueError(f'Invalid prefix reading for {words}')
        escaped = kana.encode('unicode_escape').decode('ascii')
        result.append(f'    u"{escaped}", /* {words} */')
        for word in words.split():
            add(word, -1-i, word not in COMMON_NOUNS, stress)
    keys = sorted(rows)
    if any(b.startswith(a) for a, b in zip(keys, keys[1:])):
        raise ValueError('Overlapping supplement prefixes')
    result.extend(['};', 'static const struct jp_prefix jp_prefix_loans[] = {'])
    result.extend(rows[key] for key in keys)
    return [line.encode('ascii', 'backslashreplace').decode('ascii') for line in result + ['};']]


def check_loans(cmudict):
    path = JP / 'reloq_japanese_loans.inc'
    entries = selection(KEYS)
    if path.read_text(encoding='ascii') != render_loans(cmudict, entries):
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
        print(render_loans(args.cmudict, words), end='')
