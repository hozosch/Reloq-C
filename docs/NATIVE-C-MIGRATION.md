# Native C migration while preserving accepted speech

## Starting point

ReLoq 2.4.1 is the initial behaviour and sound reference. The public ECI
interface, the shared PCM renderer in `src/reloq_core.c` and
`src/reloq_session.c`, and the platform adapters are already C. The release
uses the native language provider without a runtime bytecode interpreter.
It still contains a large amount of generated language-rule C and compatibility
records in `vendor/openevv61`; native execution alone does not mean that these
rules and data have all been independently rewritten. Their provenance is
described in `vendor/openevv61/NOTICE`.

The objective is to replace those remaining blocks incrementally with
understandable, independently maintained C and data while preserving the
accepted synthesis. Do not silently replace the established pronunciation,
voice controls, timing or dictionary behaviour with newly guessed values.

## Reference and checks

`.github/workflows/native-migration-compat.yml` pins the published Linux x64
and ARM64 2.4.1 packages by SHA-256, extracts each actual core and its bundled
community dictionary, and compares a newly built candidate on the matching
architecture. It runs on `codex/native-migration-*` branches or by manual
dispatch. The ordinary release workflow continues to fetch the current
community dictionary for each build.

`tools/compare_eci_builds.py` currently covers 16 ECI language variants, seven
sample rates, two voice configurations, selected German and English context
cases, fragmented input, three pause modes and long sentences with phrase
prediction enabled. It checks full PCM hashes,
sample counts and index positions without creating sound files. It also records
the hashes of both libraries and freezes and records a supplied dictionary
snapshot. A negative comparison against 2.4.0 detects the accepted German
Orchester change. This is a finite corpus, not evidence that every possible
utterance or setting is covered.

Extend the reference suite for the particular block being changed. Compare
phonemes and the provider's 62-control parameter spans and their timing where
they are relevant, in addition to PCM, indices, cancellation and dictionary
handling. Use platform-matched references: the Linux x64 and ARM64 comparisons
do not establish exact output on Windows or Android, or responsiveness on a
particular device. Add Windows comparisons before relying on them for that
platform, and measure latency on the target device where it matters.

## Excluding the legacy XML scanner from normal packages

The provider contains an older SSML filter whose scanner actions were
transcribed from IBM's implementation and whose eight scanner tables are
identified as copied from IBM objects in `vendor/openevv61/NOTICE`. An exact
byte comparison found all eight tables in the published 2.4.1 x64 Windows
NVDA DLL and the later DLL built from commit `73acca7`. The same check did
not find those tables in the published 2.4.1 Android ARM64 APK or in the
Linux x64 and ARM64 cores and Android ARM64 and x86_64 cores built from
`73acca7`. Both published packages were checked against their release SHA-256
digests. The complete 61,254-byte Japanese `dictman_tables` is still present
in the published Android APK; it is unrelated to these XML tables. These
findings concern those specific binaries, not every release or item.

The ReLoq ECI API does not expose the legacy filter-registration API, and
the provider's automatic filter-loading function is empty. The NVDA driver
submits text and speech commands through ReLoq's interface; the SAPI adapter
handles the speech fragments provided by Windows. The standard
`PARAMETERS_ONLY=1` provider now omits the unused standalone filter, parser,
scanner and table source files and does not initialize its private scanner
mutex. The full provider build still includes them.

`tests/check_legacy_xml_absent.py` checks the eight exact table sequences in
the linked library and checks that all four omitted objects are absent from
the provider archive. Its positive control is the earlier Windows DLL; the
absence of those sequences alone cannot rule out every possible derived item.
The Windows builds also retain their ABI, SAPI, NVDA and audio checks. The
old sources are still in the repository for the full build, and the language
rules and Japanese dictionary data require separate work. This change does not
establish that a complete package or source tree is freely redistributable.

## Replacing the Japanese character-encoding table

