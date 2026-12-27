"""Optional place names for the standalone Japanese dictionary (see NOTICE)."""
from collections import defaultdict
import csv
import hashlib
import io
import re
from unicodedata import normalize

from generate_japanese_naist import UNSPECIFIED, encode
from japanese_native_index import PLACE
from japanese_unidic import noun

DIGEST = '224830885b433754341b34d391b787398c95e705230aff267871619dc386ad57'
ENDINGS = {'市': ('シ',), '町': ('マチ', 'チョウ'), '村': ('ムラ', 'ソン'),
           '郡': ('グン',), '区': ('ク',)}
# No independent evidence for changing the existing flat readings.
DEFER = {'姫路市', '御坊市', '敦賀市', '豊中市'}


def rows(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError('Unexpected Japan Post KEN_ALL.CSV')
    with io.TextIOWrapper(io.BytesIO(data), encoding='cp932', newline='') as stream:
        yield from csv.reader(stream)


def names(records, supported):
    """Use only unambiguous municipalities and districts. A locality can veto."""
    readings = defaultdict(set)
    eligible = set()

    def add(word, kana, *, locality=False):
        if (len(word) >= 3 and word[-1] in ENDINGS and supported(word)
                and re.fullmatch('[一-鿿々ヶケノヵ]+', word)):
            readings[word].add(kana)
            if not locality:
                eligible.add(word)

    for row in records:
        word, kana = row[7], normalize('NFKC', row[4])
        add(word, kana)
        # Municipalities in a district share one column with the district.
        if word.endswith(('町', '村')) and word.count('郡') == kana.count('グン') == 1:
            district, town = word.split('郡')
            first, last = kana.split('グン')
            if first and last:
                add(district + '郡', first + 'グン')
                add(town, last)
        add(row[8], normalize('NFKC', row[5]), locality=True)
    for word in sorted(eligible - DEFER):
        if len(readings[word]) != 1:
            continue
        kana, = readings[word]
        if not re.fullmatch('[ァ-ヶー]{2,30}', kana):
            continue
        for ending in ENDINGS[word[-1]]:
            if kana.endswith(ending) and len(kana) > len(ending):
                yield word, (kana[:-len(ending)], ending)
                break


def stem_readings(wanted, naist):
    """Prefer a documented pronunciation of the exact written and spoken stem."""
    stems = defaultdict(set)
    for row in naist:
        if row[4:7] == ['名詞', '固有名詞', '地域'] and (row[0], row[11]) in wanted:
            stems[row[0], row[11]].add(row[12])
    for word, reading in sorted(wanted):
        stem = reading
        options = stems[word, reading]
        if len(options) == 1:
            stem, = options
        else:
            # Initial long vowels in e.g. 大阪狭山 and 聖籠. Avoid a
            # global long-vowel substitution across components (北相木).
            stem = re.sub('^オオ', 'オー', stem)
            stem = re.sub('^([エケゲセゼテデネヘベペメレ])イ', r'\1ー', stem)
            stem = re.sub('([オコゴソゾトドノホボポモヨロョォ])ウ(?!チ|ラ|ミ)', r'\1ー', stem)
        if re.fullmatch('[ァ-ヶー]+', stem):
            yield (word, reading), stem


def pronunciations(choices, naist):
    wanted = {(w[:-1], stem) for w, (stem, _) in choices.items()}
    pronounced = dict(stem_readings(wanted, naist))
    for w, (stem, suffix) in choices.items():
        if (w[:-1], stem) in pronounced:
            yield w, (pronounced[w[:-1], stem], 'チョー' if suffix == 'チョウ' else suffix)


def accent(stem, length, suffix):
    # The postal file contains no pitch. Use the NAIST regional suffix
    # connections C4 (村, flat) and C3 (last eligible syllable of the stem).
    if suffix == '村':
        return 0
    if length > 1 and (stem.endswith(('ン', 'ッ', 'ー')) or
                       re.search('[アカガサザタダナハバパマヤラワャァ]イ$', stem)):
        return length - 1
    return length


def supplement(words, naist, source, supported):
    choices = {w: pair for w, pair in names(rows(source), supported) if w not in words}
    with naist.open(encoding='utf-8', newline='') as stream:
        readings = dict(pronunciations(choices, csv.reader(stream)))
    codes = encode(s for pair in readings.values() for s in pair)
    added = {}
    for w, (stem, suffix) in readings.items():
        sounds = codes[stem] + codes[suffix]
        if not codes[stem] or not codes[suffix] or len(sounds) > 15 or UNSPECIFIED in sounds:
            continue
        pitch = accent(stem, len(codes[stem]), w[-1])
        words[w] = (noun(w, '固有名詞', sounds, pitch, {('地域', '一般')}),)
        added[w] = PLACE
    return added
