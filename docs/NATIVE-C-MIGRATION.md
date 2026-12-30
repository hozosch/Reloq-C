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

`tools/compare_eci_builds.py` currently covers 17 ECI language variants, seven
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

## Shared decimal calculations and digit ranges

The development branch for [issue 81](https://github.com/hozosch/Reloq-C/issues/81)
now uses one [decimal reader](../vendor/openevv61/src/reloq61_decimal.c)
for 16-bit and 32-bit results, signed remainders and final-digit removal.
The four operations replace 52 generated bodies across 13 direct adapters.
Taiwan uses the mainland Chinese entrypoints. The Spanish-based dialects
also retain their existing bindings. Language-specific decisions about
which parts of a date, clock or annotation to convert stay with the caller.

Both widths share the existing character reader. The range is delimited
by synchronization nodes and read from the units digit towards the left.
A missing digit in the range keeps the preceding lookup result, initially
zero. An unreachable boundary fails without publishing a partial number.
Output cells can alias either input. The original signed fixed-point
overflow boundary for large stress codes differs in German. The shared
calculation retains both behaviours. Division by zero returns failure.
The implementation has no rule frames, speculative branches or heap allocation.

Before removing the bodies a temporary Linux x64 build compared the shared
operations with the 2.7.0 functions in the same initialized provider.
It checked the status, argument cells, cursors, comparison and error state.
All 40,098 pairs matched, comprising 982 calls during speech, 33,280
arithmetic checks and 5,836 extra ranges on live token streams.
The direct comparison did not call the old remainder operation with a zero
divisor or with INT32_MIN and -1. The new tests cover both conditions.

The [adapter test](../tests/test_reloq_digit_input.c) checks every signed
16-bit value through each adapter, the two overflow policies, conversions,
aliases, empty and mixed input, field offsets, sync records, failed scans and
preserved cursor state. The [binding test](../tests/test_reloq_rule_migration.py)
checks the authored entrypoints, a second generation pass and Taiwan forwarding.
The [ECI test](../tests/test_eci_decimal_ranges.py) compares nonempty audio and
source indices against 2.7.0 in all 17 dialects, three number modes and two
sample rates. It includes English date parsing, French clocks and amounts,
and Japanese counters. No dictionary or acoustic table was replaced here.

## French agreement after a numeral

The French and Canadian French character-name rules could abort a whole
utterance when the following unit required the feminine form of *un*.
For example, the Linux 2.7.0 reference and the decimal-only change both
returned empty PCM for *1 minute*, *21:15* and *½ heure*. A diagnostic build
located the failure in the insertion of the feminine ending. The rule was
reading a raw workspace slot instead of the stored token position.

The [shared helper](../vendor/openevv61/src/reloq61_french_agreement.h)
receives the live end of *un*. For *une demi-heure* that is the position
saved before adding *demi*. The [generation step](../vendor/openevv61/tools/rules/french_agreement.py)
selects the two tokens from the gender and fraction operations. It retains
each language's own marker, suffix data and gender classification. This is
a targeted repair of the existing French data path, with no change to the
source of the dictionaries.

The [French test](../tests/test_eci_french_agreement.py) checks for the
vowel and final consonant of *une*, including the connected form before a
vowel, in both dialects. With three number modes and two sample rates there
are 144 non-silent indexed checks, kept separate from 168 unchanged controls.
The latter include *1 euro*, *1 an*, *½* and *01:05* and require identical
audio and index positions to 2.7.0. No result from another synthesizer is
used as a pronunciation target.

## Japanese and Korean number boundaries

Two additional inputs failed with the unmodified Linux 2.7.0 build. They
are separate from the identical-output corpus above.

* In Japanese the number scanner could accept a punctuation byte beyond
  the logical end of the sentence. For example, the last 15 digits in
  `0 32767 32768 65535 65536 1234567890.` could extend the matched word
  past the input and make the selector read it repeatedly. The
  [scanner](../vendor/openevv61/rom/jajp/dictsearch.c) now checks the
  exclusive end before fetching a character and before committing a match.
* In Korean, the optional mixed-number rule mistook the next group in
  `29/02/2024 12/24/1999.` for a fraction. It replaced the numerator before
  converting it, leaving the insertion point undefined. The
  [generator](../vendor/openevv61/tools/rules/korean_fraction.py) retains
  the single-character alternative and returns control to the regular
  number and date rules for the slash form. The actual input and source
  positions are preserved. In particular `1 2/3` reads the slash just as
  the standalone `2/3` does. This does not add a mathematical mixed-fraction
  pronunciation or teach the front end new Unicode fraction characters.

The [separate regression test](../tests/test_eci_cjk_numbers.py) compares
Japanese phone groups against the unpunctuated 2.7.0 input, then checks
bounded speech and ECI indices on the candidate. In Korean, a second space
already sidestepped the faulty alternative in 2.7.0. Only the reference
input uses this workaround. All phones, PCM and ECI indices must match.
There are 54 Japanese checks and 78 Korean checks including controls,
across two sample rates and three number modes.

## Token boundaries across languages

Six shared operations in [reloq61_boundaries.c](../vendor/openevv61/src/reloq61_boundaries.c)
replace 78 generated bodies in the 13 direct adapters. The remaining
dialects use those same adapters. The generator keeps their entrypoints
bound to the new functions. The old bodies are removed.

The common code recognizes a digit after an optional period and spaces,
handles character annotations after a slash, joins adjacent spaces when
the source projection permits, and handles insertion, separation and
copying of tokens. A language supplies its own word-end test, punctuation
handler and range copier. Korean still increments its separation count.
The current input record layout, movement and editing primitives remain
dependencies. Each edit registers its positions with the provider so that
insertions can relocate them safely.

The leading edge of a word may be reachable through synchronization
marks without having the same pointer. A trial with pointer equality
shortened Aragonese speech for `12:05 03:31 13:15.` after four previous
numeric utterances. Following those marks restored the original PCM and
indices. The [boundary test](../tests/test_eci_boundaries.py) retains
that history, checks English dates and abbreviations and compares 181
indexed utterances in 17 dialects. Its extended pass checks 6,120
phone sequences. Ten Korean date inputs require the two-space reference
described above for 2.7.0. All 6,120 also matched dev88 with unmodified
inputs in a separate Linux run.

## Recovery after a series of interrupted utterances

Cancelling from the first audio callback exposed a problem shared by
2.7.0, dev88 and dev89 on Linux x64. With the same voice, settings and
open handle, interrupted rules could leave active records behind. One
Japanese sequence filled 988 of the 999 live pointer slots in 66 stops.
The next request could terminate the process. German and English were
also affected. Reopening the engine between tests hides this problem.

Dev90 records the machine's rule state on entry to the outermost rule.
A forced exit now restores the active pointer count and scope, backtracking
stack, fence arrays, scan state and pointer registers together with the
C frame cursor. It leaves the cancellation error for the normal caller.
Each nested machine has its own saved state. Ordinary rule returns still
use their existing cleanup. The synthesis instance and its dictionaries
remain reusable.

The [repeated cancellation test](../tests/test_eci_repeated_cancel.py)
uses the public ECI callback and no audio device. For each of 17 dialects
it records a complete utterance, stops 160 consecutive requests on the
first audio block and checks that every initial block matches the first.
It then compares the complete PCM and ECI indices with the initial run.
The separate phrase and dictionary tests also cover cancellation from
another thread.

```sh
python3 -B tests/test_eci_repeated_cancel.py --library eci/libreloq_eci.so
python3 -B nvda/test_eci_analysis_cancel.py --library eci/libreloq_eci.so
python3 -B nvda/test_eci_phrase_cancellation.py --library eci/libreloq_eci.so
```

## Shared voice controls and silent intervals

The 3.0 development branch replaces 117 generated bodies with eight control
operations and one silence operation shared by 13 language modules. The Taiwan
adapter continues to forward to the mainland Chinese implementation.
The adapters describe existing record offsets. Portuguese uses a different
field order for pitch and inflection. The Japanese, Korean and Chinese
adapters preserve word-scoped volume. Silence uses the existing stream
numbers and submits 28 neutral targets in order, at the original times.

This removes the per-operation frames and speculative control flow for this
group. The interface still depends on the provider's records, fixed-point
functions, callbacks and acoustic constants. The migration does not establish
independent provenance of those inputs, the language rules or dictionaries.
In particular the Japanese grammar surrounding the function-word lookup
still needs work. The count measures removed entry points, not a percentage
of the work on #81.

Run `tests/test_reloq_rule_migration.py` to check regeneration and forwarding.
Run `tests/test_eci_voice_controls.py --release OLD --candidate NEW` with
two different libraries to compare speech and index positions for six
profiles in each of 17 language variants. That test uses a Japanese sentence
without Latin script so that the separate reading changes since 2.7.0 do
not mask control regressions. Use `nvda/test_eci_japanese_252.py --all-words`
with the last accepted development build for the mixed-script comparison.

## Syllable queries, input boundaries and German fractions

The same C readers now serve all 13 language modules for syllable membership,
stress annotations, spaces, token boundaries and uppercase marking. Twelve
modules also use the shared search for the last primary accent. Mainland
Chinese has no corresponding search. Taiwan continues to forward calls to
the mainland module. The adapters choose the local word record and annotation
field. The Spanish and Brazilian Portuguese modules use word record 2 and
the others use record 4.

This removes 65 generated function bodies from the eleven additional modules.
German also replaces one generated fraction reader. The C implementation
keeps the separator and digit offsets synchronized while expanding the number.
The existing digit, character and amount readers remain in use. The normal
German entries for *samt* and *Touch* now carry the desired sounds directly.
The separate stem corrections for those two entries have been removed.
The German Root lookup supplies default readings for *plus* and selected
*Touch* compounds after dictionary lookup. Existing language data and the
remaining generated rules still need a separate provenance review for #81.

`tests/test_reloq_rule_migration.py` checks the bindings against the language
descriptors and checks that regeneration keeps the authored functions.
`tests/test_eci_pronunciation_compat.py` checks speech and index timing across
17 variants. `tests/test_eci_decimal_ranges.py` supplies the short vowel of
*plus* to the older reference only so signed numbers can be compared.

## German number formation, syllable timing and frication

The German pair reader forms the unit plus *und* and the tens part in
the original input span. The number module also handles single digits,
leading zeroes and 10 through 19. It uses the character names for ordinary
single digits and supplies the irregular ordinal stems, including *erste*,
*dritte*, *siebte* and *achte*. For 10 through 19 it appends *te* before
the tracked end. The existing language rules still identify ordinals and
handle their grammatical context. The 17 stored fragments for the tens
and 20 more entries for the other two rules have been removed. The other
symbol numbers stay stable.

German now distributes the target duration across a syllable in C. Timing
for connected *zweiund* and *dreiund* is part of this calculation, before
focus and speech rate scaling. Removing the old adjustment from the call
wrapper gives traced and direct calls the same entry point. The minimum
duration and the underlying duration track are still provider interfaces.

All 13 adapters use the shared six-band frication writer. Each keeps its own
excitation rule. German supplies the third-pole targets for small voices
at 8 kHz and the consonantal r in *vierund*. The eleven remaining
adapters also use the existing interval writer. This step removes another
26 generated functions. It does not replace the acoustic tables.

The German timing cases in `tests/test_eci_pronunciation_compat.py` put an
index inside every pair from 00 to 99. They compare speech, phonemes and
indices for 0 to 19 in all three number modes, including dates and ordinals.
They also cover both acoustic clocks,
the seven rates, the 8 kHz head-size threshold, final vowels and connected
numbers. The sibilant tests cover German, US English and both Mandarin
variants. They check the onset separately from the vowel and verify that
changing the voice inside an utterance preserves timing. All languages
use the same head-size limits. When a word-level tag reduces the number
of available bands, the renderer uses the nearest active upper band only
if the lower bands and the bypass would otherwise be silent.

## Shared acoustics and syllable timing in 3.0.0-dev19

The remaining eleven full language adapters now share the segment routines
in `reloq61_segment_rules.c`. Each adapter describes its parameter layout
and binds its own acoustic targets. The shared code handles formants,
voicing, frication, nasal poles and zeros, and output points.

All thirteen full adapters now use `reloq61_timing.c` for syllable timing,
minimum durations, consonant and nucleus selection and duration scaling.
The bindings retain language-specific transitions and focus rules, including
the connected German number forms. Taiwan Mandarin delegates to the
Mandarin implementation as before.

Together these changes retire 217 generated implementations. The migration
test checks the bindings after regeneration. Language-specific target rules,
pronunciation data and acoustic tables remain separate migration work for #81.

## Shared voice settings and filters in 3.0.0-dev20

The 13 language adapters now use shared C routines for word defaults, formant
presets, female voice amplitude and three stages of voice filtering. This
retires 78 generated implementations. The adapters specify the layout of the
voice fields and select the language-specific preset handling. The migration
test checks the bindings and the generator excludes the retired routines.

Direct comparisons with dev19 covered 540,956 cases across the six routines,
including filter boundaries and preset selection. A separate set of 602
utterances across 17 dialects retained identical audio and reading positions.
Language-specific rules and acoustic data remain in scope for #81.

## German compounds and Catalan character names in 3.0.0-dev21

German now analyzes closed computer compounds at the first whole-root miss,
before stripping prefixes or inflections. The C implementation marks a
morpheme and syllable boundary in the original word and analyzes the head
first. This preserves the spelling of the modifier during head lookup.
A personal entry for the whole word still wins. The input pass for explicit
hyphens now runs only when a hyphen is present in the text.

The same C code owns the general initial and final compound split routines.
The migration tests check both bindings and regeneration of the entry point
after root lookup. Speech tests cover quoted compounds, explicit spelling,
dictionary priority and text fragments. The general German analyzer and the
acoustic data are still part of the remaining work on #81.

Central Catalan now has a single character inventory for native spelling,
Unicode coverage and symbol names. The Unicode layer supplies Catalan
diacritics, additional letters and CLDR labels. Voice and prosody resources
are still shared with Castilian.

## Catalan automatic spelling in 3.0.0-dev22

The Catalan branch of the native character rule selects names directly
from the Catalan inventory before the Castilian lookup. This includes the
digit one, which otherwise takes a separate path. Only the input alphabet
and the separator are shared at this step. The migration test verifies
that regenerating the rule preserves the branch.

The Catalan planner separates adjacent pronunciation groups, including
nested number expansions. It keeps sharp s in the word, validates explicit
phonetic groups and uses Catalan spelling for literal tags. Tests cover
both tag settings, punctuation, position markers inside a word and the
native availability of every printable Windows-1252 byte. The shared
acoustic and prosodic resources are unchanged.

## Catalan palatal lateral in 3.0.0-dev23

The shared Castilian adapter now selects the acoustic targets and duration
of phone `L` in `acoustic_rules_eses61.c`. Both older bodies have been
removed. In Catalan the adapter supplies a complete voiced lateral target.
The former ordinary *l* lookup could pull F4 down to 2850 Hz near *u*,
close to F3 at 2660 Hz. The new target uses the wider spacing and upper
bandwidths heard in Italian *paglia*. It retains the Catalan rise from
1730 to 2020 Hz and the established duration. No Italian engine is loaded.
Castilian and Aragonese retain their previous palatal rules.

The dev23 comparisons with 2.7.0 kept the phones, duration and reading positions of
*He llegit vint-i-dues pàgines* and check the audio following *llegit*.
*He escrit* provides an additional full waveform control. The native
Catalan test measures upper-band power against the second formant in
initial, medial and final position and checks the *Guillem* contrast.

## Catalan lateral timing in 3.0.0-dev24

The listening comparison with the Castilian test voice used the same
lateral formants as dev23. The shorter Catalan duration made the transition
in *palla* coincide with the glide in *paia*. The shared timing rule now
uses the full duration for both voices and retains their separate acoustic
targets. The Catalan test checks the sustained second formant in *palla*
and compares durations at the start, middle and end of a word.

The 2.7.0 comparison requires the position after *He llegit* to move by
exactly the increase in utterance length. It aligns the following audio
at that position and checks that the rest of the sentence is preserved.

## Shared phone acoustics and voice setup in 3.0.0-dev25

The thirteen full adapters now share the choice of formant count, synthesis
settings, phone and syllable times, nucleus selection, voicing points, noise
envelopes, voiced releases and the scheduling of formants and bandwidths.
The phone pass calls each adapter's own allophones and filters. English keeps
its dialect selection. The German frication adjustments and the Catalan
lateral retain their existing targets.

This removes 14 generated implementations per adapter, plus seven phone
initializers and seven stop burst envelopes, for a total of 196. The six
initializers with additional aspiration decisions remain language rules.
Taiwan Mandarin continues to use the Mandarin targets. The migration test
checks the record layouts, the typed bindings and regeneration.

The comparison against 2.7.0 now covers both sides of the head-size
thresholds and full breathiness. It tests intentional 8 kHz sibilant changes
separately. For the dev24 comparison the reference is the accepted speech
including these changes. The migration does not replace the remaining
allophone decisions, acoustic data or pronunciation dictionaries. The
provider's provenance notes still apply.

## Native language catalog and initial voice controls

In dev26 the provider no longer stores a settings string per language or
constructs one for each additional Spanish-based adapter. The internal
section iterator walks the native registry. Standard slots are filled
from ReLoq's public presets. The [provenance review](ISSUE81-PROVENANCE.md)
documents the initial control comparison and tests for the retired arrays
and remaining data. The voice layout and the pronunciation rules require
separate review.

## Japanese spelling without a generic action store

The dev27 character rule reads the romanized input alphabet from the
adapter and writes only the selected name. Connected words stay on the
existing path. The table overlap with both English adapters and the
scope of the implementation are documented in the
[provenance review](ISSUE81-PROVENANCE.md). The packed-set and indexed
dictionary tests enumerate all remaining generic table owners.

## Shared English spelling and Japanese phrase connections

In dev29 both English adapters use
[one spelling implementation](../vendor/openevv61/src/reloq61_english_characters.h).
The entry points still provide dialect-specific mode fields and the
existing word separator. Keeping this separator inside the edit scope
preserves the individual letters in acronyms and fractional digits.
In Japanese the [phrase planner](../vendor/openevv61/rom/jajp/reloq_japanese_phrase.h)
computes outgoing links for search and prosody from the attachment class.
See the [review](ISSUE81-PROVENANCE.md) for retained inputs and tests.

## Shared pitch steps, accent windows and timing in 3.0.0-dev31

The native adapters call `reloq61_contour.c` for three phrase-level operations. The pitch step uses the logarithm of the ratio of the initial frequency to the requested endpoint, divided by the interval length. The endpoint has a 1 Hz floor. Rounding the ratio before the logarithm matters for compatibility. The accent window scales its extent geometrically and moves its baseline according to the distance from level five. The position check measures duration from the phrase origin with scoped track cursors. It accepts a forward position or a second zero at the origin.

The Mandarin adapter shares only the step. The other twelve modules supply the six offsets for their respective layouts. `tests/test_reloq_rule_migration.py` checks the field offsets, binding markers, regeneration and the Taiwanese wrapper. See [the provenance notes](ISSUE81-PROVENANCE.md#phrase-pitch-calculations-in-dev31) for the limits of this change.

The optional renderer controls for issue 109 apply after pitch scaling and glide, before waveform synthesis. At the defaults they bypass the transformation. They preserve the voicing flag, duration and index times. English present-tense detection for issue 108 now crosses the internal CamelCase stress separator inside coordinated subjects and subjects after “but”. It leaves the marks, dictionary selection and pronunciation of the names intact.

## Phrase accents and optional contour transfer in 3.0.0-dev32

Ten modules now call `reloq61_melody.c` for `generate_intonation` and `insert_phrase_final_tones`. Each adapter provides its own record offsets and tone functions. The shared code schedules word, syllable and phrase events, then chooses the accent and closing tones. The earlier implementation informed these decisions. The remaining language rules and data still require provenance review.

`` `vfc `` accepts an ECI language and optional dialect. The equivalent native parameter `RELOQ_ECI_F0_CONTOUR` accepts a dialect ID or zero to follow the current language. With no change requested the normal streaming path needs no guide. With a different contour, the host keeps the spans of the current phrase until its syllable times and stresses are known. A private planner receives neutral voiced syllables, word breaks and punctuation. It uses no user dictionary and emits no audio. The requested language can normalize stress and has no access to the original words or their grammar. Alternative and WH questions supply a question ending.

`reloq_contour_transfer.inc` aligns the guide's fundamental frequency at syllable midpoints and phrase endpoints. The host retains its segments, voice, pauses, indices and playback clock. Pitch shifts, glide, range and bounds still operate on that track. Tone-sensitive CJK voices bypass transfer. Phrases over 256 syllables, guides over 180 seconds and unmatched syllable counts fall back to the host contour. The optional transfer can add planning latency for long phrases.

The public C test `tests/eci_contour_transfer.c` runs under `make -C eci test`. It checks the dialect, sample count, reading position, persistence, reset and direct parameter interface. NVDA passes the command through symbol processing and shares the native setting between language handles. It does no contour calculation.

## Matching pitch to voiced syllables in 3.0.0-dev33

The host now reports its vowel boundaries on the native duration track. It identifies the stressed syllable within each word and the word carrying the phrase accent. The private guide receives those roles before its own tone selection. This keeps the emphasis on “read” in “Did you read it?” even when the carrier syllables would ordinarily move the accent to the last word. Each language still decides which syllables can take its tones.

The transfer joins vowel centers, and maps the end of a tone to the last voiced part of a syllable before a voiceless coda. The last target is held through any remaining voiced release. Mapping by whole syllable length could place the final pitch rise inside the closure of the “k” in “book”. A regression test in `tests/eci_contour_transfer.c` compares the actual pitch periods in both English questions with and without a German contour. Both runs must keep the original duration and index positions.

## Word prominence and ellipses in 3.0.0-dev34

The private melody planner reads the original word weights before choosing a nuclear word. English uses levels 3 and 5 for ordinary and nuclear accents, while the other planners use 1 and 2. Reduced words retain their weaker position. The transfer also aligns the start of a stressed syllable with the voiced onset after a closure or gap, so that the accent on “Test” in “Das ist ein Test” lands on audible speech.

Commas and ellipses share a phrase class. Even the boundary tone can coincide before a question. The native input cursor at the phrase end distinguishes three dots and U+2026 from a comma. The private planner receives the actual ellipsis and selects its own tones. The reading voice still controls pauses, phonemes and ECI indices. Regression tests check the audible pitch periods, both ellipsis spellings, and the original index position for each spelling.

## Syllable timing in 3.0.0-dev35

The private contour planner now receives a syllable shape for each beat. Its neutral vowel can stand alone, follow a voiced consonant or follow a closure. A nasal, a fricative or a stop can close the syllable. The reading voice supplies these classes through vowel boundaries, voicing and frication. It keeps its original word weights, accent roles, segments, durations and pauses. If the private planner changes the syllable count, it retries with open carriers.

The transfer lines up the beginning, center and end of the vowel where both voices provide matching boundaries. It tracks the last voiced frame of both syllables so a rise can finish before a silent closure. Within each continuously voiced part of a syllable, rapid movements can use time from nearby flatter sections. The adjustment moves pitch targets in time, preserves their order and fixes both ends. The time budget scales with speech rate. An unavailable or oversized timing buffer leaves the aligned curve in place. Native contours bypass this processing.

`tests/eci_contour_transfer.c` compares pitch periods in Finnish speech and German speech with Finnish intonation. The test samples corresponding points in the vowels of “a”, “ta”, “an”, “man” and “mas” at each voice's own timing. It also checks the progression of a fall through the last syllable of a German question.

## Voiced transitions in 3.0.0-dev36

The transfer aligns matching syllable onsets and the ends of open vowels. This keeps the fall on an unstressed syllable from starting in the preceding vowel. A reduced vowel may have only a few steady frames. When an extra alignment point would compress its half vowel by more than a factor of four, the curve can use the adjacent transition as well. This timing rule leaves the reading voice's accents and phone lengths intact.

The two syllables share a continuously voiced transition at its midpoint. A break in voicing already separates the two movements. If the voice resumes before the planned start of the next syllable, the new attack can continue into its vowel.

The public ECI tests compare pitch periods at the join between two open syllables in native Finnish and in German with a Finnish contour. They sample the join both inside the phrase and at its final accent. A separate Spanish contour test checks the rise through the English vowel in “it” after “read”.

## Borrowed contours across consonants in 3.0.0-dev37

When the reading voice and the guide both have a voiced tail after the vowel, the pitch movement runs from the start of the vowel to the last voiced frame. A longer vowel followed by a shorter nasal can now carry more of the fall. The old split at the vowel boundary delayed that fall. If the vowel starts do not align, the center of the vowel remains a timing reference.

The reading planner also reports whether an onset cluster ends in a voiced consonant, with a separate class for an r sound. The guide uses a neutral cluster when voicing resumes between a closure and the vowel. The transfer aligns the beginning of that voiced consonant in the two plans. A single stop with a long release still counts as a single stop. These classes affect the private pitch guide only.

The ECI tests compare pitch periods in native German and US English with German intonation at corresponding points in the onset and in the voiced part of a syllable ending in n. They also check that the reading voice keeps its duration and index positions.

## Acoustic timing and the Mandarin English contour in 3.0.0-dev38

A borrowed contour can use the acoustic nucleus boundaries that the planner has already computed. The interval can begin in the transition into the vowel, extend over a following nasal or end before a voiced fricative becomes silent. Both voices must have compatible boundaries. The previous vowel alignment handles overlapping or severely shortened intervals. Where a voiced run stays within one semitone of its native curve, the retiming pass allows the native rate of pitch movement. This preserves short, steep falls.

`` `vfc6 `` and `` `vfc6.1 `` select the melody used for English passages by the China and Taiwan Mandarin voices. Mandarin opens its existing English bank on a private carrier. The bank receives the metrical score for both passes, including word reductions before the host assigns the foreign syllable tones. The reading voice keeps its own pronunciation and clock. The text of the request never enters the bank. The existing limit of 255 bank phones still applies. An unaligned guide falls back to the original contour.

The native ECI tests measure a fall across the vowel in English “five”, the nasal in German “fünf” and the shorter vowel in “six”. They compare periods for an English sentence with both Mandarin voices reading the English words, including reduced words, and check the language, sample count, reading position and reset.

## Timing sentence accents across different pitch ranges in 3.0.0-dev39

A borrowed accent can reach its peak at the right moment and still differ from the reading voice by more than a semitone. In dev38 that difference could switch on extra smoothing and pull the peak into the preceding consonant. The effect was especially noticeable at higher inflection settings.

For rapid pitch movements the engine now compares the shapes of the two curves over the voiced part of the syllable. It measures the reading voice's timing at the borrowed pitch range, with a twofold limit on expansion. The allowance for a matching movement fades as the root mean square difference grows from one sixteenth to one eighth of the borrowed range. Only the time adjustment uses this comparison. The selected language still sets the pitch targets.

The native ECI tests measure the rise on “list” after “Desktop” and “I read the”. They compare “checked” in a checkbox label and after two different sentence openings. They use increased inflection to expose early peaks in the audio.

## Mandarin pitch decline in 3.0.0-dev40

The Mandarin planner uses falling pitch within individual syllables, including English ones. Both Mandarin guides now use the same unrestricted fall as the Mandarin voices. The engine restores the reader’s decline limit immediately after planning the guide. It uses the reader’s syllable and voicing boundaries without taking a timing cue from the reader’s limited pitch slope.

A final stop can have a voiced release after the last scheduled syllable. The engine keeps a borrowed contour available across the silent closure until the following phrase begins. The native ECI test compares the full audio and index position for “The end.” at 100%, 4% and 0% for both variants. It then switches back to the English contour and checks that the saved limit still works.

## Word transitions in 3.0.0-dev41

The reading voice can start the next voiced consonant during the release of a stop, before the next word's nominal start. For a shared rising accent the planner checks for a preceding closure and a level lead-in. It spreads the rise over the audible onset. If the word starts with an unvoiced consonant, the low point on the reading voice's pitch track determines how much of the rise should remain when voicing begins.

The borrowed peak keeps its height. A late peak can move to the reader's accent when both turns occur in the same part of the syllable. The end of the fall stays in place. Consonant clusters with a separate voiced tail retain their existing timing. Mandarin keeps its independent tone track.

The ECI tests measure the onset and height of “list” in “Desktop list”, the turn in “Desktop list item” and the rise on “five” in “1 of 5”. They also check the sample count and word index against native English.

## Voiced onsets in 3.0.0-dev42

At intermediate inflection settings the old timing limit could pull the peak of “list” towards the start of the word. The range comparison added in dev39 keeps the peak on the vowel. The extra adjustment in dev41 extended the rise into the release of the preceding stop even when the peak was already on time.

The planner now keeps the borrowed pitch samples and the lead-in of a voiced onset. When a matching peak is late, it adjusts only the time between the low point, the peak and the end of voicing. The handling of voiceless onsets and Mandarin tones is unchanged. The ECI test covers Reed at NVDA rate 38 (ECI 82), pitch 65 and inflection 47. At ECI speed 50 it measures the early and late parts of the rise at inflections 46, 47, 48 and 50 and checks the accent height, duration and reading position.

## Incremental work

1. Measure the current rule path, first PCM, cancellation, CPU, allocations
   and binary size with representative short and long input. Separate host
   measurements from NVDA and physical-device latency.
2. Choose a small measured rule/data boundary. The shared input and syllable
   readers in `vendor/openevv61/src/reloq61_input_counts.c` and
   `reloq61_record_readers.c` are an example of an existing hand-written
   boundary across the language modules. They still adapt older state layouts.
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
