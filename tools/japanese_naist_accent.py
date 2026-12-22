"""Offline accent alternatives from other spellings in the pinned NAIST CSV.

The estimator never reads an engine, compatibility index or reference
accent. Partition by spelling so all senses of a word stay together.
"""
from collections import Counter, defaultdict
import csv
import re
from zlib import crc32


def form_default(row, stem, compound, word, value):
    """Propose an accent for a selected form using the final NAIST row."""
    from generate_japanese_naist import UNSPECIFIED
    ending = row[0][:-1] if stem else row[0]
    if not ending or not word.endswith(ending) or len(value) < 2:
        return None
    pos, group, form = row[4], row[8], row[9]
    godan = group.startswith('五段')
    verb = pos == '動詞' and (godan or group.startswith('一段'))
    if verb and not stem and (form == '仮定形' or (godan and form == '命令ｅ')):
        # ReLoq's final-mora convention for these grammatical forms.
        return len(value) - 1
    if value[0] != UNSPECIFIED:
        return None
    # Missing accents can arise when a compound has no join tag or when
    # dropping the last kana would leave a stem's accent outside the word.
    if verb:
        if stem or form in ('未然形', '体言接続特殊２'):
            return len(value) - 1
        if compound and godan and form == '連用形':
            return 0
    if pos == '形容詞' and (stem or form == 'ガル接続'):
        return len(value) - 1
    if compound and ending == 'さ' and pos == '副詞':
        return 0
    return None


