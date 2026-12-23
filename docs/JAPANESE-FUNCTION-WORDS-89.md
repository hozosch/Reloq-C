# Japanese function words in dev89

The [dev86 study](JAPANESE-FUNCTION-WORDS-86.md) counted the pronunciation
choices needed for particles, phrase endings and other short forms. This
change replaces both packed dictionary images and both lookup routines.
It leaves the selection of valid analyses, grammatical fields and accent
classes as explicit dependencies for [issue 81](https://github.com/hozosch/Reloq-C/issues/81).

## Reading and selection

[The builder](../tools/generate_japanese_functions.py) derives the sounds
of 267 hiragana spellings from the spelling, with particle and vowel rules.
For example, the particle は is pronounced *wa*, while はず starts with *ha*.
It uses [explicit kana](../tools/japanese_function_kana.txt) for the other
60 spellings. Four spellings have two possible readings each. The order
in the following table is the order in the inventory.

| Spelling | First | Second |
| --- | --- | --- |
| う | extend the preceding vowel | ウ |
| 方 | ホオ | カタ |
| 時 | トキ | ドキ |
| 来 | コ | キ |

These 331 spelling and reading pairs include internal forms such as ゴト
for 否 and モオシアグ for 申し上ぐ. They are choices for this analyzer.
In particular, the ゴト entry does not prescribe a reading for 否 in
isolation. The engine converts kana to morae at build time with its existing
encoder. Generating this index requires neither of the old dictionary
images nor a NAIST CSV.

The [grammar inventory](../tools/japanese_function_grammar.txt) retains
the original choices, their order, and the fields for category, accent,
attachment, context and penalty. For example, い has nine analyses with
the same sound. A single kana string cannot express how those analyses
attach to other words. A replacement for these fields still needs to
account for phrase selection and accent, including in unknown words.
The data provenance and redistribution questions remain open.

## Lookup

The two indexes use the same spelling storage and share ordered records
when the accent classes agree. Each input character narrows a sorted
range by binary search. A complete match can also have longer matches.
The reverse index reads the spelling from the end and returns the sounds
in speaking order. This matters when an unknown word precedes an ending.

| Direction | Spellings | Ordered analyses |
| --- | ---: | ---: |
| Forward | 324 | 507 |
| Reverse | 327 | 510 |

The three complete forms ぜよ, に対する and 存じ上げ remain reverse-only.
Two malformed extra forward results in the reference are excluded. After
せよ and 申し上げ, the old reader would also interpret bytes of the next
branch as records of length 130 and 144 with categories 186 and 220.
The new reader still returns all valid alternatives for both inputs.

## Checks

Use the 2.7.0 checkout and a library built from the same tag for the
two references below. Run the source check with a C compiler on Linux.

```sh
python3 -B tools/generate_japanese_functions.py --check
python3 -B tests/test_japanese_functions.py --reference-source ../release270 --sanitize
python3 -B tests/test_japanese_functions.py --release ../release270/eci/libreloq_eci.so --candidate eci/libreloq_eci.so
```

The source test compares 121,534 ordered queries, covering both directions,
all 112 individual context bits, long vowels, small kana and misses. It
requires the two invalid results in the reference and checks the last
available match slot separately. The binary test checks for the two packed
blocks (6,728 and 6,504 bytes) in the reference and their absence in the
candidate. It compares all 327 spellings in five contexts and 22 sentences
at two rates, whole and split at reading indices (88 PCM and index checks).
