# Japanese independence: inventory and next work

## Accepted reference and scope

The user accepted the Japanese pronunciation in the `2.4.1-dev82` NVDA
test. The corresponding source tree is commit
`3ba54930cf769cd23c317d01cfbd116ea7722db6`; its Windows core was tested
through the public ECI interface. This is a behavioral reference for future
work, not a source of copied pronunciation tables. The user asks for
OpenEVV-like pronunciation **of Latin text**, including the accepted
`window`/`windows` treatment. Ordinary Japanese and particles should keep the
accepted ReLoq/Eloquence-style speech, including when mixed with Latin. The
present Japanese implementation includes both Eloquence-derived language
rules and an OpenEVV/ViaVoice-derived romanizer, so the accepted reference is
not proof that every Japanese utterance matches original Eloquence exactly.
Finite comparisons cannot establish universal identity or licensing of the
whole distribution.

## Source review and provenance

OpenEVV's code was inspected to understand the high-level processing stages
and to design behavioral comparisons, as requested by the user. This is
source-informed work, not a blind clean-room process. OpenEVV's own `NOTICE`
distinguishes its MIT-licensed code from original-derived Japanese dictionaries,
substitution tables and language data that its MIT grant does not cover.
Neither those tables nor their transcriptions are used as replacement inputs.
New rules must have a documented independent origin, and rewriting or
regenerating protected data alone does not establish independence. Whether a
particular implementation and complete distribution meet issue 81 needs a
separate provenance and rights assessment; behavioral parity is not legal
clearance.

## Narrow independent Latin spelling rules

The active Latin path previously supported short lowercase consonant-vowel
sequences with `b`, `k`, `m`, `n`, `p` and `r` before `a`, `i` or `o`.
The independently authored extension also handles `s`, `d`, `t` and `z`
before `a` or `o`, and `si` as Japanese `shi`, following the BSD-licensed
romaji mappings documented in `data/japanese_romaji/README.md`. It preserves
the established first-mora accent for this deliberately limited pattern.
Other vowels, initial `no`, ambiguous consonant combinations, protected
dictionary entries, neighboring Latin and explicit controls retain the
established path. Known words can now use a more narrowly guarded subset as
described below. For the newly added consonants, a known English or
custom word at the start of a longer token also retains the old path because
the old analyzer can recognize such a prefix separately. This is a partial
replacement, not a general Latin or Japanese frontend.

`tools/audit_japanese_orthographic_patterns.py` generates synthetic inputs
from the independently described pattern, pinned CMU spellings and the BSD
custom word list. It uses separately built reference cores only for
comparisons, without feeding their output or tables into generated runtime
data. `tests/test_japanese_orthographic_integration.py` exercises the actual
frontend against the accepted core, including pure Japanese, particles,
mixed text, selected audio, source indices, pitch and caller dictionaries.
On Linux x64, 4,000 independently generated inputs in three contexts gave
12,000 equal phoneme comparisons; 24 pure Japanese sentences and other fixed
inputs were checked with tags both enabled and disabled, and 198 selected PCM
comparisons at three sample rates were equal. This is a finite regression
sample, not proof for every input, setting, platform or original Eloquence.

## Short-u spelling extension

`tools/audit_japanese_orthographic_u.py` investigates a conservative rule
for lowercase CV sequences containing `u`. It considers `b`, `k`,
`m`, `n`, `p` and `r`, keeps `u` except for a short-u hypothesis before `p`,
and refuses `u` immediately before `b` or `n` pending separate analysis.
Known English or custom words, known prefixes and a leading `no` are excluded
from the runtime path and default synthetic sample. The separate `--known`
audit deliberately includes eligible known spellings for comparison. This is
a general behavioral hypothesis informed by
source review and independently generated input, not a copied table. It is
now enabled for the guarded pattern in the active frontend. It makes no claim
about all English spelling or Japanese loanword accents. Other cases still use
the previous frontend, including `u` next to newly supported consonants,
`u` immediately before `b` or `n` in multi-unit sequences, known words and
protected contexts. The separately studied short vowel-plus-n pattern below
has its own bounded handling of `u`.