The former `unicodeconvt_tables` block (129,160 bytes) was copied from an
IBM object and was present byte-for-byte in the published 2.4.1 Windows and
Android ARM64 cores. It is separate from the Japanese dictionary and reading
rules. The normal Japanese converter now uses compact JIS X 0208 mappings
generated from the Unicode Consortium's published data. The verified source,
license, compatibility aliases and generation process are documented in
`data/unicode/README.md`.

Reference digests check all 65,535 non-NUL UCS-2 values in both backslash
modes, all 15,360 accepted lead/trail-byte combinations and all 64 kana-byte
entries against the previous observable mapping. A converter test also checks
buffer reuse, mixed input and invalid or incomplete byte sequences; incomplete
final sequences now stop at the input terminator. The PCM and index comparison
includes additional Japanese texts on both Linux architectures. The binary
check tests for the exact old block, with old builds as positive controls;
it does not rule out transformed copies or other original-derived material.

The Japanese dictionary, reading tables and other original-derived code and
data remain; this change by itself does not resolve issue 81.

## Japanese processing of Latin words: provenance and candidate study

The earlier `japanese-us-kana` experiment keeps the independently sourced
Japanese custom readings first. For other alphabetic words found in the
attributed CMUdict spelling index, it calls the existing US word analyzer and
maps its phones to approximate Japanese kana before the Japanese sentence
analysis. A further experiment uses independent romaji conversion for unknown
words whose entire spelling fits Japanese syllables, and tries the US analyzer
for other unknown words. Unrecognized uppercase initialisms use independently
written Japanese letter names; where US analysis fails, the independent
romaji converter supplies a last-resort reading. A spelling heuristic cannot
reliably identify the language of every name or new word. The current Japanese
analyser approximates the `wi` glide with separate kana because its existing
small-kana handling omits that onset.

Neither experiment is a comprehensive new Japanese dictionary: conventional
loanwords can differ from a regular US-to-kana approximation, and lexical
pitch accents (including the `sushi` example in
`docs/japanese-latin-accent-diagnostics.md`) are not solved. Unmigrated
Japanese lookup data and the older fallback rules remain in the binary for
explicit spelling, protected input and other paths. The US analyzer is also
partly original-derived. Per-utterance repeated words may reuse a reading, with
no pronunciation cache retained across requests or before user-dictionary
protection.

A direct comparison found that an exact ASCII entry in `JPNmain.dic`, such as
`sushi\tbanana`, previously protected the word from the new conversion but did
not actually speak the replacement, including in the older reference core.
The experiment now expands an exact ASCII main entry with a plain ASCII value
once before Latin conversion. Tests compare it to the actual spoken replacement
and include spelling, mixed sentences, indices and a cyclic pair of aliases.
Non-ASCII dictionary values, control-bearing entries, other volumes, and
non-Latin keys are not solved by this change; retaining the old path is not a
claim that those entries already work.

When Japanese uses the US worker for a phonetic approximation, that private
worker no longer loads `ENU` user or community dictionaries: an English entry
for `windows` otherwise changed the Japanese voice's output. Japanese main
entries are still handled on the Japanese side. This scoping is limited to
the Japanese worker; other multilingual paths retain their existing behavior.

In the `4d3c479` baseline, Japanese speech processes Latin words using the romanizer's English word
bank, English-to-romaji and romaji-to-kana substitution tables, letter names,
and the code that searches and applies them. The 105 1,000-byte English word
blocks in `rom_dict_jajp.c` were retained from the OpenEVV Japanese romanizer;
its dictionary lifting script describes the records as taken from original
objects. All 105 blocks were found byte-for-byte in the 2.4.1 Android ARM64
core, the `4d3c479` Windows x64 candidate and the corresponding Linux x64
candidate. Other parts of `rom_dict_jajp.c` and `dictman_tables` require their
own audit. The Unicode/Shift-JIS replacement does not replace these Latin-word
tables. Some words use dictionary candidates and others the substitution or
letter-name fallback, so a replacement needs both paths and their prosody.

