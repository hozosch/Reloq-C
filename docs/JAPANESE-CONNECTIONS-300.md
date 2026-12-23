# Japanese word connections in 3.0 development

The first attribute of a dictionary candidate formerly carried three bits
that had no effect on a Japanese word or its neighbours. The new index
drops these bits for every candidate, including inline readings.
For example, アイコン has a generated value of 0x1d and a reference value
of 0x18. Both specify the same connections, so the generated value alone
suffices after dropping the three low bits.

## What the planner reads

* In `jpath.c`, `jp_CheckAdFlag` examines bits 0x08, 0x10, 0x20 and
  0x40. Its tests on the intersection of two bytes compare the result
  with 8. The low three bits therefore cannot affect either outcome.
* `jp_SetWordAttr` also examines 0x80 when the second byte contains 0x41.
  The combined mask is 0xf8. All eight bits of the second byte stay intact.
* The original dictionary reader for offline audits retains the full
  byte. The migration and the generated pronunciation profiles apply
  the mask independently. The selected NAIST recipes are unchanged.
  A diagnostic dump of the new index now prints the reduced first byte.

## Measured change

The baseline is the [2.7.0 integration](JAPANESE-INTEGRATION-270.md)
used through dev90. The counts refer to 136,733 ordered candidates.
More than one row may apply to an individual candidate.

| Property | dev90 | 3.0 development |
| --- | ---: | ---: |
| Generated pronunciation | 135,702 | 135,702 |
| First attribute supplied by profile | 47,686 | 69,551 |
| Second attribute supplied by profile | 100,704 | 100,704 |
| Both attributes supplied by profile | 41,951 | 59,445 |
| All fields supplied by profile | 35,507 | 49,651 |
| First attribute stored separately (including inline) | 89,047 | 67,182 |

85,076 reference candidates had nonzero low bits. The index needs 21,865
fewer individual first-attribute values. The compatibility source shrank
from 841,795 to 735,728 bytes. No change was made to pronunciation, accent,
word class, homograph order or the choice of spellings. The remaining
compatibility values, selection and source provenance still need review
for issue 81. These figures do not count independently sourced words.

## Verification

Run the following checks from the repository root with the pinned NAIST
CSV and an unchanged 2.7.0 source checkout.

```sh
python3 -B tests/test_japanese_native_words.py --reference-source ../release270 --naist naist.csv --sanitize
python3 -B tests/test_japanese_native_rebuild.py naist.csv
python3 -B tools/migrate_japanese_words.py --reference-source ../release270 --naist naist.csv --check
python3 -B nvda/test_eci_japanese_252.py --previous dev90.so --candidate eci/libreloq_eci.so --all-words --jobs 4
```

The C probe compares the original and reduced bytes in the production
transition function for all 256 by 256 first-byte combinations, 11 by
11 class representatives and five pairs of second attributes. It also
checks all byte combinations in the production word-attribute function
for all 180 grammar rows. The lookup test checks every candidate against
an independently masked reference, including its position and every other
byte. The dev90 speech comparison covers 128,587 spellings and 2,400
contexts (130,968 matching traces and 19 silent in both builds), plus 672
indexed audio comparisons and 28 markup and repetition checks.