On 6,000 seeded unfamiliar strings in three contexts, the candidate's
phoneme groups matched the separately built post-kana-conversion ReLoq
development core in all 18,000 comparisons. A separate OpenEVV probe at
revision `7ffd7549e985a46ac1dcb0264c95b9111cbde304` matched all 128 seeded
strings in each of the same three contexts, with annotation-mode equivalence
for the ordinary inputs checked separately. These are small, synthetic
phoneme samples; they do not prove equal audio, cover all contexts or change
the target for native Japanese.

Against a separately built copy of the user's previously accepted core,
the integrated candidate passed 24,000 phoneme comparisons of independently
generated consonant and `u` patterns, 288 selected complete PCM comparisons,
and checks for pure Japanese, known words, indices, pitch and caller
dictionaries. These tests passed on Windows x64 and Linux x64 and ARM64;
the Android ARM64 core compiled, but was not tested on a device. A separate
broader Linux corpus gave 2,665 equal phoneme comparisons and 450 equal PCM
comparisons. The finite C spelling space was also compared with the audited
Python candidate for 235,049 short spellings. In one Linux x64 in-memory
runtime trace, a selected eligible `u` input reached the replacement path
alone and next to both particles, while a known word, a refused pattern and
a Japanese-only sentence did not. The trace is a narrow path check, not an
estimate of coverage or a license clearance.

An independent audit of the pinned CMU spelling corpus found 22 known words
matching this narrow pattern after the prefix and custom-dictionary guards.
The proposed pattern matched the accepted ReLoq core for 21 in each of the
three contexts; `manu` differed because the established reading has a
palatalized sound. This is a regression example, not a word-specific runtime
exception. It is why the implementation retains the full known-word guard
until general contextual English handling is ready. Reproduce the aggregate
with `tools/audit_japanese_orthographic_u.py --known` and a separately built
reference core. A separately built OpenEVV probe also scored 21 of 22 in each
context; that aggregate alone does not establish which spelling differed.

## Broader Latin spelling study and nasal path

The requested reference for Latin remains OpenEVV, while pure Japanese keeps
the previously accepted ReLoq/Eloquence-style output. The `u` rule above is
only a narrow spelling rule for some unfamiliar Latin input: for example,
the hypothetical `kamupaki` is proposed as `kamapaki` in that pattern. It is
not a rule for Japanese `う` or for every written English `u`.

A broader comparison used the independently compiled CMUdict/NEologd/NAIST and
nvdajp candidate index. Of 5,287 source keys with aligned candidates, 1,681
had one supported CMU-only candidate that agreed with one projected candidate.
On two separate deterministic samples of 600 keys from that cohort, only
305 and 323 respectively matched the previously accepted core exactly; 359
and 387 matched after ignoring accent marks. The cohorts are not frequency
weighted, unsupported source alternatives are ignored, and phoneme groups do
not establish audible equivalence. This rules out simply enabling the general
source-candidate path. `tools/audit_japanese_latin_consensus.py` reproduces
the aggregate without turning reference output into production data.

The next separately authored candidate handles a restricted sequence of
Latin consonant-vowel units with a nasal `n`, following independently sourced
romaji conventions. Unlike the earlier narrow paths, it can also handle
known Latin words such as `panda` when general context and dictionary guards
permit it. It excludes uppercase, explicit spelling, adjacent Latin text,
user-dictionary entries, known prefixes or internal subwords, as well as
uncertain multi-unit `s`, `nn` and `or` contexts. The nasal path uses no
individual-word exception. Everything outside the guarded pattern retains the
previous frontend, so this is not a complete replacement for the older Latin
tables. Japanese characters themselves are not rewritten.

