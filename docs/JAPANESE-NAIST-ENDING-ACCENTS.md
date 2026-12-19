# Issue 81 – name components and accent position

The [December 19 development build](https://github.com/hozosch/Reloq-C/actions/runs/50499291160)
uses the same 2.5.2 base and pinned NAIST and Unicode sources as the
[previous integration](JAPANESE-INTEGRATION-252.md). These changes affect
how the Japanese tables are built. They do not add a runtime predictor.
The [remaining provenance questions](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81)
still apply.

## Name components

For a proper name of three to six kanji, the new offline pass tries
an interior kanji between two complete noun spellings. Both edges need
attested NAIST readings and exactly one pair of cuts must fit the whole
name. The middle must have at least one sound and a cut cannot separate
a small kana from its preceding character. The inferred component has no
assigned accent or class. These components are tried last and require
a complete match of all morae.

Nineteen more slots can now be generated, including the readings used
in 英国女王, 女王杯, 長屋王 and 畑ヶ平. A component can span a spoken
join, as in ヤノ. The procedure does not claim that each component
is a standalone reading for its kanji.

## Two additional accent estimates

After the previous estimates have failed, `@t` considers kanji compounds
of three or more morae with the same final character. It distinguishes
a flat accent from an accent on one of the final three morae. Earlier
positions count against agreement. The selected position is measured
from the right, so the lengths of the compounds can differ.

The `@n` estimate matches script, mora count and the last two vowel nuclei.
It preserves the vowel of a length mark and the positions of nasal and
closure morae. An input without two nuclei has no prediction. Both
methods use the existing five-way spelling partition, exclude conflicting
votes and require a strict majority among at least eight distinct peers.
Neither may displace a prior exact match.

The following results score the methods separately on held-out NAIST
entries. The comparison column counts correct predictions if all the
same items were treated as unaccented.

| Source | Unambiguous pairs | Predictions | Correct | Always unaccented |
| --- | ---: | ---: | ---: | ---: |
| Written ending, spelling and length | 392,727 | 91,559 | 63,116 | 34,415 |
| Vowel nuclei, spelling and encoded reading | 394,671 | 289,936 | 203,324 | 83,888 |

These are separate populations. Migration uses only exact matches with the
compatibility target. It selects 1,014 sequences with `@t` and 303 with
`@n`. The selection still depends on the historical dictionary.

## Remaining fields

| Field | Explicit before | Explicit now |
| --- | ---: | ---: |
| Inline pronunciation | 1,112 | 1,093 |
| Accent on a generated pronunciation | 20,476 | 19,161 |
| Word class | 29,110 | 29,099 |
| First flag | 91,657 | 91,652 |
| Second flag | 38,182 | 38,170 |

Among already generated readings, 1,320 accents no longer need overrides
and none regressed. Fourteen of the 19 newly linked readings have a
generated accent. The other five need an explicit accent. Including
inline readings, the total number of explicit accents fell from 21,588
to 20,254. All five fields now come from the source profile for 28,152
of 136,733 slots. Source selection and the order of alternatives are
separate compatibility dependencies.

## Checks

Use the [pinned inputs](JAPANESE-ISSUE81-ENCODING.md#reproducing-the-native-japanese-checks)
and the two Linux x64 libraries from the integration and development builds.

```sh
python3 -B tools/measure_japanese_accent_sources.py --naist build/naist.csv
python3 -B tools/migrate_japanese_words.py --reference-source release-source --naist build/naist.csv --check
python3 -B tests/test_japanese_native_rebuild.py build/naist.csv
python3 -B tools/audit_japanese_native_sources.py --naist build/naist.csv
python3 -B tests/test_japanese_native_words.py --reference-source release-source --naist build/naist.csv --sanitize
python3 -B nvda/test_eci_japanese_252.py --previous previous/libreloq_eci.so --candidate candidate/libreloq_eci.so --all-words --jobs 3
```

The migration reproduced all tables. A separate clean build without the
historical checkout reproduced the three runtime files. The sanitized
lookup test matched all 136,733 ordered slots and 329,223 missing or empty
lookups. Both Linux and the packaged Windows DLL passed the existing
2.5.2 comparison and symbol tests.

Between the integration and development builds, 130,968 nonempty phoneme
traces matched and 19 inputs were silent with identical offsets across
128,587 spellings and 2,400 sampled contexts. All 672 indexed controls
and 28 SSML and repeat checks passed. For the 1,332 spellings with
changed field sources, all 3,996 indexed PCM comparisons matched,
including three silent outputs. To reproduce the last check, put the
previous index from commit `e6a8a0ca352284e75ceb7afadb2995158bb59c95`
in previous/japanese_words.inc.

```sh
PYTHONPATH=tools python3 -B - <<'PY'
from pathlib import Path
from compare_japanese_native import compare_part, field_changes
words = field_changes(Path('previous/japanese_words.inc'))
assert len(words) == 1332
assert compare_part(Path('previous/libreloq_eci.so'),
                    Path('candidate/libreloq_eci.so'), words) == (3996, 3)
PY
```