One independent candidate for exploration is `nvdajp/nvdajp-jtalk-dic` at
commit `bde8b61aed6e4063f1f4698bcaca2a4fea4dce18`. Its README describes its
English-reading dictionary, based on `bep-eng.dic`, and states GPL-2.0-or-later
for the repository. The individual BEP input identifies itself simply as GPL;
its original terms and each component's provenance must be verified before
any integration. The separate BSD libkuraji recipe explicitly excludes this
English-reading dictionary. None of these candidate files are included in
ReLoq packages by this study.

For a reproducible offline exploration, the candidate English CSV was generated
with the upstream `eng_dic_maker.py` and `alpha2mb.py` from its `bep-eng.dic`.
The generated file's Git blob SHA-1 matches the upstream CSV,
`f503edf160d7ed1833f08d27ea6266ec7bc61117`; its SHA-256 is pinned in
`tools/audit_japanese_latin.py`. Among 3,194 distinct alphabetic legacy word
keys it could decode, 2,567 also appear in that CSV. Forty-nine records that
were not decodable as Shift-JIS were excluded. Key overlap does not establish
equivalent readings, accents or behavior for unknown words.

In a seeded sample of 200 overlapping keys, feeding the candidate's plain kana
reading into the existing Japanese ECI engine produced the same phoneme string
for 54 cases. This is only an exploratory comparison: it does not apply the
candidate's accent metadata, compare sentences or implement a replacement.
It shows why simple text substitution is not yet a compatibility solution.
Run the optional study with `tools/audit_japanese_latin.py`, passing the pinned
candidate CSV, the previous `rom_dict_jajp.c` with `--legacy-source`, and a
reference ECI core. These source snapshots must be obtained separately. Reference observations are
used to evaluate a candidate, not as the source for its replacement data.

For the replacement, the user's requirement is to speak ordinary Latin words
as words, rather than spelling all Latin text; Japanese-style romaji or
katakana pronunciations are acceptable. Initialisms such as `NVDA` may be
spelled, and explicit character navigation and spelling requests still need
their own character readings. An independently authored fallback will be
needed alongside the dictionary. Evaluate familiar words,
new words and long names in isolation and within Japanese sentences, together
with source indices, responsiveness, user dictionaries and cancellation.

In the experimental Latin-word branch, the old English word bank is removed
and a separately attributed BSD-licensed Japanese custom dictionary supplies
readings for a subset of Latin words. The new ordinary-word fallback reduces
reliance on the old Japanese Latin rules, but those rules and other
original-derived data remain to be replaced or resolved. This experiment does
not complete issue 81. Changed pronunciations require a listening test before
merging, and source/provenance and sentence-level pitch need independent
review.

## Japanese Latin compatibility reading experiment

This section records the earlier all-word kana experiment. It is not the
active path in the later reference-compatible bridge described below.

The next experiment preserves the independently sourced nvdajp custom
readings as first priority and adds a separately sourced, deterministic set of
7,593 English-to-katakana readings before the US-to-kana fallback. The source
is the Apache-2.0 NEologd seed, filtered to English keys in the pinned
CMUdict; unambiguous reading selection, source hashes and upstream notices are
documented in `data/japanese_latin_neologd/README.md`. The previous ReLoq word
bank is not used to generate or select the replacement. Its behavior may be
observed separately as a compatibility reference.

In an exploratory paired sample of 322 legacy-bank keys present in CMUdict
and NEologd but absent from the higher-priority custom list, the preceding
experiment matched the old isolated-word phoneme sequence in 84 cases and
the NEologd reading in 150; after ignoring the symbolic accent markers, the
figures were 129 and 247 respectively. These selected words are not a
representative frequency sample, the direct kana test did not use this final
runtime integration, and the stripped-marker comparison does not measure
actual F0. More matching does not by itself establish correct Japanese or
identical audio. `tools/compare_japanese_latin_compatibility.py` provides an
independent CMUdict-sampled comparison of complete baseline, previous and
candidate ECI cores, including sentences with の and を.

