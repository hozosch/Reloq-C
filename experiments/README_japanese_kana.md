# Independent word-scoped Kana experiment

This research branch explores a general Latin-to-Kana word path, following
one relevant architectural property of the existing Korean foreign-word path:
the foreign reading is computed for one word while its original word and
sentence boundaries remain the caller's responsibility. The Korean code
adapts English phones into the Korean native phone graph; it does not merely
replace text with Hangul. The Japanese experiment is separate, and does not
copy Korean or original-derived Japanese rule data.

## Source model and word API

`tools/generate_independent_japanese_kana.py` selects unambiguous ASCII/Kana
pairs from the pinned NEologd seed and uses the separately sourced BSD romaji
descriptions to initialize a letter-to-Kana alignment. It learns bounded
letter-context rules from those source pairs. Neither OpenEVV's source tables
nor any synthesizer's output are used for training or model selection. The
NEologd source, its component notices and the romaji source are documented in
`data/japanese_latin_neologd/README.md` and `data/japanese_romaji/README.md`.
The declared upstream licenses and their notices do not settle the status of
the entire synthesizer or every upstream contribution.

The default NEologd source partition contains 25,716 training words and 4,691 other
source words. It generates 99,922 context rules and 244 labels in a 1,001,855
byte portable binary; SHA-256 is
`f6223ce6ecda21332898cf4620b03b9b56427565bd6989a7ceab8ab97d380379`.
The C model reader uses caller-owned immutable bytes and does not require
Python at runtime. `rjp_independent_kana_word` returns a candidate for one
ASCII word with the original input start/end offsets, without rewriting the
surrounding sentence. Existing independent canonical Windows/window forms have
priority. Invalid generated Kana fall back to source-based romaji; generated
foreign `ウィ`, `ウェ` and `ウォ` use the existing documented workaround for
the current Japanese analyzer. Source Japanese characters do not pass through
that workaround.

A second, separately pinned research model uses VOICEVOX's machine-generated
English/Kana dataset. The dataset, upstream MIT declaration, source spelling
providers, machine-generation provenance and licensing limitations are
documented in `data/japanese_latin_voicevox/README.md`. The same independently
authored letter-context learner generates 472,654 rules from 99,185 training
words, reserving 18,434 source words for validation. Its 4,729,397-byte
binary is not checked in or active. `rjp_kana_init_voicevox` validates its
distinct source metadata before the existing word API can consume it. The
normal `rjp_kana_init` continues to accept the original NEologd model only.
The upstream Kana answers may themselves contain errors, and the model does
not determine sentence context, Japanese pitch accent or acronym handling.

`rjp_independent_kana_word_with_final_y` is a separate, optional research
candidate. It considers the general class of y-final words whose independent
CMUdict pronunciation ends in /i:/ and lengthens a generated final i vowel.
It preserves a possible e+i sequence rather than treating its i as a long
vowel, and does not change canonical phonetic forms. When only the independent
unknown-word English model is available, this particular refinement is not
applied; the general unknown-word candidate remains available. The original
`rjp_independent_kana_word_with_stress` does not enable this refinement.

`rjp_independent_kana_word_with_final_vowels` adds one more separately selected
hypothesis to the final-y candidate: for an ASCII word ending in `ier`, if a
CMUdict pronunciation ends in /er/ and its generated Kana ends in an a-vowel,
the candidate lengthens that final vowel. The unknown-word fallback, unrelated
`-eer`/`-ure` spellings and canonical phonetic forms retain the prior output.
`rjp_kana_final_vowels_candidate_for_token` exposes the same optional candidate
for a selected independent-analyzer token without changing the text or the
other tokens. Neither function is connected to the active Japanese frontend.

