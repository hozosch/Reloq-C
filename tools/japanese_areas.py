"""Optional Japanese administrative names from e-Stat Statistics LOD. See NOTICE."""
from collections import defaultdict
import csv
import hashlib
import re
from unicodedata import normalize

from generate_japanese_naist import UNSPECIFIED, encode, katakana
from japanese_native_index import CIVIC, PLACE, QUALIFIED_AREA
from japanese_postal import DEFER, ENDINGS, accent, rows, stem_readings
from japanese_unidic import noun

DIGEST = '13897ade73da6a64ef15c41969bd48d7bd9a9e1aeb4a44ec8801219745bdd319'
CLASSES = {'Town': '町', 'Village': '村', 'District': '郡', 'City': '市',
           'CoreCity': '市', 'DesignatedCity': '市', 'SpecialCity': '市',
           'Ward': '区', 'SpecialWard': '区', 'Prefecture': '県'}
SUFFIXES = {**ENDINGS, '県': ('ケン',)}
# Kana alone provide no evidence for changing an established flat accent.
KEEP_FLAT = DEFER | {'つくば市', '宮城野区', '早良区'}
# Preserve the standalone reading where the former administrative name
# changes the suffix or vowel length. Require a specific location instead.
REQUIRE_PARENT = {'むつみ村', '仁多町', '鳴瀬町', '鶴ヶ島町', '葛生町'}


def records(source):
    """Read only the dated code records in this exact Turtle serialization."""
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError('Unexpected e-Stat StandardAreaCode.ttl')
    for block in data.decode('utf-8').split('\n<http://data.e-stat.go.jp/lod/sac/C'):
        if not re.match(r'^\d{5}-\d{8}>', block):
            continue
        kind = re.search(r'#administrativeClass>\s+<[^>]+#([A-Za-z]+)>', block)
        if not kind or kind[1] not in CLASSES:
            continue
        label = re.search(r'#label>\s+([^;]+);', block)[1]
        word, = re.findall(r'"([^"]+)"@ja(?!-)', label)
        reading, = re.findall(r'"([^"]+)"@ja-hrkt', label)
        parent = re.search(r'/isPartOf>\s+<[^>]+/sac/C(\d{5}-\d{8})>', block)
        yield block[:14], kind[1], word, katakana(reading), parent[1] if parent else ''


def choices(areas, postal, existing, supported):
    """Return one reading per (area, immediately preceding location)."""
    prefectures, districts = {}, {}
    observations = defaultdict(set)
    for code, kind, word, kana, parent in areas:
        if kind == 'Prefecture':
            prefectures[code[:2]] = word
        if kind == 'District':
            districts[code] = word
        if (word.endswith(CLASSES[kind]) and len(word) >= 3 and supported(word)
                and word not in existing and word not in KEEP_FLAT):
            observations[word].add((code[:2], parent, kana))

    # Veto an ambiguous bare name even when a locality is not eligible
    # for the postal dictionary itself. A more precise address can resolve it.
    local = defaultdict(set)
    for row in postal:
        if row[8] in observations:
            kana = normalize('NFKC', row[5])
            local[row[8], ''].add(kana)
            local[row[8], row[6]].add(kana)

    for word, variants in sorted(observations.items()):
        by_prefix = defaultdict(set)
        for code, parent, kana in variants:
            by_prefix[''].add(kana)
            by_prefix[prefectures[code]].add(kana)
            if parent in districts:
                by_prefix[districts[parent]].add(kana)
        for prefix, readings in sorted(by_prefix.items()):
            if (len(readings) != 1 or local[word, prefix] - readings
                    or (not prefix and word in REQUIRE_PARENT)):
                continue
            kana, = readings
            if re.fullmatch('[ァ-ヶー]{2,30}', kana):
                for ending in SUFFIXES[word[-1]]:
                    if kana.endswith(ending) and len(kana) > len(ending):
                        yield (word, prefix), (kana[:-len(ending)], ending)
                        break
            if not prefix:
                break  # The unqualified candidate covers all known contexts.


