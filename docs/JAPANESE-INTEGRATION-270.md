# Issue 81 – Japanese integration with ReLoq 2.7.0

[Japanese word connections in 3.0 development](JAPANESE-CONNECTIONS-300.md)
updates the connection attributes, complete-profile counts and the
[dev5 grammar inventory](JAPANESE-CONNECTIONS-300.md#phrase-boundaries-and-word-classes-in-dev5).

The [dev85 number reader](JAPANESE-NUMBERS-85.md) and
[dev86 counter rules](JAPANESE-COUNTERS-86.md) update the numeric data
inventory below. The rest of this report describes dev84.

The [dev84 build](https://github.com/hozosch/Reloq-C/actions/runs/51087679268)
combines [dev83](JAPANESE-NAIST-VERB-ACCENTS.md) with the changes through
[2.7.0](https://github.com/hozosch/Reloq-C/releases/tag/v2.7.0).
Commit `3af2464747880fbf077c89f5c1d0bfb0a2e07284` is the integration
baseline. The input fix and the data changes have separate commits.
The [package inventory](ISSUE81-RELEASE-INVENTORY.md#270) covers the ten
published 2.7.0 packages. The experimental dictionary is confined to the
development branch.

## Reading sources

Two passes over NAIST nouns provide more possible readings of individual
kanji. Each pass checks the written components on either side against the
reading. Both NAIST kana fields can supply evidence. An outer component
can be a complete NAIST noun or a single character from the existing
Unihan sources. Only a unique interval qualifies. A split cannot leave
a small kana, syllabic nasal, closure or vowel extension at the start of
the new reading or its right neighbor.

The first pass covers the entire source. Its new readings become available
as anchors only after that pass. The second pass handles the requested
characters. Rebuilding a subset uses the same first-pass anchors and numbering
as a full migration. A `q` recipe
identifies the character and its reading number. These readings supply
neither a word class nor an accent. Migration accepts a complete match
only after the previous tiers have failed. Examples include 誠彦, 札幌通運
and 福山通運. A match for a whole name does not establish a general
standalone reading of each character.

## Accents and grammar

The spoken rhythm, initial mora, written ending and vowel models now
consider two-mora targets. The new `@b` alternative groups spellings by
initial character, script and positions of dependent morae. The `@e`
alternative groups readings of at least three morae by script and final
two morae. It measures the position from the right, with a separate
vote for flat accent. Accents earlier than the last three morae count
against agreement. A projected accent cannot land on a vowel extension,
closure or syllabic nasal. The cross-length vote always includes all
supported source lengths, including when rebuilding a single recipe.

All senses of the target spelling are excluded by the five-way split.
Both new alternatives require a strict majority among at least eight
distinct, non-conflicting spellings. The following independent evaluation
uses NAIST alone. A model can abstain. Correct counts apply to its own
predictions.

| Model | Test pairs | Predictions | Correct | Correct if always flat |
| --- | ---: | ---: | ---: | ---: |
| Initial character and rhythm, 3–15 morae | 394,671 | 228,053 | 165,961 | 66,300 |
| Relative ending, 3–15 morae | 394,671 | 281,858 | 210,984 | 81,009 |
| Initial character and rhythm, 2 morae | 15,074 | 4,918 | 3,323 | 1,292 |
| Rhythm, 2 morae | 15,074 | 9,828 | 6,817 | 2,494 |
| Initial mora, 2 morae | 15,074 | 11,967 | 7,835 | 3,326 |

The compatibility step keeps 195 `@b` and 682 `@e` proposals. A proposal
cannot displace an existing exact accent match. The choice of alternative
still depends on the reference. Compound grammar now distinguishes e.g.
物 read as ブツ or モノ, and a final 子 read as コ in an independently
classified proper name. The final NAIST component must agree in spelling,
reading and class. Every disagreement keeps the explicit field.

## Field counts

Each column counts ordered candidate slots, including homographs. There
are 136,733 slots for 128,587 spellings. The rows overlap.

| From a generated profile | dev83 | Gained | Lost | dev84 |
| --- | ---: | ---: | ---: | ---: |
| Pronunciation | 135,665 | 37 | 0 | 135,702 |
| Accent | 121,362 | 1,094 | 0 | 122,456 |
| Word class | 108,998 | 21 | 0 | 109,019 |
| First flag | 47,388 | 375 | 77 | 47,686 |
| Second flag | 100,473 | 290 | 59 | 100,704 |
| Both flags | 41,509 | 468 | 26 | 41,951 |
| All fields | 34,912 | 614 | 19 | 35,507 |

Of the 37 additional readings, 34 also have a matching accent. The
remaining explicit accents total 14,277, including 1,031 on inline entries.
Of the 13,246 on generated readings, 1,138 lack a proposal and 12,108
differ from it. 966 spellings still use only inline readings and 56
combine generated and inline readings.

## Final incomplete stems

A failed Japanese analysis can leave no phrase candidate when the input
ends with a verb stem. The reader had already consumed the terminator
and a retry could include previously submitted speech. In the
[dev83 reproducer](JAPANESE-NAIST-VERB-ACCENTS.md#separate-observation-about-incomplete-japanese-stems)
the 2.7.0 Linux x64 build emitted 3,921,214 bytes after the twelve
preparatory utterances. A fresh request for the same stem was silent.

The analyzer now recognizes this outcome only when the end of the
current text has been reached. It finishes previously settled phrases,
preserves pending ECI indices and leaves the isolated stems silent.
The regression test exercises 扨置 and 舐め尽く before and after the
history, both complete verbs 扨置く and 舐め尽くす, split inputs and a
valid sentence in both positions. No word-specific fallback or time
limit is used. A separate Linux x64 check repeated all 19 silent
dictionary inputs on fresh engines with no history, the original
twelve utterances and their reversed order. All 57 trials produced
zero bytes with both indices at zero. The following 日本語 produced
a nonempty buffer with both indices in every trial.

## Order of alternative analyses

The [following build](https://github.com/hozosch/Reloq-C/actions/runs/51088837930)
at `9a8fd568ce6c3a5221c2b6c7a653a79a68657511` retains the dev84 runtime
and every generated C table. The offline generator now reads the word
cost from the fourth CSV field. When every selected analysis is a single
direct NAIST row and all costs differ, it proposes the complete sequence
in ascending cost order. The migration omits the old list only if the
entire sequence matches. It keeps explicit lists for ties, differences,
repeated IDs, inline readings and derived or compound analyses.

Of 6,295 spellings with multiple analyses, 713 now use this ordering.
691 have two entries and 22 have three. 666 of the 713 have at least
two different NAIST pronunciations. The others have alternative analyses
with the same pronunciation. Examples include 今日, 人気 and 愛知. The
remaining 5,582 spellings keep their full explicit lists.

In `jp-compat-2` the first digest covers the proposed orders as well as
the selected recipes and profiles. A grouped field override can now
refer to an individual recipe in an implicitly ordered group. The order
of the override lines has no effect on speech. Changing a cost ranking,
omitting a required alternative or supplying both an explicit list and
a grouped override for the same recipe fails the rebuild. The compatibility
file is 10,934 bytes smaller than it was before this step.

## Verification

The full native lookup test compares all 136,733 ordered slots against
the published word banks with the 17 previously reviewed Katakana
changes. It also checks 329,223 empty or missing keys. A separate clean
build reproduces all three native tables from the declared inputs in a
temporary directory without reading the release checkout.

Compared with the integration baseline on Linux x64, 130,968 phoneme
traces matched and 19 silent results were confirmed across all 128,587
spellings and 2,400 sentence contexts. There were 672 matching indexed
audio tests at seven sample rates and 28 SSML and repetition checks.
The 2,030 spellings affected by changed profiles or field sources
matched in all 6,090 comparisons of PCM and ECI positions. The 713
spellings whose ordering is now implicit matched in all 2,139 such
comparisons. Each spelling was read alone, followed by の音です。 and
followed by を使います。. The sets can overlap.

The direct comparison with published 2.7.0 checks the previously
reviewed Japanese readings separately. It allows the deliberate changes
for Window and Windows. Of 108 audio and 108 indexed audio checks,
12 in each set differed as expected. All 720 checks against the approved
Japanese readings passed. The Windows comparison used the two DLLs
extracted from the packaged NVDA add-ons and also exercised the incomplete
stems and 661 repetition cases in 17 dialects. These are automated
comparisons. No listening test was required for them.

To reproduce the comparisons, put the pinned NAIST CSV in naist.csv,
the 2.7.0 sources in release-source, the published Linux x64 library
in release and the integration baseline library in previous. Use the
word and profile tables from the baseline checkout in previous as well.

```sh
make -C eci -j4 libreloq_eci.so PROVIDER_LTO=-flto=4
lib=eci/libreloq_eci.so
python3 -B tests/test_japanese_incomplete_input.py --library "$lib"
python3 -B tests/test_japanese_width_integration.py --release release/libreloq_eci.so --candidate "$lib" --report japanese.json
python3 -B nvda/test_eci_japanese_252.py --previous previous/libreloq_eci.so --candidate "$lib" --all-words --jobs 5
python3 -B tests/test_japanese_native_words.py --reference-source release-source --naist naist.csv --sanitize
python3 -B tests/test_japanese_native_rebuild.py naist.csv
python3 -B tools/migrate_japanese_words.py --reference-source release-source --naist naist.csv --check
python3 -B tools/measure_japanese_accent_sources.py --naist naist.csv
python3 -B tools/audit_japanese_native_sources.py --naist naist.csv
PYTHONPATH=nvda:tools python3 -B - <<'PY'
from multiprocessing import Pool
from pathlib import Path
from compare_japanese_native import field_changes, compare_part
previous = Path('previous')
words = sorted(field_changes(previous / 'japanese_words.inc',
                             previous / 'reloq_japanese_naist.inc'))
assert len(words) == 2030
with Pool(5) as pool:
    results = pool.starmap(compare_part, [
        (previous / 'libreloq_eci.so', Path('eci/libreloq_eci.so'), words[i::5])
        for i in range(5)])
assert sum(n for n, _ in results) == 6090 and not any(s for _, s in results)
PY
```

## Additional checks against 2.7.0

A direct Linux x64 comparison with the published library covered 17
dialects, all three number modes and all four pause modes. The five
inputs were a word (日本語 for Japanese and Test elsewhere), 12345,
(212) 555-0123, two words separated by a comma and index, and two words
separated by an explicit 170 ms break. Custom pause values ranged from
70 through 250 ms in 20 ms steps. The PCM and ECI positions matched in
all 1,020 comparisons.

The Linux integration also passed 482 audio and index checks for language
boundaries, 81 pause mode cases and 24 continuous reading comparisons.
The German release tests covered 105 rate, model and text combinations,
21 custom durations and 28 explicit breaks. The 228 checks for pitch
declination and language switching also passed.

The following command compares selected byte sequences from the release
with the actual Linux libraries.

```sh
python3 -B tools/audit_issue81_payloads.py --reference-source release-source release/libreloq_eci.so eci/libreloq_eci.so
```

All 3,254 Japanese English-dictionary records, 45 Latin supplement
records and 22 packed Japanese word pages matched in the published
library. None of those complete byte sequences matched in dev84.
The function word, grammar and number block and the Chinese strings
still match both libraries. Repacking or changing a byte can remove
a match, so the field and source counts above are essential.

### Japanese grammar and number data

The following regions of `dictman_tables` in
[rom_tables_jajp.c at dev84](https://github.com/hozosch/Reloq-C/blob/a47d827ef7f4bf3f80627856c17c1036c3b991b8/vendor/openevv61/rom/jajp/rom_tables_jajp.c)
still match the corresponding bytes of both Linux x64 libraries. The
table starts are offsets in the development array. The sizes are in
bytes.

| Region | Start | Size |
| --- | ---: | ---: |
| Function words and extended entries | 0x0000 | 13,232 |
| Phrase links, penalties and vectors | 0x33b0 | 3,440 |
| Prefix of the separate accent table | 0x4120 | 264 |
| Number forms, readings and joins | 0x4228 | 8,368 |
| Word classes, phrase data and number data | 0x62d8 | 2,256 |

The first four regions add up to the 25,304-byte probe. The last
region was relocated during earlier dictionary work. Its three arrays
also match individually. The 264-byte span equals the first 264 bytes
of the 273-byte accent table. Removing a duplicate alone would leave
the underlying dependency in place. The number-reading code consumes
the 360-byte reading table through `dm_GetNumYomiPtrAt` in six-byte
units. A future independent number model needs to cover joins,
accent and counters along with the basic readings.

## Remaining dependencies

The selected inventory, choice of readings, compatibility decisions,
remaining explicit fields and Japanese grammar still require review.
A word with all fields generated can still owe its inclusion or its
position among other analyses to the reference. The broader
[issue 81 work](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81)
also covers the other languages and shared engine. No redistribution
conclusion follows from matching speech or from the binary inventory.