In the initial broader study, 10,000 seeded unfamiliar strings and 141
independent CMUdict/NEologd/NAIST spellings produced identical phoneme groups
to the previously accepted core in each of three contexts. A separately built
OpenEVV probe matched 128 synthetic inputs in each context and 140 of the
141 known spellings in each context. Diagnostic comparison found that
lowercase `koran` has a longer first `o` in that OpenEVV probe than in the
accepted core. This discrepancy predated the new code; the general `or`
guard keeps it on the old path while that class is investigated, rather than
installing a word-specific patch or claiming full OpenEVV compatibility.
That initial eligible source cohort has 127 keys because it also protects
known internal subwords and `or` contexts. These finite phoneme comparisons
are neither proof for every input nor legal clearance.

On the guarded implementation, the separate OpenEVV probe matched all 127
source-cohort spellings and 128 independently generated spellings in each of
the three contexts (alone, before `の`, and before `を`), including accent
marks. These are source-selected spelling keys, not all known words or a
frequency-weighted measure of coverage. The current ReLoq core also matched
the accepted core for 12,000 synthetic and 381 source-cohort phoneme checks,
255 selected PCM comparisons, and the sampled Japanese, indices, pitch and
caller dictionaries on Linux x64 and ARM64 and on Windows x64. The broader
accepted-core corpus also matched for 2,665 phoneme and 450 selected PCM
comparisons on both Linux architectures; Windows separately passed its CJK
source-index checks. The Android ARM64 core compiled without a device test.
All three desktop integration runs compared `he`, window-family spellings,
spelling controls and protected dictionaries as well. A one-process runtime
trace confirmed that
the real input `panda` reached the new path, while Japanese-only input,
uppercase, protected infixes and the excluded `or` class did not. This trace
checks a few routes only and does not estimate overall coverage.

The broad independent candidate proposal was also compared directly with
OpenEVV. In two small, separate samples of 32 source-agreement keys, only 21
and 18 matched including accent in each context. Therefore that proposal
remains an experiment and is not selected by the runtime. In a separate
interleaved Linux x64 timing check on this host, the median candidate phoneme
analysis time did not increase for `panda`, a mixed Japanese sentence, or a
short repeated paragraph. This is not a measurement of full audio latency or
of the user's ARM Windows device.

## Broader spelling coverage and retained ambiguities

The regular CV path now admits known English words in the same source-defined
pattern when independent prefix, internal-word, user-dictionary and context
guards permit it. Known words containing `u`, `or`, `ato` or `oda` retain the
previous path because those vowel contexts need separate analysis. This is a
class-level guard rather than a list of special words. The prior unrestricted
known-CV study covered 247 CMU spellings; 245 matched OpenEVV exactly in each
of three contexts. The two differences were already present in the accepted
ReLoq core: OpenEVV's Latin readings of `potato` and `soda` use different
vowel sounds. The general guards exclude both and seven further source keys;
they do not yet correct those older discrepancies.

The nasal candidate now also permits an `i` before a nasal, including the
common English spelling pattern `ind` as two morae. It additionally handles a
guarded set of short vowel-plus-final-n spellings, using documented romaji and
loanword mappings. The short `o`-plus-n class is entirely excluded: the
direct OpenEVV study found existing differences for `mon` and `son`, including
an abbreviation expansion. Ambiguous consonants and unsupported contexts
remain on the old path. A seeded independent sample of 10,000 unfamiliar
nasal-i strings and 41 independently sourced spellings matched the previously
accepted core in each of the three contexts. In the initial direct OpenEVV
check, 128 such synthetic inputs and those 41 spellings also matched in all
three contexts. Before the short-o guard, 55 of 57 short patterns matched in
each context; the general guard excludes all 14 short-o patterns rather than
installing the two observed differences as word-specific exceptions.