`rjp_kana_word_stress` and `rjp_independent_kana_word_with_stress` provide an
optional, 1-based mora-position hypothesis by aligning an independently sourced
English pronunciation with the Kana vowels. This preserves accent metadata
separately from the word's source range, but English lexical stress is not a
verified Japanese pitch accent. A canonical phonetic form retains its own
accent and does not receive a second hypothesis. If a hypothesis is
unavailable, the candidate reading remains available with a zero position.
The combined word-and-stress API also applies a source-phone-guided rule for
the initial long i sound in `he`/`hea`/`hee` spellings. It only changes a
generated foreign Kana candidate when the independent English pronunciation
starts with /h i:/, and does not merge a following separate vowel.
`rjp_kana_candidate_for_token` accepts an explicitly selected token from the
independent analyzer and returns its candidate with the original surface-byte
range. It neither replaces the sentence text nor chooses whether a token is
eligible for speech. The independent analyzer retains responsibility for
the surrounding Japanese tokens.

`rjp_independent_english_kana_word` is a second, general word candidate. It
starts from the independent CMUdict or letter-context English phones, applies
the independently authored Japanese phonotactic approximation, then converts
the resulting phone groups to Kana and a 1-based stress-mora hypothesis. This
mapping describes the research generator's own phonetic alphabet; it does not
read OpenEVV's Japanese tables. The special Windows/window family retains its
previous phonetic representation. If English-phone generation is unavailable,
the first source-Kana/romaji candidate provides a fallback. The companion
`rjp_english_kana_candidate_for_token` accepts the same original analyzer
token ranges as the first candidate; it does not select a method or speak it.

`rjp_kana_source_accent` separately offers an optional source-pattern accent
hint. The generator learns general mora-count and Kana-suffix contexts from
unambiguous, explicitly accented NAIST-JDIC Katakana noun pronunciations. Each
retained context must have at least 20 distinct source readings and at least
90% agreement. It generates 132 rules from 13,235 training readings; an
independent hash partition contains 1,906 held readings. Heiban/unknown accent
and ambiguous source readings are not treated as stressed-nucleus labels.
When a source accent falls on a long vowel or nasal mora, the proposal uses
the preceding nucleus. The generated source is about 6.5 KB and retains the
upstream NAIST notice in `data/japanese_latin_neologd/NAIST-COPYING` and
`NOTICE`. These are source-pattern statistics, not OpenEVV-derived data or a
guarantee that a Japanese lexical accent is the same as OpenEVV's marking.
Callers must explicitly decide whether to use the hint; no candidate or
frontend changes accent automatically.

These functions are **not connected to the active Japanese frontend**. The
caller still needs to enforce user dictionary and explicit spelling priority,
make acronym decisions, consume word boundaries and indices inside the native
Japanese graph, and integrate sentence-level accent. The generated Kana model
also needs stronger spelling rules. The project-specific Windows/window
canonical forms are protected inside the experimental word API, but the
current implementation is not safe to activate as a general replacement.

## Reproduction and limits

With the pinned `neologd.csv.xz` and CMUdict source as described in the data
READMEs, generate the Kana model and the earlier independent English sources:

```sh
python3 -B tools/generate_independent_japanese_kana.py neologd.csv.xz build/kana.bin
python3 -B tools/generate_independent_japanese_kana_voicevox.py voicevox.jsonl build/voicevox-kana.bin
python3 -B tools/generate_japanese_latin_oov.py build/oov.bin
python3 -B tools/generate_japanese_latin_cmu.py cmudict.dict build/cmu.bin
```

`tests/test_independent_japanese_kana.py` verifies portable C predictions
against the source-generated model, including malformed data, case and buffer
bounds. The C word and stress tests exercise source boundaries, fallback and
mora indexing. In one fixed test of 10,000 random ASCII spellings, the
word-scoped candidate produced 10,000 nonempty outputs: 8,461 from the Kana
model and 1,539 from its romaji fallback. It also produced nonempty output for
all 18,278 one-, two- and three-letter lowercase ASCII strings. This is
coverage on finite synthetic samples, not a claim that the words are
pronounced correctly or that all possible inputs are covered.

