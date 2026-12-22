# Japanese function words after dev86

This is a feasibility study for [issue 81](https://github.com/hozosch/Reloq-C/issues/81).
The [dev86 counter changes](JAPANESE-COUNTERS-86.md) leave both function-word
dictionaries in use. The forward lookup handles known phrases. The reverse
lookup helps analyze unknown words. Its keys appear in reverse character
order, while its morae are already in speaking order.

## Candidate readings

The reverse dictionary has 510 records under 327 spellings, excluding
the initialization record. There are 331 distinct spelling and reading
pairs. Four spellings have two readings each, namely う, 方, 時 and 来.
A test of each distinct pair and each record gave the following results.

| First matching source | Pairs | Records |
| --- | ---: | ---: |
| Direct hiragana conversion | 247 | 405 |
| Particle or vowel adjustment | 20 | 31 |
| Whole NAIST spelling with one candidate sound sequence | 18 | 25 |
| Whole NAIST spelling with multiple candidate sequences | 25 | 25 |
| NAIST component with one candidate sequence | 1 | 1 |
| NAIST component with multiple candidate sequences | 17 | 19 |
| No matching proposal | 3 | 4 |
| Total | 331 | 510 |

The spelling rules, including は as wa and へ as e in particle positions,
can supply 267 pairs. With the 19 single-candidate matches this gives
286 pairs for a first implementation. Another 42 have the required sound
sequence among multiple candidates. Selecting a matching candidate by
looking at the old answer measures coverage only. It leaves the choice of
reading, grammatical role, accent and attachment unresolved. Some NAIST
matches can come from different word classes. The vowel rules were tested
on this inventory and have no demonstrated accuracy on arbitrary text.

The three missing proposals are the vowel extension for one use of う,
the reading of 否 as *goto* in this resource, and 申し上ぐ. In particular,
a standalone input in the ECI frontend can follow a different dictionary
path. These are internal readings, so changing them on the basis of an
isolated utterance could affect other phrases.

The next comparison should retain the two search directions, alternatives,
candidate order and behavior of long vowel marks. Record the candidates
before and after known and unknown words, then compare full sentences,
accent positions and ECI indices. No function-word reading was changed
by this experiment. The inventory, overlap between the two lookup paths
and the attachment fields still need separate provenance review.

## Reproduction

Run from the [dev86 source](https://github.com/hozosch/Reloq-C/tree/42228d22a295328c794a1da1fec425680299723c)
with the pinned Open JTalk NAIST CSV in the repository root as
`naist.csv`. The experiment reads the retained reverse dictionary as the
comparison target. It makes no changes to the runtime tables.

```sh
PYTHONPATH=tools python3 -B - <<'PY'
import csv
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path
from audit_issue81_payloads import arrays
from generate_japanese_naist import JP, DIGEST, encode

# The reverse search stores keys backwards and readings in speaking order.
blob = dict(arrays(JP / 'rom_tables_jajp.c', 'dictman_tables'))['dictman_tables'][:6728]
seen, entries = set(), []

def visit(start, tail):
    while start not in seen:
        seen.add(start)
        word = blob[start:start+2].decode('cp932') + tail
        child, flags, sibling = blob[start+2:start+5]
        pos = start+5
        for _ in range(flags >> 4):
            size = blob[pos]
            assert 6 <= size <= 14 and pos+size <= len(blob)
            entries.append((word, blob[pos+6:pos+size]))
            pos += size
        if child:
            assert pos == start+2+child
            visit(pos, word)
        skip = (flags & 15)*256+sibling
        if not skip:
            return
        start += 3+skip

for offset in range(2, 168, 2):
    index = int.from_bytes(blob[offset:offset+2], 'big')
    if index not in (0, 65535):
        visit(168+index, '')
words = {w for w, _ in entries}
pairs = set(entries)
assert (len(entries), len(words), len(pairs)) == (510, 327, 331)

def katakana(word):
    return ''.join(chr(ord(c)+96) if 'ぁ' <= c <= 'ん' else c for c in word)

def particle(word):
    k = katakana(word)
    if k in ('ハ', 'ヘ'):
        return {'ハ':'ワ', 'ヘ':'エ'}[k]
    k = re.sub('(ニ|デ|コソ|ヨウ)ハ', r'\1ワ', k)
    k = re.sub('([ヨソ])ウ$', r'\1ー', k)
    return k.replace('ヨウ', 'ヨオ').replace('ドウ', 'ドオ').replace('セイ', 'セエ')

plain = {w:katakana(w) for w in words if re.fullmatch('[ぁ-んー]+',w)}
alternates = {w:particle(w) for w in plain}
source = Path('naist.csv')
assert hashlib.sha256(source.read_bytes()).hexdigest() == DIGEST
naist = defaultdict(set)
with source.open(encoding='utf-8', newline='') as f:
    for row in csv.reader(f):
        if row[0] in words:
            naist[row[0]].update(k for k in row[11:13] if re.fullmatch('[ァ-ヴー]+', k))
sounds = encode(set(plain.values()) | set(alternates.values()) |
                {k for candidates in naist.values() for k in candidates})

def bucket(w, m):
    if w in plain:
        if sounds[plain[w]] == m:
            return 'direct'
        if sounds[alternates[w]] == m:
            return 'particle or vowel'
    candidates = {sounds[k] for k in naist[w]}
    if m in candidates:
        return 'NAIST single' if len(candidates) == 1 else 'NAIST multiple'
    return 'open'

# Only split where one central span contains all kanji.
def segments(word):
    for i in range(len(word)):
        for j in range(i+1, len(word)+1):
            left, center, right = word[:i], word[i:j], word[j:]
            if re.fullmatch('[ぁ-んー]*', left+right) and re.search('[一-龠]', center):
                yield left, center, right

pending = {w for w, m in pairs if bucket(w, m) == 'open'}
cores = {center for w in pending for _, center, _ in segments(w)}
citations = defaultdict(set)
with source.open(encoding='utf-8', newline='') as f:
    for row in csv.reader(f):
        text = row[0]
        if not text:
            continue
        for k in row[11:13]:
            if not re.fullmatch('[ァ-ヴー]+', k):
                continue
            if text in cores:
                citations[text].add(k)
            if (row[4] == '動詞' and text[:-1] in cores and text[-1] in 'うくぐすつぬぶむる'
                    and k.endswith(katakana(text[-1])) and len(k) > 1):
                citations[text[:-1]].add(k[:-1])

def candidates(w):
    for left, center, right in segments(w):
        for k in citations[center]:
            joined = particle(left) + k + katakana(right)
            yield joined
            yield re.sub('([オコゴソゾトドノホボポモヨロョ])ウ', r'\1オ', joined)

sounds.update(encode({k for w in pending for k in candidates(w)}))
def tier(w, m):
    value = bucket(w, m)
    if value != 'open':
        return value
    pool = {sounds[k] for k in candidates(w)}
    if m in pool:
        return 'compound single' if len(pool) == 1 else 'compound multiple'
    return 'open'

for sample in (pairs, entries):
    print(Counter(tier(w, m) for w, m in sample))
print(sorted(w for w, m in pairs if tier(w, m) == 'open'))
PY
```