This remains a listening experiment: the independent source contains some
names and context-specific uses; a single listed reading does not always
mean a single possible meaning. The current analyzer can still differ in
pitch, mora grouping and particles, and its small-kana workaround is an
approximation. Unknown words still use the prior fallback, whose US and
Japanese providers remain partly original-derived. The other Japanese
grammar, pronunciation, synthesis and prosody data also remain. None of
these steps alone completes issue 81.

## OpenEVV behavior as the Japanese Latin reference

The requested goal is the previous OpenEVV pronunciation behavior in general,
including unfamiliar words, mixed sentences, word boundaries and prosody. A
list of alternative conventional Japanese readings is not a sufficient
replacement. Independently authored or properly licensed rules and data are
required; the original tables are not inputs to a replacement generator.

For a reference check, the Japanese OpenEVV probe from `Mudb0y/openevv` at
revision `7ffd7549e985a46ac1dcb0264c95b9111cbde304` was built separately in
bytecode mode and fed Shift-JIS input. Its phoneme groups were compared with
the released 2.4.1 Linux core over 68 English, romaji, synthetic and case
examples, alone and before each of の and を. The two matched in 67 of 68
cases for each context. One difference was capitalized `Windows`: OpenEVV
used a long o, while 2.4.1 used o followed by u. This small, selected study
supports 2.4.1 as a practical baseline for further evaluation; it does not
establish that the systems or their audio are always equivalent. In response
to the user's preference, all three cases of this word now use the OpenEVV
capitalized variant. A source-based proper-name reconciliation in the
generator implements this without a word-specific runtime rule; see
`data/japanese_latin_neologd/README.md`.

`tools/compare_japanese_openevv.py` compares separately supplied ReLoq 2.4.1,
a candidate core and, optionally, that separately built OpenEVV probe. Its
synthetic Latin inputs come from a fixed syllable generator and are excluded
from the pinned CMUdict and nvdajp custom word list. They are test stimuli,
not extracted legacy entries. Reports distinguish full symbolic phoneme-group
equality from equality without stress markers and cover both Japanese
particles. They do not establish native-speaker correctness or actual F0.

`experiments/japanese_latin_accent.c` is a separately written, bounded
single-group marker transport. It is not connected to production and does not
predict an accent. In a separate simulation, independent romaji readings were
passed through the existing Japanese analyzer, then the transport placed a
primary marker on the first generated syllable before reinserting the group
into a sentence. On 1,200 synthetic CV strings absent from the independent
CMUdict and custom list, this combined reading-and-marker simulation matched
2.4.1 phoneme groups in 542 cases, compared with 14 for the previous candidate,
both alone and in the two tested Japanese contexts. Fifteen examples selected
after matching the phonemes also had identical PCM. These artificial strings
are not representative of normal language; changing the reading and the
marker together does not prove which caused an individual improvement.
Importantly, the existing Japanese analyzer used by the simulation remains
partly original-derived. The simulation does not establish a safe general
accent predictor, independent Japanese frontend, source-index behavior or
dictionary precedence, and it has not been enabled in the add-on.

`tools/audit_japanese_accent_transport.py` reproduces this experiment using
separately built shared libraries for the independent romaji converter and
the marker transport. `tools/audit_japanese_stress_projection.py` is another
offline experiment: it aligns CMUdict English stressed vowels with the
candidate's Japanese vowel-bearing phoneme groups and places the marker using
the experimental transport. On 1,200 seeded CMUdict words, 327 were evaluable
with the same phonemes when accent markers were removed. The current candidate
matched 2.4.1 on 118 of those; the projection matched 221, but it changed 52
previously matching examples to nonmatches. A guard that left already marked
candidate groups alone matched 178, improving 67 and worsening 7 of the 327.
This is a selected diagnostic subgroup, not a population-wide accuracy claim;
the other 873 words could not be assessed by this comparison. Neither variant
is enabled: pronunciation differences, real sentence context, subjective
speech and the legal status of the rest of the Japanese pipeline remain.

For example, after building the candidate core and obtaining the pinned
CMUdict separately, a Linux researcher can build the two experiment helpers
and reproduce the studies with:

