# Mandarin pronunciation and word boundaries

## Building character readings

The generator starts with the [primary readings](../unicode/kMandarin-15.1.txt)
for all 20,901 entries of U+4E00 to U+9FFF that have a Unicode 15.1.0
Unihan `kMandarin` value. The [supplement](../unicode/mandarin-alternatives-15.1.txt)
adds distinct pronunciations of 6,058 characters. The generator takes the
remaining `kMandarin` values, then `kHanyuPinlu` and `kHanyuPinyin`, in that
order. It normalizes the syllables to the engine's spelling and removes
duplicates. After choosing lexical defaults, the generator adds
[secondary readings](../unicode/mandarin-secondary-15.1.txt) from
`kTGHZ2013` and `kXHC1983` as contextual alternatives. These projections
use no ReLoq word input.

For a lexical item, prefer the first reading with a full tone, falling
back to the primary if there is none. For example, the neutral readings
of 地 and 子 remain available. Their default lexical readings are now
`di4` and `zi3`. A later grammatical rule can still modify surface tones.

## Word list

Each line of [words.tsv](words.tsv) contains a spelling in UTF-8 of up to
eight characters, a decimal grammatical category and an optional selection,
separated by tabs. Positions start at one. Multiple choices are separated
by spaces and follow character order. The generator rejects missing or
redundant choices and invalid source labels.

| Label | Example | Meaning |
| --- | --- | --- |
| No selection | 地 | Compose all syllables from lexical defaults. |
| `=` | 银行 with `2=hang2` | Select a listed reading of that character. |
| `^` | 列陈 with `2^zhen4` | Use a reading of a traditional partner. Both directions must be unambiguous after removing self-mappings. |
| `~` | 万乘之尊 with `2=sheng4 3~zhi0` | Apply a word-specific neutral tone to a supported syllable. |
| `!` | 一暴十寒 with `!yi2po4shi2han2` | Supply a whole reading that the above rules cannot produce. |

In dev59 the five groups have 93,792, 6,945, 8, 415 and 442 entries.
For example, the direct readings of 迹 in 足迹 and 一 in 一丘之貉 now
come from kTGHZ2013 and kXHC1983 respectively. The neutral default
for 们 remains in place for 你们.
For counting, a row with a neutral-tone choice takes priority over a
traditional choice, and a traditional choice over direct alternatives.
A literal can also cover a non-syllabic control or an unavailable character.
The C reader stores the selected sequences as syllable IDs. Only the
literal group requires a separate pool of pronunciation strings.

The [2.7.0 input](https://github.com/hozosch/Reloq-C/blob/d402d1693b382d42a275b49edc0364129a01d129/vendor/openevv61/rom/cjk/reloq_cjk_data.inc)
was used to migrate the vocabulary. The old lower-bound search picked the
first row for 鼾. The unused second row had the same reading and a zero
category and was omitted. The spelling inventory, segmentation choices,
category codes, decisions between alternative readings and exceptional
forms remain derived from earlier work. A listed character pronunciation
does not establish an independent choice for a particular word.

## Traditional spellings

The reader tries the text as written before trying the folded spelling.
For a Han character in Big5 but outside GB 2312, use the first Unicode 17
simplified form present in GB 2312, otherwise the existing missing-character
marker U+25A1. All other characters initially keep their spelling.
[folding.tsv](folding.tsv) records the source character, expected default
and final form for the 420 exceptions inferred from 2.7.0. In 18 cases that
restores the original spelling. The generator checks the middle field and
rejects stale decisions. Of the 8,707 nonidentity mappings, 8,305 need no
exception. The separate [traditional reading check](../chinese_traditional_readings.json)
still protects pronunciation distinctions in many-to-one families. Only
ideographs enter the folding function. Kana and punctuation use their
own paths.

## Regenerating and testing

From the repository root, run the following two commands. The generated
files can be deleted before this step. No release checkout is required.

```sh
python3 tools/generate_cjk_characters.py
python3 tools/generate_mandarin_readings.py
```

[Unicode sources and digests](../unicode/README.md) document how to check
the projections. Verify the migration separately against the pinned source
and optionally check the built library for the former complete arrays.

```sh
python3 tools/generate_cjk_characters.py --check
python3 tools/generate_mandarin_readings.py --check --migrate release-source
python3 tests/test_cjk_characters.py --reference-source release-source --image eci/libreloq_eci.so
python3 tests/test_mandarin_readings.py --reference-source release-source --image eci/libreloq_eci.so
```

Running the migration without `--check` replaces the text lexicon.
When changing a reading, edit the word list and regenerate normally.
Review differences against the pinned comparison separately.
