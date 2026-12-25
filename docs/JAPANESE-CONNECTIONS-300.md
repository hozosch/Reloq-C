# Japanese word connections in 3.0 development

The first attribute of a dictionary candidate formerly carried three bits
that had no effect on a Japanese word or its neighbours. The new index
drops these bits for every candidate, including inline readings.
For example, アイコン has a generated value of 0x1d and a reference value
of 0x18. Both specify the same connections, so the generated value alone
suffices after dropping the three low bits.

## What the planner reads in dev1

* In `jpath.c`, `jp_CheckAdFlag` examines bits 0x08, 0x10, 0x20 and
  0x40. Its tests on the intersection of two bytes compare the result
  with 8. The low three bits therefore cannot affect either outcome.
* `jp_SetWordAttr` also examines 0x80 when the second byte contains 0x41.
  The combined mask is 0xf8. All eight bits of the second byte stay intact.
* The original dictionary reader for offline audits retains the full
  byte. The migration and the generated pronunciation profiles apply
  the mask independently. The selected NAIST recipes are unchanged.
  A diagnostic dump of the new index now prints the reduced first byte.

## Class-specific connections in dev2

The generator and the migration tool each keep the features their own
word class needs. A class supplied by the compatibility index can differ
from the predicted class. Any additional features that class needs are
still stored. The runtime planner is unchanged.

* Plain words and modifiers (POS 0–75) need the two affix permissions
  and the matching flag in the first byte. POS 120 needs the matching
  flag. Both groups keep the join bit when the second byte contains
  0x41. Short POS 0 readings also keep it because the hiragana check can
  supply 0x41 after lookup. These groups can discard second-byte bit 0x10.
* Affixes (POS 76–85) use the matching bit and the full second byte.
* Name components (POS 118, 119 and 126) retain the five first-byte
  features and the second-byte flags for pruning, katakana analysis
  and single-word paths. Other positions keep the dev1 representation.

## Measured change

The [2.7.0 integration](JAPANESE-INTEGRATION-270.md) describes the
baseline used through dev90. Each column covers the same 136,733 ordered
candidates. More than one row may apply to an individual candidate.

| Property | dev90 | 3.0 dev1 | 3.0 dev2 | 3.0 dev4 |
| --- | ---: | ---: | ---: | ---: |
| Generated pronunciation | 135,702 | 135,702 | 135,702 | 135,702 |
| First attribute supplied by profile | 47,686 | 69,551 | 72,679 | 85,729 |
| Second attribute supplied by profile | 100,704 | 100,704 | 112,664 | 113,711 |
| Both attributes supplied by profile | 41,951 | 59,445 | 63,451 | 74,604 |
| All fields supplied by profile | 35,507 | 49,651 | 52,428 | 61,325 |
| First attribute stored separately (including inline) | 89,047 | 67,182 | 64,054 | 51,004 |
| Second attribute stored separately (including inline) | 36,029 | 36,029 | 24,069 | 23,022 |
| Compatibility file size in bytes | 841,795 | 735,728 | 712,844 | 649,147 |

Dev1 dropped 21,865 individual attributes. Dev2 dropped another 15,088.
Dev3 kept the same dictionary. Dev4 saves 14,097 more overrides on balance.
Of the first attributes, 20,683 now match the proposed profile and 7,633
need a new override. For the second attribute the counts are 1,758 and
711. These are counts of fields. No spelling or analysis is discarded.
The number of spellings, selected source sequences, readings, accents
and their order are unchanged. Fully generated fields can still belong to
a reference-selected spelling or analysis. The 1,031 inline readings,
remaining compatibility fields, grammar, selection and other language
modules still need review for issue 81.

## Writing planned morae

The writer in `reloq_japanese_mora_output.h` composes each sound from
the onset and vowel already used by the kana encoder. It handles glides,
gemination and length across accent marks. It scans the existing output
once per run. This replaces the 1,800-byte block of kana and romanization
tables, including unused rows. The comparison executable alone links the
old writer and its tables from the 2.7.0 checkout.