```
cc -std=c11 -O2 -fPIC -shared -Iinclude src/reloq_japanese_romaji.c -o /tmp/jp-romaji.so
cc -std=c11 -O2 -fPIC -shared -Iexperiments experiments/japanese_latin_accent.c -o /tmp/jp-accent.so
python3 tools/compare_japanese_openevv.py --baseline /path/to/2.4.1.so --candidate eci/libreloq_eci.so --cmudict /path/to/cmudict.dict --openevv-probe /path/to/probe-jajp
python3 tools/audit_japanese_accent_transport.py --baseline /path/to/2.4.1.so --candidate eci/libreloq_eci.so --cmudict /path/to/cmudict.dict --romaji-library /tmp/jp-romaji.so --accent-library /tmp/jp-accent.so
python3 tools/audit_japanese_stress_projection.py --baseline /path/to/2.4.1.so --candidate eci/libreloq_eci.so --cmudict /path/to/cmudict.dict --accent-library /tmp/jp-accent.so
```

Remaining work includes general English-shaped unknown words, real-word and
held-out comparisons, source indices, user dictionaries,
explicit spelling, inline controls, cancellation, latency and acoustic
contours around the particle. Do not select or generate pronunciation data
from the old reference outputs.

## Interim reference-compatible Japanese Latin bridge

The requested target is OpenEVV's general Latin pronunciation, including its
particular accent and spelling behavior. The previous all-word kana layer
altered many accepted readings, so it is no longer applied to all Latin words.
Uncovered words temporarily pass to the existing Japanese fallback. Its
English-to-romaji and romaji-to-kana rules still contain original-derived
data. The old 105-block Latin word bank has not been restored, so even this
fallback does not reproduce every earlier dictionary entry. Neither this
bridge nor an absence of those blocks completes issue 81.

The source-pinned `tools/generate_japanese_canonical_families.py` generates a
small independently sourced family layer. It requires a unique proper-name
reading in the NAIST-JDIC input, a unique compatible NEologd reading that
differs only by long-o notation, and a CMUdict stem/inflected pronunciation
pair with the same English phonemes before terminal S/Z. Basic Japanese mora
mapping and CMUdict stress alignment produce the internal annotated reading.
Unsupported or ambiguous mappings are omitted. No legacy dictionary or
reference output is a generator input. The current inputs produce two forms,
`window` and `windows`, which share the same stem and stress in all cases.
This is a narrow source-derived bridge, not a general independent English
frontend or a claim that natural Japanese pitch accent has been validated.

A separate, narrowly scoped dictionary candidate restores the Latin word
`he`. The pinned NEologd seed records the same spelling as a proper name with
the reading ヒー, and pinned CMUdict gives the English word `HH IY1`.
`tools/check_japanese_independent_he.py` verifies both source snapshots and
readings. An independently written mapping of the stressed vowel to the
first mora supplies the candidate's accent. The Japanese analyser places the
candidate in the normal sentence path; it is not inserted as a phonetic
annotation that would split neighbouring words or Japanese particles. The
candidate retains caller-dictionary and explicit-spelling priority. It is an
interim single-word correction, not a general independent English lexicon or
evidence that the remaining Japanese parser, tables or speech data are free of
original-derived material.

A separate independently written CV rule handles only unknown lower-case ASCII
words of two to four simple syllables using consonants `bkmnpr` and vowels
`aio`. It leaves an initial `no`, known CMUdict or custom words, mixed case,
explicit spelling, protected caller dictionaries and unsupported forms on
their existing paths. It also preserves the existing path when a Latin or
numeric token is nearby across whitespace or punctuation: inserting a
phonetic group there can alter the preceding word and the sentence flow.
The implementation emits conventional syllables with an initial marker. It
does not import the old English substitution tables or word bank. This
deliberately small grammar is not a general English G2P.

