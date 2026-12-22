# Issue 81: Japanese encoding, release-compatible development

For the current counts, the revised compatibility format and the tests on
the [2.7.0 development branch](JAPANESE-INTEGRATION-270.md), see the
integration report, [dev85 number reader](JAPANESE-NUMBERS-85.md),
[dev86 counter rules](JAPANESE-COUNTERS-86.md) and
[function-word study](JAPANESE-FUNCTION-WORDS-86.md).
The sections below document successive stages.

The first development branch was based on the published ReLoq 2.4.2 source
(`e044d54aa0b45bdbc3fc3ae6ac69f3d03171d65e`). The earlier research branch
remains separate. Its three-build comparison found 66/300 pre-existing
phoneme differences and 9/39 PCM differences against 2.4.2 (including
Windows and hello) but zero new differences from the width normalization
change. The release-compatible port therefore does not include unrelated
Latin experiments, changes to other languages or common rule migrations.

The first port covered Unicode/JIS conversion, hiragana-to-katakana conversion
and width normalization. Subsequent work covers Latin analysis and Japanese vocabulary.
[Current dictionary coverage and outstanding dependencies](#field-level-grammar-and-a-spelling-based-search-index)
are recorded below. See [the Unicode data provenance](../data/unicode/README.md).
The original 129,160-byte encoding block and 492-byte hiragana conversion
block have been removed from the source. The complete 896-byte reading
block, including the former 342-byte width slice, and a duplicate 126-byte
halfwidth table are gone. Other
original-derived Japanese tables and rules remain. The observed legacy
analyzer behavior for halfwidth voiced u, historically pronounced kana,
and ASCII aliases is kept because this is a compatibility change, not a
pronunciation redesign.

The focused Linux x64 workflow verifies all converter digests, independently
derived Unicode/width expectations, absence of the removed exact blocks
with the release as a positive control, phoneme and indexed audio
comparisons with the actual 2.4.2 source build, and the CJK pitch-decline
exclusion. It is not a native-speaker or all-platform sign-off. The remaining English exceptions, Japanese dictionary and morphology,
pitch and acoustic rules and other languages remain in scope for issue 81.
The current work does not establish free redistribution for the product.

For current dictionary coverage see [Japanese stems, names, character
readings and noun classes](#japanese-stems-names-character-readings-and-noun-classes)
and [remaining work](#remaining-work-for-issue-81). Counts in earlier
sections describe those revisions.

## Verified encoding-only release comparison

The [Linux x64 verification run](https://github.com/hozosch/Reloq-C/actions/runs/49556448611)
passed on the candidate commit `bc31a6fa2e4d7d1ad53d8e6c877332b0dc573058`. All 146,494
legacy encoding results, 65,536 hiragana conversion byte pairs, 256 ASCII and
65,536 Unicode width/mark combinations matched their expectations; the
legacy width and cursor checks also passed. The two exact original encoding
and hiragana blocks were present once each in the unmodified reference
library and absent from the candidate. The selected speech suite produced
zero differences from 2.4.2 across 300 phoneme comparisons, 39 byte-exact PCM
comparisons and 39 indexed PCM/callback comparisons. All 228 CJK
declination/exemption and switching checks passed using the release reference.
These are finite automated tests on Linux x64; no Windows/Android listening or
device test was performed.

## Latin OW in Japanese text

The project reading of Window is ウインドー with accent on the second mora.
Windows adds ズ. A complete Latin token, including ordinary case and width
variants, enters the Japanese candidate search through the kana interface.
Explicit spelling and caller-supplied readings retain their own paths.
Japanese writing such as ウィンドウズ or おう is outside this rule.

For other English words, [the generator](../tools/generate_japanese_ow.py)
selects spelling keys from the CMUdict revision credited in [NOTICE](../NOTICE).
Every listed pronunciation must contain one OW and no AW. The spelling must
also contain a single ow or ou, with no competing written o for ou. To
reproduce the list, run `python3 tools/generate_japanese_ow.py cmudict.dict --check`
against the pinned source. The build uses the checked-in keys offline.

For an eligible English candidate, the rule replaces one separate u after
an o mora with a vowel length mark. There must be a unique such pair.
The native Japanese planner still assigns the phrase accent. Thus hello
retains its long final o, now and how keep their a + u, and the change does
not apply to arbitrary Latin strings or ambiguous readings. Existing English
lookup and conversion rules still supply many base readings. The OW
correction by itself does not replace those dependencies or close #81.

## Shared mora encoder and user dictionary

[The mora encoder](../vendor/openevv61/rom/jajp/reloq_japanese_mora.h)
maps the kana syllabary and Japanese letter names to the existing planner's
consonant and vowel interface. It uses Unicode kana order, Japanese voicing,
small vowel and glide combinations, moraic nasal and consonant length, and
written Japanese letter names. The Japanese input reader, spelling fallback
and user dictionary share this code. It was developed with access to the
older implementation. Existing coding conventions and compatibility quirks
were checked against that implementation, including the small vowels
that affect a dictionary caret. The code does not require the former
serialized reading block. A 25-mora user dictionary reading now ends inside
its field, preserving the adjacent accent byte even at full capacity.

[The comparison](../tests/test_japanese_mora.py) builds separate probes for
2.4.2 and the candidate. It checks 52 letter entries, 2,752 small-kana
combinations and 15,236 readings and caret positions. A boundary sentinel
checks the 25-mora fix on the candidate.

## Independent regular Latin fallback

[The direct generator](../vendor/openevv61/rom/jajp/reloq_japanese_latin.h)
adapts the project's earlier [CV and nasal research](https://github.com/hozosch/Reloq-C/blob/cf3417bc5ebf732bc627c0e509985ffd321561a1/docs/JAPANESE-ISSUE81-PLAN.md).
It works at the point where a rule candidate is constructed. Ordinary
dictionary selection takes place separately. This preserves existing word
boundaries, dictionary alternatives, annotations and spelling mode. The
generator emits the same internal mora representation as the kana encoder.
It handles two to four regular open syllables and bounded nasal codas in
two- and three-syllable words. It accounts for short u before p, si, and
the expanded diphthong in ind. The diphthong can move the accent. Ambiguous
patterns, including leading no, or, some u environments and potential short
acronyms, stay outside this path.

The [regular spelling test](../tests/test_japanese_regular_latin.c) links
the release converter into a separate test executable. The exhaustive
lowercase comparison covers 676,568 accepted spellings with their accents,
including 78,111 with a nasal and 980 with later stress. It includes synthetic
words. To measure overlap with CMUdict, run the following against Linux cores
using the pinned input from the OW generator.

```sh
python3 tools/audit_japanese_regular_latin.py cmudict.dict --release release.so --candidate candidate.so
```

Of 117,215 unique lowercase alphabetic keys of length 3 through 17, 574
satisfy this rule. This measures eligibility only. The word dictionary can
win even on these keys. In the Linux x64 build, all 1,722 phoneme comparisons matched 2.4.2
for each word on its own and before の and を. The
reference is used for testing only. No pronunciation output from this test
is stored as replacement data.

## Source and binary scope

The four obsolete Japanese lookup families (normal words, kana, single
kanji and single-kanji kana) had 1,616 arrays occupying 2,553,852 bytes
of raw data. Their old lookup code and declarations are now removed.
The 2.4.2 Linux linker already discarded these arrays. The packed analysis
array still contained their hash and variant indexes, so those 12,704
bytes were removed along with the 896-byte reading block. This initially reduced it to 47,654 bytes. Removing the English
index and romaji conversion data brought it down to 44,126 bytes.
Removing the packed English group leaves 27,560 bytes. The width test
compares all surviving ranges against
2.4.2 and checks the removed ranges in the candidate binary.

For a reproducible check of selected remaining payloads, point this command
at a checkout of `e044d54aa0b45bdbc3fc3ae6ac69f3d03171d65e` and the
little-endian libraries. Each hits array follows the input library order.

```sh
python3 tools/audit_issue81_payloads.py --reference-source release-source release.so candidate.so
```

This checks exact byte sequences. Missing matches can result from linking,
optimization or different representation. They do not prove independent
origin. Exact matches identify what still needs investigation and cannot
determine licensing status.

The Linux x64 comparison against 2.4.2 for `c3fbb019eaf4b0cf589e9929727fda8955e6ec45`
found the full English dictionary, supplement, two substitution groups,
function word and number data, all 22 packed Japanese word banks and the
Chinese string block in both libraries. The removed Japanese reading and
index sequences were present only in 2.4.2. Neither library contained
exact copies of any of the nine tested Klatt or eight XML scanner arrays.
Those sources remain in the tree. The audit reports matches for these
specific blocks only and does not check the whole synthesizer.

## Native romaji conversion and Latin lookup

In `6ce0654262c5`, ReLoq consumes the intermediate
romanized sounds directly. The reader selects a consonant row and vowel,
handles glides, closed syllables and vowel length, and maps the stressed
input position to a mora. Automatic spelling uses the shared Japanese letter
names directly, retaining the longer W and the previous cutoff for long
clusters. Neither route needs the old 3,288-byte romaji conversion group.
At that point the first stage for unresolved English words still required
its original spelling rules and stress data. This work used the existing source and
observed behavior for compatibility. It does not claim clean-room isolation.

The English lookup now searches the sorted page starts, then checks records
in order, including readings that span adjacent pages. The separate
supplement is only queried at Latin initials. Of 311 records in its ten pages,
45 begin with a full-width Latin letter in the actual input encoding. They
are retained verbatim (1,017 bytes) and scanned in order. The remaining
records, padding and both 240-byte lookup indexes are gone. The user-editable
dictionary is separate. The audit reports `supplement_latin_records` as a
subset of the old supplement, so these two totals must not be added.

To repeat the direct comparison, supply the previous OW-enabled build from
`c3fbb019eaf4b0cf589e9929727fda8955e6ec45` as approved.so and the new
build as candidate.so. The 2.4.2 source supplies test spellings only.
The conversion probe uses the pinned CMUdict file from the workflow.

```sh
python3 tests/test_japanese_romaji.py --reference release-source --cmudict cmudict.dict
python3 tools/compare_japanese_latin_lookup.py --reference-source release-source approved.so candidate.so
```

### Verification of the romaji conversion and lookup

The [Linux x64 run](https://github.com/hozosch/Reloq-C/actions/runs/49572073044)
tested `6ce0654262c581280f080e5012b8316cf91a303f`. The isolated English converter
matched 2.4.2 on 117,432 CMUdict spellings and 155,132 generated cases,
including status, mora sequence and accent. These tests bypass dictionary
selection. They exercise the converter even for words usually read from
the dictionary. The integration checks against 2.4.2 reproduced the OW
differences reported below. All 228 CJK pitch and switching checks passed.

In the direct check against the previous OW-enabled build, all 3,243
distinct English dictionary spellings and 45 Latin supplement spellings
matched as standalone words and before の and を (9,864 phoneme comparisons).
All 240 audio comparisons matched byte for byte, including 120 with index
callbacks. This includes mixed Japanese, NVDA, nVDA, he, hello, Window and
Windows. This check covers Linux x64 only and does not include a listening test.

The exact-block audit of the downloaded Linux library (SHA-256
`cc02d7e5bf2175f4b33d49c043a7dee96b0edc978c20a10f079d108409b52451`)
found no matches for the old romaji conversion group, English index,
padded supplement or supplement index. It still found all 45 original
Latin supplement records, 105 English pages, the English spelling group,
function word and number data, and all 22 packed Japanese word banks.

## Productive English spelling and stress

[The Japanese spelling reader](../vendor/openevv61/rom/jajp/reloq_japanese_english.h)
at `048b49a953a46de1dd623a91c2a674707993b145` replaces the mutable English
rule interpreter. It analyzes long vowels with silent e and inflection,
closed syllables, spelling pairs, consonant doubling, vocalic r and past
tense forms. Stress is selected alongside the sounds. Spelling fallback,
the regular CV path and dictionary selection stay separate.

The previous group had 970 slots. The last was an empty end marker.
Of the 969 nonempty entries, 617 no longer exist as individual table entries.
This includes 26 uppercase entries bypassed by automatic spelling, duplicate
and unreachable cases, and groups now handled by common algorithms.
The old 16,566-byte group and its initialization code are gone.

The [352 retained exceptions](https://github.com/hozosch/Reloq-C/blob/048b49a953a46de1dd623a91c2a674707993b145/vendor/openevv61/rom/jajp/legacy_english_context.inc)
at that stage were original-derived data. They consisted of 18 detachable
suffixes, 66 word endings and 268 other contexts. The conversion test checks each record
against the original spelling, output, continuation and stress fields.
The binary audit counts these records separately from the packed group.
A missing packed group alone says nothing about the remaining exceptions.
Development used the existing source and compatibility comparisons. This
work makes no claim of clean-room isolation or redistribution clearance.

### Measuring dependence at 352 exceptions

Run the following command using CMUdict at the revision pinned in the
workflow. Only temporary copies are modified. The tool disables each
group separately, then all three together. It compares converter status,
morae and accent across 117,432 distinct spellings of length 2–17.

```sh
python3 tools/measure_japanese_english.py cmudict.dict
```

| Exceptions disabled | Changed results | Of which only stress changed |
| --- | ---: | ---: |
| Detachable suffixes | 2,240 | 378 |
| Word endings | 6,808 | 1,750 |
| Other contexts | 32,925 | 1,495 |
| All three groups | 39,963 | 3,127 |

The effects overlap. Each result compares with the full reader.
This deliberately bypasses English word lookup and the direct CV path.
These counts do not estimate how often a listener will hear a difference.

### Verification of English word formation

[Linux x64 verification](https://github.com/hozosch/Reloq-C/actions/runs/49665872310)
compared the converter against 2.4.2 on 117,432 CMUdict keys, 155,132
generated cases and 48,854 extra inflection and casing cases. All 321,418
matched on status and, for successful results, morae and stress. Additional
local differential probes covered every lowercase four-letter string.
All four-letter strings matched the preceding reader. The integration
checks reproduced the expected OW differences against 2.4.2, and all 228
pitch-decline and switching checks passed.

The downloaded Linux x64 library (SHA-256
`e03dd59493e66d76c11fbdd704b2e8c07c49bad00cf863ba903bf5cdd8505486`)
contained all 352 exception records and neither old substitution block.
The audit still detected 105 English dictionary pages, 45 supplement records
and 22 packed Japanese word banks. To repeat the direct comparison above,
use the preceding build at `6ce0654262c581280f080e5012b8316cf91a303f` as
approved.so. All 9,864 phoneme and 240 audio comparisons matched. An
additional local sample of 29 words including armed and player matched
on 87 phoneme comparisons and 174 indexed audio comparisons before の and を
at three sample rates. No listening test or other platform build was run
for this change.

## Shared spelling patterns at 149 exceptions

Commit `1d6279503dba8656a62c61c8020f958de18140c5` adds [shared spelling
patterns](../vendor/openevv61/rom/jajp/reloq_japanese_patterns.h) for
initial syllables, vowel and consonant groups, derivation and inflection.
For example, re- and pre- share a vowel decision, and related endings
such as -tion and -sion share stress handling. Some plurals use the
retained singular as input. Those stems still count as dependencies.

The [remaining records at that point](https://github.com/hozosch/Reloq-C/blob/1d6279503dba8656a62c61c8020f958de18140c5/vendor/openevv61/rom/jajp/legacy_english_context.inc)
included 18 detachable suffixes, 24 endings and 107 other contexts.
This removes 203 individual records. Source-informed rules can still
encode compatibility decisions from the earlier reader. The count measures
retained records only, without establishing independent provenance.

At that commit the isolation command above gave the following results.

| Exceptions disabled | Changed results | Of which only stress changed |
| --- | ---: | ---: |
| Detachable suffixes | 2,240 | 378 |
| Word endings | 2,958 | 938 |
| Other contexts | 10,546 | 1,387 |
| All three groups | 15,574 | 2,556 |

With all retained records disabled, 101,858 of 117,432 spellings now
match the complete reader, up from 77,469. The enabled reader remains
the production path. This experiment excludes dictionary selection.

### Which records affect the most spellings?

Run `python3 tools/measure_japanese_english.py cmudict.dict --rank` for
a second experiment. A temporary copy masks one key at a time, keeping
its position, first character and length. Every other record stays active.
The top five results and a stress-sensitive ending are shown below.

| Key | Changed results | Stress only |
| --- | ---: | ---: |
| `%mc` | 966 | 0 |
| `ore` | 690 | 0 |
| `is#` | 665 | 0 |
| `!ly#` | 592 | 79 |
| `ier@` | 554 | 0 |
| `ity#` | 383 | 383 |

These are spelling counts, without frequency weighting. Names that start
with Mc are common in this corpus. The ending -ity shows why comparing
morae alone would miss changes. Two endings (`nger#` and `oress#`) produced
zero differences here. That is insufficient evidence to delete them.

### Verification with the remaining records enabled

The [Linux x64 run](https://github.com/hozosch/Reloq-C/actions/runs/49672192573)
matched the 2.4.2 converter on all 326,866 cases, including 5,448 new
combinations. The separate regular Latin check matched 676,568 spellings.
The integration test reproduced the expected OW differences below,
and all 228 CJK pitch and switching checks passed. An additional local
probe of 1,061,344 combined spelling patterns matched the preceding reader.

The downloaded library (SHA-256
`50bdc24df890ca72166294899a2018f0926d0be0779a689120b5fcebad7b22b1`)
contains the 149 retained records, 105 English pages, 45 Latin supplement
records, 22 Japanese word banks, grammar and Chinese strings. Neither
packed English spelling nor the old romaji group matched.

All 9,864 phoneme and 240 audio comparisons with the preceding reader
(`048b49a953a46de1dd623a91c2a674707993b145`) matched. Against the earlier
OW-enabled `6ce0654262c581280f080e5012b8316cf91a303f` library, the
[extended suite at that point](https://github.com/hozosch/Reloq-C/blob/14a95ef260f2bcb142efa95f7c5dc5756d57ff2c/tools/compare_japanese_latin_lookup.py)
matched all 9,981 phoneme and 708 byte-exact PCM
comparisons. These include the base cases plus 39 words tested on their
own for phonemes and before の and を for both phonemes and audio.
All 354 indexed audio comparisons also matched the index positions.
The audio tests use three sample rates. There was no listening test.

```sh
python3 tools/compare_japanese_latin_lookup.py --contexts --reference-source release-source approved.so candidate.so
```

In ten local runs per version, alternating order, median time for the
117,432-key isolated C probe including input and output was 139.5 ms
before this change and 142.6 ms after it. Run times overlapped. This
microbenchmark does not measure NVDA response time.

## Detachable endings and spelling contexts at 76 exceptions

Commit `30f6d30c714918e562f55c044db9455a524e47ef` replaces 73 of the
149 individually retained records. The reader separates adverbial
endings, plurals and other suffixes into a base and a shared ending.
It postpones their output until the stem has received its accent.
Early and late splits differ on one-letter stems. Closed syllables,
vowels around r, nasal groups, affricates and derivational endings
use common operations. For example, -ity and -ogy both shift stress
to the preceding nucleus and end in a long i.

The [76 remaining entries](https://github.com/hozosch/Reloq-C/blob/c37d36d4ffbdd66649585a15fb28841885a168b7/vendor/openevv61/rom/jajp/legacy_english_context.inc)
include four detachable suffixes, three word endings and 69 other contexts.
Their matcher now reads the input without rewriting the following letters.
The audit checks that all retained lookahead is a literal suffix or one
trailing consonant test. The `muni` entry keeps both n and i available
to the next syllable. The conversion tests include this boundary.

The isolation experiment on 117,432 spellings now gives these counts.

| Exceptions disabled | Changed results | Stress only |
| --- | ---: | ---: |
| Detachable suffixes | 170 | 55 |
| Word endings | 59 | 0 |
| Other contexts | 4,405 | 941 |
| All three groups | 4,628 | 992 |

The previous all-disabled result was 15,574. The largest remaining
individual effects were initial Mc (966), final land (273, all in
stress) and initial sy (201). All groups remain active in normal use.
This is a measure of dependence on the retained records. The C patterns
were developed with access to the prior reader. Compatibility work of
this kind cannot establish independent origin by counting deleted records.

### Verification

The [Linux x64 comparison](https://github.com/hozosch/Reloq-C/actions/runs/49936549658)
checked 332,096 converter inputs against 2.4.2, including 5,230 new
suffix and lookahead cases. All matched, including stress and status.
All 676,568 regular Latin spellings passed separately. The integration
suite reproduced the intentional OW differences described below. All
228 pitch and language-switching checks passed.

The candidate library (SHA-256
`58daed78d595967af342be70ad225c02798739dbc8b529bc87b3236a819927e2`)
contains all 76 retained records. The packed English spelling and romaji
groups are absent. The audit still finds 105 English dictionary pages,
45 Latin supplement records, 22 Japanese word banks, grammar and Chinese
strings. The extended comparison with the previous build at
`1d6279503dba8656a62c61c8020f958de18140c5` matched all 10,059 phoneme
and 1,020 byte-exact PCM comparisons. All 510 indexed comparisons also
matched the callback positions. The 65 extra words include community,
ammunition, woodland, beautifully, ability and biology.
The following command repeats this last comparison.

```sh
python3 tools/compare_japanese_latin_lookup.py --contexts --reference-source release-source previous.so candidate.so
```

Local comparisons with the preceding reader covered 1,533,183 inputs
including every lowercase four-letter string, paired fragments and
randomized compound spellings. All matched on status and successful
readings including stress. An AddressSanitizer and UndefinedBehaviorSanitizer
run on the same inputs completed without a diagnostic. In ten alternating
local runs per version the isolated 117,432-word probe took a median
214.1 ms before and 207.5 ms after. The distributions overlap. There was no
NVDA latency measurement or device listening test.

## Offline English dictionary experiment

For the dictionary path, the spelling-only tests are insufficient.
The [new comparison](../tools/audit_japanese_english_lookup.py) reads
the 2.4.2 English records for evaluation. Of 3,243 normalized keys,
3,193 are lowercase alphabetic words of length 2–17. Eleven have multiple
records. A match with any alternative counts once. On these 3,193 keys
the isolated spelling reader matches both morae and accent on 43 and
only morae on a further 573. This measurement preceded the first dictionary replacements.

The [experimental generator](../tools/japanese_loan_trial.py) reads
the pinned CMUdict pronunciations credited in [NOTICE](../NOTICE). It
selects a pronunciation with the fewest reduced AH0 vowels, using file
order for ties. It adapts the sounds to Japanese, supplies support vowels
and closures, and assigns length and stress. A separate [C probe](../tools/japanese_loan_probe.c)
passes the result to the project's mora encoder. Generation reads no
original dictionary entries and uses no English exception records.
Of the 117,432 CMUdict inputs, one exceeds the 26-unit converter limit.
The trial emits aggregate evaluation counts and installs no readings.

Use the same pinned CMUdict file and unmodified 2.4.2 checkout as above.

```sh
python3 tools/audit_japanese_english_lookup.py --reference-source release-source --cmudict cmudict.dict
```

All rows below use the same 3,009 shared keys. These comparisons precede
the OW adjustment and phrase planning. They do not measure intelligibility
or word frequency. The spelling reader is invoked directly, bypassing
dictionary lookup, the CV path and explicit Window handling.

| Generator | Morae and accent match | Only accent differs | Different morae |
| --- | ---: | ---: | ---: |
| Spelling reader | 39 | 538 | 2,432 |
| Spelling reader with all 76 records disabled | 74 | 502 | 2,433 |
| CMUdict with primary stress | 709 | 224 | 2,076 |
| CMUdict with accent counted from the end | 587 | 346 | 2,076 |

The last row tests the third mora from the end, moving left past length,
closure and nasal markers. Primary stress produces more exact matches
overall. For he the primary-stress trial matches the original. For hello
it preserves the long final o but puts the accent on mora two instead
of one. Window and Windows produce the approved long o and second-mora
accent. These intentionally differ from the raw dictionary.

## First two CMUdict migrations

The [first migration](https://github.com/hozosch/Reloq-C/actions/runs/49942661963)
moved 845 single-reading words, including he and hello, to CMUdict.
The [second](https://github.com/hozosch/Reloq-C/actions/runs/49949032385)
added 449 for a total of 1,294 out of 3,254 records. At this stage the
remaining 1,960 records occupied 52,468 bytes before the offset index. This includes every alternative
of all eleven ambiguous spellings. The supplement contained another copy of
the record for element. Exact-word and case-sensitive prefix lookup now
share one generated reading. The 44 remaining supplement records precede
that prefix and occupy 991 bytes. The prefix check preserves the available
input length and the order relative to other candidates.
Counting page matches alone misses these dependencies.
The audit now also checks individual English records against the binary.

The [selection file](../tools/japanese_loan_keys.txt) lists words and the
rules to apply. It contains no kana strings or numeric accent positions. The prefix flag enables the additional lookup.
Both the word list and the choice of rules were selected by comparison
with 2.4.2. This remains relevant to provenance review. Regenerating the
readings uses these choices, the pinned CMUdict, selected HISS rows and ReLoq code. Neither
Python nor a CMUdict installation is required at runtime.

The first CMUdict migration used these strategies before the spelling reader was added.

| Adaptation | English stress with loan adjustments | Japanese accent rule |
| --- | ---: | ---: |
| Initial rules | 845 | 149 |
| Extra spelling cues | 225 | 75 |

The extra spelling cues recover reduced vowels from aligned vowel groups
and account for doubled stops, clusters and glides. The Japanese rule
counts three morae from the end, moving left past length marks, closures
and nasals. It runs only for selected entries, before phrase selection.
Window and Windows retain the two vowel positions at the raw dictionary
interface for annotation compatibility. The existing normal-text path
keeps the approved long o and the accent on the second mora. No changes
were made to the user dictionary, word boundaries or phrase planner.

## Spelling rules for Japanese loans

The [loan reader](../vendor/openevv61/rom/jajp/reloq_japanese_loan_rules.h)
computes a reading directly from lowercase letters. It uses spelling
groups, silent final e, vowel length, consonant closures, supporting vowels
and productive endings. Stress accounts for the first vowel, weak prefixes,
suffixes and the mora count. Voiced plurals keep the accent of the stem.
The reader uses the shared mora encoder without consulting either lexicon
or the 76 remaining English contexts.

| Input to the candidate search | Records | Stored pronunciation |
| --- | ---: | --- |
| Spelling rules | 913 | None |
| CMUdict | 1,188 | Adapted sounds and stress policy |
| HISS | 20 | Katakana with accent marks |
| Retained English records | 1,133 | Original candidates including alternatives |

The first use of the second accent pattern covered 153 spelling keys
and 31 CMUdict keys. It accounts for unaccented short loans and shifts the count towards
the stem for weak endings on longer loans. Both patterns use the same
mora sequence. That pass replaced 146 more original records (115 spelling,
31 CMUdict) and moved 38 CMUdict keys to spelling. The selection still
encodes which accent pattern to apply. Neither accent pattern uses external kana data.
The [remaining records](../vendor/openevv61/rom/jajp/rom_dict_jajp.c)
occupy 30,642 bytes before the offset index.
The rule keys include he, hello, keyboard, apple, reader, window and windows.
Element shares the same rule between exact and prefix lookup.

The compatibility index still selects the words eligible for these rules.
This preserves the established general reader for unseen words. The index
was selected against 2.4.2 and remains in scope for provenance review.
There is no claim of independent origin for the selection or of accuracy
on unseen text.

The [standalone probe](../tools/japanese_loan_rules_probe.c) links neither
dictionary. The audit command above checks all 3,193 alphabetic spellings
of length 2–17 before word selection or the OW adjustment. The original
general reader matches both morae and accent on 43. The spelling reader
with English vowel shifts matches the morae on 848. With literal vowels
it matches 466. In the first mode the default, adapted and stem accents
yield 535, 214 and 413 complete matches. In the second mode those counts
are 281, 129 and 212. The union covers 837 unsegmented spellings before
filtering for grammar, length and multiple readings. These counts measure
compatibility on this corpus. They do not measure prediction on unseen text.

To reproduce the table and compare all ordered candidates, run

```sh
python3 tools/japanese_loan_trial.py cmudict.dict --keys tools/japanese_loan_keys.txt > generated.inc
cmp generated.inc vendor/openevv61/rom/jajp/reloq_japanese_loans.inc
python3 tests/test_japanese_loan_lookup.py --reference release-source --cmudict cmudict.dict --library build/candidate/libreloq_eci.so
```

The test checks all 3,243 spellings and 119,774 misses. It verifies
the entire candidate, including reading, accent and grammatical attributes.
It also checks which lookup supplied each result. The binary check verifies
that the selected original records are absent and the retained block is
present. These checks do not establish redistribution rights.

## Components within a single loan

The compound pass retired 248 more original records. Of these, 54 now
use the spelling reader and 194 use CMUdict. Another 32 CMUdict words
move to spelling. All 20 HISS entries are unchanged.

The optional plus sign in the selection marks a reviewed internal
boundary, for example `check+out`. Lookup uses the whole folded spelling.
Both parts must have at least three letters. There are 86 such spelling
keys. The reader converts both sides separately, so a word-final
consonant can keep its own supporting vowel. It joins them into one
candidate and counts the right component's accent from the boundary.
An unaccented right part defaults to its first mora. The shared
adapted pattern can then apply to the whole result. The standalone
audit measures unsegmented predictions separately from these 86 keys.

For 62 CMUdict compounds the generator adapts the components before
joining them. By default the right component keeps its stress. The
`left` option preserves the left stress. Single words can select
`secondary` for the first secondary stress in the source pronunciation.
The optional `restore` policy recovers reduced vowels from aligned
spelling groups and handles w glides. The `compact` policy shortens
selected vowels. The `open` policy omits consonant closures and updates
the stress offset. The generator validates each combination and the
lookup test compares the full result with the release.

This selection does not change word boundaries in input text or attempt
arbitrary splits on unknown words. The compatibility index still depends
on the release comparison for word selection, splits and adaptation
choices.

## CMUdict vowel and glide variants

Another 112 records now come from the same pinned CMUdict. The generator
applies four optional policies to single words before converting stressed
byte offsets to mora positions.

* `diphthong` preserves two vowel positions in EY and OW, handles vowels
  before intervocalic r and lengthens open o, as in baby and story.
* `reduced` permits short final vowels and supplies a support vowel before
  syllabic n or l, as in Fuji and heaven.
* `glides` handles reduced vowels following y, removes a redundant w after
  ku or gu and adapts du to zu, as in frequent and undo.
* `orthographic` recovers vowels from aligned spelling groups, including
  intervocalic ER in camera. It allows a long stressed AA and a closure
  before a coda affricate, as in palm and Cambridge.

The generator uses neither the converter dictionaries nor BEP. Word
selection and policy choices still depend on comparison with 2.4.2.
Only the generated index and readings change at runtime. Previous
selections and the handling of unknown input remain unchanged.

## Literal vowels, stem accent and source alternatives

Relative to cf0f390, this pass replaces another 100 original entries.
Of these, 56 use spelling and 44 use CMUdict. A further 85 previously
generated CMUdict entries move to spelling. All HISS entries are unchanged.

* The optional `literal` spelling mode keeps adjacent short written
  vowels and omits the final stop doubling used by the English rules.
  It keeps shared suffixes and consonants. Its 92 selections include
  radio, stereo, camera and Fuji.
* The `stem-accent` pattern discounts one weak final mora on words
  of five morae or more and backs up to the nearest syllable head.
  It is used by 57 spelling entries and eight CMUdict entries.
* For 37 spellings, `variant` selects the first distinct alternative
  pronunciation in the pinned CMUdict file after the default choice.
  Examples include Friday and Wednesday. A missing alternative is an
  error during generation. The original source word list and adaptation
  choices remain subject to provenance review.

The 2,121 replacements at 1b45cb0 apply to the 3,254 English records read by the
Japanese engine. This ratio says nothing about the share of the entire
Japanese lexicon or the synthesizer that is independently sourced.

The [strict 2.4.2 comparison](https://github.com/hozosch/Reloq-C/actions/runs/50147776397)
passed at `1b45cb026837c0f4c3023e30c8bc5a4206b6fa5f`. For a separate
Linux x64 comparison with `cf0f3905c06efd54e2d8365c70e1f557021883b7`
(same OW policy), all 10,284 phoneme and 1,920 audio comparisons
matched. The 185 changed spellings also matched in 1,665 indexed
audio tests across three sample rates, alone and in two mixed-script
phrases. The additional tests use title case before の and capitals
before を. In the two native libraries the exact English record matches
drop from 1,233 to 1,133. Both still match 76 context records, 44 Latin
supplement records, the function word, grammar and number block, and
all 22 packed Japanese word banks. To repeat with those Linux libraries:

```sh
git show cf0f3905c06efd54e2d8365c70e1f557021883b7:tools/japanese_loan_keys.txt > previous-keys.txt
python3 -B tools/compare_japanese_latin_lookup.py --reference-source release-source \
    previous.so candidate.so --contexts --previous-keys previous-keys.txt
python3 -B tools/audit_issue81_payloads.py --reference-source release-source previous.so candidate.so
```

## HISS loanword readings

A separate path uses 20 entries directly from
[HISS main.csv](https://github.com/actlaboratory/HISS-dictionary/blob/1de549e0e75b4e3f6df5bd39a6e77f53c8711da3/main.csv).
The [selected rows](../data/hiss/japanese-loans.csv) preserve the original
spelling, marked reading and kind. See [NOTICE](../NOTICE) for the MIT
license. ReLoq converts kana using its own mora encoder, applying the
accent mark after a complete mora. An unmarked reading stays flat.
The HISS kind field is retained for verification only. The regular noun
interface was checked separately against the original grammar bytes.
No dictionary lookup or download outside the binary is required at runtime.

The 1,602 spellings left after the second accent pattern included 30 direct
HISS hits. Of those, 22 matched the mora sequence and 21 also matched the
accent. Environmental exceeds the inline length limit. Manhattan differs
in accent. Both remain in the original records. Macintosh, readme, quiz
and penguin use HISS. To verify the exact subset against an unmodified
copy of upstream main.csv, including its original line endings, run

```sh
python3 tools/japanese_loan_trial.py cmudict.dict --check --verify-hiss /path/to/HISS-dictionary/main.csv
```

## Separate Katakana dictionary evaluation

The [offline comparison](../tools/audit_japanese_katakana.py) reads
two JSON files from an external checkout of
[EnglishToKanaConverter](https://github.com/actlaboratory/englishToKanaConverter/tree/d79080e263bbc97af148783fc0d67710d70ec9e3).
It verifies their hashes and tests exact keys with the ReLoq kana encoder.
The converter's compound rules, case logic and spelling fallback are outside
this test. Its README identifies GPL version 2 for the program and credits
the Bilingual Emacspeak Project and HISS for the data. Distribution terms
for including the data in ReLoq have not been established. Neither the
converter nor its dictionaries are part of the build.

```sh
python3 tools/audit_japanese_katakana.py --reference-source release-source --dictionaries /path/to/englishToKanaConverter/dictionaries
```

The selection at 1b45cb0 leaves 1,122 distinct spellings. Of 863 direct
matches, 294 match the mora sequence, 189 match either accent and 177
fit the single-reading noun interface. Of these, 176 also have identical
kana in the original BEP data. Both external dictionaries remain audit-only.

The selection at cf0f390 leaves 1,222 distinct spellings. Of 947 direct
matches, 324 match the mora sequence. Of those, 139 agree with the
third-from-end accent and 79 with the adapted accent. The union covers
204, including 192 that fit the single-reading noun interface.

With the 1,334 spellings retained at 6043797, 1,048 have a direct entry and 381 match
the mora sequence. Counting only those matches, 167 agree with the
third-from-end accent and 94 with the adapted accent. The union covers
244, including 232 that fit the current single-reading noun interface.
These are potential matches before accent selection and phrase testing.
Pass the selection file from commit 15b5930 via `--keys` for the preceding
1,748 spellings. That comparison gives 1,332 direct hits, 535 matching
mora sequences and 372 matches with either accent pattern.

To compare the spelling and kana strings with the
[BEP copy in NVDA Japanese](https://github.com/nvdajp/nvdajp/blob/64482bf2496f5165f54b0c6180ac5cc19c06bc72/miscDepsJp/jptools/jtalk/bep-eng.dic),
append `--bep /path/to/bep-eng.dic` to the audit command. With the
selection from 0cd1a77, 252 of the 270 potential matches also occur in
BEP with identical kana. At 6043797 the counts were 219 of 232. The BEP
header says GPL without a version. This comparison checks overlap only.
Neither external dictionary is used to generate the new readings.

### Original BEP source

[BEP 2.2](https://github.com/bep-argv/bep-ss/tree/4d53464acb7cb06e3ed2488ab7e0be6494d3c364)
includes an earlier Shift-JIS `bep-eng.dic`. The July 19, 2002 ChangeLog
entry records inclusion of the updated dictionary. Section 8 of the
[README](https://github.com/bep-argv/bep-ss/blob/4d53464acb7cb06e3ed2488ab7e0be6494d3c364/README)
states GPL version 2 or later for the software. Section 10 credits
Jun Ishikawa's Grassroots DOS screen reader and thanks him for
permission to use the dictionary. The text of that permission is
not reproduced there. Keep this provenance separate from the NVDA
Japanese copy and the converter's own terms.

For a separate comparison pass use `--original-bep /path/to/bep-ss/bep-eng.dic`
with the same audit command. The probe verifies the source hash,
normalizes half-width kana, skips ambiguous or unsupported readings
and checks exact isolated words only. It does not interpret BEP flags
as Japanese accent positions or recreate BEP's matching behavior.

With the selection at 0cd1a77, 268 of 270 potential converter candidates
had the same reading in the original BEP data. After the compound pass
231 of 232 do. The remaining spelling is `possibility`. All 231 produce
byte-identical single-reading noun records with at least one of two
accent patterns. The reference determines which pattern counts as a
match for evaluation. This is a coverage bound before independent accent
selection and phrase tests. No BEP records are written to the source
tree, built into ReLoq or required for CI.

## Mora length, closure and pitch selection

[775be06](https://github.com/hozosch/Reloq-C/commit/775be06d4e6ed7f3cd68ccdbfbf11013a742cd1f)
replaces 202 more of the English records used by the Japanese reader.
Eighty of the new readings come from the spelling rules and 122 from the
pinned CMUdict. Another 125 words previously using CMUdict now run
through the spelling rules alone. All new keys occur in the pinned
CMUdict. The number of stored CMUdict readings falls by three overall.

| Source in the Japanese reader | Before | After |
| --- | ---: | ---: |
| Shared spelling rules | 913 | 1,118 |
| CMUdict | 1,188 | 1,185 |
| HISS | 20 | 20 |
| Original English records | 1,133 | 931 |

The rules compute morae from spelling or romanized sounds before
adjusting the weight of the stressed syllable or the ending. A closure
can precede a stop, affricate or fricative in the supported onset set.
A long vowel repeats the vowel of the preceding mora. Neither operation
splits an existing heavy pair or expands a nine-mora reading. The pitch
pattern is applied after insertion. A penultimate accent moves left over
a long vowel marker, closure or nasal. The other new choices are an
initial accent and a flat reading. For example, message uses a closure,
coffee a long vowel and a penultimate accent, and Nintendo a flat reading.

The new field occupies one byte per entry in the loan index. Each entry
selects shared rules. The reader needs no additional dictionary at runtime
and includes no external converter code or BEP readings. Policy selection is word-specific and uses the reference
for compatibility. The 2,323 replacements cover 71.4% of this set of
3,254 records. Text coverage and provenance require separate evaluation.

### External dictionary comparison after this change

The [Katakana probe](../tools/audit_japanese_katakana.py) now reports
both its original two patterns and the full set of six. It keeps the
external kana unchanged. For the 920 remaining spellings the converter
has 684 exact hits. Of those, 209 produce the same sequence of morae.
With the two earlier patterns 124 match a complete single-reading noun.
With six patterns the upper bound is 172. Of those, 170 have identical
kana in the original BEP data. The original BEP probe also reconstructs
170 matching noun records. The test uses the reference to score any
matching accent, so it does not demonstrate independent accent selection.
Both external sources remain outside the build.

### Verification of the new loan policies

The [2.4.2 comparison](https://github.com/hozosch/Reloq-C/actions/runs/50297989495)
passed for Linux x64. The lookup test compared all candidate bytes in
order for the 3,243 keys, plus 119,976 negative probes. All 332,096
conversion checks and 228 pitch-decline and switching checks passed.
The published [2.5.0 Linux x64 add-on](https://github.com/hozosch/Reloq-C/releases/tag/v2.5.0)
from build 1797593660 also passed the same strict Japanese width and OW
integration comparison as 2.4.2. The report contained the same counts
and permitted changes, including the accepted Window and Windows vowels.

For the comparison with the previous Japanese build (1b45cb0), both
libraries use the same OW policy. All 10,284 phoneme comparisons matched.
All 1,920 standard audio comparisons matched, including 960 with indices.
An additional 2,943 indexed audio comparisons covered the 327 changed
spellings alone, title-cased before の and uppercased before を, at three
sample rates. Both PCM and index positions were identical. These tests
do not include a human listening evaluation or an NVDA device test.

The binary comparison found 931 of the original English records in the
candidate, down from 1,133. Both builds still matched 76 spelling contexts,
44 Latin supplement entries, the grammar and numbers block and all 22
packed Japanese word banks. To repeat with the two Linux x64 libraries
and the 2.4.2 reference checkout:

```sh
git show 1b45cb026837c0f4c3023e30c8bc5a4206b6fa5f:tools/japanese_loan_keys.txt > previous-keys.txt
python3 -B tools/compare_japanese_latin_lookup.py --reference-source release-source previous.so candidate.so --contexts --previous-keys previous-keys.txt
python3 -B tools/audit_issue81_payloads.py --reference-source release-source previous.so candidate.so
python3 -B tests/test_japanese_width_integration.py --release published250.so --candidate candidate.so --report comparison250.json
```

## Consonant groups, adjacent vowels and heavy syllables

[e4879d4](https://github.com/hozosch/Reloq-C/commit/e4879d4071ed0bbed142680a88a5fdc9f01ae8a5)
replaces 153 more records. All 153 spellings occur in the pinned
CMUdict. The reader derives 69 of these readings from spelling and 84
from CMUdict pronunciations. Another 33 words move from CMUdict to
spelling. The 2,476 replacements account for 76.1% of the original
3,254 English records used by the Japanese reader. This percentage
measures entries in one table. It cannot predict coverage of Japanese
text or establish permission to redistribute the rest of the engine.

| Source in the Japanese reader | Before | After |
| --- | ---: | ---: |
| Shared spelling rules | 1,118 | 1,220 |
| CMUdict | 1,185 | 1,236 |
| HISS | 20 | 20 |
| Original English records | 931 | 778 |

The joined spelling option handles vowel groups before r in floor and
a nasal before a consonant in Washington. The CMUdict adapter can insert
a glide between vowels in buyer and adapt the onset of hood in childhood.
The reader can double the first eligible consonant, lengthen the first
vowel or shorten the first long vowel. It tracks the stress position
through each operation. Pitch choices can include a dependent mora in
the stressed syllable or exclude a two-mora ending from the count.
These are per-word choices checked against the reference. Unlisted
words do not automatically use these options.

### Internal apostrophes

[96ac3af](https://github.com/hozosch/Reloq-C/commit/96ac3af8f2eb12695733629af595a086fdf180c7)
uses CMUdict for 30 more entries, including I'm, we're, let's and o'clock.
The analyzer already widens the apostrophe to FA 56. The lookup accepts
exactly that byte pair within a selected key. It leaves the original
span in the output record and does not change punctuation handling,
tokenization or any English dialect. Other encodings and punctuation
still take the original lookup path. The generator rejects a leading,
trailing or repeated apostrophe and forbids using these keys as
spelling rules, compounds, HISS entries or prefixes.

All 38 spellings with an internal apostrophe occur in the pinned source.
Eight retain their original readings because the tested alternatives
did not match both the sequence of morae and the accent. The remaining
words are couldn't, there'll, they're, wasn't, what's, where're, where's
and wouldn't. The [CMUdict audit](../tools/audit_japanese_english_lookup.py)
keeps the original 117,432 letter-only cases and scores the 6,586
spellings with an internal apostrophe separately.

The reader now has 1,220 spellings, 1,266 CMUdict readings and 20 HISS
readings. Together they replace 2,506 of 3,254 records (77.0%).

### Remaining spellings

The 748 original records represent 737 spellings. Of the 726 with a
single record, 606 letter-only keys and eight with apostrophes have a
pronunciation in the pinned CMUdict reader. Another 100 letter-only
keys pass its filter but have no entry, and 12 other keys fall outside
its spelling filter. Eleven other spellings have two records each.
Seven pairs are byte-identical. Two differ only in accent and two differ
in morae. Preserve the number and order of all candidates when extending
the single-reading interface.

The [external dictionary probe](../tools/audit_japanese_katakana.py)
found 542 exact spellings in the converter and 143 matching mora
sequences. With the same six pitch patterns as the preceding evaluation,
126 matched complete single-reading nouns. Original BEP 2.2 also
produced 125 of these with identical kana. These counts use the
reference to score pitch. Neither source was added to the build.

### Verification of both changes

The [Linux x64 workflow](https://github.com/hozosch/Reloq-C/actions/runs/50309772353)
passed at `32bc802dbe6f84c1c7f3c45f9d12368a1d2ca057`.
The lookup test verified the complete ordered records for all 3,243
keys and 126,797 negative probes. The standalone lookup also passed
with AddressSanitizer and UndefinedBehaviorSanitizer. All 332,096
conversion comparisons with 2.4.2 and 228 pitch and switching checks
passed. The width and OW report against the published 2.5.0 Linux x64
build was unchanged, including the accepted vowel differences.

Compared with the previous Japanese build from run 50297989495, the
two changes together preserved all 10,284 phoneme results and 1,920
standard audio results. For the 216 changed keys, 1,944 additional
indexed audio comparisons across three sample rates preserved every
sample and index position. The apostrophe check added 1,216 phoneme
and 76 indexed audio comparisons, including curly and full-width
apostrophes, repeated punctuation, longer tokens and Japanese phrases.
These are automated comparisons on Linux x64.

The binary audit found 748 original English records, down from 931.
Both builds still contain the same 76 English context records, 44 Latin
supplement entries, 22 packed Japanese word banks and the grammar,
function word and number block.

To compare these two builds, use the commands in the preceding section
with the following key list and comparison options.

```sh
git show 02e9561c18b9c763551d18b234238fdd339f8e8c:tools/japanese_loan_keys.txt > previous-keys.txt
python3 -B tools/compare_japanese_latin_lookup.py --reference-source release-source previous.so candidate.so --contexts --apostrophes --previous-keys previous-keys.txt
```

## Compound pronunciation from CMUdict

This change retires the last standalone English spelling exception table.
Its 76 entries covered word formation and stress, separately from the
748 remaining English dictionary records. The reader distinguishes
modifiers such as over-, compound heads such as -land, internal roots,
detachable endings and final syllables. It can reuse the same head for
a plural or derivative and return an onset to the next syllable.
For example, the reader recognizes the full spelling of “friend” but
leaves the d for the next step. Initial sy- and the combining form
aero- use spelling rules.

The [compound generator](../tools/generate_japanese_compounds.py) takes
only the pinned CMUdict as pronunciation input. It applies the existing
phone adapter to whole words or to marked spans of related words.
For example, the reading of -sition comes from the last five phones of
“position”. The program checks the input digest, spelling boundaries
and generated field sizes. The build uses the checked-in output without
loading an external dictionary at runtime.

The inventory, word boundaries, adaptation options and stress priorities
were chosen with access to the previous reader. Reproducible CMUdict
pronunciations do not establish independent origin of those choices or
the rest of the system. The binary audit still checks exactly the same
76 historical records, now identified by their positions in the pinned
2.4.2 reference. It checks the complete packed spelling table separately.
No reference rows go into generation.

On the 117,432 letter-only test inputs, disabling the new components
together changed 4,384 results, including 992 stress-only changes.
Removing Mc- alone changed 966 results. Removing -land changed 273
accents without changing any morae. The 342,841 local comparisons with
2.4.2 include 10,745 new component and boundary cases. All matched on
status, morae and accent.

```sh
python3 -B tools/generate_japanese_compounds.py cmudict.dict --check
python3 -B tools/measure_japanese_english.py cmudict.dict --rank
python3 -B tests/test_japanese_romaji.py --reference release-source --cmudict cmudict.dict --library candidate.so
python3 -B tools/audit_issue81_payloads.py --reference-source release-source previous.so candidate.so
python3 -B tools/compare_japanese_latin_lookup.py --contexts --apostrophes --reference-source release-source previous.so candidate.so
```

### Verification and use for selected loanwords

The [compound reader build](https://github.com/hozosch/Reloq-C/actions/runs/50331053223)
passed the Linux x64 comparison. The same 76 historical records that
matched the previous binary were absent. This checks one representation
of the data. Source provenance requires separate review. At this step,
all 748 English dictionary records and all 44 supplement records still
matched. All 10,437 phoneme and 2,532 audio comparisons against the
previous Japanese build passed, including 1,266 with indices.

The [loanword build](https://github.com/hozosch/Reloq-C/actions/runs/50331718942)
uses the compound reader for 129 whole-word loans including beautifully,
buyer, doorknob and manual. Each key exists in the pinned CMUdict.
The reader works within the folded word. It performs no recursive
dictionary lookup. The generated index selects the source before applying
the existing weight and pitch options. The key list and adaptation
choices were tested against the reference, so pronunciation coverage on
unseen words remains a separate question.

Of the 129 spellings, 46 replace original records. Another 83 previously
stored their own CMUdict-derived pronunciations. None of those 83 needs
more weight or accent choices than its previous set of options.

| Japanese reading source | Before | After |
| --- | ---: | ---: |
| Spelling rules, including the compound reader | 1,220 | 1,349 |
| Individual CMUdict readings | 1,266 | 1,183 |
| HISS readings | 20 | 20 |
| Original English records | 748 | 702 |

This accounts for 2,552 of 3,254 records in one table (78.4%). The
remaining 702 records cover 691 spellings, including all 11 spellings
with two alternatives. The separate converter probe now gives an upper
bound of 114 matching nouns with six possible pitch choices. The original
BEP probe matched 113 of these. Neither dictionary enters the build.

### Case-sensitive supplement lookup

The [supplement build](https://github.com/hozosch/Reloq-C/actions/runs/50332188780)
reuses 13 more readings, including Microsoft, Office and LINUX. It
requires the exact capitalization before producing a prefix candidate.
The generated index preserves the phrase class of proper names and
selects a separate accent for GATEWAY, LINUX and UNIX. It leaves the
ordinary folded reading untouched. With the earlier element change,
14 of the 45 Latin supplement entries now share the loan reader. The
original supplement shrinks from 991 to 704 bytes (31 records).
All 45 keys are prefix-free as a set. No match can displace an earlier
candidate by moving to the shared lookup.

### Combined verification

All three Linux x64 workflows passed. In the final lookup test every
field matched for 3,243 spellings, including the order of alternatives.
The 130,628 negative probes concern the exact word lookup. The separate
prefix check covers every supplement spelling, truncated and extended
inputs, and case changes. The test now encodes uppercase A at 82 60 and
also retains the older shifted probes. The lookup passed AddressSanitizer
and UndefinedBehaviorSanitizer on the same inputs.

Compared with the [preceding Japanese build](https://github.com/hozosch/Reloq-C/actions/runs/50309772353),
the final library at `7dac3660efd272ac4c8a13e75fece6a89ae48f46` matched
all 11,833 phoneme comparisons and 4,039 audio comparisons. These include
1,161 additional checks of audio and index positions for the 129 changed
words at three rates. The comparison report against the published 2.5.0
Linux x64 library was unchanged, including the intentional OW differences.
The binary scan found 0 of 76 historical contexts, 702 of 3,254 English
records, 31 of 45 Latin supplement records and all 22 packed Japanese
word banks. The grammar, number and function-word block also remains.
These automated tests cover Linux x64.

```sh
git show c37d36d4ffbdd66649585a15fb28841885a168b7:tools/japanese_loan_keys.txt > previous-keys.txt
python3 -B tools/compare_japanese_latin_lookup.py --contexts --apostrophes --reference-source release-source --previous-keys previous-keys.txt previous.so candidate.so
```

## Katakana readings for the supplement and ordinary loans

The [supplement change](https://github.com/hozosch/Reloq-C/actions/runs/50338031380)
removes the last 31 packed Latin supplement records. Fourteen of the
45 keys share ordinary readings. The other 31 use 28 project spellings
in Katakana. For example, Am/pm, AmPm and am/pm share one reading.
TOSHIBA and WebSphere have an explicit accent mark. The other spellings
use existing mora-based accent rules. The generated index is ordered by
the bytes used by the analyzer. A match requires the correct case and
punctuation, including the slash in Am/pm and the hyphen in J-PHONE.
The prefix can end before the end of the input. The prefix-free check
prevents a shorter key from hiding another candidate.

The [first group of 314](https://github.com/hozosch/Reloq-C/actions/runs/50338691173)
and [another 167](https://github.com/hozosch/Reloq-C/actions/runs/50339411422)
use project readings in [the loan selection](../tools/japanese_loan_keys.txt).
Each `kana` line specifies an unmarked Katakana spelling and one of the
existing accent rules. The generator interns equal spellings. The C
reader converts them with the same kana routine as the 20 HISS entries.
The source groups stay separate. The HISS subset and CMUdict inputs
are unchanged. For example, behavior and behaviour share ビヘービアー
but select different accent rules. The spelling matters for the adapted
rule, which checks English endings. Historical keys such as jersy remain
exact keys and introduce no general autocorrection.

These spellings were written for ReLoq, including variants for English
names, loanwords and abbreviations. The old lookup was available during
development. Its keys, candidate classes, morae and accents informed
compatibility tests and the selection among proposed readings and
policies. Some selected readings preserve unusual historical pronunciations.
No BEP pronunciation list or converter output was imported. Generation
uses the checked-in selections and the pinned inputs without reading
the historical dictionary. The selection and provenance still need
review for issue 81.

| Source in the English table | Records |
| --- | ---: |
| Spelling rules, including the compound reader | 1,349 |
| CMUdict | 1,183 |
| HISS | 20 |
| Project Katakana and shared accent rules | 481 |
| Original records | 221 |
| Total | 3,254 |

This replaces 3,033 of 3,254 records (93.2%) in the English table used by
Japanese. The 45 supplementary keys are counted separately. The remaining
6,252 bytes of original English records cover 210 keys. Counting each
record once gives the following breakdown.

| Remaining case | Records |
| --- | ---: |
| Ordinary single readings within the current size limits | 164 |
| Seven keys with two identical candidates each | 14 |
| Four keys with two different candidates each | 8 |
| One letter, more than 13 letters, or more than nine morae | 15 |
| Keys ending in one or more 0xffff pairs | 11 |
| Contractions with an internal apostrophe | 8 |
| Different grammatical attributes (fizz) | 1 |

A later replacement should keep the number and order of candidates even
for duplicate rows. The four keys with distinct candidates are channel,
copyright, exchange and impress. A key ending in 0xffff needs a check
of the analyzer's input representation before interpreting it as an
ordinary abbreviation.

### Verification against the preceding Japanese build and 2.5.1

All three Linux x64 builds passed. The final candidate at
`2c3b982fd22755ba4499042102cf54041f38c0a3` passed the 2.4.2 workflow,
including 676,568 regular Latin spellings, 342,841 conversion comparisons
and 228 checks of pitch decline and language switching. The dictionary
test compared every field and the candidate order for all 3,243 spellings
and checked 131,589 negative keys. The local lookup also passed with
AddressSanitizer and UndefinedBehaviorSanitizer enabled.

The binary scan against the preceding Japanese build found 0 of 45
original Latin supplement records, down from 31, and 221 of 3,254 English
records, down from 702. No historical spelling contexts matched. All 22
packed Japanese banks and the 25,304-byte grammar, number and function-word
block still matched. These are exact sequence checks.

The [preceding build](https://github.com/hozosch/Reloq-C/actions/runs/50332188780)
and the new build each passed the same comparison against the published
2.5.1 Linux x64 core. The two JSON reports were identical. The deliberate
OW differences relative to the published version remain, including the
long o without a separate u in Window and Windows. The long final o in
hello is unchanged.

Direct comparison of these two Japanese development builds gave 11,833
matching phoneme comparisons and 8,033 byte-identical audio comparisons.
The latter comprise 2,802 general checks, 76 with apostrophes, 4,329 with
indices for the 481 changed words and 826 with indices on each side of a
Latin span. The last group covers all 45 supplement keys and 14 other
spellings before の and を at all seven sample rates. Callback order and
byte offsets matched in the indexed cases. These tests use the Linux
x64 ECI interface. They do not measure perceived quality on a device.

To reproduce the comparisons, use the libraries from the preceding
build and the final candidate as previous.so and candidate.so. Use the
unmodified 2.4.2 source for release-source.

```sh
git show a56a20446e6a6cf05abcf9189df68040ebd842a5:tools/japanese_loan_keys.txt > previous-keys.txt
python3 -B tools/compare_japanese_latin_lookup.py --contexts --apostrophes --segmented --reference-source release-source --previous-keys previous-keys.txt previous.so candidate.so
python3 -B tools/audit_issue81_payloads.py --reference-source release-source previous.so candidate.so
```

## Long and alternative readings, contractions and invalid keys

The [loan change](https://github.com/hozosch/Reloq-C/actions/runs/50352717870)
covers another 179 spellings and 190 records. These include the eight
remaining contractions, all ten readings that exceed nine morae and
the single-letter key i. The checked-in Katakana proposals include
variations in vowel length, consonant closure, voicing and the use of
full-size versus small kana. The compatibility comparison selected
spellings and accents from these variants using the old dictionary.
Generation uses the project text and the existing pinned sources. The
pronunciation choices and the historical key set still need provenance
review.

The new keys include 121 with a shared first accent policy and 58 with
an explicit mark after a mora. Long readings continue to use the
planner's separate word storage. Weight changes stay limited to inline
readings. The generated index also keeps the exceptional grammatical
attribute of fizz.

All eleven keys with two rows are represented directly. The `repeat`
option preserves both candidates when they are identical. The `also`
option gives the second reading and accent separately. A lower-bound
lookup returns the first candidate first, including when there is room
for just one in the planner. For example, channel has two different
readings, while copyright has the same spelling in kana with different
accents. Prefix references use the expanded index.

### Why eleven old rows were removed without replacement

The old table contains eleven keys with one or three trailing 0xffff
pairs. The text path cannot produce these byte pairs. The classifier
accepts only the 52 full-width Latin letters for KIND_LATIN. The context
pass can relabel such letters as KIND_ENGWORD. The word collector also
admits the apostrophe at FA56. The two hashes after the collected text
are outside its declared length.

A direct lookup of any of these eleven malformed keys now returns no
candidate. The reference test explicitly counts them as negative cases
and still compares the complete ordered records for all 3,232 valid
keys. No rule expands an ordinary stem or a period to a removed key.
The [planner test](../tests/test_japanese_loan_boundaries.c) exercises
all 65,536 pairs using the real input classifier. It also checks the last
candidate slot and the last long-word slot and verifies that inline
candidates are still available when long-word storage is full.

| Source in the Japanese English table | Records |
| --- | ---: |
| Spelling rules and compound reader | 1,349 |
| CMUdict | 1,183 |
| HISS | 20 |
| Project Katakana (660 keys) | 671 |
| Unreachable input keys removed | 11 |
| Original records still present | 20 |
| Historical total | 3,254 |

The remaining 557 bytes contain one entry each for beyond, bridegroom,
busiest, charade, chicago, dandelion, disaster, elsewhere, mason,
netherlands, palindrome, plague, poultry, radium, schweitzer, shudder,
sip, souvenir, switzerland and windowpane. The independent candidates
tested did not reproduce those readings. In particular, Chicago has an
unusual two-mora output. Revisit these cases separately before changing
the approved sound.

### Verification of alternative and long readings

The first build and the [expanded test run](https://github.com/hozosch/Reloq-C/actions/runs/50353078241)
produced byte-identical Linux x64 cores with SHA-256
`a774216b7563580c3748e3f71280e013f2ebe634951fbfd457e977e4c2aa5888`.
The core grew by 16,384 bytes from the [previous Japanese build](https://github.com/hozosch/Reloq-C/actions/runs/50339411422).
The binary audit found 20 original English records, down from 221.
All 22 packed Japanese word banks and the grammar, function-word and
number block still match. No historical spelling contexts or Latin
supplement records matched. This measures exact byte sequences only.

The local dictionary check passed with AddressSanitizer and
UndefinedBehaviorSanitizer. It compared all fields for every valid
candidate and rejected 132,016 negative keys. The 2.5.1 comparison
report is unchanged, including the intended long o in Window and
Windows. The direct comparison between Japanese builds is separate
from that check because they both have the same OW policy.

Both workflows passed, including 676,568 regular Latin spelling checks,
342,841 comparisons of status, morae and accent and 228 pitch decline and
language switching checks. Against the previous Japanese build, the
comparison suite yielded 12,229 matching phoneme comparisons and 5,679
byte-identical audio comparisons. The counts include 396 cases with
abbreviation and compound boundaries, 1,611 indexed audio cases for
the 179 changed keys and 1,190 segmented checks across seven sample rates
for 85 words and abbreviations. The latter count includes the earlier 826
checks only once. The indexed cases also matched callback positions.

An additional local run matched 2,864 phoneme comparisons across eight
contexts per changed key with tags on and off, including full-width text,
numbers, case transitions and explicit spelling. Nine more indexed audio
comparisons covered mixed sentences and repeated long words. All audio
checks used Linux x64 and the ECI interface.

```sh
git show 5c9ccb12b6f1d1a86184cdb690f64dd97b4f9fac:tools/japanese_loan_keys.txt > previous-keys.txt
python3 -B tools/compare_japanese_latin_lookup.py --contexts --apostrophes --segmented --reference-source release-source --previous-keys previous-keys.txt previous.so candidate.so
python3 -B tools/audit_issue81_payloads.py --reference-source release-source previous.so candidate.so
```

## Japanese readings for the final 20 Latin words

The Latin lookup now has a single generated index. It produces 3,243
ordered candidates for 3,232 valid spellings. Eleven malformed historical
rows remain excluded. Of the 3,243 candidates, 1,349 use spelling rules
or the compound reader, 1,183 use CMUdict, 20 use HISS and 691 use
project Katakana. The old 557-byte fallback, offset index and second
search are gone. The former data file now handles key matching and the planner
record format. The dictionary and productive spelling paths use the same
compiled word formation code. A miss returns zero entries to the existing
planner, which can still use productive readings for unknown words.

The final 20 are deliberate pronunciation changes. Their targets are
project choices written in Japanese, independent of the old record
bytes. Use Katakana to represent the sound of each Latin name or word.
Keep the English name recognizable when the Japanese name differs. For less common words, use a phonetic approximation in
Katakana. Keep the approved ウインドー of Window in windowpane. Examples
of usage checked when choosing spellings include the
[a wedding glossary](https://www.jhs.ac.jp/weddingplanner/glossary/sp/ha/hu/147-2.php),
[a clothing glossary](https://www.fastretailing.com/jp/glossary/4037.html)
and [Tokyo Disney Resort](https://www.tokyodisneyresort.jp/tdr/resortline/souvenir.html).
These sites are not build inputs. The target accents follow the sound
of the Japanese text in the reference synthesizer. Agreement with that
voice does not establish that each accent is idiomatic.

| Latin word | Japanese target |
| --- | --- |
| beyond | ビヨンド |
| bridegroom | ブライドグルーム |
| busiest | ビジエスト |
| charade | シャレード |
| chicago | シカゴ |
| dandelion | ダンデライオン |
| disaster | ディザスター |
| elsewhere | エルスウェア |
| mason | メイソン |
| netherlands | ネザーランズ |
| palindrome | パリンドローム |
| plague | プレイグ |
| poultry | ポールトリー |
| radium | ラジウム |
| schweitzer | シュバイツァー |
| shudder | シャダー |
| sip | シップ |
| souvenir | スーベニア |
| switzerland | スイッツァーランド |
| windowpane | ウインドーペーン |

The first comparison caught an early accent in dandelion and an extra
vowel in elsewhere. The revised readings use the regular third-from-last
accent in both cases. In エルスウェア the Japanese text analyzer joins ウェ
after ス. The Latin reader expresses the resulting morae as エルスエア to
avoid an extra u. The expected text in the test remains エルスウェア.
An explicit accent on the last mora of プレイグ matters before a particle.

The [dictionary test](../tests/test_japanese_loan_lookup.py) still compares
every byte of every other valid candidate to 2.4.2, including alternatives.
For revised words it checks the text span, attribute bytes and length
bounds. The [speech test](../tests/test_japanese_width_integration.py)
checks all 20 against spoken Japanese text in three contexts, with
upper, lower and initial capitals, at both widths and both tag settings.
Explicit spelling must still match the old letter-by-letter output.
The comparison tool uses Japanese text for these words only when
requested with `--kana-targets`. For indexed audio on isolated words,
the tool supplies a Japanese full stop on both sides to equalize the
different end pauses normally applied to Latin and Japanese input.
The phoneme checks also cover unpunctuated words.

### Country names after listening feedback

The first listening sample used the local names オランダ and スイス.
For a screen reader these substitutions obscure which English words
were on the page. The [updated readings](https://github.com/hozosch/Reloq-C/commit/37825dbf1c2c7aa7369a1352dde08b880c172165)
keep the ending of Netherlands and the last part of Switzerland.
The two project spellings above are phonetic approximations. The
Japanese text analyzer still handles オランダ and スイス as written.
The integration test covers these Japanese inputs, the two new
Katakana targets, Latin spelling mode, both character widths and
the particles の and を.

The Linux x64 [country name build](https://github.com/hozosch/Reloq-C/actions/runs/50362015856)
was compared locally to the shared reader build below. The two words
matched their Japanese targets in 144 phoneme comparisons. The other
18 revised words matched the preceding build in 1,296 comparisons.
Audio and ECI callback positions matched for all 168 comparisons against
the two new Katakana targets and 252 comparisons against the previous
readings of the other 18 words. These tests span seven sample rates.
All 9,858 comparisons of the remaining English dictionary and prefix
inputs were unchanged. The separate 2.5.1 integration check also passed.

The existing Japanese voice renders ツァー close to a long ta in this
context. This change only selects a reading for each Latin word and
leaves the shared Japanese sound conversion untouched.

### Verification before the country name change

The [pronunciation build](https://github.com/hozosch/Reloq-C/actions/runs/50358702917)
and the [shared reader build](https://github.com/hozosch/Reloq-C/actions/runs/50359032553)
passed the Linux x64 workflow. Each run includes 720 comparisons to
Japanese targets, 342,841 spelling conversions, the full dictionary
check and 228 pitch decline and language switching checks. The local
lookup test with AddressSanitizer and UndefinedBehaviorSanitizer also
passed with 132,056 negative keys.

The reference for general regression checks was the
[previous Japanese development build](https://github.com/hozosch/Reloq-C/commit/3b7e47558a19db5b2681b07158d0ab23cd97e810).
In the comparison against the pronunciation build, 12,169 phoneme and
4,068 audio comparisons matched the previous input unchanged. The
remaining 60 phoneme and 180 indexed audio comparisons matched the
Japanese targets for the revised words. Between the two new builds
all 12,229 phoneme and 4,248 audio comparisons used identical input.
The local segmented comparison of the revised readings with Japanese
text passed for 20 keys, three case variants, two particles and seven
sample rates (840 PCM and callback comparisons). The checks compare
callback offsets as reported by ECI. They do not measure screen reader
navigation on a device.

The shared reader build is 53,985,584 bytes (48 bytes smaller than
the previous development build). SHA-256 is
`81b2cf640235a0bb4fe77b4b21d257bdee120db610f159667a68b47e72e92421`.
A second comparison against the published Linux x64 core from 2.5.1
passed the width and pronunciation suite. Both poultry and windowpane
also occur in the OW inventory. Their new Japanese readings are tested
directly. Window, Windows and hello keep their previous expectations.

The binary audit found zero of the 3,254 exact English records and
zero of the 45 Latin supplement records. It still found all 22 packed
Japanese banks and the grammar, function-word and number block. Exact
byte checks cannot establish the origin or permission to redistribute
the remaining data, the word selection or past compatibility decisions.

```sh
# Run this historical comparison from commit c9f419f46b6fa842feb05105b76e1dfcdcfe3264.
git show 3b7e47558a19db5b2681b07158d0ab23cd97e810:tools/japanese_loan_keys.txt > previous-keys.txt
python3 -B tools/compare_japanese_latin_lookup.py --contexts --apostrophes --segmented --kana-targets --reference-source release-source --previous-keys previous-keys.txt previous.so pronunciation.so
python3 -B tools/compare_japanese_latin_lookup.py --contexts --apostrophes --segmented --reference-source release-source --previous-keys previous-keys.txt pronunciation.so shared.so
python3 -B tools/audit_issue81_payloads.py --reference-source release-source previous.so shared.so
```

## First NAIST-JDIC readings for Japanese words

The 2.4.2 index contains 128,587 distinct written forms and 136,733
ordered candidates. The [first migration](https://github.com/hozosch/Reloq-C/commit/2c14bcba160663cbdaa73c2d192dbeabe267efa5)
replaces the pronunciations and accents of 62,423 candidates. The
written form, sequence of encoded morae and accent must all match.
56,680 spellings have every reading covered and 3,593 have a mixture
of old and new readings. The index still supplies the spelling list,
three grammatical bytes per candidate and the order of alternatives.
Compatibility with the old index also determined which source rows
were selected. None of these choices is counted as independent here.

The source is [NAIST-JDIC in Open JTalk](https://github.com/r9y9/open_jtalk/tree/462fc38e7520aa89e4d32b2611749208528c901e/src/mecab-naist-jdic).
See [NOTICE](../NOTICE) for attribution and the upstream terms.
The SHA-256 of the UTF-8 CSV is
`ab4463fb4aa953986b4e4be13d332e5ca4bb0451615f34fdefc46c971ec8016e`.
The generator reads 61,466 one-based CSV record numbers from
`tools/japanese_naist_rows.txt`. It converts the pronunciation in column
13 with the project's Katakana encoder and checks the length against
column 14. It takes the source accent from that column. The first
matching source row suffices even if several grammatical variants use
the same pronunciation. The 44,010 distinct pronunciation and accent
pairs occupy 222,237 bytes. Regenerating this pool from the row list
requires no historical dictionary. Reproducing the row selection and
the residual index still requires the 2.4.2 source.

Of the remaining 74,310 candidates, 15,166 match the morae but have
a different accent, 6,333 have other readings for the same spelling
and 52,805 lack a usable source row after conversion and length checks.
The last six need a longer length field. The reader now bounds each
record by its node and explicitly stores lengths of 16 or 17 morae.
The old four-bit lengths wrapped to zero or one in ｂ７４７ｘ,
岡本工作機械製作所, 三井住友海上火災保険, 電通国際情報サービス,
日本色材工業研究所 and 放電精密加工研究所. The migration checks the
expected byte span up to the separator for each of these records.

The 22 repacked banks use 1,925,716 bytes. A nonzero high nibble and
a zero low nibble select a pronunciation table by mora count. A base
255 index keeps the node separator out of the reference. A zero header
introduces a longer inline reading. The [root index](https://github.com/hozosch/Reloq-C/commit/64717acc2536d7ff81fd4935edeab2b541030f0a)
uses another 16,388 bytes to restrict the first lookup to a range of
at most 16 character codes. All tables are static. The installed engine
needs neither the CSV nor a dictionary service. Repacking changes the
physical byte sequences even where the underlying records are still
in use. The count above tracks logical replacements.

### Reproducing the native Japanese checks

Use the 2.4.2 checkout named `release-source` for the index and a Linux
x64 build of [the approved Latin revision](https://github.com/hozosch/Reloq-C/commit/563c00c266242d658c3c84cd913abd21b21785a3)
as `previous.so`. Use the [indexed build](https://github.com/hozosch/Reloq-C/actions/runs/50367360302)
as `candidate.so`.

```sh
mkdir -p build
curl -fsSL https://raw.githubusercontent.com/r9y9/open_jtalk/462fc38e7520aa89e4d32b2611749208528c901e/src/mecab-naist-jdic/naist-jdic.csv -o build/naist.csv
python3 -B tools/generate_japanese_naist.py build/naist.csv --check
python3 -B tools/migrate_japanese_words.py --reference-source release-source --naist build/naist.csv --check
python3 -B tests/test_japanese_native_words.py --reference-source release-source --naist build/naist.csv --sanitize
python3 -B tools/compare_japanese_native.py --jobs 6 --reference-source release-source --naist build/naist.csv previous.so candidate.so
```

The C lookup and decoder matched all 136,733 ordered candidates and
329,223 empty or missing keys under AddressSanitizer and UndefinedBehaviorSanitizer.
The probe uses actual CP932 byte paths so IBM and NEC aliases remain
distinct. The six extended records are verified against their complete
payloads and rendered on the candidate only. In ordinary text the
alphanumeric example follows the Latin and number paths.

The separate comparison with 2.5.1 passed, including 720 checks for
the 20 words above. The Linux x64 workflow passed against 2.4.2.
The additional comparison with the preceding development build separates
the 128,581 other spellings into 128,279 spoken inputs and 302 that
produce no audio in isolation. The latter include 283 single characters
outside the Shift-JIS repertoire used by the converter, plus 19 signs
and isolated forms. For example, 髙 is silent and 髙山 currently yields
only the second character. That limitation predates the new dictionary.
Handling extensions needs a separate compatibility decision.

The ECI phoneme probe can report unexpected tags for an empty result.
Querying 髙山, 聳やか, 髙山 and 聳やか in succession reproduced this in
both builds. Rendering the same sequence returned zero samples for
each 聳やか. The test checks the actual PCM and callback offsets for
all 302 silent inputs, separately from the phoneme comparisons.
The complete forms 聳やかす, 聳やかした, 架かる, 舐め回す and 扨置く all produced
nonempty identical audio and callback positions.

All 130,679 nonempty phoneme traces matched, covering the other
128,279 spellings in isolation and 2,400 examples with の or を. The
audio comparisons used 100 sampled spellings and 33 controls, each
with both particles at seven sample rates. All 1,862 PCM streams and
the ECI callback positions matched byte for byte. Fourteen additional
sentence comparisons passed. These checks cover Linux x64 and do not
measure Windows screen reader latency or validate Japanese naturalness.

For the next comparison, 2,560 of the 15,166 accent-only differences
have a choice between zero accent and an accent on the last mora.
In 1,384 cases the old reading has zero accent, and in 1,176 it has
final accent. Check these with a following particle even when they
sound alike in isolation. This migration retains the previous accents.

## Japanese stems, names, character readings and noun classes

The [NAIST expansion](https://github.com/hozosch/Reloq-C/commit/005f6cc0f599ef1596ea14a98ce3c3d2893ed4fe)
and [character and noun update](https://github.com/hozosch/Reloq-C/commit/9d76b4520a07225efa0efb698fd40107986ab04d)
cover 133,607 of 136,733 candidate pronunciations. This counts ordered
candidates, including repeated pronunciations with different grammatical
roles. The 130,103 selected source sequences cover all candidates of
125,513 written forms and some candidates of 178 more. Another 2,896
written forms have no replacement yet.

| Source used to produce the morae | Source or rule accent | Retained accent | Candidates |
| --- | ---: | ---: | ---: |
| Direct NAIST pronunciation | 62,423 | 15,166 | 77,589 |
| NAIST reading alternative or stem | 2,115 | 477 | 2,592 |
| Multiple NAIST components | 16,129 | 23,543 | 39,672 |
| With a Unihan component | 829 | 9,747 | 10,576 |
| With literal Kana and no Unihan component | 56 | 436 | 492 |
| With an inferred name component | 372 | 1,637 | 2,009 |
| With omitted written Kana and no inferred name | 410 | 267 | 677 |
| Total from the new generation path | 82,334 | 51,273 | 133,607 |

Each candidate counts once. Name and omitted-Kana components take precedence
over Unihan and literal Kana if both are involved. A generated accent on
a mixed reading can come from the join rule on a later component.
Unihan supplies no pitch information. A total of 3,126 candidates retain
both the old pronunciation and accent, including the six extended
records. The percentage of matched sounds is not a measure of how much
of the product has permission for redistribution.

### How to trace a source sequence

Each line in `tools/japanese_naist_rows.txt` describes one written form
and one reading. Concatenate its space-separated references in order.
The generator needs the pinned NAIST CSV above, [Unicode 17.0.0
kJapanese](../data/unicode/README.md) and these references. It checks
both source digests. The selection step still uses the 2.4.2 inventory,
including the old spelling, morae and accent. Selection of alternatives
and actual dictionary coverage thus remain compatibility decisions.

| Reference | Input and operation |
| --- | --- |
| Decimal number | One-based NAIST row, using column 13. An optional `r` takes the alternate spelling in column 12. |
| `s` suffix | Remove the corresponding final Kana and mora of a regular verb or adjective base form. |
| `uXXXX.I` | One-based reading I of the Unicode character with hexadecimal code XXXX, expanding inclusive ranges. |
| `kXXXX…` | Literal written Kana, four hexadecimal digits per character. |
| `l` suffix | Long-vowel alternative to a Unihan or Kana sequence. |
| `v` or `q` suffix | Voice the initial consonant inside a compound or replace an eligible final mora with a small tsu before a matching onset. |
| `nXXXX.I` | One-based inferred name reading in sorted order for character XXXX. |
| `oI.N` | NAIST row I with N matching final written hiragana omitted, retaining their sounds. |

The matcher consumes the complete spelling and pronunciation together.
It considers direct and compound NAIST forms first, then adds Unihan
and written Kana for unmatched words. Finally it checks omitted Kana
and name parts. For two-character proper names, the generator subtracts
a known single-character noun reading from the corresponding edge of
the name. It accepts a remaining reading only with at least two different
neighboring characters as evidence. This heuristic does not determine
which reading of a new name is correct. The selected sequences reproduce
the existing choices. It does not expose a new fallback for unseen names.

For NAIST joins the project uses C1 to offset a nonzero right accent,
C2 for the first mora on the right, C3 for the last on the left,
C4 for a flat compound and C5 to retain the left accent. Unknown joins
leave the accent unspecified. When the result is unavailable or differs
from the reference, the index carries a separate compatibility accent.
In those cases the source table stores the generated value or a flag for an unknown accent.

### Word classes and storage

For an unmodified direct row, the generator checks all NAIST analyses
with the same written form and pronunciation, including other accents.
It assigns a class only if they agree on a supported noun category.
The planner mapping uses 0 for general nouns, 126 for proper nouns,
1 for nouns taking suru and 3 for adjectival noun stems. In 55,456
candidates the source supplies the same class and the index omits
that byte. The other 81,277 candidates retain their class. All candidates
still use two original-derived attributes. The ordering of alternatives,
surface inventory, choice of which matches to accept and fallback data
also need further work.

A record with header 0xF1 through 0xFE uses a source class and the
length in the low nibble. A nonzero high nibble with low nibble zero
still gives the length for records with all three attributes. Both use
two base-255 index digits. A preceding byte from 238 through 253 holds
an explicit compatibility accent from 0 through 15. The first table
byte encodes a class and accent, or 255 for an unknown accent. The
decoder rejects missing required accents and unavailable class codes.
The extended inline and remaining short inline records keep their
previous format.

The 22 banks now occupy 1,756,569 bytes. The external pronunciation
tables contain 102,582 distinct records in 549,900 bytes. Together
these payloads grew by 158,516 bytes relative to the first NAIST
version. The root index is unchanged. An isolated lookup benchmark
over 128,581 shuffled keys had a median of 0.405 microseconds versus
0.388 in the preceding indexed build, across 24 timed passes each.
This measures traversal and decoding on the Linux test host.

### Comparing the two accent policies

There are 15,166 direct NAIST readings with a retained accent across
14,385 distinct written forms. The comparison changes only the
compatibility accent on those direct links. It tests all forms alone,
before `の音です。` and before `を使います。`. As more than one candidate
can share a spelling, the test counts changes in the selected output.
It cannot establish that an alternative never used by these contexts
is redundant.

The isolated trial used copies of the Linux x64 build with regenerated
data for the 22 banks. Exactly 15,166 accent prefix bytes differed.
To build the same experiment from source, use a separate checkout at
`9d76b4520a07225efa0efb698fd40107986ab04d`. In the retained-accent branch
of `tools/migrate_japanese_words.py` replace the single line that appends
the accent prefix with the following expression.

```python
result.append(ACCENT_PREFIX + (source_value[0] if kind == 'direct' else value[0]))
```

Regenerate that checkout with the migration command above without
`--check`, then build its Linux library as `trial.so`. Keep the normal
build as `candidate.so`. For the comparison against the preceding
indexed build, use `64717acc2536d7ff81fd4935edeab2b541030f0a` as
`previous.so`. Run the following in the current checkout.

```sh
python3 -B tools/measure_japanese_native_accents.py --reference-source release-source --naist build/naist.csv previous.so candidate.so
python3 -B tools/measure_japanese_native_accents.py --reference-source release-source --naist build/naist.csv --experiment candidate.so trial.so
```

Changing those accent bytes alone changed the phoneme trace for 12,600
spellings. Of these, 1,733 matched in isolation and differed only with
a particle. For example, あいおい acquired a different accent before の.
Eight spellings also differed in grouping, including 合わ. Another 1,784
spellings had matching nonempty traces in these contexts, and 架 was
silent in all three. No trial accents were merged. The previous count
of 2,560 flat versus final differences included every eligible source
alternative. Among the rows actually selected, 2,498 have that contrast.

### Logical dependency audit

Run the following command against the checked-in source without any
checkout of 2.4.2.

```sh
python3 -B tools/audit_japanese_native_sources.py --naist build/naist.csv
```

The audit traverses the actual packed index and checks the written form
and full table entry for every link against the generated sources.
Among the 51,273 retained accents on generated readings, 35,864 differ
from a predicted accent and 15,409 lack a prediction. Of the 3,126
inline candidates, 192 have one written character, 1,543 have two and
756 have three. These numbers include short forms and variants. They
are distinct from the number of silent inputs. An exact whole-bank
binary scan cannot recover this breakdown after the offsets change.

### Verification of the expanded dictionary

The direct accent comparison with the preceding development build
had zero differences across all 14,385 spellings in three contexts.
The diagnostic program renders up to eight words per observed pattern
in the three contexts. In the source-accent experiment, 110 of these
195 sampled PCM streams changed. The sample is stratified by observed
change and does not estimate a frequency in normal text. Comparing
the same 195 examples against the preceding development build with
the compatibility accents enabled gave identical audio and markers.

The [first Linux x64 build](https://github.com/hozosch/Reloq-C/actions/runs/50371602660)
and [expanded build](https://github.com/hozosch/Reloq-C/actions/runs/50372698694)
both passed the comparison with 2.4.2. The second also passed the
local integration suite against 2.5.1. The sanitizer check verified
136,733 candidates and 329,223 missing or empty keys. All candidates
kept their morae, accents, order and three planner attributes.

The separate comparison with the preceding indexed build matched
130,679 nonempty traces, 302 silent PCM and index results, 1,862
indexed audio samples and 14 sentences. The six extended records
also rendered successfully. As before, these tests do not establish
that the 302 silent inputs or partial readings of unsupported characters
are desirable. No Windows, NVDA, SAPI or Android listening test is
included.

## Supplementary input characters and native dictionary coverage

Results below supersede the counts in the preceding development steps.
All 136,733 candidate slots are counted, including alternative readings of
the same written form. Counts for different fields overlap.

| Field | Previous generated count | Current generated count | Still supplied explicitly by the compatibility index |
| --- | ---: | ---: | ---: |
| Pronunciation | 133,607 | 134,608 | 2,125 |
| Accent | 82,334 | 106,069 | 30,664 |
| Word class | 55,456 | 90,117 | 46,616 |
| Pair of planner flags using a neutral default | 0 | 12,631 | 124,102 |

Of the 30,664 explicit accents, 2,125 accompany inline pronunciations,
22,257 override different predictions and 6,282 lack a prediction.
Of the 128,587 spellings, 126,487 have generated pronunciation data for
every reading, 114 have both types and 1,986 have only inline records.
The 2,125 inline candidates include 1,099 two-character forms and 161
single-character forms. The six extended records remain inline.

### How to reproduce a reading

The new pass starts only after the previous matches have been fixed.
The following conventions extend the source sequence format above.

- An x reference selects a symbol, a date, a full-width Latin letter
  or a digit name. A separator with no sound must be inside the word.
  A j reference selects a Japanese numeral or counter form.
- A suffix of :l represents a long vowel across two components.
  A suffix of :p changes the h-series onset after a closure or nasal.
  The check for a permissible onset after a closure runs after both
  parts have been realized.
- An s reference uses a native Unihan reading without its final
  inflectional kana. A leading d writes the preceding kanji as 々
  and allows the second reading to undergo its own sound changes.
- An m reference infers a name component from two or more different
  NAIST neighbors. It uses Unihan to read the neighboring character.
  The earlier n references continue to use NAIST for both sides.

The first new pass covers 774 candidates and the additional pass covers
227. The generator reconstructs the whole spelling and mora sequence.
It takes 131,083 selected sequences to produce 101,217 distinct table
entries. The 22 index banks occupy 1,671,046 bytes and the pronunciation
tables occupy 543,793 bytes, a combined reduction of 91,630 bytes.
This measures the arrays alone.

### Pitch and grammatical information

A trailing @ selects an alternative accent. For 4,780 such sequences,
the generator uses a flat project default for isolated Unihan readings.
For the remaining 18,607 it uses estimates from NAIST-JDIC. The estimator
groups spellings into five partitions by CRC32 of their UTF-8 bytes.
It excludes the target partition, including all analyses of the target
spelling. Each different spelling, mora count and accent votes once.
At fixed mora count, try the last two characters within the same writing
system, the last character, spelling length, writing system alone and
finally all scripts. Require at least eight votes and use the smallest
accent position in a tie.

The compatibility step accepts an alternative only when it preserves
a prior reading and no already matching accent for that sequence is
displaced. The 23,387 marked sequences supply accents to 23,457 candidate
slots. These are selected matches. They cannot measure the accuracy of
the estimator on new words. The diagnostic for the 14,385 original
spellings uses the raw source accents to keep its comparison set stable.

Direct entries require a consistent class across analyses of a spelling
and pronunciation. Additional classes use verb conjugation, adjective
stems, the final component of a compound, names and isolated kanji.
The decoder uses these classes only where they agree with the planner.
A 0xEN header with a nonzero low nibble carries a two-byte table index.
It uses the source class, source accent and two neutral flags. A 0xFN
header with N from 1 through 14 retains two explicit flags. Both 0xE0
and 0xF0 remain ordinary length references. The decoder rejects a
compatibility accent prefix on a record with neutral defaults.

Even a record with neutral defaults still relies on the index for its
presence, position and choice of source. Reproducing the external table
without the old dictionary does not reproduce those decisions independently.

### Japanese text input

The Japanese text adapter now reaches 283 additional CP932 kanji found
in the word index. Of these, 281 are also standalone keys. Together
with the two full-width currency signs, 283 formerly silent single
inputs produce audio. Another 45 spellings contain an affected character.
For example, 髙山 now yields タカヤマ and 山﨑 yields ヤマサキ. These
are readings for the tested spellings. Individual people may use other
readings. The base JIS mappings and unsupported characters are unchanged.
See [the mapping sources](../data/unicode/README.md).

### Testing an inventory chosen without the compatibility list

The following diagnostic builds a proposal before it reads the reference
dictionary. The shipped voices do not use this proposal.

```sh
python3 -B tools/measure_japanese_native_selection.py --reference-source release-source --naist build/naist.csv
```

Consider only direct rows with one to ten written characters that round-trip
through CP932. Collapse repeated identical analyses. Require exactly one
candidate with a known class per spelling and give it neutral flags.
CP932 representability alone cannot establish that the analyzer visits a key.

The 483,939 eligible rows contain 397,462 spellings. Of the 217,316
unambiguous proposals with a class, 160,276 would introduce a new spelling.
71,547 reference spellings have no proposal. For the 57,040 shared spellings,
the first difference in each comparison was as follows.

| First difference | Spellings |
| --- | ---: |
| More than one reference reading | 1,584 |
| Mora sequence | 3,036 |
| Accent | 8,062 |
| Class | 2,856 |
| Non-neutral flags | 37,419 |
| Identical single candidate | 4,083 |

Flags are the largest remaining difference within this overlap. Even
the identical candidates may change segmentation if other words are
added or removed. Test the surrounding sentence before adopting a new
inventory.

### Verification

The [input change](https://github.com/hozosch/Reloq-C/actions/runs/50378270719),
[accent and class change](https://github.com/hozosch/Reloq-C/actions/runs/50379221096)
and [additional readings](https://github.com/hozosch/Reloq-C/actions/runs/50379904819)
use the Linux x64 comparison with 2.4.2. The local verification also uses
the earlier development library and the 2.5.1 integration suite.

The C reader under AddressSanitizer and UndefinedBehaviorSanitizer returned
the expected 136,733 ordered candidates and 329,223 empty or missing keys.
All candidate morae, accents and planner bytes matched. An isolated lookup
benchmark on the same 128,581 shuffled keys before and after the change
gave median CPU times of 0.411 and 0.410 microseconds per lookup over 12
passes of six traversals each. The checksums matched. These results cover
the lookup loop only and are too close to infer a speed improvement.

The separate input check requires changed indexed audio for all 328
affected forms, prior silence for the 283 single inputs and a nonempty
phoneme trace in the new build. The controls include 髙山, 山﨑, 塚崎, ￠ and ￡
compared with their kana readings without pitch markers. For binaries
from before the input extension, use the additional switch shown here.

```sh
python3 -B tools/compare_japanese_native.py --reference-source release-source --naist build/naist.csv --before-extensions build/previous/libreloq_eci.so build/candidate/libreloq_eci.so
```

An additional test used Windows, windows, window, Window, Chicago, hello,
he, Switzerland, Netherlands and NVDA across all seven sample rates.
The 210 indexed audio comparisons in isolation and with の and を matched
the previous development build. Another 210 comparisons combining those
words with the three restored names matched the build that introduced the
CP932 extension. The report against 2.5.1 retained exactly the previously
accepted Latin differences.

The remaining 19 silent results in the dictionary sweep comprise two
punctuation inputs and 17 stems. All 17 produced matching nonempty audio
and markers in full forms alone and in two sentence contexts. The forms
tested were 囁く, 堪る, 忝ない, 悄気込む, 扨置く, 架する, 架かる, 痺れる,
竦み上がる, 聳やかす, 舐め回す, 舐め尽くす, 褄どる, 褄取る, 訝しい,
辷る and 靡く. This does not guarantee useful output for an incomplete
fragment during character navigation.

The original 14,385-spelling accent set matched in all three contexts.
A separate check took the union of spellings marked @ and the 328
extension cases. Comparing against the build with just the input fix,
23,275 spellings had matching traces in isolation and with both particles.
褄ど and 舐め回 were silent in all three contexts on both builds.
The two samples overlap and should not be added together.

Without the additional switch, the full comparison between the input
fix and the final build matched 130,962 nonempty phoneme traces, 19
silent PCM and marker results, 1,862 indexed audio controls and 14
sentences. All six extended inputs rendered. These checks cover Linux
x64. They do not include a listening test in NVDA, SAPI or Android.

## Field-level grammar and a spelling-based search index

This section supersedes the earlier totals. It counts ordered candidates,
including distinct readings of a single spelling. Before and after refer
to the development branch at `335cff0` and the implementation described
here. Several fields can be generated for the same candidate.

| Candidate field | Previously generated | Now generated | Still explicit in the index |
| --- | ---: | ---: | ---: |
| Pronunciation | 134,608 | 135,171 | 1,562 |
| Pitch accent | 106,069 | 106,374 | 30,359 |
| Planner class | 90,117 | 105,358 | 31,375 |
| First planner flag byte | 12,631 | 36,274 | 100,459 |
| Second planner flag byte | 12,631 | 92,180 | 44,553 |

Both flag bytes are generated for 28,725 candidates. Of those, 24,073
use two neutral defaults. Across all generated fields, 4,878 first bytes
and 3,837 second bytes are nonzero. A neutral byte is a default and does
not establish that a grammatical distinction was inferred. For 17,647
candidates, all fields come from the source profile. The index still
chooses the candidate, its position and its source recipe.

Of the 30,359 explicit accents, 1,562 accompany inline pronunciations,
22,318 override a different estimate and 6,479 lack an estimate.
The pronunciation pool covers every reading of 127,041 spellings.
Another 74 have mixed sources and 1,472 use only inline readings.
Among the 1,562 remaining inline entries, 773 have two characters and
374 have three.

### Additional pronunciations

The existing 131,083 selected sequences remain available. A further
558 sequences cover 563 candidate slots across 556 spellings. The new
pass is limited to residual entries and accepts only exact matches of
the full written form and the complete sequence of morae.

- Codes a and b identify NAIST noun and proper-name rows and the side
  being inferred. The reading of the opposite kanji must leave exactly
  one possible cut using the available single-character NAIST and Unihan
  readings. This uniqueness test applies to the selected edge of one row.
  It does not imply a unique reading in another word.
- Code h removes written kana at the edges only if they match the
  pronunciation. Code i accounts for omitted medial okurigana. Code t
  forms a bound stem ending in a closure from a Unihan on-reading.
  It is valid only as an isolated stem in the index.
- Code y selects a project-supplied personal-name reading (nanori) of one
  kanji. Code w identifies a written component by its Unicode characters.
  Examples include abbreviations and the place-name reading of ケ.
  Neither list acts as a runtime substitution on arbitrary text.

Alignment covers 465 additional candidates. Project readings and
abbreviation components supply another 92 short candidates. All six
16- and 17-mora entries are now assembled from components as well.
For example, 岡本工作機械製作所 uses 岡本, 工作, 機械 and 製作所.
The historical length exceptions are used to read the comparison
fixture. The shipping index contains no special case for those words.

### Grammar and storage

A reading table has one row per distinct encoded record of a given
mora count. The first byte indexes a four-byte profile for that length.
The profile contains two planner flags, class and accent. A missing
class or pitch uses 255. Zero is a valid class and a valid pitch.
The per-length profile tables decouple class selection from accent
availability. Selecting a known class no longer requires a predicted
accent.

When NAIST analyses disagree on a direct word, the selected row may
propose a class. A compound can retain a proper name from an earlier
component. Adverbs, nominal forms and bound stems have separate rules.
A given name can supply 0x20, a surname 0x40 and a verbal noun 0x10 in
the second flag byte. Unmarked fields default to zero. Only individually
matching fields are accepted. The separate inventory diagnostic uses
strict mode and still requires consensus for direct analyses.

An inline candidate starts with a length of 1 through 15, followed by
accent, three explicit fields and morae. An external record has a nonzero
high nibble for length. Bit 3 adds 15 to that length. Bits 0 through 2
select profile values for the first flag, second flag and class. Only
unselected fields follow the header, then the optional pitch override
and the two base-255 reference digits. The runtime validates the length,
field count, index and profile bounds. All eight masks occur in the index.

The builder reconstructs prefix groups from Unicode spellings and the
CP932 codec, with the same IBM aliases as the text adapter. Each depth
has its own byte array and absolute offsets within that array. The old
22 storage partitions and their branch addresses are no longer inputs
to the builder. The reference reader remains separate. It supplies the
inventory and ordered candidates used to decide compatibility.

The ten index arrays use 1,552,887 bytes. The 102,472 pronunciation rows
use 549,835 bytes and their profiles use 2,572 bytes. These three payloads
total 2,105,294 bytes before the root offset table and C descriptors.

### First-character lookup

The first level uses the low six bits of the CP932 lead byte and the
whole trail byte to select a range. Leads 81 through 9F and E0 through
FC have disjoint low six bits, in ascending order. The generator rejects
other leads. The C lookup still compares the original two bytes, including
the high lead bits. An invalid input cannot match a valid key by folding
to the same slot. The sanitizer sweep includes every 16-bit input and
the alternate CP932 encodings.

The root table grew from 4,097 to 16,385 offsets of four bytes. Including
that table, the combined data decreased from 2,231,227 to 2,170,834 bytes.
The new lookup trades some of the reduction in the index for a direct
first-character lookup. It does not allocate per voice.

### Verification of the independent fields

The [grammar change](https://github.com/hozosch/Reloq-C/actions/runs/50381986200),
[reconstructed index](https://github.com/hozosch/Reloq-C/actions/runs/50382787955)
and [direct lookup](https://github.com/hozosch/Reloq-C/actions/runs/50383196805)
are tested on Linux x64. To regenerate and verify the source data and
the reader against the pinned 2.4.2 source, use the commands in
[the original instructions](#reproducing-the-native-japanese-checks).
The candidate audit requires only the public inputs and the current tree.

```sh
python3 -B tools/audit_japanese_native_sources.py --naist build/naist.csv
```

The C reader under AddressSanitizer and UndefinedBehaviorSanitizer
matched all 136,733 candidate slots, their ordering, all three planner
fields, accent and mora sequence, plus 329,223 empty or missing keys.

The following extra audio check uses the development build at
`335cff0` for both the previous list and previous binary. Use a prior
binary with the same CP932 input coverage. The long-record option
requires the corrected decoder. Omit it for an older binary because
the original decoder can read past those six entries.

```sh
python3 -B tools/compare_japanese_native.py --reference-source release-source --naist build/naist.csv --previous-recipes previous/tools/japanese_naist_rows.txt --previous-has-long-support build/previous/libreloq_eci.so build/candidate/libreloq_eci.so
```

For a local lookup benchmark, the same shuffled set of 128,581 keys
was used with the previous reader, the new reader with grouped root
ranges and the new reader with direct root access. The six extended
records were excluded from the timing set. Each of the six possible
execution orders was run once, with six timed passes of six traversals
per variant in each order. All checksums agreed. Median CPU time per
lookup across 36 passes was 0.511, 0.522 and 0.330 microseconds respectively.
Absolute timings varied between passes. This measures a lookup loop
and does not predict end-to-end NVDA latency.

The three development builds retained the same 130,962 nonempty traces
and 19 silent results in the dictionary sweep, 1,862 indexed comparisons
and 14 sentences. The 14,385-spelling pitch test gave no changes in
isolation or with the two particles. The 2.5.1 integration report kept
the previously approved Latin differences.

On both builds with the reconstructed tree, all 1,668 audio and
position-marker comparisons for the 556 affected spellings agreed
with the preceding development baseline. Three silent results were
the incomplete stem 痺 alone and with the two particle contexts.
Four full forms including 痺れる and 足が痺れた。 matched with speech
at all seven rates. The additional checks included 126 comparisons
for the six long records, 126 for restored names and currency controls,
210 for Latin words and 210 for mixed input. The earlier name sample
was byte-identical after re-rendering. These tests cover Linux x64 and
do not establish Windows, NVDA, SAPI or Android performance.

## Rebuilding the native tables without a reference checkout

Normal generation needs the pinned NAIST CSV described above, the checked-in
Unicode data, the project encoder, the source sequences and the separate
compatibility file. No release tree, engine or previously generated Japanese
word tables are required. The encoder now includes the shared mora header
directly, so it does not pull in the English compound table.

```sh
python3 -B tools/generate_japanese_native.py build/naist.csv --output-dir build/native
python3 -B tools/generate_japanese_native.py build/naist.csv --check
python3 -B tests/test_japanese_native_rebuild.py build/naist.csv
```

Omit both options to write into the Japanese source directory. The clean
build test copies just the declared inputs into a temporary directory, runs
the generator there and compares all three outputs byte for byte. It also
checks malformed data, ambiguous groups and stale fingerprints. Separately,
the original migration and sanitized C comparison still require the pinned
2.4.2 source. Changing the compatibility selection is distinct from
reproducing the current tables.

### What the compatibility file contains

The following description covers version 1. In
[version 2](JAPANESE-INTEGRATION-270.md#order-of-alternative-analyses)
the first digest also binds NAIST order proposals. Grouped patches can
supply individual fields in implicitly ordered sets of alternatives.

The first line of `tools/japanese_native_compat.txt` binds two SHA-256
digests to the format version. The first covers ordered recipes, their
spellings and encoded profiles. The second covers the remaining lines
with LF endings. Recipe numbers start at one in sorted order. Each field
is a hex byte or `--` to take the source value. The fields are the first
flag, second flag, class and pitch, in that order.

- A line starting with `@` applies the same four-field patch to a list
  of single-candidate recipe numbers.
- For ordered alternatives, each number can have a slash and its own
  patch. Reusing an ID allows different grammatical analyses of one
  pronunciation. An exclamation mark introduces four fields and the
  remaining morae, all in hex, for a reading without a recipe.
- Only a spelling without any linked reading needs a literal key. The
  equals sign introduces its UTF-8 bytes in hex. Otherwise the key comes
  from the linked recipes and all must agree.
- A single recipe without a patch needs no entry in this file. Any
  unspecified field in that recipe is an error.

Of 128,587 spellings, 127,338 are assembled from the selected sequences.
16,500 need no patch or ordering entry, 104,555 have a single patched
candidate and 6,283 have an explicit group with at least one linked
reading. The other 1,249 keys use only inline candidates. Reproducing
a key from a sequence does not explain why it was selected for inclusion.
The inventory, recipe choices, order and remaining values are still
compatibility decisions. The new file separates these decisions from the
source profiles. It does not change their provenance or licensing.

### Additional sources and pitch estimates

All 131,641 earlier recipes are retained. The next 230 matched readings
use Unihan alternatives (code e), proper-name components (code f), or
both. Names must share a written edge with at least three different
neighboring kanji and two different sounds beyond the hypothesized cut.
Only complete matches enter the pool. The inferred boundaries are
hypotheses and do not supply a default reading for unfamiliar names.
The Unihan sources and their scope are listed in data/unicode/README.md.

After trying the existing written-ending estimator, the marker `@m`
selects an estimate based on the last three or two spoken morae and
the total mora count. At least one earlier mora must remain outside the
ending. Each NAIST spelling gets one vote, conflicting accents for a
spelling abstain, and all spellings in the target's fifth of the data
are excluded. A strict majority of at least eight contributing spellings
is required. The estimator never reads reference accents. The migration
chooses an estimate only when it preserves a candidate and displaces no
earlier match. This selection uses the reference, so the 3,911 selected
estimates covering 3,919 candidate slots are not a prediction accuracy
measurement.

### Updated counts

These figures supersede the counts in the preceding section. The unit
is an ordered candidate, so a word can contribute more than once.

| Field | Generated | Still explicit |
| --- | ---: | ---: |
| Pronunciation | 135,401 | 1,332 |
| Pitch accent | 110,465 | 26,268 |
| Word class | 105,526 | 31,207 |
| First planner flag | 36,362 | 100,371 |
| Second planner flag | 92,387 | 44,346 |

Of 26,268 explicit accents, 1,332 accompany inline readings. For the other
24,936 candidates, 19,460 override a different estimate and 5,476 have no
estimate. Of 28,805 generated pairs of flags, 24,150 are neutral. All fields
are generated for 18,136 candidates, including some in groups that still
require an explicit order. The 1,332 inline readings occur in 1,317
spellings, including 68 with both generated and inline candidates.

### Written coverage before selecting a pronunciation

```sh
python3 -B tools/measure_japanese_native_selection.py --naist build/naist.csv --spelling-coverage
```

This separate test reads the first CSV column, before any filtering for
a pronunciation, word class or accent. Each distinct spelling counts once.
A dynamic program over the current keys finds the fewest pieces that can
spell a word verbatim and counts all segmentations with that minimum.
It never infers a reading from an ambiguous boundary.

| Written evidence in NAIST | All keys | Keys with only inline readings |
| --- | ---: | ---: |
| Exact spelling | 76,558 | 212 |
| One shortest split into components | 41,475 | 796 |
| Several equally short splits | 4,900 | 22 |
| No complete split | 5,654 | 219 |

These counts describe the spelling of a known key. They do not measure
which keys an independent segmenter would select. In particular, single
characters can make an exact split possible even where the pronunciation
of the compound cannot be derived from its components. The 219 uncovered
keys refer to NAIST alone, before consulting Unihan or project rules.

### Historical inline trial before the Katakana correction

Use revision `c2155d6` for this historical experiment. For the current
comparison use the instructions under Katakana corrections below.
The following diagnostic writes only to a new file. Use a disposable
checkout to build each trial. Replace only its generated Japanese word
index with the trial file and rebuild the Linux library. Keep an unmodified
build of the same revision as the baseline.

```sh
python3 -B tools/measure_japanese_inline.py omit --naist build/naist.csv --trial-index build/omit.inc
python3 -B tools/measure_japanese_inline.py katakana --naist build/naist.csv --trial-index build/katakana.inc
python3 -B tools/measure_japanese_inline.py omit --compare baseline.so omit.so
python3 -B tools/measure_japanese_inline.py katakana --compare baseline.so katakana.so
```

The omit trial retains the search paths, all generated candidates, their
order and every override. It drops just the 1,332 inline candidates. Empty
nodes can still lead to longer words. The katakana trial keeps the word
class, flags and accent and encodes the actual spelling for ten isolated
review cases. It does not change kana processing for any other word.
The two tests are separate. Neither trial index is shipped.

The local Linux x64 comparison used copies of the candidate library with
the trial index data substituted, leaving other tables in place. The
three positions below cover the word alone, then the word followed by
`の音です。` and `を使います。`. Equality requires identical samples and
index offsets. A star indicates a difference.

| Omit trial pattern | Spellings |
| --- | ---: |
| `***` | 1,185 |
| `*=*` | 6 |
| `*==` | 2 |
| `=**` | 2 |
| `===` | 122 |

The 122 equal results do not prove that the candidates are redundant.
In a separate check, suppressing just the inline candidates on those
122 paths changed the output of `喚く。`, `小汚ない。`, `間合い。` and `録る。`.
For example, 喚 still matched in all three short tests. A simultaneous
change to several entries cannot establish which individual candidate
the analyzer selected.

For the katakana trial, all ten pairs differed in all three contexts.
The review order is カヤバ, パル, ボニータ, ホーネン, ナカボーテック,
ポシェット, フクシマフーズ, サイバーエージェント, アチーヴ and リヴァプール.
The first two changes correct a transposition and a voiced onset. In both
cases the position of the original accent is preserved.

### Verification on Linux x64

Use the previous sequence file and two builds with long-word support to
include changed pitch sources in the comparison. The jobs setting applies
to the extra comparisons as well as the full trace sweep.

```sh
git show 454ff8b:tools/japanese_naist_rows.txt > build/previous-rows.txt
python3 -B tools/compare_japanese_native.py --jobs 6 --reference-source release-source --naist build/naist.csv --previous-recipes build/previous-rows.txt --previous-has-long-support previous.so candidate.so
```

The native rebuild and migration agree byte for byte. The sanitized
lookup test checked all 136,733 ordered candidates and 329,223 probes
for absent or empty keys. Relative to the development baseline at
`454ff8b`, the 230 new pronunciation recipes and changed accent sources
affect 4,121 distinct written forms. All 12,363 audio and index checks
for these spellings matched with nonempty speech in isolation and with
the two particle contexts. The 14,385-spelling pitch comparison also
reported no changes. The previously approved sample with 髙山, 山﨑 and
塚崎 reproduced byte for byte. These comparisons do not verify other
platforms or resolve the remaining source and selection questions.

## Katakana corrections and additional native profiles

This section supersedes the counts above. The comparison baseline is
`c2155d6`. The current runtime tables are from `081906b`. Neither the
Latin tokenizer nor the shared speech engine changed in these commits.

### Scope of the pronunciation changes

The ten isolated Katakana entries in the preceding review are active.
The heard sample used Katakana inputs. In particular, サイバーエージェント
retains the イ in サイ, アチーヴ ends in a voiced labial and リヴァプール
uses バ instead of パ. The Latin strings CyberAgent, achieve and Liverpool
remain separate inputs. No case folding or loanword rule was changed.

The same spelling-based conversion now retains the nasal in オーヴン.
It also covers six mixed-script names. The generator encodes the written
Katakana on either side of the kanji. It must find a complete matching
reading for the remaining kanji, retain the previous mora count of the
mixed word and preserve the original pitch index. This prevents a spelling
correction from changing the reading of the rest of the name.

| Written form | Katakana segment before | Katakana segment now |
| --- | --- | --- |
| カヤバ工業 | カバヤ | カヤバ |
| カワチ薬品 | カウチ | カワチ |
| ミロク情報サービス | ミクロ | ミロク |
| ミロク製作所 | ミクロ | ミロク |
| 伊藤忠エネクス | エクネス | エネクス |
| 東京エネシス | エナシス | エネシス |

The list limits the scope of the migration. It is not a runtime list of
replacement pronunciations. The sanitized lookup test has independent
mora fixtures for these 17 changes. Every other slot still has to match
the original fixture, including identical ordering of alternatives.
Grammatical bytes and pitch must match for all slots, including the 17.

### Additional source matches

A further 127 readings retain every original mora. Three kinds of source
are available only when an earlier match failed.

- `g` strips a complete independently attested noun at a written boundary
  within a NAIST noun. The split must have one possible reading boundary,
  and cannot cut inside a contracted sound. The remaining piece can cover
  multiple kanji. Its parent noun supplies no class or accent.
- `c` covers project components for calendar notation, common expressions,
  abbreviations and conventional phonetic kanji spellings such as 欧羅巴.
- `z` handles ウィ, ウェ and ウォ in the offline matcher. After a mora
  ending in u, the existing vowel can supply the glide. Else the candidate
  uses the W row. This covers names such as ウィン, クウェート and
  スウェーデン and several longer compounds without a global change to ウ.

The additional pitch estimator, marked `@p`, looks at the first two or
one written characters, script and total mora count. A prefix must leave
at least one character outside the match. The same exclusion by spelling,
strict majority and minimum of eight unambiguous peers apply as for the
spoken ending estimator. Estimates from this pass cannot displace an
existing exact match. Acceptance still depends on the reference. This
is a compatibility count, not a held-out accuracy estimate.

### Planner metadata

Unclassified forms can now use the grammatical evidence of nominalized
stems, suffixes, pronouns, prenominals and additional godan forms. The
strict unselected NAIST experiment continues to use its original class
consensus. The two flag bytes are proposed independently using script,
name type, mora count and grammatical category. These are engineering
defaults for the planner, not a full interpretation of its flag space.

| Field | Generated before | Generated now | Explicit now |
| --- | ---: | ---: | ---: |
| Pronunciation | 135,401 | 135,545 | 1,188 |
| Accent | 110,465 | 112,430 | 24,303 |
| Class | 105,526 | 107,459 | 29,274 |
| First flag | 36,362 | 39,510 | 97,223 |
| Second flag | 92,387 | 96,924 | 39,809 |

The counts apply to 136,733 candidate slots. Of the 24,303 explicit
accents, 1,188 are inline and 23,115 override generated readings. Of
those overrides, 18,030 differ from a proposal and 5,085 have no proposal.
Both flags are generated for 33,155 candidates, including 23,969 pairs
of neutral values.

Measuring only the net change hides exceptions. The new defaults supply
7,662 first flags and 4,700 second flags that previously needed an
override. Conversely, 4,514 first fields and 163 second fields now need
an override. The values retained include the previous 0x20 for 2,592
first fields and zero for the rest. In total 6,841 candidates gained
complete profiles and 2,344 lost them. This leaves 22,633 with all fields
generated, up by 4,497. No new per-entry rule selector was introduced
for these flag proposals.

All candidates are linked for 127,412 spellings, 63 use both sources
and 1,112 use only inline candidates. For the latter group, 185 exact
spellings occur in NAIST, 705 have one shortest segmentation, 20 have
several and 202 have none. This is written coverage only. The inventory,
accepted alternatives, ordering, remaining overrides and other language
data still require separate provenance work.

### Reproducing the current pronunciation checks

Use a build of `c2155d6` as previous.so and `081906b` as candidate.so.
The katakana mode now compares the active corrections. Generating the
historical Katakana trial is no longer needed.

```sh
python3 -B tools/measure_japanese_inline.py katakana --compare previous.so candidate.so
python3 -B tools/measure_japanese_inline.py omit --naist build/naist.csv --trial-index build/omit.inc
python3 -B tools/measure_japanese_inline.py direct --naist build/naist.csv --trial-index build/direct.inc
```

As above, use a separate disposable build tree per trial. Substitute its
generated japanese_words.inc, leave all other tables unchanged and rebuild
the library. Use each build only for the corresponding comparison.

```sh
python3 -B tools/measure_japanese_inline.py omit --compare candidate.so omit.so
python3 -B tools/measure_japanese_inline.py direct --naist build/naist.csv --compare candidate.so direct.so
```

The direct trial is deliberately separate from migration. Start with
1,102 spellings that have a single inline candidate and no alternatives.
183 occur in the NAIST spelling column. Of these, 160 have one distinct
written pronunciation across the CSV rows. Require a single encoded
profile under strict class consensus, the same class and pitch as the
existing slot, and an unchanged mora count. Of the 160, two lack a
single usable profile, 21 differ on class, 59 on pitch and 22 on length,
in that order. This leaves 56 possible substitutions. They keep all
planner bytes and change only the sounds. One CSV pronunciation is not
evidence of a unique reading in Japanese. For example, 何方 can be read
as どちら or どなた. None of the 56 proposals is active.

For the local trial checks the regenerated arrays were substituted in
isolated copies of the Linux x64 build. The direct trial kept the lengths
of all ten arrays and changed 86 mora bytes. The omit trial kept every
spelling path including those needed by the extended CP932 input.
Neither trial library is a distribution artifact.

In the new omission test 1,072 spellings differed in all three contexts,
six matched only before の, two differed only in isolation, two differed
only with a particle and 93 matched throughout. This covers all 1,175
spellings with inline candidates. Repeated matches are a useful way to
prioritize follow-up tests. They do not prove redundancy, especially for
inflected forms.

For the direct trial, 54 spellings changed in all three contexts.
貝独楽 matched only before の. コンツェルン gave identical audio
and markers in all three tests despite different encoded inputs.
The reading of 何方 changed in every context, illustrating why a
single source proposal cannot automatically replace the old reading.

### Verification of the expanded profiles

Both generation paths agree on the runtime tables. The sanitized native
lookup probe checked 136,733 ordered slots and 329,223 missing or empty
lookups. The Linux x64 initial speech sweep compared 128,587 isolated
spellings using phoneme traces, checking actual speech on differences
and silent probes. Exactly the 17 listed corrections differed.

The full audio check selected the union of spellings for which at least
one ordered candidate changed its source mask for pronunciation, pitch,
class or either flag. This covers 18,935 spellings. In 56,805 comparisons
of PCM and index positions, 56,754 matched and 51 differed. The latter
are exactly the 17 corrections in all three contexts. The other
18,918 spellings matched in all three. No comparison in this set was
silent. The separate 14,385-spelling direct-accent cohort was unchanged
in all three contexts. The 2.5.1 integration report also remained
unchanged relative to the preceding development build.

Across seven sample rates the 357 indexed audio comparisons for the
17 corrections all differed from the baseline as intended. All 210
comparisons for the first ten matched the reviewed sample build.
Another 525 controls and 112 mixed-script checks matched, including
the earlier CP932 names and Latin spellings. Both previous listening
files (the ten Katakana pairs and the three restored names) reproduced
byte for byte. The [Linux x64 workflow](https://github.com/hozosch/Reloq-C/actions/runs/50404008603)
passed. These tests do not establish behavior on Windows or Android.

## Written endings, counters and additional accent sources

This section supersedes the counts above. Compare `1545b0b` with
`9f65f11`. The two builds use identical pronunciations, pitch values,
grammatical attributes and alternative order, including the 17 reviewed
changes. Only the sources and representation of those fields changed.

### Reading proposals

The `r` recipes match a kanji with a written hiragana tail. Use readings
from the Unicode sources and NAIST forms whose kana ending agrees with
the spelling. Try the full form, a bound stem or a possible conditional
form such as ヘダテレ from ヘダテル. The entire written tail must occur
at the end of the proposed reading and leave sound for the kanji.
These are alternatives for the offline matcher. An ending by itself
does not establish the grammatical analysis of a verb.

The `v` recipes supply counting forms, place name separators and parts
of fullwidth identifiers. This covers spellings such as 三ッ井, 七ヶ宿,
零点 and ｐ２０８. No global rule for small ッ, ヶ, or Latin spelling
was added to the engine. As before, candidates must match every mora.

All prior recipes remain available. 52 new sequences use written
endings and 20 use counting or identifier components. They cover 76
additional slots across 72 spellings. The separate direct substitution
trial now has 55 candidates. 七ヶ宿 can retain the original reading
with the counting rule. The alternative reading of 何方 remains inactive.

### Pitch and planner defaults

After all earlier accent proposals have failed, `@r` groups readings by
script, written length and the positions of vowel extensions, nasal
morae and closures. `@s` uses the first two spoken morae and total mora
count. Both require at least three morae. A spelling and all its analyses
are excluded from their own votes by the same five-way partition as
before. A group needs eight distinct unambiguous peers and a strict
majority. No selected pitch can replace a prior exact match.

The following check scores each method separately on the pinned
NAIST input. It uses no migration data or recipe selection.

```sh
python3 -B tools/measure_japanese_accent_sources.py --naist build/naist.csv
```

Among 394,671 distinct spelling/reading pairs with one source accent,
the rhythm method returned 328,405 predictions with 219,339 matches.
The spoken onset method returned 268,956 predictions with 190,228
matches. Always returning zero for the same predictions would match
98,405 and 83,904 respectively. These cohorts overlap. Neither result
measures agreement with a human listener or with the compatibility
dictionary. Only exact matches are activated by migration.

Planner classes now cover additional godan stems, conjunctions and
selected nominal or verbal forms. The flag defaults distinguish
single and compound noun recipes and use the written length and
category for proper names. The explicit residual still preserves
all disagreements. In particular 12,312 first flag matches were gained
and 6,746 lost. The second flag gained 1,650 and lost 23. Overall
8,104 slots gained complete profiles and 2,874 lost them.

| Field | Generated before | Generated now | Explicit now |
| --- | ---: | ---: | ---: |
| Pronunciation | 135,545 | 135,621 | 1,112 |
| Accent | 112,430 | 115,145 | 21,588 |
| Class | 107,459 | 107,623 | 29,110 |
| First flag | 39,510 | 45,076 | 91,657 |
| Second flag | 96,924 | 98,551 | 38,182 |
| All five fields | 22,633 | 27,863 | 108,870 with at least one exception |

Of the explicit accents, 1,112 accompany inline readings. For the
remaining 20,476 a proposal differs in 15,798 cases and is unavailable
in 4,678. Of the 128,587 spellings, 127,484 have only generated readings,
60 have mixed sources and 1,043 have only inline readings. Of these
last 1,043, NAIST includes 178 spellings directly, 664 with a unique
shortest split, 17 with tied splits and 184 without any full split.
The choice of spellings, recipes and alternatives still depends on
compatibility with the old dictionary.

### Reproducing the speech check

Use a prior index with the same spelling order and layout. The extra
index comparison looks at inline versus generated readings, accent
overrides and the three field bits. Comparing only the text of the
recipes misses changes to the grammatical defaults. A renumbered pool
alone is ignored. The test compares the union of both sets in isolation,
before の and before を, including PCM and the two index positions.

```sh
python3 -B tools/compare_japanese_native.py --naist build/naist.csv \
  --reference-source release-source --previous-has-long-support \
  --previous-recipes previous/tools/japanese_naist_rows.txt \
  --previous-index previous/vendor/openevv61/rom/jajp/japanese_words.inc \
  previous.so candidate.so
```

A clean rebuild with the declared source files reproduced all three
tables byte for byte. The migration check against 2.4.2 also reproduced
the selection and compatibility file. The sanitized lookup test verified
136,733 ordered slots and 329,223 missing or empty keys.

The accent comparison checked 14,385 spellings in all three contexts,
including one consistently silent entry and 24 indexed audio controls.
Neither phoneme nor audio differences appeared. The 2.5.1 integration
report matched the preceding branch build. The two listening files for
the last 17 corrections reproduced byte for byte.

Across seven sample rates, all 3,549 audio and index checks on 169
spellings matched. The set includes every new reading, the previous
56 direct trial spellings, the 17 reviewed changes, six long records,
three CP932 names and 16 Latin controls, with one overlap. All 112
additional mixed-script checks matched too.

Recipe changes alone identified 2,740 spellings. Including changes
to the source of each field raised the union to 22,140. All 66,420
indexed audio comparisons matched and none was silent. The
[Linux x64 workflow](https://github.com/hozosch/Reloq-C/actions/runs/50412268383)
passed both jobs including the strict comparison with 2.4.2.
These checks do not cover Windows, NVDA or Android.

The broader comparison checked 128,581 isolated spellings and 2,400
contexts. It found 130,962 equal nonempty phoneme traces and 19
consistently silent inputs with identical index positions. The six
long records were tested separately. The additional 1,862 indexed
comparisons and 14 sentences matched.

## Remaining work for issue 81

See the [published package inventory](ISSUE81-RELEASE-INVENTORY.md)
for Windows, Linux, Android and Apple. The [2.7.0 integration](JAPANESE-INTEGRATION-270.md)
retains the removal of the XML scanner sources from the native provider
build. The counts below refer to that integration.

1. Review the compatibility choices for the compound inventory, shared
   onsets and stress separately from the source of the pronunciations.
   Evaluate productive rules on unseen forms and keep a separate count
   for changes that affect only the accent.
2. Review the provenance of the key list and the compatibility
   choices for ordinary readings and the 45 Latin supplement keys.
   Keep the final vowel of hello and the accepted treatment of Window
   and Windows as regression cases. Use independently sourced candidates
   with their original attribution and pronunciation alternatives.
   Retain the source positions and phrase joins when evaluating context,
   user dictionaries and mixed text.
3. Replace or establish the provenance of the 1,031 inline Japanese
   readings, the 13,246 explicit accents on generated readings, the
   27,714 retained word classes, 89,047 explicit first flag bytes
   and 36,029 explicit second flag bytes. Review the inventory of
   written forms, the CP932 filter, the personal-name components,
   source and accent selection and the ordering of alternatives. Test
   changes in isolation and with particles. After the
   [dev86 counter changes](JAPANESE-COUNTERS-86.md), review number
   segmentation and normalization, counter selection, four compatibility
   readings, 109 explicit base accents and the local inflection and pitch
   choices. Check the [function-word candidates](JAPANESE-FUNCTION-WORDS-86.md)
   against both search directions. Review word selection and sentence accents.
   The research branch contains a separate lexicon and lattice prototype.
   Direct substitution has not demonstrated release-compatible speech.
4. Review the language rules and shared voice data separately. The tree
   contains 15 language directories under `vendor/openevv61/lang`. The
   selected binary checks also include the Chinese string data, XML scanner
   and Klatt tables named in the provider sources. Check source archives
   and actual build inputs on every shipped platform. Preserve the component
   notices and record which inputs are independently authored or have
   verifiable permission before making a distribution claim.

## Previous combined verification

[Linux x64 verification](https://github.com/hozosch/Reloq-C/actions/runs/49564668622)
passed at `c3fbb019eaf4b0cf589e9929727fda8955e6ec45`.
The 906 general phoneme comparisons included 78 expected changes. Each of the
three OW cohorts changed 773 of 966 lowercase words. At phrase end 43 of the
changed words also lost the separate final accent marker when the vowel
became long. Before の and を the merged vowel retains the accent, including
the case where u itself bore the accent in wheelbarrow.

There were 108 audio and 108 indexed audio comparisons at three sample
rates, each with 12 intended differences for Window and Windows. All other
selected audio, including hello, matched byte for byte. All 228 pitch decline
and language switching checks passed. These checks cover Linux x64 and do
not include listening tests on NVDA, SAPI or Android.