## Reading annotations and geminated stems in dev3

The annotation parser now constructs hiragana from an onset, optional
glide and vowel. It uses the project JIS encoder for the resulting kana
and four currency names. This removes the 1,631-byte sound and kana block
and the 65-byte block containing those names. The latter was also present
as unused bytes after the terminator of a telephone delimiter. The binary
checks cover both copies. The parser reads a counted
input, including the final group, without requiring a trailing byte.

For a single kanji before って, the planner now checks all the inflection
classes at the root of the word index. Six compatibility exceptions retain
the separate particle analysis. This replaces a linear scan of a 1,140-byte
list. The word index itself and the remaining compatibility data described
above are still dependencies for issue 81.

The input probe compares 303,414 results including accent placement,
mixed case, long vowels, doubled consonants, unsupported sequences,
length limits and currency amounts. The word probe checks all 65,536 keys
against the 377 distinct nonempty stems in the reference.

## Word connections in dev4

The generator proposes affix permissions from the NAIST analysis and
the written word. Short two-kanji nouns and native stems have different
defaults. For example, 新聞 uses the two affix flags, while 食べ also
receives the kana matching flag. 書け has a possible ichidan analysis,
but the same spelling and pronunciation occur as the conditional of
書く. The generator checks those alternatives before assigning stem
features. A compound never acquires the flags of an independent verb
just because it ends in one. The rules also handle mixed kanji and kana
and the nominalizing suffix さ. The migration keeps explicit exceptions
whenever the proposed features differ from the required ones.

One more bit can be removed from 3,532 candidate records. Each edge in
the lookup tree consumes exactly one input character. The hiragana
count cannot exceed that depth even when all characters are marked as
hiragana. A three-mora reading reached by two edges therefore cannot gain
0x41 during lookup. The join bit remains when the second byte already
has 0x41 or the path could supply it. The comparison uses the length of
the raw Shift-JIS path independently of the generator's Unicode length.

## Input and prosody in dev4

The readers use the existing JIS decoder for punctuation and weekdays,
accept the supported currency codes in their original widths and parse
date field order directly from the annotation. A final incomplete
two-byte character inside an annotation is rejected. All user dictionary
classes use the same affix and matching features as the word planner.
For a verbal noun, the generated flags omit the unused POS 1 bits.
The ESPR writer shares the named onsets of the mora encoder, composes
vowel length and emits pitch targets separately from the transcript.

This removes the remaining input symbol, annotation, user dictionary,
phoneme and word label tables from `rom_tables_jajp.c`. Its 5,144-byte
historical grammar block is still present. Binary checks distinguish
the user dictionary defaults from the optional ESPR path, which some
linkers already discard. The source probe exercises the latter directly.

The expanded probe compares 575,750 results. These include all 65,536
two-byte prefixes, all 140,608 uppercase currency triplets with every
combination of widths, both size outputs on failure, all single mora
codes and all pairs, user dictionary inputs and boundary labels.

## Phrase boundaries and word classes in dev5

The planner now chooses a connection cost from the grammatical features
of both words. A more specific feature normally wins. A vowel stem with
a nominal use can keep the noun's cost, and a kanji can retain a previous
choice when it has no applicable feature. A zero cost permits the join.
A negative cost excludes it. The same rules support scoring a new path and
checking whether a join is possible without changing its cost.

The rules replace fourteen signed cost tables, two phrase masks and the
offsets used to look up compound attachment, function word links and break
preferences. The planner still targets the reference's costs. The new
implementation and tests do not establish independent provenance for
those choices.

Phrase-initial verbs, adjectives and copulas have a direct index by
attachment family and category. The generator derives 37 keyed classes
from 88 eligible entries. It also supplies the unqualified verb class.
The two senses of category 9 remain distinct. All 180 class IDs remain
stable, including the empty rows. The lexical classifier still uses 110
reference-derived feature records.