`tools/audit_japanese_latin_coverage.py` reproduces the source-defined guarded
cohorts and the comparisons; the current source cohort contains 238 known CV
spellings, 41 longer nasal-i spellings, and 43 short nasal spellings. Counts
are neither usage-frequency estimates nor proof of universal audio parity.
In the guarded direct OpenEVV test, all of those spellings and 128 independently
generated nasal-i strings matched the candidate phonemes, including accent,
in each of the three tested contexts. Annotation mode was checked on the
ordinary inputs before comparing phonetic candidates.
`tools/audit_japanese_latin_or.py` separately investigates long and short
o+r hypotheses without selecting them for runtime. The optional
`tools/audit_japanese_cv_loanwords.py` evaluates source-provided loanword
readings with compatible syllable shapes; it remains a research experiment
and does not automatically override the spelling rules.

In that o+r study, OpenEVV agreed with the short-o hypothesis for 128 seeded
unfamiliar strings and seven of eight source spellings. The remaining known
spelling, `koran`, used the long-o hypothesis; the accepted ReLoq core used
short o for all eight. This small, non-frequency-weighted sample does not
identify a general contextual rule. Similarly, the separate source-loanword
study matched OpenEVV exactly for 94 of 110 unchanged-vowel candidates, zero
of nine long-vowel-only changes, and nine of 13 vowel-quality changes in each
context. The `potato` source reading belongs to the last group and matches
OpenEVV there, but blindly selecting the same source group would change other
words incorrectly. No isolated word patch or source-loanword selection was
added from these outcomes.

On Linux x64 and ARM64 and on Windows x64, the integrated candidate matched
the previous core on 12,966
source-cohort and seeded phoneme checks, 324 selected audio comparisons and
the tested Japanese, dictionaries, spelling controls, indices and pitch
changes. Earlier u/nasal suites and `he` also passed on those three desktop
targets. A broader 2,665-phoneme/450-PCM corpus passed on both Linux targets,
and the Windows CJK source-index tests passed. The Android ARM64 core compiled;
there was no Android device test. A one-process runtime trace
confirmed that `bikini`, `man` and `binda` reached the new paths, while a
caller dictionary, guarded words and Japanese-only input did not. A small
interleaved Linux x64 timing check on this host did not show a slowdown in
the sampled inputs; it is not a measurement of full audio latency or the
user's Windows-on-ARM machine.

## Inventory: work still required

* The active Japanese fallback in `dictsearch.c` uses English-to-romaji and
  romaji-to-kana substitutions inside `rom_tables_jajp.c`. The 61,254-byte
  `dictman_tables` is original-derived; its last 19,854 bytes contain those
  two substitution-table groups. Other portions contain function words,
  grammar/penalty and phrase vectors, number, reading and lookup data. Merely
  dropping the Latin word-bank blocks did not replace these rules.
* `dm_InitSupplementDictionary` still supplies the 10,000-byte
  `jajp_s_szSuppD0` and its 240-byte index; `ds_Do` consults this supplement
  at Latin input positions. The pinned source contains 58 records beginning
  with Latin, representing 56 distinct case-folded forms. An offline
  simulation of its index lookup finds all 56. This describes the source and
  simulated lookup; it is not proof of how often real utterances reach them.
  In a source-coverage audit, NEologd has a matching spelling for 45, NAIST
  for 17, CMUdict for 32, and the nvdajp custom dictionary for 7. These sets
  overlap; seven of the 56 match none of those four sources. Ten NEologd
  spellings have multiple distinct readings. A spelling match is not proof of
  equivalent pronunciation, accent or source rights for the whole engine.
* `rom_dict_jajp.c` retains original-derived Japanese lexical and kanji
  tables. `japanese_words.inc` adds about 2,043,248 bytes of packed Japanese
  word banks to the source build; its provenance and relationship to the
  original dictionary are not established by its current header. Treat that
  data as not cleared until its origin and generation are documented or it
  is replaced. Separating a bank into a new file does not establish that it
  is independently sourced.
* Japanese grammar, contextual phrase selection and prosody still use other
  legacy tables. `lang/jajp61` also contains generated C rules and constants
  from the existing provider; generating C from older rules is not an
  independent reimplementation. The US frontend and other languages must be
  assessed separately for issue 81. A clean Japanese text frontend alone
  would not establish independence of the complete synthesizer.