On 4,691 source validation words, 1,483 Kana readings were exact. The model's
context threshold was selected while looking at that partition, so this is not
a strictly untouched validation score. On a separate, non-frequency-weighted
sample of 512 known English words and 256 generated unfamiliar spellings,
feeding raw candidate Kana through the accepted ReLoq Japanese frontend gave
27/512 and 4/256 exact standalone phoneme captures. Projecting the experimental
English stress onto Kana-derived phone annotations gave 83/512 and 9/256.
These captures include accent markers, use the existing Japanese frontend, and
are not listening tests or native graph integration. In the same three-context
check, the existing independent Windows/window canonical forms matched the
accepted ReLoq phonemes. The later initial long-i refinement matched the
accepted ReLoq `he` capture in all three contexts. In a selected class of 82
source words, it changed 34 candidates, turning 19 previous mismatches into
exact matches in every context and causing no exact match to regress in that
class. This selected class is not representative of all words. The 512/256
aggregate scores above were unchanged after the rule.

A separate direct OpenEVV probe also matched `he` in the standalone, の and
を contexts after this refinement. Within the same selected class of 82 source
words, it changed 34 candidates, turning 19 previous mismatches into exact
matches in each context and causing no previous exact match to regress. On a
different sample of 64 known English words and 32 generated unfamiliar words,
the complete candidate matched 14/64 and 1/32 OpenEVV phoneme captures,
including projected stress, in each of the three contexts. These samples are
small, not frequency-weighted, and do not test acoustic or native-graph parity.
The deliberately selected Windows/window forms instead follow the user's
accepted ReLoq behavior; they are not exact matches for unmodified OpenEVV.

The newer English-phone-to-Kana candidate on the above 512/256 accepted-ReLoq
sample matched 111/512 and 11/256 exact standalone phoneme captures after its
stress hypothesis was projected through the existing Japanese frontend; the
same exact counts held in the の and を contexts. The earlier source-Kana
candidate matched 83/512 and 9/256. The corpus test produces English-phone
Kana candidates for all 117,476 noncanonical, first-variant CMUdict ASCII
words and keeps the two canonical forms. This checks conversion coverage, not
OpenEVV equivalence or listening quality.

The source-accent pattern gave suggestions for 739 of the 1,906 held Japanese
source readings and agreed with 679 of those suggestions. In the 512/256
accepted-ReLoq comparison, using the suggestion when present and otherwise
keeping English stress produced 118/512 and 12/256 exact captures. Relative to
English stress alone, 11 known words improved and four regressed; one unfamiliar
spelling improved. These are small, selected, non-frequency-weighted captures,
not an acoustic or production integration test. The source partition and
accepted-ReLoq sample informed assessment of the context thresholds; they are
not untouched estimates of general performance. The regression cases are why
the source accent remains a separate option rather than an automatic change.

In the separate direct OpenEVV sample of 64 known and 32 generated unfamiliar
spellings, the English-phone Kana candidate produced 12/64 and 3/32 exact
captures with English stress; applying an available source-accent hint gave
14/64 and 3/32. The earlier letter-to-Kana candidate produced 14/64 and 1/32.
The same exact counts held in the standalone, の and を contexts. This sample
is small and not frequency-weighted; its aggregated counts do not demonstrate
that the accent hint avoids individual regressions. All projections still use
the reference Japanese frontend to evaluate Kana phones and are not an
end-to-end native graph or listening test.

A source-only decision-tree experiment attempted to choose between the two
general candidates using English phones, spelling and Kana features. It was
trained solely on 487 held-out source-reading examples and validated on 191
more, with no reference synthesizer outputs in training. In the 512-word
accepted-ReLoq comparison it produced 111 exact matches: 13 improvements and
13 regressions relative to always using the English-phone candidate. This
small, non-frequency-weighted experiment is not a reliable selector; no such
selection has been added to the candidate API or active frontend.

A separate local graphone trial aligned English phone units with Kana using
6,241 independently sourced spelling/reading pairs. On 1,165 held source
pairs its final pass reproduced 455 readings, versus 431 for the direct
English-phone candidate and 478 for the source-Kana candidate. In the 512/256
accepted-ReLoq comparison it produced 101/512 and 7/256 exact captures,
including one and two invalid candidate readings respectively. The trial used
reference output only for comparison, not training. It performed worse on
the compatibility sample and has not been added as a runtime candidate.

