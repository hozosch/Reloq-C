# Japanese word index from public source data

The dev7 generator can build a separate Japanese word index, pronunciation
pool and CP932 extension list from the pinned NAIST-JDIC CSV, Unicode data,
the project's kana encoder and the planner's class conventions. It has no
input for a release dictionary, selected recipes, exclusions, accent
overrides or an engine transcript. It writes only to a new directory.

The [normal build](JAPANESE-CONNECTIONS-300.md#two-kanji-compounds-in-dev7)
still uses the standard dictionary. Both builds share the rest of the
engine, including grammar, prosody, numbers and Latin handling. This
experiment isolates a source dependency for [issue 81](https://github.com/hozosch/Reloq-C/issues/81).
It does not establish a license for the rest of the synthesizer.

## How entries are selected

Start with kana and kanji spellings of up to ten characters that round-trip
through the two-byte encoding. Compare all direct analyses for a spelling,
including a veto for a missing reading or unsupported class. Equal readings
must also agree in accent, word class and both connection attributes.

When analyses disagree, a common noun with a strictly lower NAIST cost
than all its competitors can supply a reading. For instance, 学校 also
occurs as a place name. An unsupported analysis with a lower or equal
cost prevents that choice. Ambiguous hiragana nouns are left to the
grammar to avoid taking the particle は from 今日はいい天気. Personal
suffixes such as さん attach to a family or given name and preserve an
internal accent on the name.

Godan verbs and adjectives can supply an inflecting stem from their
dictionary form. Two labels for the same stem, as in 使う, count as one
when spelling, class, reading and accent agree. An inflecting stem can
coexist with a noun. This lets the grammar distinguish 使います from the
standalone noun. Stems precede nouns, and the word index preserves this
order. No acoustic table or pronunciation list from the compatibility
build enters these decisions.

## What the tests measure

The generator runs in an isolated directory containing only its declared
source files. The test compiles the planner's C lookup code against the
generated tables. Each spelling must return exactly the ordered profiles
written by the generator. A second probe runs against the standard word
index only after generation has finished.

There are 227,746 spellings, 228,708 candidates and 190,915 distinct
profiles including the morae. All 227,746 C lookups agree with the
generated data. The following comparison counts only the first difference
per spelling. It is a dictionary comparison, not a listening score.

| Result for a generated spelling | Count |
| --- | ---: |
| Additional spelling | 162,717 |
| Different number of candidates | 4,265 |
| Different reading in at least one ordered slot | 3,763 |
| Different accent | 8,492 |
| Different word class | 3,790 |
| Different connection attributes | 15,612 |
| All ordered slots identical | 29,107 |

The two dictionaries share 65,029 spellings. The other 63,558 standard
spellings have no entry in this experiment. A missing entry can change
segmentation or cause a word to be skipped. An extra entry can also
change a known phrase. The experimental tables are kept out of all
installable packages.

## Listening comparison

On Linux x64 at 16 kHz, the 14 example sentences in
`tools/compare_japanese_native.py` and the forms 月見里さん。 and 小鳥遊さん。
all produced identical audio on standard dev6 and dev7. Comparing standard
dev7 with a separate build using these three experimental tables, 13 of
16 cases matched in both phonemes and PCM, including both names.
The remaining differences were pitch accents in 電車, 東京都 and ヘルプ.
This small test guided development, including the treatment of verb
stems and honorifics. It does not estimate accuracy on unseen text.

## Reproduction

Use the [pinned source](JAPANESE-ISSUE81-ENCODING.md) and run these
commands from the project root. The test needs Python, a C compiler and
the address and undefined behavior sanitizers on Linux.

```sh
python3 -B tests/test_japanese_base.py ../naist.csv
python3 -B tools/generate_japanese_base.py ../naist.csv --output-dir ../base
```

For synthesis comparisons use a separate disposable checkout of this
revision and put the three generated includes in its
`vendor/openevv61/rom/jajp` directory. Build that copy with the normal
ECI makefile. Keep the standard checkout and library for comparison.
