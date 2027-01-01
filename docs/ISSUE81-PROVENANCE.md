# ReLoq language data and redistribution review

[Issue 81](https://github.com/hozosch/Reloq-C/issues/81) asks whether a distribution such as Bear Rescue can include the complete synthesizer. **The provenance review is still open.** The GPL covers ReLoq's own work. The upstream MIT grant covers the code identified in the [provider notice](../vendor/openevv61/NOTICE). Neither notice establishes permission for all of the language inputs. A native C build and unchanged speech establish technical properties only.

## What changed in 3.0 dev26

ReLoq now builds its catalog from its public language IDs and initializes the eight voice slots using its existing [voice preset function](../include/reloq_inline_tags.h). The [catalog](../vendor/openevv61/src/reloq61_languages.c) registers 17 dialects, including Greek, Aragonese and Catalan. These three previously constructed settings by copying and patching Spanish text. They still share some Spanish analysis and acoustic resources.

The 14 complete settings arrays (32,048 bytes) and the corresponding 14 text files were removed. The old settings parser no longer assembles or reads any of them. The provider does not offer external concatenative voices or visual mouth-shape maps. The ECI phoneme interface and ReLoq's public presets remain in use.

We measured which initial controls produce no inline change command in the public phoneme output of [dev25](https://github.com/hozosch/Reloq-C/commit/22ff6819c9136c1d8cc5474ec010187f3c4b0e71). These comparison points prevent an unintended first-utterance change. They do not change a user's settings.

| Dialect | Pitch | Inflection | Volume |
| --- | ---: | ---: | ---: |
| Japanese | 74 | 35 | 92 |
| French (France), Mandarin (both variants) | 69 | 30 | 92 |
| Other registered dialects | 65 | 30 | 92 |

The [control test](../tests/test_eci_catalog.py) can repeat the observations on either side of the change. The implementation uses the existing internal voice layout. It was developed in the existing repository with knowledge of the previous implementation. This is not a claim of clean-room development.

## Japanese character handling in 3.0 dev27

The Japanese adapter now registers zero generic sets and zero generic dictionary actions. Its one placeholder set, the character action array and a generated character-name routine have been removed. The [replacement](../vendor/openevv61/lang/jajp61/character_rules_jajp61.c) operates on a single romanized input token. Standalone nasal and stop symbols need their spoken names. A vowel normally stays a vowel. A separator keeps successive names distinct. The normal word planner still handles the nasal in connected words.

Development used synthetic text, public phoneme and audio comparisons and observations of input and output tokens at the existing internal rule boundary. The spelling choices use Japanese letter names and the existing romanization conventions. The new rule does not read a character action array. Its adapter retains the existing ABI, stream identifiers and record conventions. The change does not establish independent provenance for the surrounding romanizer, its constants or the word index.

The same 1,616-byte sequence also occupied a subrange of each English action store. The Linux x64 and Windows x64 dev26 images contained three complete occurrences. Dev27 and dev28 still contained the two English copies. The reference check verifies both overlaps.

The [character tests](../tests/test_japanese_character_names.py) cover isolated, repeated, halfwidth and connected forms, literal command characters and source positions. A lone backquote now takes the same Japanese character-name path during a phoneme request as during synthesis. An empty normalized input no longer causes the reader to scan past its mark array.

### Japanese phrase lookahead in dev28

The [lookahead step](../vendor/openevv61/rom/jajp/txtanal.c) now starts each search with an empty list of continuations. A prefix can still be spoken when no following word is available. The [history test](../tests/test_japanese_incomplete_input.py) feeds `いンー`, `いー`, then `いーー` on one handle. The last request used to replay the nasal from the first request, even on 2.7.0. The test checks both phonemes and indexed audio. This change uses the existing record layout, dictionary search and phrase matching functions. Their provenance remains under review.

## English character names and Japanese dependencies in dev29

Both English adapters now call [one character rule](../vendor/openevv61/src/reloq61_english_characters.h). It builds names from letters, accents, punctuation, digit context and the radio spelling alphabet. The ordinary English planner pronounces the resulting words. English names and spelling cues were chosen in this repository with access to the prior code and checks of dev28 expansions and speech. US and British Z, the name of zero in US telephone numbers and ZIP codes, and the difference between a standalone symbol and one inside a word are examples of compatibility requirements.

The generated name routines and both 1,616-byte action ranges have been removed. Slot 20 has an empty descriptor to keep the other dictionary IDs stable. The old names are absent from that slot even in a binary without optimization. The source and image checks now reject a single complete match. The existing projections, mode fields, dictionary actions for other rules and downstream pronunciation data remain in use. The [English tests](../tests/test_eci_pronunciation_compat.py) compare character-mode audio and marks, running text, all four text modes and fragmented input against the release.

In Japanese the [phrase rule](../vendor/openevv61/rom/jajp/reloq_japanese_phrase.h) computes possible target classes directly during search. It adds agreement conditions and pitch cues only when a phrase is committed. This removes the 280-byte outgoing dependency block including its padding and two extra processing steps. The [comparison](../tests/japanese_phrase_probe.c) exercises all 46 classes against the 2.7.0 decisions. It checks which links the planner accepts and the resulting transition, avoiding any requirement to preserve unused bits.

The categories and matching behavior were analyzed using the previous implementation. The function word inventory, class assignments and the 38 penalty and 187 context vectors still need provenance work. These changes do not constitute a clean-room implementation or establish permission to bundle the complete synthesizer in Bear Rescue.

### Regenerating the English adapters in dev30

The [US](../vendor/openevv61/lang/enus61/character_rules_enus61.c) and [British](../vendor/openevv61/lang/engb61/character_rules_engb61.c) entries now live outside the generated units. The [action writer](../vendor/openevv61/tools/module/sets.py) removes the named range on both the text and C output paths. The [binding tests](../tests/test_reloq_rule_migration.py) verify the grammar field offsets, stable IDs for the other action slots and repeatable generation. Both 2.7.0 English set files regenerate to the current files after removing the shared action.

## Phrase pitch calculations in dev31

The provider now uses a shared implementation of the logarithmic pitch step in 13 language modules. Twelve of these modules also share accent window scaling and pitch position checks. Taiwanese Mandarin reuses the Mandarin step through its existing adapter. The 37 former generated function bodies were removed. The new implementation uses the existing record layouts, fixed-point operations and duration evaluator.

The earlier code was available during development. This change documents and consolidates the calculations, including the existing 0.86 decay factor. It does not establish independent provenance for the formulas, coefficients, language-specific choice of accents or supporting data. The inventory below still applies. The optional range and limits in the renderer are separate ReLoq controls.

## Phrase accents and final tones in dev32

The [shared C implementation](../vendor/openevv61/src/reloq61_melody.c) replaces two generated routines in each of ten language modules. It schedules accents around the main stress and selects phrase and boundary tone calls. The regeneration tests check the twenty bindings and the record offsets. With contour transfer off, comparisons cover the complete waveform and index positions.

The previous implementation was available when identifying the call order, conditions and fields. The language-specific tone functions, voice records and underlying language data remain in use. This step reduces duplicated generated code. It establishes neither independent provenance nor redistribution rights for the remaining material. The optional contour transfer uses the existing planners without extracting or adding a bank of recorded pitch curves.

## Spelling dispatch in dev43

Eleven further modules now select the character-name rule from the active
alphabet, the local order of letters, the digit order and punctuation groups.
[The resolver](../vendor/openevv61/src/reloq61_spelling.h) covers German, Spanish
(Spain and Mexico), French (France and Canada), Brazilian Portuguese, Italian,
Finnish, Korean and both Mandarin locales. Greek, Aragonese and Catalan share
the Castilian grammar for this step. Their own text processing remains in place.
English and Japanese use their separate spelling paths.

The [writer](../vendor/openevv61/tools/module/sets.py) removes 2,230 indexed
entries across these eleven modules, or 17,872 bytes with alignment before
linker deduplication. No named character action store remains. Other action
numbers remain stable. [The comparison](../tests/test_reloq_spelling_actions.py)
checks all 256 field values in each of the 14 affected locales against a
separate 2.7.0 checkout. This includes duplicate keys, unmatched codes, Italian
case distinctions, uppercase and lowercase Ü in Mandarin, and the two grave
accent positions. It also checks regeneration and the absence of the removed
blocks in the new stores. To check a built core as well, run

```sh
python3 tests/test_reloq_spelling_actions.py --reference-source release-source --image eci/libreloq_eci.so
```

The previous dictionaries were available when determining which cases the
grammar expects. The alphabet metadata, case numbering and pronunciation rules
still need provenance review. This removes a lookup layer and its stored keys.
It does not establish independent authorship of the pronunciation rules.

## English contextual pronunciation in dev44

Both English dialects use [one rule for lead](../vendor/openevv61/src/reloq61_english_lead.h).
It checks the surrounding noun phrase, the objects of prepositions and
coordinated substances. The rule selects an existing pronunciation in the
active dialect. If the context gives no clear signal, the grammar makes
the choice. The separate [read rule](../vendor/openevv61/src/reloq61_english_read.h)
now recognizes a time clause followed by a directive or prediction.

The old following-word sets 201 and 202 are vacant in both modules. This
removes 1,536 bytes including alignment. The [generator](../vendor/openevv61/tools/module/sets.py)
retains the other set numbers. The [comparison](../tests/test_english_lead_sets.py)
checks regeneration, the 202 former set members across both dialects and
the absence of each old block. Pass a reference checkout and a candidate image.

```sh
python3 tests/test_english_lead_sets.py --reference-source release-source --image eci/libreloq_eci.so
```

The previous lists were inspected for compatibility. Their vocabulary,
the existing grammar, inflection rules and pronunciation templates remain
part of the provenance review. These changes do not establish independent
origin for all of the linguistic decisions.

## Calendar words in dev49

The [calendar rule](../vendor/openevv61/src/reloq61_calendar.h) identifies
weekday and month names for English, French, Spanish, German, Italian,
Brazilian Portuguese and Finnish. Ten modules share this code across 22
requests. The existing lexers still decide when to ask and whether the
initial letter has already been normalized. The Spanish module also
serves Greek, Catalan and Aragonese. This does not add translated calendar
names for those adapters.

The names were written here in calendar order using ordinary spellings.
Initial case, short forms and the bindings were checked against 2.7.0.
The Finnish rule recognizes the partitive ending on the month stem.
The standard forms `septembre` and `toukokuuta` are accepted in addition
to `séptembre` and `toukukuuta` for compatibility. The old sets were
inspected, so this is not a claim of independent clean-room provenance.

The generator vacates the old descriptors, removes 348 entries (2,517
bytes including padding) and adjusts the offsets of later sets without
renumbering them. The [comparison](../tests/test_reloq_calendar.py) checks
the bindings, positive and negative word forms, regeneration from 2.7.0
and the absence of the old blocks in candidate images.

```sh
python3 tests/test_reloq_calendar.py --reference-source release-source --image eci/libreloq_eci.so
```

## Numeral words in dev50

The [numeral rules](../vendor/openevv61/src/reloq61_numerals.h) handle 28
word sets in ten modules, one Italian action and two Finnish actions.
The English rules combine roots and endings for cardinal and ordinal
numbers. Other rules distinguish German tens, Spanish gender and number,
French units and scales, Italian shortened forms, Finnish cases and
Brazilian Portuguese hundreds. The Finnish actions also select branches
for single digits, fractions, units and currency symbols. The surrounding
grammar still decides when to call these rules and how to speak the result.

The new code uses ordinary spellings, stems and inflection patterns.
The old data were inspected for bindings, accepted forms and return codes.
For compatibility the rules still accept `kahdeksän`, `desoito` and
`cinqüenta`. They also accept `kahdeksan`, `dezoito` and `cinquenta`.
This replaces particular lookups. Independent provenance of all choices
and their callers remains unresolved.

The generator removes 647 set entries and 66 indexed entries (5,889
bytes including padding). The descriptors stay in place to preserve the
other slot numbers. The [test](../tests/test_reloq_numerals.py) checks
the old entries, additional forms, nearby misses and regeneration from
2.7.0. Pass an image to check for residual complete blocks as well.

```sh
python3 tests/test_reloq_numerals.py --reference-source release-source --image eci/libreloq_eci.so
```

## English noun and verb stress in dev51

The [stress rules](../vendor/openevv61/src/reloq61_english_stress.h)
share five spelling tests between the English dialects. They match
prefix and stem combinations in the current grammatical span. The
grammar can still ask for either pattern of `recount`. British English
also accepts `process` in the first group. The [role
decision](../vendor/openevv61/src/reloq61_english_roles.h) uses nearby
words to resolve examples such as “Please record the record”. The
dialect supplies the pronunciation.

The old blocks were examined for spellings, assignments and dialect
differences. The generator retires ten sets with 171 entries (1,472
bytes including padding). Their slot numbers remain reserved. The
replacement still reflects the earlier vocabulary choices. Their
provenance and that of the surrounding pronunciation grammar remain
open. The [comparison](../tests/test_english_stress.py) checks all
previous entries, nearby spellings, dialect boundaries, regeneration
and optionally the absence of the complete retired blocks in a build.

```sh
python3 tests/test_english_stress.py --reference-source release-source --image eci/libreloq_eci.so
```

## English phrase accents in dev52

US and British English share [phrase rules](../vendor/openevv61/src/reloq61_english_phrase.h)
for function words, contractions, modifiers of `record`, contexts
around `do` and verbs that may be shortened. The verb matcher first
identifies the spelling of an inflection and then checks whether the
stem and form are eligible in that context. The caller still supplies
the grammatical context and the exact span.

The generator vacates 21 named slots per dialect, removing 1,050
entries across both dialects (6,944 bytes including padding). We
examined both the spellings and the assignments in the old blocks.
This removes the packed blocks from the build. The choice of words,
their assignments and the surrounding grammar still need provenance
review for #81.

The [comparison](../tests/test_english_phrase.py) checks regeneration,
every previous spelling, neighbouring forms, invalid inflections and
dialect boundaries. With the optional image argument it also searches
the binary for the complete original blocks.

```sh
python3 tests/test_english_phrase.py --reference-source release-source --image eci/libreloq_eci.so
```

## Mandarin and Korean spelling rules in dev54

The [CJK predicates](../vendor/openevv61/src/reloq61_cjk_words.h) replace seven
sets in each Mandarin locale and sixteen Korean sets. These include repeated
syllables, tone and abbreviation tests, Korean particle combinations and
question words. The [generator](../vendor/openevv61/tools/module/sets.py)
checks the layout before retiring 1,183 entries across the three modules.
The combined set stores shrink by 12,318 bytes. Both Mandarin stores retain
a one-byte placeholder for the loader.

In Mandarin slot 5 the declared span reaches into the following set.
The old search accepted 29 entries. The tests keep that boundary and
check near misses, case, tone changes and Korean suffix combinations.
The selection of spellings and exceptions still follows the prior
vocabulary. Independent sources for those choices remain to be reviewed.

Run the comparison against a separate checkout of the pinned 2.7.0 release.
The optional image check rejects any of the four old complete arrays.

```sh
python3 tests/test_cjk_word_rules.py --reference-source release-source --image eci/libreloq_eci.so
```

## Mandarin base readings in dev56

The [character table](../data/mandarin/README.md) is generated entirely
from the Unicode 15.1 kMandarin projection. The reader now composes
91,973 of 101,602 distinct lexical readings from their characters. The
combined byte pool drops from 1,981,690 to 1,002,713 bytes. Both Mandarin
locales use this path. A rejected folded match cannot overwrite an
earlier accepted reading.

The [C lookup test](../tests/test_mandarin_readings.py) compares every
distinct spelling, category and tone against the 2.7.0 search, and checks
one negative input per spelling. The separate text lexicon retains 9,629
exceptional readings and all spelling and category choices. Those choices
remain subject to provenance review, including the decision to override
a default. The presence of an independent character table does not by
itself establish independent word selection.

## Hanja, spelling variants and Mandarin lexical choices in dev58

The [character generator](../tools/generate_cjk_characters.py) rebuilds
the 4,620 Korean Hanja entries from the KS X 1001 readings in Unihan.
It obtains 4,605 results through the field priority and the Korean
initial-sound rule. Fifteen named preferences retain the earlier choices.
The generator also builds modern compatibility letter names from Hangul.
The 43 empty jamo names keep their former language marker.
The earlier character tables and token sequences were available during
development. The phonetic token interface remains a separate dependency.

The Mandarin reader folds only ideographs. Big5 and GB 2312 membership,
Unicode simplified variants and the missing-character marker account
for 8,305 of its 8,707 nonidentity mappings. The [compatibility file](../data/mandarin/folding.tsv)
records 402 substitutions and 18 decisions to keep the input.
The old table also contained 32 entries outside the two eligible Han
ranges. Those entries have no callers in this reader.

The [Mandarin generator](../tools/generate_mandarin_readings.py) uses
full lexical tones and the [supplemental readings](../tools/mandarin_options.py)
from Unihan. All 101,602 spellings keep their prior reading and category.

| Source of the word reading | Words | What remains to review |
| --- | ---: | --- |
| Lexical defaults | 93,792 | Vocabulary, segmentation and grammatical categories |
| Alternatives for the same characters | 6,279 | Selection of a listed reading in context |
| Reversible traditional partner | 416 | Selection and applicability across forms |
| Word-specific neutral tone | 409 | Tone choice and any other selections in the word |
| Whole literal reading | 706 | Complete exception, control or spelling outside the table |

The five groups are mutually exclusive. All groups retain word selection
and category decisions. The reduction from 9,629 to 7,810 words with
nondefault choices concerns the default tone rule. The 706 literal
readings are only one part of that remaining set. The [word list notes](../data/mandarin/README.md)
document the format and the tests. The candidate inventory tracks the
spelling pool, literal pool and sequences of selected syllables separately.
The original inputs are only required for the explicit migration and
comparison tests. A repeatable build alone cannot settle data provenance.

## Additional Mandarin sources in dev59

The [supplementary projection](../data/unicode/mandarin-secondary-15.1.txt)
provides 446 further syllable choices for 423 characters from the
kTGHZ2013 and kXHC1983 fields. The generator chooses lexical defaults
before reading this projection. In particular, the contextual alternative
`men2` for 们 cannot displace the neutral form in 你们.

The additional fields support 264 previous whole readings. Another 408
entries previously needed a traditional partner and now have direct
evidence for the same characters. The new totals are 93,792 lexical
defaults, 6,945 direct selections, 8 traditional, 415 with a word-specific
neutral tone and 442 whole exceptions. These remain 7,810 word-specific
decisions in all. All 101,602 spellings and grammatical categories still
need their own provenance review.

## Indexed dictionary actions in dev59

Run `python3 tools/audit_issue81_dictionaries.py` from the repository root.
The development workflow saves the same report as `issue81-dictionaries`.
It groups tables with the same name, 40-byte descriptor and complete
stored bytes, including padding. Each group lists its module and slot
bindings. The SHA-256 covers the descriptor followed by the stored bytes.
This counts source entries, including repeated spellings. Packed sets,
the Japanese banks and the Mandarin spelling pool are separate.

There are 141 populated tables across 13 modules. Counting each of the
104 distinct blocks once gives 11,968 entries out of 17,086 stored entries.

| Modules | Entries per module | Entries in paired identical blocks |
| --- | --- | ---: |
| English, US and Britain | 3,434 and 4,224 | 3,390 |
| French, France and Canada | 1,509 and 1,022 | 959 |
| Spanish, Spain and Mexico | 509 and 509 | 509 |
| Mandarin, mainland and Taiwan | 260 and 260 | 260 |
| Korean | 2,731 | 0 |
| German | 1,240 | 0 |
| Italian | 623 | 0 |
| Brazilian Portuguese | 416 | 0 |
| Finnish | 349 | 0 |

For English the 23 common tables cover slots 0 through 19 and 21 through
23. Their keys can be reviewed together. Test each dialect against its own
baseline, since the calling rules and pronunciations can differ even with
the same keys and actions. Slot 24 has a different purpose in each
dialect. Britain also uses 25 and 26. The largest single table belongs
to Korean. It contains 1,947 entries that select consonant tensification.
Grouping by content helps plan replacements. No dictionary action has
been retired by this count.

## Shared English and Korean word actions in dev60

The [native selector](../vendor/openevv61/src/reloq61_word_actions.h)
handles all 23 common English requests and the 19 remaining Korean
requests. The US and British grammars still have separate regional
rules. An English compound returns the position between components,
counting source letters and skipping markers. The Korean Latin reader
also gives the language name Kannada its own pronunciation, 칸나다.

The [word sources](../data/word-actions/README.md) separate ordinary
spelling, suffix combinations and Hangul from the old indexed records.
The dictionary report distinguishes the old stores from these native
selectors. Counting a spelling in two request families gives two choices.

| Inventory | dev59 | dev60 |
| --- | ---: | ---: |
| Entries in generic indexed tables | 17,086 | 7,575 |
| Same entries counting a shared block once | 11,968 | 5,847 |
| Shared English word choices in the new selector | 0 | 3,389 |
| Korean word choices in the new selector | 0 | 2,706 |

The change retires 9,511 indexed entries. Those include both copies of
the English data and repeated keys. The [comparison](../tests/test_word_actions.py)
checks all 9,484 distinct module, request and spelling combinations,
including which answer the original search selected for a repeated key.
The US module retains 44 indexed regional entries and Britain retains 834.
The empty Korean store uses one placeholder byte for the loader.

The vocabulary and its bindings still depend on earlier choices, including
the 1,926 distinct Korean tensification keys. The work removes an indexed
lookup implementation for these requests. A decision about redistribution
also needs the origin of the examples, assignments and downstream rules.
The binary inventory now tracks each new word pool and selector array and
skips all-zero descriptors that match unrelated padding.

## Retirement of the indexed action dictionaries in dev61

The [word selectors](../vendor/openevv61/src/reloq61_word_actions.h)
now serve the remaining 76 word requests across the language modules.
The last 7,575 entries in the old indexed dictionaries are gone. The
module writer emits no action descriptors, stores, offsets or placeholder
bytes. Creating a voice no longer allocates, copies or initializes the
action tables. The language adapter callbacks and the reserved state
fields retain their positions. The standalone indexed search header
remains available to historical tests outside the synthesizer.

| Count | dev60 | dev61 |
| --- | ---: | ---: |
| Entries served by the legacy indexed search | 7,575 | 0 |
| Old action descriptor slots, including vacant slots | 157 | 0 |
| Native word choices, counting shared families once | 6,095 | 11,922 |
| Choices built by the form generators within that total | 145 | 301 |

The [inventory](../tools/audit_issue81_dictionaries.py) counts a choice
once per family and spelling. The 5,827 additional choices preserve
7,561 distinct module, request and spelling combinations. The difference
comes from shared dialects. Repeated keys in the old tables account for
the other 14 entries. The French adapters can share the same homograph
roots even though the old storage blocks differ. The adapters keep
separate proper names, homographs and Canadian loanword rules.

English, German and Finnish rules can ask for the start of the second
part of a compound. German also uses a split when selecting between
several branches, for example in *Antarktis*. The selector returns a
case and an optional letter count. The caller skips source markers when
walking to that position. No legacy word request assigned a right endpoint.

The [complete comparison](../tests/test_word_actions.py) checks all
17,086 word records migrated in dev60 and dev61 against the selected
2.7.0 answer, including 982 records with a boundary. The spelling and
numeral tests cover their own dedicated requests. The [ECI test](../tests/test_eci_word_actions.py)
checks actual output and source positions across 16 dialects. Japanese
has its own dictionary and tests.

**Open provenance work.** The [word sources](../data/word-actions/README.md)
record the earlier choices, including the case assignments used by the
form generators. They still require review or replacement. The 2,320
packed membership slots, including vacant ones, are a separate part of
the grammar. The Japanese reading and accent sources, Mandarin vocabulary,
language rules and acoustic data also remain in scope for issue 81.
The zero in the first row covers only the former indexed search.

## Retirement of the packed membership tables in dev62

The second lookup path answered yes or no for a language-specific word
group. For example, a grammar can check whether an expression introduces
a date or starts a compound. All 13 modules now use immutable native
requests and the previously separated language rules. The module writer
no longer emits packed tables or stores. Starting a voice no longer
constructs descriptors or copies pointers for these lookups.

The [new sources](../data/word-groups/README.md) keep regional differences
and record the callers of each list. The [generator](../tools/generate_word_groups.py)
shares lists across dialects and stores complete words and phrases with
common suffixes. Its data come from eight text files and the form rules.
It needs no historical checkout to build.

| Measure | Count |
| --- | ---: |
| Historical packed descriptor slots including 136 vacant slots | 2,320 |
| Active membership requests | 2,184 |
| Historical records for those requests | 152,242 |
| Memberships after removing repeated entries within each request | 151,683 |
| Distinct lists after sharing identical membership across callers | 1,399 |
| Distinct spellings, including stems and phrases | 86,569 |

The [membership test](../tests/test_reloq_packed_set_tables.py) reads
the original 2.7.0 inputs, checks the old search for each distinct key,
compares each assignment and probes the compiled C reader for both hits
and misses. It checks every regional binding. The dedicated tests cover
the other 136 slots. The [ECI test](../tests/test_eci_word_actions.py)
includes 136 comparisons of phonemes, audio and source positions.

**Scope of the change.** The two old runtime lookup implementations are
retired. The data sources document the earlier word choices, which still
need independent evidence, replacement or permission. For example, a
single change to the shared English measurement forms reaches both
dialects. The [inventory](../tools/audit_issue81_dictionaries.py)
separates active membership requests from word choices that select a
pronunciation branch. These counts do not measure progress on the
remaining acoustic and language rules or Japanese and Mandarin lexicons.

## Shared language state in dev64

The language rules read and write variables at fixed offsets. Fourteen
adapters used to describe each variable twice, in a text declaration and
in a set of C tables. At startup a generic reader interpreted a type code
for every variable and allocated five separate index tables.

The [shared definition](../vendor/openevv61/tools/module/state_layout.py)
now groups these variables into common sections and eleven layouts. Both
Spanish adapters share a layout, as do the French pair and the Mandarin
pair. The generated C constructors place typed ranges and records directly.
Each rule instance owns its variables and five indices in one allocation.
The two halves of each index still point to the same values. Resetting a
sentence clears each value once. No state is shared between voices.

The same definition supplies offsets to the offline rule tools. To check
the generated header, run the first command below. Only the comparison
test needs a separate checkout of 2.7.0 in `release-source`.

```sh
python3 -B vendor/openevv61/tools/module/state_layout.py --check
python3 -B tests/test_reloq_state_layout.py --reference-source release-source --sanitize
```

The [comparison](../tests/test_reloq_state_layout.py) builds all fourteen
adapters in a test directory and exercises the C allocator, index bindings
and two successive resets. It checks all 11,094 variable positions and
record widths against 2.7.0. Add `--image path/to/library` to check a built
library for complete retired type arrays.

**Scope of the change.** The individual declarations and type arrays are
retired. The variable order, types and record widths preserve requirements
derived from the earlier modules. Rules that use those offsets, their
initial values and the origins of the data still require review.

### Greek acoustic controls in dev65

The first full build of dev64 caught a dependency in the Greek adapter,
which uses the Castilian layout. It now resolves its two phone tokens,
four timing variables and seven acoustic levels through the typed indices.
The comparison also checks all thirteen addresses on both resets.
Use dev65 or later to test the combined change.

## Character classes and record writes in dev68

Each input record carries case and a character class. Some languages
also require an accent, a phoneme name or a Korean syllable role.
The [new generator](../vendor/openevv61/tools/module/input_features.py)
classifies each symbol of the existing alphabet using Python's CP1252
decoder, Unicode case and canonical decomposition, punctuation groups
and language rules. The Finnish grammar treats y as a vowel. Both
Spanish grammars mark acute stress. Japanese uppercase vowel letters
select the same phone as their lowercase partners.

The existing grammar determines field order and the numeric identifiers
for each category. Compatibility choices include the C1 separator,
uppercase Ú in French and the handling of thorn. Earlier records were
inspected during development. Their per-character bytes have been
removed from all fourteen statement descriptions. Regular generation
uses no reference checkout. The alphabet inventories, phoneme
descriptions, exceptional behavior and surrounding rules still require
provenance review.

The [adapter writer](../vendor/openevv61/tools/module/link.py) groups
identical character records within each language. The fourteen tables
now require 3,971 bytes including their indices, down from 10,557
before linker optimizations. Each character uses a single byte to
select its class. The ordinary phoneme path retains direct numbering.
The generator also verifies that each field is written at its read
offset with the width of its declared type. One shared C writer replaces
826 generated callbacks. Case conversion writes its known byte fields
directly. The two extra fields for English words and phones in Mandarin
use the shared writer as well. The test checks their byte offsets both
when first installed and on reinitialization.

The private runtime previously included a source file containing fifteen
numeric tables copied from an older object. The current native grammar
and renderer already implement the active pitch, time and speed controls
elsewhere. The obsolete table readers, table definitions and extraction
script have been removed. The complete arrays were already absent from
the dev65 Linux x64 and Windows x64 linked images.

To regenerate one adapter, run `python3 vendor/openevv61/tools/module/link.py write dede61`.
For verification, check out 2.7.0 in a separate directory and run

```sh
python3 -B tests/test_reloq_input_features.py --reference-source release-source --sanitize --image eci/libreloq_eci.so
```

The [test](../tests/test_reloq_input_features.py) checks regeneration,
every field write, 2,898 character records and 599 phone records. It
also checks the remaining byte IDs against the default input record.
The optional image check rejects each complete old character block.

## What still needs work

The dev53 Linux x64 build contained the following **selected complete byte sequences**. Each distinct sequence is counted once, even when multiple adapters share it.

| Input | Matches | Where to start |
| --- | ---: | --- |
| Lookup and action data | 44 | Review the individual sets in `vendor/openevv61/lang/*/delta_sets_*.c`, their keys, priorities, actions and callers. Replace a complete set from documented sources, then remove the obsolete entries. |
| Chinese lexical readings | 1 | Review `chinese_strings` in `rom/cjk/reloq_cjk_data.inc`. Test segmentation, alternatives, tones and both Mandarin locales when substituting a licensed lexicon. |
| Current Japanese spelling index | 10 | See the [Japanese audit](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81). Separate the origin of the readings from the inventory of spellings, ranking, accents and flags. |

Five of these sequences were also listed in every image of the [2.7.0 inventory](issue81-release-270.json).
Dev54 replaces four complete set arrays. Dev56 replaces the fifth complete
sequence, the combined Chinese string pool. From dev58 the inventory separately scans the three Mandarin
arrays described above. The vocabulary remains derived from the earlier list.
The earlier scan included an all-zero Mandarin descriptor span.
Removing the character blocks, lead, calendar and numeral sets changed the surrounding arrays. A byte comparison
stopped matching those complete arrays before the individual entries were
migrated. Since dev62, the scanner tracks the three word group arrays and
26 word selector arrays separately. The ten current Japanese banks have a different representation.
Their generator still uses original-derived choices. A changed representation
cannot resolve provenance.

These probes omit the transcribed language and acoustic rules, constants, initial state, record layouts, symbol tables, other dictionaries and smaller fragments. Review those separately. The report counts definitions in mixed `delta_rules_cNN_*.c` files per module as a navigation aid. These include wrappers and code already maintained by ReLoq. The count measures neither original authorship nor the number of replacements needed. A shared module can affect several dialects.

## How to verify a build

Use the source commit recorded by the package. From its root, after building the Linux core, run

```sh
python3 -B tools/audit_issue81_settings.py --check-source --max-character-copies 0 eci/libreloq_eci.so
python3 -B tests/test_eci_catalog.py --observe --library eci/libreloq_eci.so
python3 -B tools/audit_issue81_candidate.py eci/libreloq_eci.so > inventory.json
```

The first command rejects restored inputs or matches for any of the 14 complete modules, three distinct voice groups and 13 distinct phoneme groups. The group checks overlap the modules. The shipped code does not consume the fingerprints. For a positive control, run the same scanner with `--expect-present` on a 2.7.0 core, or use `--reference-source` with a separate checkout of the [pinned release](https://github.com/hozosch/Reloq-C/tree/d402d1693b382d42a275b49edc0364129a01d129). The second command loads the specified library, so use a trusted build.

The third command reads the files without executing them. It also accepts a Windows add-on, a Linux add-on or tarball, and an Android APK. For SAPI use the individual core DLLs. Each image has a SHA-256 digest and a list of matches. Look up a digest in `probes` to find the corresponding source paths and symbols. Use `--require-no-matches` to return a nonzero status while any tracked data remain. On dev60 that result is expected. The development workflow saves separate Linux and Windows reports. For previous releases see the [package inventory](ISSUE81-RELEASE-INVENTORY.md).

This scan looks for exact little-endian arrays of at least 64 bytes in the selected current sources. It cannot recognize all transformations, establish that a path runs, or certify permission when there are no matches. Check the [project notices](../NOTICE), the source tree and corresponding build scripts alongside the binary.

## Contributing a replacement

Choose a concrete behavior and its inputs. Record the source, revision, license and generator for each new dataset. For new rules, document the intended behavior, boundary cases and independent evidence used to implement it. A useful contribution can start with ordinary text and expected readings without supplying a proprietary file.

Compare pronunciations, accent, PCM and ECI positions with the accepted version. Record intentional improvements separately. Check that the old material is absent from both source inputs and packaged cores. Keep attribution for all data that remain. If the origin is unresolved, record that uncertainty even if the implementation passes every speech test.
