# Issue 81: Japanese encoding, release-compatible development

This branch is based directly on the published ReLoq 2.4.2 source
(`e044d54aa0b45bdbc3fc3ae6ac69f3d03171d65e`). The earlier research branch
remains separate. Its three-build comparison found 66/300 pre-existing
phoneme differences and 9/39 PCM differences against 2.4.2 (including
Windows and hello) but zero new differences from the width normalization
change. The release-compatible port therefore does not include unrelated
Latin experiments, changes to other languages or common rule migrations.

The first port covered Unicode/JIS conversion, hiragana-to-katakana conversion
and width normalization. Subsequent work below also changes Latin analysis. See [the Unicode data provenance](../data/unicode/README.md).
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
exclusion. It is not a native-speaker or all-platform sign-off. General English word formation, Japanese dictionary and morphology,
pitch and acoustic rules and other languages remain in scope for issue 81.
The current work does not establish free redistribution for the product.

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
index and romaji conversion data brought it down to 44,126 bytes. The width test compares all surviving ranges against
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
The first stage for unresolved English words still requires its original
spelling rules and stress data. This work used the existing source and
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

### Verification of the new conversion and lookup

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

### Remaining work for issue 81

1. Replace the remaining 16,566-byte English spelling to romaji group,
   including stress selection. In an earlier diagnostic, forcing the
   letter fallback in place of both original substitution groups
   changed 1,008 of 1,038 sampled CMUdict spellings. Suppressing
   English dictionary lookup alone changed 30. The sample took every 113th
   key in sorted order before the regular generator was enabled. The purpose
   was to locate dependencies, not to estimate real speech frequency.
2. Replace the 105 English word blocks and the 45 remaining original
   supplement records. In the 2.4.2 path, both hello and he depend on
   dictionary lookup. Keep the final vowel of hello and the accepted
   treatment of Window and Windows as regression cases. Use independently
   sourced candidates with their original attribution and pronunciation
   alternatives. Retain the source positions and phrase joins when evaluating
   context, user dictionaries and mixed text.
3. Establish the provenance of the 22 packed Japanese word banks
   (2,043,248 bytes) or replace them. Independently address the grammar,
   numbers, function words, word selection and sentence accent code.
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
