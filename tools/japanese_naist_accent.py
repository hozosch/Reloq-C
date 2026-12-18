"""Offline accent alternatives from other spellings in the pinned NAIST CSV.

The estimator never reads an engine, compatibility index or reference
accent. Partition by spelling so all senses of a word stay together.
"""
from collections import Counter, defaultdict
import csv
import re
from zlib import crc32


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