| Contents of the compatibility block in bytes | dev4 | dev5 |
| --- | ---: | ---: |
| Links, penalties and context vectors | 3,440 | 3,440 |
| Second copy of the accent prefix | 264 | 0 |
| Word classes | 720 | 440 |
| Phrase scoring, masks, links and break weights | 720 | 0 |
| Total | 5,144 | 3,880 |

The separate 273-byte accent data remains in both versions. Removing its
duplicate does not change that dependency. The word-class difference
covers 32 empty rows and 38 generated rows. The source grammar inventory,
lexical selection, explicit exceptions and remaining reference data
still need work under [issue 81](https://github.com/hozosch/Reloq-C/issues/81).
The byte totals describe this one array only.

The phrase probe compares all pairs of 180 dictionary classes, the empty
mask and every single feature and pair of features. Each pair is tested
with eight attribute combinations in both scoring modes. This gives
8,042,896 costs and another 52,560 checks for boundaries, attachments,
class access, dictionary links and break preferences. The dictionary
probe also compares the actual phrase-initial candidates of 327 spellings,
covering every keyed class. Binary tests look for five exact reference
sequences in the Linux core and Windows DLL.

## Two-kanji name evidence in dev6

The generator now counts the first and last characters of two-kanji nouns
in the pinned NAIST-JDIC CSV. Each spelling contributes once per role, even
if it has several readings. Before classifying a compound we remove all
contributions from that spelling. The classifier sees neither the selected
ReLoq candidates nor the historical fields. The application of the prediction
is limited to two-component nominal analyses. No direct dictionary entry,
spelling, mora sequence or accent is chosen by this classifier.

For each role the score is the product of the two remaining neighbour
counts. A decision needs at least two left and three right examples, a
strict majority of pairs and a majority on at least one side. Given
names can follow a surname. Family and place names can introduce a
longer name. Ambiguous cases keep their previous prediction. Each
disagreement with the existing planner still has an explicit override.

| Generated fields in 136,733 candidates | dev5 | dev6 |
| --- | ---: | ---: |
| First attribute | 85,729 | 86,947 |
| Second attribute | 113,711 | 113,711 |
| Both attributes | 74,604 | 75,835 |
| Word class | 109,019 | 110,566 |
| Complete profile | 61,325 | 62,880 |
| Compatibility file size in bytes | 649,147 | 638,246 |

This removes a net 2,765 field overrides. Of the first attributes, 1,754
now match the prediction and 536 need a new override. For word classes
the counts are 1,740 and 193. These are counts of fields, not independent
dictionary entries. The selection of spellings, analyses and order still
uses compatibility data. So do 1,031 inline readings. This improvement
does not establish the redistribution status of the whole lexicon.

The separate family-name rule uses two project-requested spellings
and readings, 月見里 (ヤマナシ) and 小鳥遊 (タカナシ). These are whole
names. They cannot be predicted by the two-kanji classifier. The native
planner receives the original three characters with a surname reading
from the kana encoder. The regular spellings 山梨 and 高梨 provide speech
comparisons, including the accent. 月見里 can also be read Tsukimisato.
ReLoq defaults to Yamanashi. In 小鳥遊び and 小鳥遊ぶ, the final kanji
belongs to the following verb. Tests keep these readings separate and
exercise source indices between all three characters. The two additions
are outside the historical spelling inventory counted above.

## Two-kanji compounds in dev7

The affix predictor now checks the full reading of a short common noun
against Unicode's kJapaneseOn data. Both characters must be covered.
For example, the first part of 学校 contracts before the second. 日本
also has a change of onset after the closure. The predictor recognizes
long vowels, voicing and the iteration mark 々. If either character lacks
usable evidence, it keeps the previous proposal. For a known pair it
proposes both affix permissions only when the two readings fit. This
changes neither the pronunciation nor the class of a word.

The standard generator applies this test to direct and compound analyses.
When the proposal differs from the intended permissions the compatibility
file retains them. No additional dictionary input is needed at runtime.

| Generated fields in 136,733 candidates | dev6 | dev7 |
| --- | ---: | ---: |
| First attribute | 86,947 | 90,271 |
| Both attributes | 75,835 | 79,361 |
| Complete profile | 62,880 | 65,850 |
| Compatibility file size in bytes | 638,246 | 617,356 |

5,270 first attributes now match. Another 1,946 need an override, for a
net reduction of 3,324 fields. The 1,031 inline readings, the selection
and order of alternatives and the accent exceptions remain. These
figures measure fields supplied by rules, not distribution rights.

Compared with dev6, 9,526 spellings have a changed prediction or field
source. Each was read on its own, before の音です。 and before を使います。.
All 28,578 PCM buffers and ECI positions matched. Across the complete
128,587 spellings and 2,400 sentence contexts, 130,968 phoneme traces
matched and 19 silent results were verified with audio and indices.
The C lookup test also verifies the order and all effective fields of
every candidate, including the 17 previously approved Katakana changes.

See the [separate word index experiment](JAPANESE-BASE-300.md) for
selection from NAIST without the compatibility inputs.

## Phrase links and incomplete input in dev8

The planner computes the link to the next phrase, the possible link
across it and the following pair's link in a single pass. Each phrase
starts with cleared state, including the last or only phrase. Reusing an
engine can no longer leave the previous sentence's break marks in that
slot. An empty continuation after an accepted prefix follows the same
end-of-input handling as an isolated incomplete stem.

The comparison with 2.7.0 now covers all pairs of boundary values,
16 representative groups for phrase links and all 19,530 chains of one
through six phrases over five phrase kinds. The new planner starts with
deliberately dirty state and must match a fresh reference. The probe
checks 8,042,896 connection costs and 5,537,812 boundary, attachment and
dictionary results. The ECI test also checks the spelling mode after an
incomplete stem. Explicit spelling must still work on the next request.

The [separate word index](JAPANESE-BASE-300.md#standalone-kanji-in-dev8)
now adds standalone readings from NAIST and Unicode. The standard
word tables are unchanged from dev7.

## Verification

Run the following checks from the repository root with the pinned NAIST
CSV and an unchanged 2.7.0 source checkout.

```sh
python3 -B tests/test_japanese_phrase_rules.py --reference-source ../release270 --sanitize
python3 -B tests/test_japanese_functions.py --reference-source ../release270 --sanitize
python3 -B tests/check_legacy_japanese_phrases_absent.py dev4.so --expect-present
python3 -B tests/check_legacy_japanese_phrases_absent.py eci/libreloq_eci.so
python3 -B tests/test_japanese_mora_input.py --reference-source ../release270 --sanitize
python3 -B tests/test_japanese_native_words.py --reference-source ../release270 --naist naist.csv --sanitize
python3 -B tests/test_japanese_native_rebuild.py naist.csv
python3 -B tools/migrate_japanese_words.py --reference-source ../release270 --naist naist.csv --check
python3 -B nvda/test_eci_japanese_252.py --previous dev4.so --candidate eci/libreloq_eci.so --all-words --jobs 4
```

The transition probe exercises each attribute byte in turn across all
256 by 256 pairs, 11 by 11 grammatical classes and five pairs of the
other byte. It checks 79,298,560 transitions and 11,993,088 word
attributes against the planner. The second check includes all 180
grammar rows, the short-path bound and both outcomes of the short hiragana rule. The output
probe checks all 65,536 pairs of mora codes under eight prefixes and
three accent placements, plus variable-length sequences.

The lookup test checks every candidate against the reference with the
verified masks applied. The speech test covers 128,587 spellings and
2,400 contexts, 672 indexed audio comparisons and 28 markup and
repetition checks.