`tests/test_independent_japanese_kana_token.py` connects the bridge to actual
tokens produced by the independent Japanese analyzer in 22 mixed-text tests
for each of the three general candidates.
The original byte offsets, the input text and dictionary entries for の/を
remain available. This checks analysis and candidate preparation only; it
does not validate their pronunciation in a spoken sentence.

Rebuild or verify the source-accent contexts with the pinned NAIST CSV:

```sh
python3 -B tools/generate_independent_japanese_kana_accent.py naist.csv
python3 -B tools/generate_independent_japanese_kana_accent.py naist.csv --check
```

`tools/audit_japanese_kana_english_diphthongs.py` evaluates another proposed
general refinement without adding it to the candidate API. It aligns the
independent English /aɪ/ vowel with generated Kana, using an English
`i`-consonant-`e`/`ing` spelling class to select source words. Of 4,170
selected CMUdict words, 1,177 candidates changed. Compared with standalone
accepted ReLoq phoneme captures, 210 previous mismatches became exact matches
and 16 previous exact matches regressed; ignoring accent, the corresponding
counts were 373 and 22. The selected words include names and are not
frequency-weighted, and these are neither direct OpenEVV comparisons nor
listening tests. Because the hypothesis also regresses existing matches, it
is retained only as a reproducible research probe, not as a word rule.

For the VOICEVOX-source model, `tests/test_independent_japanese_kana_voicevox.py`
recreates the rules and compares C inference with the source learner over all
18,434 held readings and 10,000 random ASCII spellings. Additional tests cover
origin mismatch, invalid data, output bounds, Windows/window casing, `he` and
the input range. The token-bridge test also runs this model with independent
Japanese analyzer tokens and checks that の and を and their input ranges are
retained; it is not an end-to-end pronunciation test.

On 512 held VOICEVOX-source words excluded from the earlier samples, the new
model matched 115 accepted ReLoq standalone phone captures with projected
English stress, compared with 108 for the English-phone candidate. Ignoring
accent, the counts were 170 and 159. On 256 generated spellings absent from
CMUdict and the complete VOICEVOX source dataset, the respective counts were
22 versus 20 including accent, and 33 versus 26 without accent. Applying the
optional independent Kana-accent pattern instead gave 119/512 and 19/256
exact matches, illustrating that it can also introduce regressions. The same
counts held in the の and を probe contexts. These finite samples are not
frequency-weighted, and accepted-ReLoq captures use injected annotations.

In a separate direct OpenEVV probe of 64 held source words and 32 generated
source-excluded spellings, the VOICEVOX-source candidate matched 14/64 and
3/32 exact phoneme captures with projected English stress; the English-phone
candidate matched 9/64 and 3/32. The counts also held in の and を contexts.
This small comparison is not an acoustic listening test or native graph
integration. The deliberately canonical Windows/window family follows the
user's accepted ReLoq behavior rather than unmodified OpenEVV. Neither the
new model nor the accent hint is suitable to activate solely on these scores.
`tools/audit_independent_voicevox_kana.py` reproduces these measurements from
the pinned data and a separately built reference probe.

In the final-y length study, 1,318 out of 8,265 y-final CMUdict spellings
changed under the separate candidate. With projected English stress, 450 of
those changed from an accepted-ReLoq mismatch to an exact standalone phone
capture; none of the previous exact captures regressed. Ignoring accent, 538
changed to exact and none regressed. An initial version without the e+i guard
regressed two exact captures; this is why the guard is present. A separate
direct OpenEVV sample of 64 affected known words improved from 0 to 24 exact
captures in standalone, の and を contexts. The class and guard were examined
using these development comparisons, which are neither frequency-weighted nor
listening tests. In the 512-word held-source accepted-ReLoq sample above, the
candidate rose from 115 to 119 exact captures; the 256 generated unfamiliar
spellings were unchanged because this refinement requires a CMUdict entry.
`tools/audit_independent_voicevox_final_y.py` reproduces the comparisons. The
candidate remains separate from the active frontend and needs broader word,
sentence, audio and pronunciation checks before it could be considered for
integration.