def form_defaults(path, rows):
    """Apply planner defaults before trying statistical accent proposals.

    Keep the raw NAIST analyses available to the independent source audit.
    """
    from generate_japanese_naist import split_key
    heads = defaultdict(list)
    for seq in rows:
        key = split_key(seq[-1])[0]
        if re.fullmatch('[1-9][0-9]*r?s?v?', key):
            heads[int(re.match('[0-9]+', key)[0])].append((seq, 's' in key))
    with path.open(encoding='utf-8', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            for seq, stem in heads.get(i, ()):
                word, value = rows[seq]
                accent = form_default(row, stem, len(seq) > 1, word, value)
                if accent is not None:
                    rows[seq] = word, bytes([accent]) + value[1:]


def fold(word):
    return crc32(word.encode('utf8')) % 5


def script(word):
    if re.fullmatch('[一-鿿々豈-﫿]+', word):
        return 'kanji'
    if re.fullmatch('[ァ-ヶー・]+', word):
        return 'katakana'
    if re.fullmatch('[ぁ-ゖー]+', word):
        return 'hiragana'
    if re.search('[ぁ-ゖ]$', word):
        return 'inflected'
    return 'mixed'


def features(word, length):
    kind = script(word)
    if len(word) >= 2:
        yield length, kind, word[-2:]
    yield length, kind, word[-1]
    yield length, kind, len(word)
    yield length, kind, None
    yield length, None, None


def samples(path):
    # Repeated analyses of the same spelling and accent get one vote.
    seen = set()
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            if not re.fullmatch('[0-9]+/[0-9]+', row[13]) or not row[0]:
                continue
            accent, n = map(int, row[13].split('/'))
            item = row[0], n, accent
            if 0 <= accent <= n <= 15 and item not in seen:
                seen.add(item)
                yield item


def estimate(path, targets):
    """Return one estimate per (spelling, mora count), without self-votes."""
    wanted = {f for word, n in targets for f in features(word, n)}
    totals = defaultdict(Counter)
    held_out = defaultdict(Counter)
    for word, n, accent in samples(path):
        group = fold(word)
        for f in features(word, n):
            if f in wanted:
                totals[f][accent] += 1
                held_out[f, group][accent] += 1
    result = {}
    for word, n in targets:
        group = fold(word)
        for f in features(word, n):
            votes = totals[f] - held_out[f, group]
            if sum(votes.values()) >= 8:
                result[word, n] = min(votes, key=lambda a: (-votes[a], a))
                break
    return result


def predictions(path, rows):
    estimates = estimate(path, {(w, len(v)-1) for w, v in rows.values()})
    result = {}
    for seq, (word, value) in rows.items():
        n = len(value) - 1
        if len(seq) == 1 and seq[0].startswith(('u', 'e')):
            # Project default for isolated character readings.
            result[seq] = 0
        elif (word, n) in estimates:
            result[seq] = estimates[word, n]
    return result


def endings(sounds):
    # Keep at least one preceding mora outside the suffix.
    for size in (3, 2):
        if len(sounds) > size:
            yield len(sounds), sounds[-size:]


def ending_votes(rows, samples, features=endings):
    """One vote per spelling for an unambiguous accent on a shared sound sequence."""
    wanted = {key for _, value in rows.values() for key in features(value[1:])}
    votes = defaultdict(dict)
    for word, sounds, accent in samples:
        for key in features(sounds):
            if key in wanted:
                by_word = votes[key]
                if by_word.setdefault(word, accent) != accent:
                    by_word[word] = None
    predictions = majority(votes)
    result = {}
    for seq, (word, value) in rows.items():
        for key in features(value[1:]):
            if (key, fold(word)) in predictions:
                result[seq] = predictions[key, fold(word)]
                break
    return result


def spoken_samples(path, rows, *, cross_length=False):
    from generate_japanese_naist import encode
    lengths = (range(3, 16) if cross_length else
               {len(value)-1 for _, value in rows.values() if len(value) >= 3})
    if not lengths:
        return
    samples = []
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.reader(stream):
            if not row[0] or not re.fullmatch('[0-9]+/[0-9]+', row[13]):
                continue
            accent, n = map(int, row[13].split('/'))
            if (n in lengths and 0 <= accent <= n <= 15
                    and re.fullmatch('[ァ-ヶー]{1,30}', row[12])):
                samples.append((row[0], row[12], n, accent))
    codes = encode(kana for _, kana, _, _ in samples)
    for word, kana, n, accent in samples:
        if len(codes[kana]) == n:
            yield word, codes[kana], accent


def ending_predictions(path, rows):
    """Estimate pitch from spoken endings, independent of written endings."""
    return ending_votes(rows, spoken_samples(path, rows))


def onsets(sounds):
    if len(sounds) >= 3:
        yield len(sounds), sounds[:2]


def onset_predictions(path, rows):
    return ending_votes(rows, spoken_samples(path, rows), onsets)


def rhythm(word, sounds):
    """Preserve length, nasal and closure positions, ignoring segment identity."""
    pattern = bytes(m if m in (253, 254) else 240 if 240 <= m <= 244 else 0
                    for m in sounds)
    return script(word), len(word), pattern


def nucleus_key(word, sounds):
    """Match the two final vowel nuclei, preserving long vowels and codas."""
    tail = []
    nuclei = 0
    for mora in reversed(sounds):
        if mora in (253, 254) or 240 <= mora <= 244:
            tail.append(mora)
        else:
            tail.append(mora % 8)
            nuclei += 1
            if nuclei == 2:
                return script(word), len(sounds), tuple(reversed(tail))
    return None


def dependent(mora):
    return mora in (253, 254) or 240 <= mora <= 244


def initial_rhythm(word, sounds):
    """Match the initial written character and syllable lengths."""
    return script(word), word[0], bytes(map(dependent, sounds))


def written_rhythm(word, sounds):
    """Group a written ending by its pattern of dependent morae."""
    # A long vowel, closure and syllabic nasal all extend a syllable.
    pattern = bytes(map(dependent, sounds))
    return script(word), word[-1], pattern


def initial_mora(word, sounds):
    return script(word), len(sounds), sounds[0]


def rhythm_votes(rows, samples, features=rhythm):
    keys = {seq: (features(w, v[1:]), fold(w)) for seq, (w, v) in rows.items() if len(v) >= 3}
    wanted = {k for k, _ in keys.values() if k is not None}
    votes = defaultdict(dict)
    for word, sounds, accent in samples:
        key = features(word, sounds)
        if key in wanted and votes[key].setdefault(word, accent) != accent:
            votes[key][word] = None
    estimates = majority(votes)
    return {seq: estimates[key] for seq, key in keys.items() if key in estimates}


def rhythm_predictions(path, rows):
    return rhythm_votes(rows, spoken_samples(path, rows))


def nucleus_predictions(path, rows):
    return rhythm_votes(rows, spoken_samples(path, rows), nucleus_key)


def written_rhythm_predictions(path, rows):
    return rhythm_votes(rows, spoken_samples(path, rows), written_rhythm)


def initial_predictions(path, rows):
    return rhythm_votes(rows, spoken_samples(path, rows), initial_mora)


def initial_rhythm_predictions(path, rows):
    return rhythm_votes(rows, spoken_samples(path, rows), initial_rhythm)


def relative_ending_votes(rows, samples):
    """Compare two final morae across lengths, within a single script.

    Keep flat accents distinct from accents on the final three morae.
    Earlier accents count against agreement. Never put a new accent on
    a closure, nasal or vowel extension.
    """
    keys = {seq: ((script(w), v[-2:]), fold(w))
            for seq, (w, v) in rows.items() if len(v) >= 4}
    wanted = {k for k, _ in keys.values()}
    votes = defaultdict(dict)
    for word, sounds, accent in samples:
        if len(sounds) < 3:
            continue
        key = script(word), sounds[-2:]
        if key in wanted:
            distance = min(len(sounds)-accent+1, 4) if accent else 0
            if votes[key].setdefault(word, distance) != distance:
                votes[key][word] = None
    estimates = majority(votes)
    result = {}
    for seq, key in keys.items():
        distance = estimates.get(key, 4)
        value = rows[seq][1]
        if distance == 0:
            result[seq] = 0
        elif distance < 4 and not dependent(value[-distance]):
            result[seq] = len(value) - distance
    return result


def relative_ending_predictions(path, rows):
    # All source lengths must participate even for a single selected row.
    return relative_ending_votes(rows, spoken_samples(path, rows, cross_length=True))


def tail_votes(rows, samples):
    """Generalize a Japanese compound ending across different mora counts.

    Preserve flat accents. Project an accent in the final three positions
    back from the right edge. Other accents count against agreement.
    """
    votes = defaultdict(dict)
    keys = {seq: (w[-1], fold(w)) for seq, (w, v) in rows.items()
            if len(w) >= 2 and script(w) == 'kanji' and len(v) > 3}
    wanted = {k for k, _ in keys.values()}
    for word, n, accent in samples:
        if len(word) < 2 or word[-1] not in wanted or n < 3 or script(word) != 'kanji':
            continue
        position = min(n - accent + 1, 4) if accent else 0
        by_word = votes[word[-1]]
        if by_word.setdefault(word, position) != position:
            by_word[word] = None
    estimates = majority(votes)
    result = {}
    for seq, key in keys.items():
        position = estimates.get(key, 4)
        if position < 4:
            result[seq] = len(rows[seq][1]) - position if position else 0
    return result


def tail_predictions(path, rows):
    return tail_votes(rows, samples(path))


def majority(votes):
    """Require a strict majority and eight distinct non-conflicting peers."""
    predictions = {}
    for key, by_word in votes.items():
        total = Counter()
        held_out = defaultdict(Counter)
        for word, accent in by_word.items():
            if accent is not None:
                total[accent] += 1
                held_out[fold(word)][accent] += 1
        for group in range(5):
            support = total - held_out[group]
            n = sum(support.values())
            if n >= 8:
                accent, count = support.most_common(1)[0]
                if 2*count > n:
                    predictions[key, group] = accent
    return predictions


def prefixes(word, n):
    for size in (2, 1):
        if len(word) > size:
            yield word[:size], n, script(word)


def prefix_predictions(path, rows):
    """Try a written prefix of a different spelling of the same mora count."""
    wanted = {k for word, value in rows.values() for k in prefixes(word, len(value)-1)}
    votes = defaultdict(dict)
    for word, n, accent in samples(path):
        for key in prefixes(word, n):
            if key in wanted:
                by_word = votes[key]
                if by_word.setdefault(word, accent) != accent:
                    by_word[word] = None
    estimates = majority(votes)
    result = {}
    for seq, (word, value) in rows.items():
        for key in prefixes(word, len(value)-1):
            if (key, fold(word)) in estimates:
                result[seq] = estimates[key, fold(word)]
                break
    return result


# Try alternatives in order. Never let a later proposal replace an
# existing exact match. All callers share the same recipe markers.
ESTIMATORS = {'@': predictions, '@m': ending_predictions, '@p': prefix_predictions,
              '@r': rhythm_predictions, '@s': onset_predictions,
              '@t': tail_predictions, '@n': nucleus_predictions,
              '@h': written_rhythm_predictions, '@i': initial_predictions,
              '@b': initial_rhythm_predictions, '@e': relative_ending_predictions}