The `dictsearch.c` comment saying that Latin words use independent
English-to-kana rules is not a complete description of the current path: the
supplement and fallback described above are still reachable.

## Completed independent conversion

The hiragana-to-katakana conversion used for Japanese user-dictionary readings
now maps Unicode character identities through the existing Unicode-published
JIS X 0208 data. Historical wi/we follow the accepted modern vowel readings;
small wa remains unchanged to preserve the established behavior and avoid the
former hang. A trailing incomplete lead byte is handled without reading past
the terminator. The old 492-byte table was physically removed from the source
and from the tested core. `tests/check_legacy_japanese_kana_absent.py` checks
for that exact block, with the accepted previous core as a positive control;
this cannot detect transformed copies or unrelated original-derived data.

`tests/test_japanese_kana_conversion.c` compares all 65,536 two-byte input
combinations with Unicode/JIS-based expectations, and tests mixed and
in-place input. Those comparisons were run against the accepted previous
implementation before removal. A separate minimal-buffer check was added
for a trailing incomplete lead byte and passed with address/undefined-behavior
sanitizers on the new implementation. This is one small, genuinely removed block;
it does not replace the Japanese dictionaries or fulfill issue 81 by itself.

## Width normalization and release 2.4.2 regression gate

The new behavioral reference is the published ReLoq 2.4.2 source tag
(`e044d54aa0b45bdbc3fc3ae6ac69f3d03171d65e`). The earlier accepted
research branch diverged from that tag, so comparisons now distinguish a
new change from a difference already present in the branch parent. A
difference from 2.4.2 is not automatically considered acceptable.

The input analyzer, user-dictionary conversion and codeset converter now
share width normalization based on Unicode character identities and the
existing independently sourced JIS X 0208 mapping. The old 342-byte
width/voicing section of the original-derived Yomi data is zeroed in place
to keep unrelated legacy offsets unchanged. The separate 63-entry
Shift-JIS halfwidth mapping in `codeconv.c` was removed. Normalization uses
Unicode's compatibility forms and voicing composition, with documented
input-interface aliases for the old quote, yen, macron and hyphen choices.
In the analyzer-specific path, halfwidth voiced u retains the previous
nonstandard mapping instead of silently changing speech; the codeset
converter uses standard VU. This compatibility choice is deliberately
separate from the general Unicode rules.

Local standalone tests passed 256 ASCII values and 65,536 halfwidth/mark
pairs against Python's Unicode NFKC and Shift-JIS mapping, 95 ASCII, 63
kana and 126 voiced-analyzer comparisons against the byte slice identical
to the 2.4.2 source, and 32,256 codeset cursor cases. The original slice
is used only as a regression oracle, not to supply runtime rules. The
new focused Linux x64 workflow checks actual builds of the release,
branch parent and candidate, including mixed Latin/Japanese, particles,
halfwidth kana, PCM, index callbacks, and pitch-decline exclusion. Its
results are separate from the local primitive tests. This work still
uses the legacy reading data for unrelated analysis and does not replace
the general English-to-romaji rules or establish unrestricted redistribution.

## Acceptance corpus and audit tools

`tools/compare_japanese_accepted_corpus.py` deterministically samples fixed
examples, CMUdict English words, NEologd Latin spellings, Shift-JIS-representable
NAIST-JDIC Japanese words, and synthetic unfamiliar strings. It compares each
alone, with の, with を, in a Japanese sentence and adjacent to Latin text.
It records phoneme groups and selected complete PCM at 11.025, 16 and 48 kHz,
the source hashes, seed and both core hashes. The accepted core is supplied
separately, and no reference output or legacy word-bank content selects or
generates the candidate data. Existing ECI tests separately exercise indices,
caller dictionaries, explicit spelling and the requested Windows forms.

For the conversion change, 128 sampled words per source plus fixed cases
gave 2,665 equal phoneme comparisons and 450 equal PCM comparisons against
the accepted Linux x64 build. As a negative control, an earlier broad kana
experiment differed in 566 of 745 selected phoneme comparisons. These are
selected samples, not population estimates or a substitute for listening to
materially changed speech.