The final-ier candidate changes 94 of the 117,480 all-letter CMUdict source
words with the VOICEVOX-source model; it does not change 10,000 generated
unknown spellings or the other source words. The spelling/phone condition was
developed after comparing a larger set of terminal English vowels. In a direct
OpenEVV comparison of the 16 affected words also held from source-model
training, 8 changed from a mismatch to an exact phone capture and none of the
previous exact captures regressed. The same counts occurred standalone and
with の and を. In a separate fixed sample of 64 affected source words, 25
changed to exact and none of the previous exact captures regressed, again in
all three contexts. These development-informed samples are not
an untouched or frequency-weighted estimate. An exploratory broader comparison
found that unconditionally lengthening other terminal vowels caused
regressions; those broader hypotheses are not in the candidate. The extended
`tools/audit_independent_voicevox_final_y.py --suffix ier --held-source-only`
reproduces the direct comparison from the separately supplied probe.

For faster research comparisons, `tools/openevv_batch_probe.c` links to an
externally built OpenEVV reference and reuses an instance across test inputs.
`tests/test_openevv_batch_probe.py` compares mixed annotation modes, repeated
words and Japanese contexts against the original fresh-process probe. On its
fixed 252-input sample the captures were identical; this finite check does not
prove equivalence for all possible inputs. The definitive comparisons above
still use fresh reference processes. The batch probe and its external reference
are research tools, not ReLoq runtime dependencies.

A local source-only prototype also trained phone-context-to-Kana rules on
98,774 independent spelling/reading pairs with CMUdict phones. On 512 source
words held from training, it matched 100 standalone OpenEVV phone captures,
versus 119 for the earlier VOICEVOX-source candidate with the final-y option;
28 words improved and 47 regressed. On 256 generated spellings absent from the
two source datasets, it matched 14 versus 23, with 7 improvements and 16
regressions. The phone model was therefore not added to the frontend. These
non-frequency-weighted captures used the separately verified batch reference,
are not listening tests, and did not provide training data for either model.
Another local source-trained decision-tree trial selected between the two
candidates using spelling, phone and Kana features. In a separate 512-word
sample held from selector training, it produced 149 exact OpenEVV captures
versus 142 for always choosing the source-Kana candidate: 14 improvements and
7 regressions. On 256 source-excluded generated spellings it produced 24 versus
23, with 3 improvements and 2 regressions. These results did not justify
activating the selector or adding it to the runtime.
An additional local 100-tree source-trained selector with a fixed 0.8
confidence threshold chose the phone candidate for 18 of those 512 held
words: eight exact OpenEVV matches improved and one regressed. Among 256
source-excluded generated spellings it selected 25, producing two improvements
and no regressions. On 2,332 held source disagreements, 117 of the 127
selected cases favored the phone candidate. These finite samples do not prove
that the threshold avoids regressions on other words; the tree ensemble and
the second phone model were not integrated or shipped.

A local lookup trial used the VOICEVOX-source word/reading pairs directly,
falling back to the general candidate for words absent from that source. It
matched 128 of the same 512 OpenEVV captures versus 119 for the general
candidate, but 26 previous exact matches regressed while 35 improved. All
512 words could occur in this source dictionary, so they are not held out
from the lookup. The generated source-excluded spellings fell back unchanged.
Because direct lookup also introduced regressions, it was not adopted as the
general replacement.
Restricting that local lookup to the 5,462 spellings whose VOICEVOX and
NEologd readings agreed after the existing Kana adaptation did not resolve the
problem: 21 of the 512 comparison words had a matching source reading, nine
candidates changed, one became exact and three previous exact matches
regressed. These are small, development-informed counts; the two upstream
datasets are not assumed to be statistically independent. No such consensus
lookup was added to the runtime.

A local accent study applied several general stress positions to the same
independent Kana candidate, evaluated using the separately verified OpenEVV
batch probe. On 512 source-model-held words, the existing English-stress
hypothesis matched 119 exact phone captures. Always using first-position
stress matched 103, and a third-mora-from-end hypothesis matched 87. Applying
the available NAIST-source accent hint gave 125 matches: 8 improvements and
2 regressions. On 256 source-excluded generated spellings it gave 20 versus
23 for English stress, with three regressions. These are development samples,
not acoustic tests or universal estimates.

