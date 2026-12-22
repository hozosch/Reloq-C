# Issue 81 – Japanese numbers and counters in dev85

The [dev86 report](JAPANESE-COUNTERS-86.md) covers the subsequent removal
of the two counter blocks, additional tests and remaining compatibility
accents. The results and commands below refer to dev85.

[Development build](https://github.com/hozosch/Reloq-C/actions/runs/51101519759)
at [607c56f](https://github.com/hozosch/Reloq-C/commit/607c56f14b096c9056da6ba34f4a11e767ea6c36)
continues the [dev84 integration](JAPANESE-INTEGRATION-270.md). The proposed
release target for the completed [issue 81](https://github.com/hozosch/Reloq-C/issues/81)
work is **3.0.0**. The test add-on keeps the development version 2.7.1-dev85.
The published 2.7.0 packages are unchanged. All five jobs passed, including
the check of the ten published packages and the Windows comparison of
the two NVDA DLLs. The [NVDA test artifact](https://github.com/hozosch/Reloq-C/actions/runs/51101519759/artifacts/17564268586)
is available while GitHub retains it.

## Numerals

The scanner recognizes kanji numerals through the project's Unicode/JIS
decoder. Both the input reader and the dictionary search use the same
classification. Full-width digits use the existing range test. The decimal,
fraction, range, bracket and grouping symbols map directly to parser tokens.

[generate_japanese_numbers.py](../tools/generate_japanese_numbers.py) selects
19 stems and two alternatives from the numeric nouns of the pinned NAIST-JDIC
CSV. Each generated entry identifies the source row. The mora encoder checks
the length against the pronunciation and accent fields. The two alternatives
provide シチ in a range and レー at a decimal point.

[The number rules](../vendor/openevv61/rom/jajp/reloq_japanese_numbers.h)
compose a digit with a small place value, including voicing in 三百 and
三千 and gemination in 六百, 八百 and 八千. The reader groups by powers
of ten thousand, attaches 万, 億 and 兆 to the previous word and retains
the source positions of the groups. When a number is spelled out in pairs,
ニ and ゴ use a long vowel. An unpaired final digit keeps its normal
length. Group accents, forms after a range marker and the split positions
were checked against the existing planner.

## Counter vocabulary

The [input list](../tools/japanese_counter_sources.txt) selects 519 entries
for 517 spellings. 着 and 度 each have two entries. The first column is the
one-based ID of the retained joining record. This selection, its order and
the mapping to joining records remain compatibility decisions. The
[generator](../tools/generate_japanese_counters.py) does not read the
historical dictionary. It checks the input digest, character order, maximum
number of matching prefixes, and the capacity of the planner's records.

| Source of the pronunciation | Entries |
| --- | ---: |
| NAIST row with the same spelling | 430 |
| Other NAIST spelling, such as ＫＢ using キロバイト | 21 |
| Direct katakana | 6 |
| Compounds with 月余り or 国語 | 12 |
| Locally specified unit and compound readings | 46 |
| Explicit compatibility readings marked with ! | 4 |

The four marked entries preserve the observed pronunciation of ｋΩ,
ウォン, フィート and 呎. They require separate review. The 430 direct
matches use 428 distinct NAIST rows because the two entries for each
of 着 and 度 share a base reading. Of those 430 matches, 341 use NAIST
rows classified as counters. The others use their pronunciation only.
NAIST attribution is recorded in [NOTICE](../NOTICE). The generated data ship with the core. Lookup finds the first matching
character by binary
search, checks the remaining input length and returns matching prefixes
in the existing order.

## What remains

The original-derived joining records occupy 2,080 bytes. The counter
inflections, onset changes and pitch rules occupy another 652 bytes.
The 519 active records have 90 distinct combinations of fields. Any
replacement must allow different meanings of the same spoken form.

For example, the ECI output pronounces 3回 as *sankai* and 3階 as
*sangai*. For 1回 and 1階 the sounds match but the accent differs.
The 519 entries have 365 distinct base pronunciations. Of the 97
pronunciations shared by several entries, 23 groups covering 65
entries give different sounds or accents in at least one of the
25 tested contexts. This comparison excludes the length of the
written spelling. Matching the other contexts does not establish
that the remaining groups are interchangeable.

### Testing the existing NAIST compound accent policy

A separate experiment used the NAIST join tags of the 430 direct
matches to predict the first field of the joining record. It used
the existing `join_accent` policy in
[generate_japanese_naist.py](../tools/generate_japanese_naist.py).
C1 predicts the counter's accent or a flat group for an unaccented
counter. C2 places the accent on its first mora, C3 at the boundary
and C4 gives a flat group. The other eight inputs have no independent
proposal for this field.

| NAIST tag | Predictions | Same field | Different field |
| --- | ---: | ---: | ---: |
| C1 | 164 | 144 | 20 |
| C2 | 69 | 49 | 20 |
| C3 | 167 | 149 | 18 |
| C4 | 22 | 10 | 12 |
| Total | 422 | 352 | 70 |

In a local test build, substituting all 422 predictions for just that
field changed 1,489 of the 12,975 joins. All 70 disagreements affected
at least one tested result. **Dev85 keeps the existing joining records.**
The 352 equivalent predictions are candidates for a future partial
replacement. The selection of those cases would still need provenance
review.

Even with the same NAIST pronunciation, accent, length and joining tag,
14 groups covering 31 direct matches differ in at least one joined
reading. For instance, 件 and 県 both have ケン, 1/2 and C3. ReLoq
reads 3件 with a voiced onset and 3県 with an unvoiced one. A model
that only receives those NAIST fields cannot reproduce both results.

### Exact binary checks

The seven complete historical blocks below occur in both the 2.7.0
and dev84 Linux x64 libraries. The dev85 Linux x64 library and the Windows
x64 DLL built for the NVDA add-on contain none of the seven full sequences.

| Block | Bytes |
| --- | ---: |
| Digit and unit pairs | 120 |
| Number readings | 360 |
| Counter dictionary | 5,808 |
| Character groups and adjacent unused bytes | 123 |
| Kanji list and padding | 41 |
| Token conversion | 32 |
| Reading index | 20 |

The 6,504 bytes describe the old blocks. The new implementation has
its own code and data. A change to one block also breaks the former
25,304-byte aggregate match, so the audit now checks the subranges.
It still finds the function words, phrase links, accent prefix, word
classes, phrase data and both counter blocks. Number segmentation,
normalization, the compatibility choices above and the
[other language and engine dependencies](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81)
remain under review. The binary checks do not determine redistribution rights.

## Verification

The native probe compares all 65,536 possible byte pairs, 55,971
positional, serial and normalized number inputs and 787 counter lookup
keys against 2.7.0. It checks the ordered candidates and 12,975 joins
(519 entries with 25 endings or contexts), including morae, accents and
source lengths. It also checks selected readings directly against kana.
The clean rebuild reproduces all five native and numeric tables from
the declared inputs in a temporary directory.

The ECI regression test checked 98 phrases in all three number modes
against 2.7.0. All 294 comparisons were byte-identical on Linux x64
and all 294 were byte-identical on Windows x64, including ECI positions.
The packaged Windows DLL also passed 661 repetition tests in 17 dialects.
An additional Linux x64 comparison combined each of the
517 spellings with 1, 3, 6, 8 and 10 in all three modes. All 7,755
utterances matched both 2.7.0 and dev84 in PCM and ECI positions.
The full comparison with dev84 matched 130,968 phoneme traces and
confirmed 19 silent inputs across 128,587 spellings and 2,400 sentence
contexts. It also passed 672 indexed audio comparisons and 28 SSML
and repetition checks. The 1,020 cross-dialect comparisons described
in the [integration report](JAPANESE-INTEGRATION-270.md#additional-checks-against-270)
matched 2.7.0. These are automated comparisons.

In a local Linux x64 timing check the median time from calling the ECI
wrapper to its first PCM callback was 0.290 ms for dev84 and 0.288 ms
for dev85. The test alternated which library ran first, with four
warm-up rounds followed by 128 rounds of 12 inputs each. The median
paired difference was below 0.001 ms. This measures a warm engine in
memory and excludes screen reader queues and device playback.

Use the 2.7.0 checkout in release-source, its Linux library in release,
the dev84 library in previous and the same verified naist.csv as the
[development workflow](../.github/workflows/japanese-integration-270.yml).

```sh
make -C eci -j4 libreloq_eci.so PROVIDER_LTO=-flto=4
lib=eci/libreloq_eci.so
python3 -B tools/generate_japanese_numbers.py naist.csv --check
python3 -B tools/generate_japanese_counters.py naist.csv --check
python3 -B tests/test_japanese_native_rebuild.py naist.csv
python3 -B tests/test_japanese_numbers.py --reference-source release-source --naist naist.csv --sanitize
python3 -B tests/test_japanese_numbers.py --release release/libreloq_eci.so --candidate "$lib"
python3 -B nvda/test_eci_japanese_252.py --previous previous/libreloq_eci.so --candidate "$lib" --all-words --jobs 4
python3 -B tests/check_legacy_japanese_numbers_absent.py --expect-present release/libreloq_eci.so
python3 -B tests/check_legacy_japanese_numbers_absent.py "$lib"
python3 -B tools/audit_issue81_payloads.py --reference-source release-source release/libreloq_eci.so previous/libreloq_eci.so "$lib"
```

To check homophones and repeat the additional Linux counter audio comparisons
with all three libraries in the same process, run the following from the
repository root.

```sh
PYTHONPATH=nvda:tools:tests python3 -B - <<'PY'
from collections import defaultdict
from pathlib import Path
import subprocess
import tempfile
from generate_japanese_counters import counter_rows
from test_japanese_numbers import compile_probe
from compare_japanese_native import EciIndex, voices, render
from _reloq_eci_direct import NUMBER_READING

words = sorted({w for w, _, _ in counter_rows(Path('naist.csv'))})
payload = b''.join(bytes([len(w)]) + w.encode('shift_jis') for w in words)
with tempfile.TemporaryDirectory() as tmp:
    probe = Path(tmp) / 'probe'
    compile_probe(Path.cwd(), probe, False)
    out = subprocess.check_output([probe, 'counters'], input=payload).decode()
groups = defaultdict(list)
for word, block in zip(words, out.split('matches ')[1:], strict=True):
    for entry in block.split('class ')[1:]:
        header, *joins = entry.splitlines()
        key, length, base = header.split()
        if int(length) == len(word):
            assert len(joins) == 25
            groups[base].append(tuple(line.partition(':')[2] for line in joins))
distinct = [group for group in groups.values() if len(set(group)) > 1]
assert (len(groups), len(distinct), sum(map(len, distinct))) == (365, 23, 65)

paths = [Path(p) / 'libreloq_eci.so' for p in ('release', 'previous', 'eci')]
with voices(*paths) as engines:
    for mode in range(3):
        for engine in engines:
            engine.set_parameter(NUMBER_READING, mode)
        for digit in ('1', '3', '6', '8', '10'):
            for word in words:
                parts = [EciIndex(1), digit+word, EciIndex(2), 'です。', EciIndex(3)]
                a, b, c = [render(engine, parts) for engine in engines]
                assert a == b == c and a[0] and a[1][1][1] > 0, (mode, digit, word)
                assert a[1][-1] == (3, len(a[0]))
print(len(words)*15, 'utterances matched across all three builds')
PY
```