`tools/audit_japanese_supplement_provenance.py` reports only aggregate counts
against pinned public sources. It reads a pinned legacy source snapshot solely
for provenance and lookup simulation; it never emits old entries and is not a
generator input for production. The old snapshot remains subject to its own
provenance and distribution terms.

## Independent Japanese lexicon prototype

`tools/generate_independent_japanese_lexicon.py` compiles the pinned
NAIST-JDIC CSV without looking at the old Japanese dictionary or any speech
output. All 486,757 rows and all 14 fields after the surface spelling are
retained, including pronunciation, accent, part of speech, inflection and
connection identifiers. Competing entries are not collapsed to one reading.
The generated experimental index contains 400,185 exact UTF-8 surface keys;
60,970 have multiple source rows, with up to 18 rows for a surface.

`experiments/independent_japanese_lexicon.c` is a portable, immutable C reader
for that index. It checks lengths, offsets, key order and record strings before
lookup; the caller owns the buffer. It does not normalize or select a reading,
and it is not linked into the normal speech engine. The file embeds the input
snapshot's digest as provenance metadata; that metadata alone is not an
authentication mechanism for arbitrary files. The reproducible local build is
41,408,873 bytes uncompressed, or approximately 5.2 MiB with xz -6. These
figures are for the prototype, not the eventual package or memory budget.

`tests/test_independent_japanese_lexicon.py` checks deterministic generation,
multiple candidates, exact lookup and corrupt files. It also checked that all
486,757 rows of the pinned source can be retrieved intact from the compiled
index. `tests/test_independent_japanese_lexicon_c.c` exercises truncated and
single-byte-corrupted buffers; the standalone check passed under address and
undefined-behavior sanitizers locally. On the development host, validating the
full index took approximately 0.16 seconds; this is not a measurement on the
user's device or a measurement of speech startup.

The dictionary itself does not produce Japanese speech. Source compatibility
does not imply matching OpenEVV's pronunciation.

## Independent sentence-analysis prototype

`experiments/independent_japanese_analyzer.c` combines this lexical index with
independently compiled data from the same NAIST-JDIC snapshot: a 1,377 by
1,377 connection-cost matrix and the `char.def` and `unk.def` character and
unknown-word definitions. `independent_japanese_lattice.c` independently
searches for the least-cost complete path, rather than deciding each word in
isolation. It keeps the selected dictionary record, including the source's
pronunciation, pitch-accent and connection fields. The UTF-8 input is checked
and token positions refer to the unchanged source bytes, including whitespace.
Unknown tokens retain their original spelling and case and have no generated
pronunciation. In particular, this does not yet pronounce Latin text, choose
accent phrases or control the synthesizer. Nothing in this prototype is linked
to the active Japanese frontend.

The matrix generator checks the pinned source SHA-256
`b8ff0c65c1024680ebf81b820d789435c64b039d077666e67b34093f041eb36a`.
The separate generated matrix is 3,792,318 bytes and its 1,896,129 costs
were compared byte-for-byte with a separately compiled MeCab matrix. All
63,487 tested valid BMP character classifications and 40 unknown-word records
were also checked against the separate reference data. Character values above
the BMP use the source's default category. The workflow retains attribution
for both the source data and the separately built MeCab comparison tool;
MeCab is not a ReLoq dependency.

For 5,551 fixed and seeded generated Japanese/Latin input sentences, including
5,000 synthetic sentences sampling words from the pinned dictionary, the
experimental analyzer selected exactly the same surface spans, dictionary
features, word costs and complete path costs as the separate MeCab executable
built using the same pinned NAIST sources. These tests include `Windows`,
`windows`, `Window`, `window`, `NVDA`, `he`, the particles `の` and `を`,
whitespace, long unknown Latin sequences and supplementary Unicode. An
additional 5,000 random small candidate graphs were compared with exhaustive
path search, and 4,000 generated text inputs passed the native analyzer under
address/undefined-behavior sanitizers locally. Passing these tests verifies
selected analysis behavior, not pronunciation, OpenEVV equivalence, or the
correctness of every sentence. MeCab is used solely as an evaluation oracle,
not as an input to generate the independent data.