Requiring a source-accent context to have unanimous training votes and at
least 50 observations selected only 11 of the 512 known-word candidates. On
independent held NAIST readings that condition gave 46 correct of 46 available
hints; in the OpenEVV sample it improved one exact capture and regressed none.
When additionally restricted to CMUdict-backed words it left the generated
unknown spellings untouched. This small coverage and limited target gain do
not establish a generally reliable accent rule, and no new automatic accent
selection was added. `tools/audit_independent_kana_accent_confidence.py`
reproduces the source-confidence and target comparisons with the pinned NAIST
and VOICEVOX data and the separately built batch probe.

A further source-only selector study compares the VOICEVOX-source and
English-phone candidates using general spelling, English-phone and Kana
features. Its small decision tree is trained on 8,545 labeled candidate
disagreements from the VOICEVOX model's held source words; a second hash
partition is reserved from selector training. On 2,853 source-validation
disagreements it chose the closer reading 2,012 times, compared with 1,954
for always choosing the VOICEVOX-source candidate. In a separate sample of
512 words from that held partition, compared with accepted ReLoq captures,
it matched 147 versus 139 for always selecting VOICEVOX: 14 improvements and
six regressions. On 256 generated unfamiliar spellings it matched 13 in both
cases. These samples are not frequency-weighted, and the general technique
and tree thresholds were informed by earlier research. The selector is not
integrated or activated. `tools/audit_independent_voicevox_gate.py` reproduces
the experiment with separately installed scikit-learn and numpy; it does not
train on reference synthesizer output.

For a separate direct OpenEVV comparison of the external e2k spelling-to-Kana
research model, 16/64 known words and 3/32 generated unfamiliar words matched
exactly after English-stress projection, compared with 12/64 and 3/32 for the
earlier English-phone candidate. Ignoring accent markers, the respective
counts were 29/64 and 6/32 versus 17/64 and 3/32. The same counts occurred in
the standalone, の and を contexts. This small, non-frequency-weighted test
uses separately built OpenEVV and injected annotations; it is not an acoustic
or production integration test. The e2k weights are not part of this project;
their source and redistribution terms are discussed in
`README_japanese_general_word.md`.

## Human-reviewed source experiment

The separate VOICEVOX/JMdict-source model and input provenance are documented
in `data/japanese_latin_curated/README.md`. This model learns general letter
contexts; exact source words are not installed as word overrides. The JMdict
project's Japanese entry was reviewed for loanword status, but its selected
English gloss is not guaranteed to be the original English spelling. The
independent JTCA comparison supplies one editorial style, not an exhaustive
list of valid forms. Both compare written Katakana, not Japanese audio or
pitch. For example, the Japanese Agency for Cultural Affairs recognizes
conventional variants in loanword spelling, including omitted final length
marks: <https://www.bunka.go.jp/kokugo_nihongo/sisaku/joho/joho/kijun/naikaku/gairai/honbun06.html>.

`tools/audit_independent_curated_kana.py` compared the previous VOICEVOX model
with the combined model plus optional final-vowel and final-stop hypotheses.
All 1,979 JMdict-derived comparison spellings were withheld from both models'
training, although the CMU pronunciation index can contain the English
words. The exact written-form matches rose from 911 to 973: 124 words gained
an exact match and 62 lost one. In the 127-word held JTCA comparison, matches
changed from 69 to 68: seven gained and eight lost. Thirteen of 104 held words
shared by the two lists had no identical spelling between those lists. A
missing exact match does not prove that a reading is invalid, and a match
does not validate the pronunciation or accent. The samples are not weighted
by frequency and include specialist terms and names.