In an offline simulation, all 206 eligible two-syllable and 5,456 eligible
three-syllable strings, plus 10,000 seeded four-syllable strings, had the same
isolated symbolic groups as the separately supplied ReLoq 2.4.1 baseline.
For 127 independently chosen examples, the groups also matched a separately
built OpenEVV probe in isolation and in each of two mixed contexts. On 37
selected strings, injecting the independent annotation yielded identical PCM
to 2.4.1 in three contexts and at three rates (333 comparisons). These are
restricted artificial samples; they do not prove behavior for all names,
other letters, case patterns, prosody, hardware, or native Japanese speakers.
`tools/audit_japanese_independent_cv.py` reproduces the comparisons against a
candidate build and separately supplied references.

The annotation is inserted after ordinary input sanitization. When the word
ends the input exactly, the bridge adds the same final punctuation that
ordinary text would receive. Trailing whitespace remains unchanged; elsewhere
it leaves the surrounding text to Japanese sentence
analysis. Explicit spelling and protected caller-dictionary entries retain
priority. The ASCII main-dictionary alias path expands replacements once and
tracks whether the alias really ends the containing utterance. Public ECI
tests cover case, mixed-script contexts, spelling, dictionary precedence,
source indices, tags and output at several rates. The separately supplied
OpenEVV probe in `tools/compare_japanese_reference_contexts.py` checks a
selection of mixed sentences plus the user's requested case and stem change.
Symbolic equality alone does not establish exact audio or universal parity.

In one independently written selection of 29 mixed Japanese/Latin sentences,
the bridge matched the separately built OpenEVV phoneme groups in 19 cases;
the prior all-word kana experiment matched 9, and ReLoq 2.4.1 matched 28.
For 36 Window/Windows case, prefix and particle contexts the bridge matched the
requested target groups; the prior experiment matched 18. These examples are
hand-picked, not representative, and a mismatch can also reflect Japanese
phrase analysis. They show that the broad compatibility goal remains open.

Before this bridge, a diagnostic build that bypassed the all-word layer but
kept the no-bank native fallback matched ReLoq 2.4.1 in 780 of 800 seeded
CMUdict words, compared with 79 of 800 for the prior all-word candidate. On
800 sampled keys covered by the latter's independent loanword list the counts
were 713 and 159. Each count is a selected phoneme-group comparison, repeated
with the tested の and を contexts, not a natural-frequency estimate or proof
that 2.4.1 equals OpenEVV in general. Ten of 31 hand-picked highlights still
diverged in that fallback, including familiar words. The independently
implemented general replacement, those remaining readings, full sentence
prosody and independent provenance for the rest of the Japanese/US providers
remain open.

## First shared block

The sorted packed-string search used by the language rule sets now has a
standalone C interface in `include/reloq_packed_set.h`; the remaining provider
only adapts its existing records to that interface. The search allocates no
memory and does not change the stored rules or acoustic parameters. Its input
span follows the existing format: in a few sets the terminating zero for the
last probed string lies beyond the nominal span, so the backing store must
include that terminator.

The C test checks ordinary, high-byte, duplicate and boundary cases against an
independent linear search. A second test compares the compiled implementation
against the 2.4.1 algorithm on every checked-in language set and related
misses, including entries at those span boundaries. Both tests run in the
native migration and package workflows. This replaces one shared lookup
mechanism, not the generated linguistic rules or their source data; their
existing provenance remains unchanged.

The companion lookup for indexed language dictionaries is now also a
standalone C function in `include/reloq_indexed_dict.h`. It retains the
original lower-middle search, which matters for duplicate keys, and the
original handling of unaligned signed offsets and empty keys. A regression
test compares the returned value positions against 2.4.1 on every checked-in
language action table, including existing duplicate keys. This concerns the
language provider's own tables; release builds continue to fetch the latest
community dictionary separately.

## Shared phrase preparation

The token-minimum rule used during optional phrase prediction now shares its
direct C implementation across British English, Finnish, Brazilian Portuguese,
Italian, Japanese and both French variants as well as German and US English.
Both Spanish variants use their own direct threshold policy. Chinese and
Korean retain their separate special-mode thresholds in direct C as well;
the Taiwan entry continues to use the Chinese implementation. Thirteen
generated rule bodies have been removed; the existing language settings,
spelling and acoustic data are unchanged.