The prototype currently caps text at 8,192 bytes and candidates at one million.
These are research safeguards, not proposed production API limits. Its 41 MB
uncompressed lexicon and separate matrix, startup validation, ambiguous paths,
user-dictionary priority and device-level latency need production design and
measurement. Japanese pitch-accent phrasing and mapping readings into the
existing speech engine, independent Latin pronunciation and acronyms, number
reading, ECI indices and mixed-language timing remain to be implemented and
checked against the accepted build before any switch. The source's reading for
`を` is a dictionary label, not a claim about the sound produced by ReLoq.

## Independent Latin candidate experiment

`tools/generate_independent_japanese_latin.py` combines four independently
attributed inputs already used by the project: CMUdict, the NEologd seed,
NAIST-JDIC and the nvdajp custom dictionary. Exact pinned hashes are checked
before use; root `NOTICE` and `data/japanese_latin_neologd/README.md` retain
the corresponding notices and origins. This generation reads neither the
legacy Japanese supplement nor any output from a reference synthesizer.
It retains English ARPAbet pronunciation/stress alternatives, Japanese
readings, accent metadata where supplied, original spelling, source IDs,
costs and complete source records. NEologd and NAIST connection IDs belong to
different dictionaries and are **not** interchangeable. They are provenance,
not edge costs in the NAIST matrix.

The compiled research index has 143,146 keys and 214,846 candidate records.
Its 6,195 `aligned_cmu_neologd` records are additional alternatives, produced
by the project's independently written mora/stress-alignment experiment from
combinations of source readings and CMUdict pronunciations. Unsupported kana
and excessively ambiguous combinations are left unresolved rather than
guessed. It also retains the two separately derived canonical `window` and
`windows` forms, alongside any other candidates. The latter are not selected
by reference-output matching. The index is 33,505,985 bytes uncompressed or
about 4.1 MiB with xz -6 on the development host; these are research figures,
not a production package or memory commitment.

`experiments/independent_japanese_latin.c` looks up candidates for an ASCII
Latin token without changing the source text. Lookup is ASCII-case-insensitive,
but casing is separately reported to future context and spelling decisions.
The source's fullwidth Latin spellings are indexed under their ASCII keys while
the original spellings remain attached to each row. This is not a fullwidth,
accented-letter, apostrophe or hyphen input solution. Unknown words can expose
an independently sourced romaji alternative when valid; nothing here selects
that alternative or automatically spells an unknown word. The API can consume
token offsets from the experimental sentence analyzer. It is not integrated
into normal speech, and user dictionary precedence, acronyms, numbers, timing,
and language transitions are still to be implemented for production.

The native reader was checked with 3,500 independently sampled original
source rows and 10,000 generated inputs under address/undefined-behavior
sanitizers. Mixed Japanese/Latin tests preserve the source spans and the
particles `の` and `を`. Against the separately supplied Japanese core,
36 chosen phoneme comparisons for case variants of `he`, `window` and
`windows`, alone and next to particles, matched the relevant unselected
source-derived and English-only phone candidates. This is a finite
phoneme-level check, not an audible test or proof of general equivalence.

The exploratory `tools/audit_independent_latin_candidates.py` tries each
supported source candidate in the old Japanese engine and compares its ECI
phoneme output with the original Latin input. On 128 seeded NEologd spellings
selected independently of the engine, plain source candidates matched exactly
for 13, and the union of plain and aligned candidates matched for 16; this was
the same count for the selected isolated, `の` and `を` contexts. Ignoring
accent marks raised the plain-candidate count to 45. The audit is an optimistic
best-candidate check, not a selection algorithm, frequency estimate, audio test,
or proof of native Japanese accent. In the tested mixed contexts, the direct
Kana reading for `he` retained the sounds but differed in the accent marker;
the independently projected candidate matched. Conversely, the generalized
projection of `windows` retains an extra mora, while the independent canonical
family candidate preserves the accepted form. These results rule out enabling
the generic candidate path wholesale; they do not justify adding isolated
reference-derived dictionary corrections.