`rjp_independent_kana_word_with_stop_consensus` tests a narrow general rule:
use the second source prediction when the two generated model readings match
except for ッ before a final ク, プ or ト, subject to the documented vowel
guard. In the same held comparisons, it changed one exact match in each list
from a miss to a hit and lost none; those hits are the same word appearing
in both lists, not independent evidence. The decision was development-
informed, so these results do not prove the rule generally safe. An optional
token bridge preserves source byte boundaries and leaves surrounding Japanese
tokens untouched. Tests cover 10,000 unfamiliar ASCII spellings, selected
mixed sentences, the agreed `Windows`/`window` canonical forms and `he`,
buffer sizes and memory sanitizers. These checks do not prove pronunciation.
The combined model, consensus and bridge remain research-only and are not
selected by the active frontend; license conditions for distributing the
combined source data/model remain to be resolved.

A separate OpenEVV phoneme comparison, reproducible with
`tools/audit_independent_curated_openevv.py`, used 128 held VOICEVOX-source
English words and 64 generated spellings absent from both Kana sources and
the CMU index. Ignoring accent markers, the combined-source stop-consensus
candidate changed matches against the VOICEVOX-source final-vowel candidate
from 44 to 45 of the 128 held words: two gained and one lost a match. The
accent-mark-inclusive diagnostic counts were 31 and 33. For the 64 unfamiliar
spellings both had 11 matches without accent markers; the combined candidate
had 168 versus 160 phoneme-unit edit errors. The same counts were observed
standalone and adjacent to の and を. Thirty-six fresh-process
checks of the reused probe passed for selected words and contexts. These
small, non-frequency-weighted samples measure agreement with OpenEVV, not
whether another reading is accepted Japanese. Kana readings were injected as
phoneme annotations for the comparison, not played through an integrated
frontend; 121/128 held words and 61/64 unfamiliar words had projectable
accent hypotheses, and the rest used their unannotated Kana readings.

OpenEVV may apply phrase-wide pitch decline to Japanese as well. That audible
contour is not a target for this work: Japanese speech should keep ReLoq's
existing accepted contour. The phoneme callback used above does not capture
the F0 curve. Its `.0`, `.1` and `.2` markers are annotation data, not a
measurement of the resulting pitch, and agreement on them does not establish
the correct Japanese pitch accent. The `without_accent` and paired
`gained_without_accent`/`lost_without_accent` results are the separate
segmental comparison; they too say nothing about audible F0 or whether a
different Japanese pronunciation is acceptable.

In ReLoq's ECI language-run scope, Japanese and both Chinese variants force
the adjustable declination limit to 100, which means no additional percentage
cap is applied. This leaves the underlying language's contour in place; it
does not assert that every natural F0 fall is removed. The production
`nvda/test_eci_declination_cjk.py` regression test checks the setting across
Japanese/Chinese speech and inline switches to English. The independent Kana
experiments do not change this policy.

On the current Linux x64 production core, the CJK declination test passed all
228 checks, including different output rates, gender settings, mixed Japanese/Latin
text and language switches. It compares settings within the same build; it
does not prove an absolute F0 contour against an external recording. The
production Japanese Latin test also passed 31 checks. A separate phoneme-only
comparison of the production core with the pinned OpenEVV probe found the
same `he` output, while `Windows`/`windows` share ReLoq's canonical form and
the pinned OpenEVV's lowercase form has the extra vowel. These checks do not
measure F0 or replace a listening test.

A separate exploratory phone-context model, trained from the independently
documented English and VOICEVOX sources, also matched some held JMdict-derived
written forms that both letter-context models missed. It missed many others
that the letter models matched. A small source-trained selector showed some
potential but also made incorrect switches; the study is not evidence that
the phone model can safely replace either candidate. No phone selector or
additional model is included in the frontend.

In a further local prototype, the 3:1 source weighting was retained, but a
winning context was required to have two actual observations instead of
allowing a single weighted observation to satisfy the repetition threshold.
That reduced the rule count from 622,871 to 552,367. In the same held source
lists the direct Python predictions changed from 65 to 67 exact JTCA written
forms, but from 968 to 954 exact JMdict-derived forms. These prototype scores
do not include the C candidate's fallback or final-vowel refinements, so they
are not directly comparable to the counts above. This is a tradeoff on two
limited, development-observed samples, not evidence that the stricter rule
improves pronunciation; it has not replaced the checked-in model generator.
