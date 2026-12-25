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

## Isolated words

The full comparison exposed an issue with partial readings. In the trial
build, a word such as まっ向 could leave the small tsu (っ) alone at the
end of the phrase list. The planner tried to join it to a nonexistent
successor and revisited the same phrase indefinitely. The grouping pass
now advances once per phrase, carrying a pending join only when another
phrase follows. The phrase tests compare 4,608 regular chains with 2.7.0
and check terminal fragments separately.

After that fix, both builds completed all 128,587 standard spellings on
Linux x64 with the default 11,025 Hz voice. Each input had ECI markers at
the start and end. The five workers each kept their two engines open for
their entire sequence. The counts below describe the first run. They
measure audio buffers and can vary with the preceding utterances.

| Output | In both indices | Only in standard index |
| --- | ---: | ---: |
| Identical, nonempty | 49,895 | 7,873 |
| Different, both nonempty | 13,544 | 43,608 |
| Empty only in trial | 1,579 | 12,069 |
| Empty only in standard | 5 | 3 |
| Empty in both | 6 | 5 |

A difference can be as small as an accent change, and a nonempty result
can omit part of a word. Three runs produced 13,648, 13,702 and 13,665
empty trial buffers for inputs spoken by the standard build. All three
runs had 57,768 identical nonempty pairs. These are observations, not
expected counts for a regression test.

The first run included 1,579 losses for spellings present in the trial
index. Of these, 1,578 also occurred as verb or adjective stems in NAIST.
Testing their 1,599 full dictionary forms gave 1,093 identical and 506
different nonempty pairs. The remaining spelling was the suffix 氏.
Of the other 12,069 losses, 9,861 had no exact spelling in the NAIST CSV.

For a smaller history check, open a fresh Japanese engine and synthesize
八代集 by itself. Open another and synthesize each spelling below as a
separate request in order, then synthesize 八代集. Keep the engine open
between requests and put an ECI index at either end of each request.

```text
全速力 全選択 全部門 全都銀 全金 全銀連 全限月 全集 全面安 全項目 全駅 兪 八ツ山 八丁ノ湯 八丈支庁 八事
```

In the trial, the final request produced 28,094 bytes in isolation and
zero bytes after this sequence. Both standard dev6 and dev7 returned the
same 23,914 bytes in both cases. The cause of the trial's history
dependence is still open. Recheck it along with stand-alone stems and
missing entries before considering a switch to the trial index.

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
With the trial checkout at `../trial`, run the audio check as follows.

```sh
python3 -B tools/compare_japanese_base.py eci/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so ../base/japanese_words.inc --jobs 5
```