For words with CMUdict pronunciations but no source Japanese reading,
`experiments/independent_japanese_arpabet.c` also generates an English-only
candidate on demand. Its separately authored Python counterpart in
`tools/independent_latin_mora.py` provides a portable comparison. The
conservative phonotactic approximation inserts vowels in consonant
clusters and uses source stress, without consulting the reference engine.
For background, the [Phonetic Society of Japan's description of loanword
epenthesis](https://www.jstage.jst.go.jp/article/onseikenkyu/19/1/19_KJ00010049463/_pdf)
describes the usual vowel choices, while a [loanword accent corpus
study](https://www.cambridge.org/core/journals/phonology/article/probabilistic-model-of-loanword-accentuation-in-japanese/5D36CF24987326E35054BE795B99F3D0)
shows why English stress alone does not determine Japanese pitch accent.
Neither helper is connected to the speech engine. The C path accepts bounded
ASCII ARPAbet input and deliberately refuses unsupported sounds or unclear
primary stress. Its results were compared with the Python specification for
all 125,834 eligible CMUdict variants: 82,299 produced a candidate in both,
and the rest were rejected in both. Agreement verifies the port, not
pronunciation quality. On 128 seeded CMUdict spellings, it produced candidates for 84 and at
least one matched the development core's phoneme groups exactly for 11, or 16
after ignoring accent marks; all candidate families combined matched for 14.
Most differences in this sample therefore remain even when accent marks are
disregarded. These are diagnostic
counts over synthetic samples, not frequency-weighted estimates. `he` and the
accepted `window`/`windows` forms happen to match, but many ordinary words do
not. A contextual, independently implemented general path remains necessary.

The development comparison used the post-kana-conversion source based on the
accepted `dev82` tree; the CI phoneme test separately builds `dev82` itself.
The source is still under active development and exact release compatibility
requires wider comparisons, user listening tests after integration, and
independent handling of out-of-dictionary words.

## Order of the substantive replacement

1. Keep the accepted `dev82` reference, user-dictionary priority and the
   differential corpus. Add tests for source indices, punctuation, casing,
   mixed-language phrasing and real platform builds before switching paths.
2. Extend the independent Latin-word candidate path for the Japanese
   sentence analyzer into contextual selection and pronunciation. Use independently sourced word readings,
   English phoneme/stress data and documented romaji rules, retaining variants
   rather than deciding purely by spelling. Handle unknown words and acronyms;
   do not reactivate the prior blanket kana rewrite. Preserve particle joins
   and phrase boundaries, and use the accepted build only as an output
   oracle. Replace the residual Latin supplement and both original-derived
   substitution rule groups only after the general path has demonstrated
   coverage and behavioral compatibility. Keep fallback explicitly marked
   until then.
3. Replace Japanese lexical lookup, morphology, function words, numbers and
   contextual accent/phrase selection with documented sources and separately
   authored algorithms. The pinned BSD-licensed NAIST-JDIC snapshot is a
   possible starting point: its 486,757 rows contain 400,185 distinct written
   forms and 25,805 forms with more than one distinct pronunciation/accent
   pair. Those alternatives and connection information must survive lookup;
   choosing the first reading or replacing each word with kana is not enough.
   A dictionary alone does not reproduce the accepted phrasing or voice.
4. Independently address the Japanese language's timing, intonation and
   acoustic-target rules, then the remaining US/other language providers and
   shared voice data. Maintain an itemized provenance inventory and compare
   control spans, PCM, responsiveness and platform behavior. Recheck release
   notices and all shipped platforms before describing the whole project as
   freely redistributable.