Before removing those bodies, a temporary comparison build checked the old
and new rule on 582 calls made during speech and 324 explicit combinations in
initialized language states. This caught a signed Spanish boundary that was
then corrected. Another 528 direct comparisons covered the Chinese and Korean
outer and special rules in initialized Mandarin, Taiwan and Korean states.
`tests/run_reloq_input_minimum.py` exercises the actual adapters for every
16-bit requested value across their mode conditions. The generator regression
checks that refreshing generated rules continues to use these authored bodies.
The PCM comparison now also enables phrase prediction for long sentences,
and a separate test checks interruption and exact recovery for the affected
language variants.

## Shared character and syllable counts

Eleven more language modules now use the shared direct reader for character,
cumulative-character and syllable counts. This removes 33 generated rule
bodies; Taiwan continues to use the Chinese entrypoints. The existing German
and US English readers retain their accepted behaviour.

The original cumulative-character and syllable rules refuse a nonempty span
whose initial projection is absent, whereas a marked but empty projection is
valid. The outer character-count rule retains its zero result in that case.
The checked entrypoints preserve those distinctions, including the output
cell's state on failure, without changing the existing German or US English
policy. Temporary side-by-side builds compared over 52,000 old and new calls
across live speech and controlled boundary cases, including all 33 entrypoints.
`tests/run_reloq_input_projection.py` exercises the actual adapters over
modeled character and syllable paths, multiple layouts, empty and missing
projections, 16-bit overflow, conversion, error state and cursor preservation.
These readers still use the existing record format and do not replace the
language data or establish a different provenance for it.

## Shared input accounting

Eleven additional language modules now use the same direct C input accounting
already used by German and US English. The adapters supply their existing
language-specific state offsets; the Taiwan locale retains the Chinese
entrypoints. This removes another 33 generated rule bodies for normalized,
unnormalized and total input counts without replacing their record data.

A temporary side-by-side build compared more than 78,000 calls across all 33
entrypoints during speech, including controlled signed 16-bit boundary values.
The focused accounting test uses the real adapters with modeled record and
search outcomes. It covers character ranges, absent projections, integer wrap,
complete and incomplete input, the search's success and failure branches,
error state, and restoration of the caller's read cursor. The rule-generator
check keeps these authored bindings intact when generated sources are refreshed.

## Shared digit input

All thirteen language modules now use shared direct C to convert a character
record or the first input character at a token position into a decimal digit.
This removes 26 generated rule bodies. Taiwan keeps the Chinese entrypoints;
Greek and Aragonese retain their existing Spanish-backed paths. The input
alphabet, character records and their provenance remain unchanged.

The record conversion compares all fields, preserving the existing five-,
six- and seven-byte layouts and the historical partial copy in the Italian
rule. The stream conversion skips synchronization nodes and inspects a single
character and restores the caller's scan and fence state. Both retain the
order of argument conversion and output writes when cells alias.

A temporary side-by-side build compared 32,204 old and new calls in initialized
language states and real speech across 16 ECI variants. It included every
declared input code, modified character features, empty stream positions,
aliased cells and multiple output kinds. `tests/run_reloq_digit_input.py`
checks the real adapters on all 256 byte codes, modeled stream boundaries,
record features, caller state and aliases. The generator test validates the
language record layouts, digit mappings and authored bindings. The fixed 2.4.1
comparison also covers numbers, separators and fragmented numeric input.

## Shared language setup and case normalization

Eleven additional language modules now use shared direct C for case
normalization and the corresponding voice defaults, pitch window, file
number, acoustic variables, symbolic state and word pointers. The common
syllable-stream pointer rule is shared by nine modules and the common token
reset by nine. Together these replace 95 generated rule bodies. The adapter
offsets describe the existing language records; the 80 default voice values and
the character mappings retain the existing data and provenance.

