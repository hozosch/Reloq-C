# Japanese word connections in 3.0 development

The first attribute of a dictionary candidate formerly carried three bits
that had no effect on a Japanese word or its neighbours. The new index
drops these bits for every candidate, including inline readings.
For example, アイコン has a generated value of 0x1d and a reference value
of 0x18. Both specify the same connections, so the generated value alone
suffices after dropping the three low bits.

## What the planner reads in dev1

* In `jpath.c`, `jp_CheckAdFlag` examines bits 0x08, 0x10, 0x20 and
  0x40. Its tests on the intersection of two bytes compare the result
  with 8. The low three bits therefore cannot affect either outcome.
* `jp_SetWordAttr` also examines 0x80 when the second byte contains 0x41.
  The combined mask is 0xf8. All eight bits of the second byte stay intact.
* The original dictionary reader for offline audits retains the full
  byte. The migration and the generated pronunciation profiles apply
  the mask independently. The selected NAIST recipes are unchanged.
  A diagnostic dump of the new index now prints the reduced first byte.

## Class-specific connections in dev2

The generator and the migration tool each keep the features their own
word class needs. A class supplied by the compatibility index can differ
from the predicted class. Any additional features that class needs are
still stored. The runtime planner is unchanged.

* Plain words and modifiers (POS 0–75) need the two affix permissions
  and the matching flag in the first byte. POS 120 needs the matching
  flag. Both groups keep the join bit when the second byte contains
  0x41. Short POS 0 readings also keep it because the hiragana check can
  supply 0x41 after lookup. These groups can discard second-byte bit 0x10.
* Affixes (POS 76–85) use the matching bit and the full second byte.
* Name components (POS 118, 119 and 126) retain the five first-byte
  features and the second-byte flags for pruning, katakana analysis
  and single-word paths. Other positions keep the dev1 representation.

## Measured change

The [2.7.0 integration](JAPANESE-INTEGRATION-270.md) describes the
baseline used through dev90. Each column covers the same 136,733 ordered
candidates. More than one row may apply to an individual candidate.

| Property | dev90 | 3.0 dev1 | 3.0 dev2 |
| --- | ---: | ---: | ---: |
| Generated pronunciation | 135,702 | 135,702 | 135,702 |
| First attribute supplied by profile | 47,686 | 69,551 | 72,679 |
| Second attribute supplied by profile | 100,704 | 100,704 | 112,664 |
| Both attributes supplied by profile | 41,951 | 59,445 | 63,451 |
| All fields supplied by profile | 35,507 | 49,651 | 52,428 |
| First attribute stored separately (including inline) | 89,047 | 67,182 | 64,054 |
| Second attribute stored separately (including inline) | 36,029 | 36,029 | 24,069 |
| Compatibility file size in bytes | 841,795 | 735,728 | 712,844 |

Dev1 dropped 21,865 individual attributes. Dev2 drops another 15,088.
The number of spellings, selected source sequences, readings, accents
and their order are unchanged. Fully generated fields can still belong to
a reference-selected spelling or analysis. The 1,031 inline readings,
remaining compatibility fields, grammar, selection and other language
modules still need review for issue 81.

## Writing planned morae

The writer in `reloq_japanese_mora_output.h` composes each sound from
the onset and vowel already used by the kana encoder. It handles glides,
gemination and length across accent marks. It scans the existing output
once per run. This replaces the 1,800-byte block of kana and romanization
tables, including unused rows. The comparison executable alone links the
old writer and its tables from the 2.7.0 checkout.

## Reading annotations and geminated stems in dev3

The annotation parser now constructs hiragana from an onset, optional
glide and vowel. It uses the project JIS encoder for the resulting kana
and four currency names. This removes the 1,631-byte sound and kana block
and the 65-byte block containing those names. The latter was also present
as unused bytes after the terminator of a telephone delimiter. The binary
checks cover both copies. The parser reads a counted
input, including the final group, without requiring a trailing byte.

For a single kanji before って, the planner now checks all the inflection
classes at the root of the word index. Six compatibility exceptions retain
the separate particle analysis. This replaces a linear scan of a 1,140-byte
list. The word index itself and the remaining compatibility data described
above are still dependencies for issue 81.

The input probe compares 303,414 results including accent placement,
mixed case, long vowels, doubled consonants, unsupported sequences,
length limits and currency amounts. The word probe checks all 65,536 keys
against the 377 distinct nonempty stems in the reference.

## Verification

Run the following checks from the repository root with the pinned NAIST
CSV and an unchanged 2.7.0 source checkout.

```sh
python3 -B tests/test_japanese_mora_input.py --reference-source ../release270 --sanitize
python3 -B tests/test_japanese_native_words.py --reference-source ../release270 --naist naist.csv --sanitize
python3 -B tests/test_japanese_native_rebuild.py naist.csv
python3 -B tools/migrate_japanese_words.py --reference-source ../release270 --naist naist.csv --check
python3 -B nvda/test_eci_japanese_252.py --previous dev2.so --candidate eci/libreloq_eci.so --all-words --jobs 4
```

The transition probe exercises each attribute byte in turn across all
256 by 256 pairs, 11 by 11 grammatical classes and five pairs of the
other byte. It checks 79,298,560 transitions and 11,927,552 word
attributes against the planner. The second check includes all 180
grammar rows and both outcomes of the short hiragana rule. The output
probe checks all 65,536 pairs of mora codes under eight prefixes and
three accent placements, plus variable-length sequences.

The lookup test checks every candidate against the reference with the
verified masks applied. The speech test covers 128,587 spellings and
2,400 contexts, 672 indexed audio comparisons and 28 markup and
repetition checks.