def pitch(stem, length, suffix):
    # The source supplies kana only. Estimate the downstep on the stem,
    # with a flat connection for -mura and three-mora stems before -cho.
    if suffix == 'ムラ' or (suffix == 'チョー' and length == 3):
        return 0
    return accent(stem, length, suffix)


def prefix_table(prefixes):
    lines = [f'#define JP_QUALIFIED_AREA {QUALIFIED_AREA}', f'#define JP_CIVIC {CIVIC}',
             'static const struct { unsigned char chars, text[20]; } jp_area_prefixes[] = {']
    for word in prefixes:
        code = word.encode('cp932')
        if not 1 <= len(word) <= 10 or len(code) != 2 * len(word):
            raise ValueError(f'Unsupported area prefix {word}')
        lines.append('    {%d, {%s}},' % (len(word), ', '.join(map(str, code))))
    lines.append('};\n')
    return '\n'.join(lines)


def civic_compounds(words, added, forms, codes):
    """Preserve both the place stem and the NAIST noun, e.g. 京都 + 市立."""
    for word in sorted(added):
        if (word, '') not in forms:
            continue
        endings = {'県': '立警庁政民人', '市': '立', '区': '立'}.get(word[-1], '')
        for last in endings:
            full = word + last
            if full in words or len(full) > 10:
                continue
            # The existing common noun supplies the full suffix, including
            # the overlapping kanji. Do not select a homonymous surname.
            head, tail = forms[word, '']
            choices = {p[4:] for p in words.get(word[-1] + last, ())
                       if p[2] == 0 and p[4:].startswith(codes[tail])}
            if len(choices) != 1:
                continue
            sounds = codes[head] + choices.pop()
            if len(sounds) <= 15:
                downstep = len(codes[head]) + 1
                added[full].append(bytes([0, 0, CIVIC, downstep]) + sounds)


def supplement(words, naist, source, postal, supported):
    selected = dict(choices(records(source), rows(postal), words, supported))
    prefixes = sorted({prefix for _, prefix in selected if prefix})
    if len(prefixes) > 255 * 255:
        raise ValueError('Too many Japanese area prefixes')
    ids = {w: divmod(i, 255) for i, w in enumerate(prefixes)}
    wanted = {(word[:-1], stem) for (word, _), (stem, _) in selected.items()}
    with naist.open(encoding='utf-8', newline='') as stream:
        stems = dict(stem_readings(wanted, csv.reader(stream)))
    forms = {}
    for (word, prefix), (stem, ending) in selected.items():
        spoken = stems.get((word[:-1], stem))
        if spoken:
            if word.startswith('龍ヶ') and spoken.startswith('リュウガ'):
                spoken = 'リューガ' + spoken[4:]
            forms[word, prefix] = spoken, 'チョー' if ending == 'チョウ' else ending
    codes = encode(s for pair in forms.values() for s in pair)
    added = defaultdict(list)
    for (word, prefix), (stem, suffix) in forms.items():
        sounds = codes[stem] + codes[suffix]
        if not codes[stem] or not codes[suffix] or len(sounds) > 15 or UNSPECIFIED in sounds:
            continue
        downstep = pitch(stem, len(codes[stem]), suffix)
        profile = noun(word, '固有名詞', sounds, downstep, {('地域', '一般')})
        if prefix:
            if profile[:3] != bytes([0, 0, 126]):
                raise ValueError(f'Cannot restore place attributes for {word}')
            profile = bytes([*ids[prefix], QUALIFIED_AREA]) + profile[3:]
        added[word].append(profile)
    civic_compounds(words, added, forms, codes)
    words.update({w: tuple(group) for w, group in added.items()})
    return dict.fromkeys(added, PLACE), prefix_table(prefixes) if prefixes else ''