Ten of the additional languages use the same 57 uppercase-to-lowercase pairs
as German and US English. Finnish uses a distinct input alphabet and has its
own equivalent mapping. French syllable-stream setup, and Finnish and Italian
token reset, have extra behavior and remain in their existing rules until they
are migrated separately. Chinese retains its extra symbolic pointer and French
its mode-dependent one. Brazilian Portuguese uses its own pitch field layout.
Taiwan continues to use the Chinese entrypoints.

Before removing the bodies, a temporary side-by-side build compared 98,155
old and new calls across all 95 entrypoints using real initialized language
states, including representative speech and explicitly invoked less common
rules. `tests/run_reloq_lowercase.py` checks all 256 input identifiers,
normalization flags and span boundaries using the real adapters.
`tests/run_reloq_language_init.py` covers each 16-bit file number, voice
defaults, pitch fields, mode branches and token reset combinations. The
generator binding test preserves both the migrated rules and the identified
language-specific exceptions.

## Shared word and single-character ranges

Eleven additional language modules now use the shared single-character input
and word-range readers. Ten also use the shared token-range rule, removing 32
generated bodies in total. Spanish and Brazilian Portuguese use word stream
2; the other supported language records use stream 4. The reader follows the
existing record links and reads only the 16-bit word ordinal instead of copying
a complete record, whose size varies between languages. The inclusive count,
16-bit wrap, output aliases and caller cursor are preserved. Taiwan continues
to use the Chinese entrypoints.

The Chinese token-range rule is deliberately retained: its equal-mode branch
counts syllables, while the other languages use a different mode condition and
word counts. A temporary direct comparison exposed this distinction on an
initialized Chinese state, so it must not be replaced by the generic rule.
The focused test checks that this syllable rule remains bound until it is
migrated separately.

Temporary side-by-side builds compared 6,361 calls across all 32 replaced
entrypoints, including natural speech and explicit boundary and mode cases.
`tests/run_reloq_word_ranges.py` tests the real adapters on modeled record
paths, including the two word-stream layouts, missing records, signed wrapping,
mode selection, output aliases and restored cursors. The migration test also
checks the actual record descriptors and keeps the generated bindings stable.
These changes retain the old record data and do not alter its provenance.

## Shared 16-bit arithmetic

Thirteen generated copies of the scalar absolute-value rule now use a shared
direct C calculation. It preserves the rule's 16-bit result for -32768 and
the order of input and output access, including aliased cells. The Taiwan
locale keeps its existing Chinese entrypoint, and record-backed input still
uses the provider's existing argument reader.

Before removing the generated bodies, a temporary side-by-side build matched
3,312 old and new calls made during speech in eight dialects. This included
record-backed values. `tests/run_reloq_absval.py` separately covers every
16-bit input through all 13 language adapters, with distinct and aliased
output cells, argument conversions and error state. This is a local scalar
replacement; it does not change the remaining language rules or source data.

## Incremental work

1. Measure the current rule path, first PCM, cancellation, CPU, allocations
   and binary size with representative short and long input. Separate host
   measurements from NVDA and physical-device latency.
2. Choose a small measured rule/data boundary. The shared input and syllable
   readers in `vendor/openevv61/src/reloq61_input_counts.c` and
   `reloq61_record_readers.c` are an example of an existing hand-written
   boundary for German and US English; they still adapt older state layouts.
   Their priority as a performance target needs profiling rather than a guess.
3. Define typed inputs, outputs, ownership and cancellation for the chosen
   block. Keep a narrow adapter to the remaining provider and replace one
   complete behaviour at a time; retain the existing ECI API and renderer.
4. Compare the old and new implementations with the fixed reference and
   focused edge cases, including all relevant dictionaries, voices and
   controls. Remove the old block only when its callers have migrated and the
   checks pass. Preserve provenance of rules and data separately; changing C
   syntax alone does not establish independent origin.
5. Repeat for the other shared and language-specific blocks, then remove
   obsolete record, frame and arena dependencies. Make performance claims only
   for measured improvements and recheck responsiveness on target devices.

If an intentional pronunciation or sound improvement is accepted later, update
the reference deliberately and document that change. A migration failure is
not a reason to silently replace the reference or accept a different sound.
