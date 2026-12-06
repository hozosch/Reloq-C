# Provenance inventory and replacement work

ReLoq C aims to become an implementation whose code and data can be used,
modified and redistributed under established free-software terms. The
current project is **not yet known to meet that goal as a whole**. ReLoq's
own code is offered under GPL-3.0-or-later; that grant does not license
third-party material. This document records the first audit findings, not a
complete inventory or a legal determination.

The current release does not require the original DLL/SYN modules at runtime.
That fact alone does not establish independent authorship of the compiled
rules or data.

## First findings

The source references below describe the tree at the 2.3.2 release. Source
presence, build inclusion and actual binary contents are separate questions.
Compiling an object does not prove every part survives linking, and a table
missing from one binary does not prove that the entire package is independent.

| Component | Evidence and present status |
| --- | --- |
| English and German language provider | [`README-ReLoq.md`](../vendor/openevv61/README-ReLoq.md) describes the 6.1 rules as transcribed from Apple modules and the C port as partly generated. [`Makefile.native`](../vendor/openevv61/Makefile.native) includes both language directories in the provider build. Other languages and their data need the same file-by-file audit. |
| Japanese romanizer tables | [`rom_tables_jajp.c`](../vendor/openevv61/rom/jajp/rom_tables_jajp.c) describes the tables as lifted byte-for-byte from IBM objects. Its complete 61,254-byte `dictman_tables` array was found byte-for-byte in the release packages listed below. Other Japanese data and code still require separate review. |
| XML scanner tables | [`eci_xmltok_tables.c`](../vendor/openevv61/src/eci/ssml/eci_xmltok_tables.c) is identified in the [vendor notice](../vendor/openevv61/NOTICE) as lifted from an IBM object. The file is in the source tree and is selected by the provider's source wildcard. Its presence in each final binary has not been established. |
| Klatt tables | [`klatt_tables.c`](../vendor/openevv61/src/klatt/klatt_tables.c) is identified in the vendor notice as lifted from an IBM object. The provider's default `PARAMETERS_ONLY=1` build explicitly excludes it; other build configurations still need review. |
| Community dictionaries | [`data/community/LICENSE.md`](../data/community/LICENSE.md) and its manifest declare CC0 1.0. Their source and contribution history should still be documented and reviewed independently of the bundled provider. |
| ReLoq engine, adapters and test material | ReLoq-authored work and other included data have different histories. Being outside `vendor/openevv61` is not, on its own, evidence that every file, generated table or test fixture has independent provenance. The acoustic and voice data, observed lexicons, generators and references need individual review. |

The vendor notice contains inherited upstream descriptions and later ReLoq
additions. Some historical paths or build descriptions need not describe the
current release; check the current files and build configuration as well.

## Binary check for the Japanese table

For 2.3.2, the entire `dictman_tables` byte array was compared with the native
libraries inside the release packages. The package hashes were compared with
the [2.3.2 release](https://github.com/hozosch/Reloq-C/releases/tag/v2.3.2)
and the release manifest. A match was found in:

- Linux x64 Speech Dispatcher archive and Linda add-on;
- Windows x64 NVDA add-on;
- Android arm64 and x86_64 APKs.

The table was also found in the x64 SAPI build payload. Its payload and core
hashes match the installer build metadata, but the SAPI installer itself was
not independently extracted for this check. These findings do not establish
the status of any other table, language, test, platform or release.

## Historical German word-to-phoneme experiment

There is an earlier, partial word-to-phoneme implementation in
[`reloq_german_g2p.c`](../src/reloq_german_g2p.c). On Linux, its existing unit
test builds and passes with the two source files below, without linking the
current OpenEVV provider:

```sh
cc -std=c11 -O2 -Wall -Wextra -ffunction-sections -fdata-sections -Iinclude \
  tests/test_reloq_german_g2p.c src/reloq_german_g2p.c \
  src/reloq_german_morphology.c -Wl,--gc-sections -o /tmp/reloq-german-g2p-probe
/tmp/reloq-german-g2p-probe
```

This is not the former German acoustic planner and is not being proposed as a
return to that earlier German synthesis path. It is not a complete alternate
synthesizer. Its source comments refer both to public-output observations and
to named internal functions of the original; one function is described as
formulated from `assign_ger_vowel_diaphons`. Its included data, history and
test expectations therefore need a provenance review before it can be treated
as a behavior-only implementation. A passing historical unit test does not
establish parity with the current language provider, its sound, or
redistribution status.

## Japanese replacement research

Japanese word readings, morphological analysis, accent and sentence prosody
are separate problems. A single-kanji reading list is useful, but a character
can have different readings depending on the word and context. A promising
candidate for further investigation is the
[libkuraji JTalk dictionary](https://github.com/nishimotz/libkuraji-jtalk-dic),
based on NAIST-JDIC and Japanese NVDA additions. The repository states BSD
3-Clause terms for its own additions and includes the underlying component
notices; the exact version and all included files must be checked before use.
This version does not contain the separate general English reading dictionary.

An initial Linux experiment built dictionary source commit
`1381f9d4bd58886b306922793b194974751253db` with MeCab commit
`61b90ba6e669dc2d7d533d4a80d206f3b31d52b1`. The analysis produced word
boundaries, readings, word classes and accent fields for sample texts. The
compiled dictionary occupied about 67.7 MB, or 14.9 MB in this experiment's
gzip-compressed tar archive. These are measurements of the experiment, not
predictions of final package size or runtime performance.

The raw MeCab result for both `雨が降ります` and `雪が降ります` selected
`オリ` for `降り` instead of the intended precipitation reading `フリ`. The
dictionary does contain both readings; in the experiment the analyzer selected
`オリ` in those examples as well as in `駅で降ります`, where that reading is
appropriate. This is a limitation of this experimental dictionary and analyzer
combination, not a test of the full Open JTalk or NVDA Japanese speech
frontend. Contextual disambiguation, numbers, Latin text, unknown words and
prosody all need further work and native-speaker review.

A second experiment passed that same analysis through the Open JTalk 1.11
pronunciation, number and accent-processing stages from commit
`462fc38e7520aa89e4d32b2611749208528c901e` of the
[r9y9/Open JTalk fork](https://github.com/r9y9/open_jtalk). The `オリ` reading
remained in the two precipitation examples. This was an isolated frontend
test using the libkuraji dictionary, not a complete Open JTalk audio build or
a test of any particular NVDA Japanese release.

For comparison, ReLoq 2.3.2's public phoneme output also reads the inflected
`降り` as `o.ri` in the same rain and snow examples, while `雨が降る` produces
`fu.ru`. The observations show a context/inflection problem in both paths;
they do not establish which replacement strategy will generalize best.

The current [`ic_ReadSentence`](../vendor/openevv61/rom/jajp/inputchar.c)
ends an internal analysis unit at some Japanese commas (`、`). The later
[`pc_WriteBGInfo`](../vendor/openevv61/rom/jajp/prosctrl.c) emits different
markers for final and non-final groups. This makes the boundary a useful
investigation point, but it does not by itself prove what a listener hears or
which stage produces an undesired final melody.

A separate probe of the released 2.3.2 Linux x64 library's phoneme output
found comma markers in four of six sample sentences whose input had no comma.
For `今日は天気がいいので公園へ行きます。`, the output places one after the
first phrase. Adding an explicit comma after `ので` moves the emitted comma to
that later position. Run
`python3 tools/observe_japanese_boundaries.py --library /path/to/libreloq_eci.so`
to repeat these observations. Adding `--audio-dir /path/to/new-directory`
creates controlled original/trial WAV pairs for examples without source
commas and verifies the unchanged phoneme roundtrip first. The probe does not
establish whether a contour sounds sentence-final.

In a user's Japanese Windows OneCore listening test, audible pauses occurred
at punctuation in the tested examples; compare further examples and
distinguish pauses from sentence-final melody before deciding which boundaries
or contours to change.

OneCore is a useful comparison, not a rule that human Japanese speech never
pauses without a written comma. In a small
[Japanese reading study](https://www.isca-archive.org/icslp_1998/fujisaki98b_icslp.pdf),
one native speaker read a 15-sentence story five times with punctuation removed
and still made pauses within sentences. Other
[read-speech research](https://www.isca-archive.org/icslp_1992/kaiki92_icslp.html)
observed variation by grammatical boundary. These findings do not establish
that any particular synthetic pause or duration is natural. Pitch-accent and
phrase cues can also be present without an audible silence; compare naturalness,
intelligibility and screen-reader responsiveness with Japanese listeners.
The [JSUT corpus](https://sites.google.com/site/shinnosuketakamichi/publication/jsut)
offers paired Japanese text and recordings from one native speaker as a possible
human reference, though one reader cannot represent all natural speech. Its
audio has separate terms and is not generally redistributable; check those terms
before use or sharing rather than assuming the text license applies to audio.

In a controlled offline trial, seven sample sentences were synthesized once
as text and again from their unmodified public phoneme output; the PCM was
byte-identical for each pair. Removing only the emitted comma in each of four
sentences whose input contained no comma shortened the audio by approximately
0.32–0.37 seconds. For one of those sentences, the original recording contained
an approximately 0.35-second low-energy interval where OneCore Ayumi had no
comparable internal interval. With an explicit comma in the same sentence,
both recordings contained a low-energy interval at a comparable position;
its precise alignment still needs a listening check. These are limited test
cases with different voices and default speaking rates, not a general boundary
algorithm or proof of a particular sentence-final contour. Source indices,
other punctuation, longer utterances and listening quality remain to be tested.

A further listening comparison keeps the existing speech samples on either
side and cuts only a run of zero-valued PCM, leaving about 80 ms of silent
core at three selected boundaries. This is audio editing for comparison, not
an implemented pause rule or a claim that 80 ms is universally natural.
Do not assume that merely replacing the dictionary also replaces the existing
language rules, romanizer tables or acoustic provider.

### Phrase prediction and Japanese boundaries

The public phrase-prediction setting already exists and defaults to off. A
proposal for Japanese is to keep the current additional phrase pauses when
it is on and avoid automatically introduced audible pauses when it is off,
while retaining explicitly written punctuation and requested pauses. This is
an experimental policy, not a claim that all Japanese speakers pause only at
punctuation or that ReLoq would otherwise match OneCore's prosody. Pitch
accents, non-silent phrase transitions, source positions and the treatment of
long text require separate verification. Because the setting defaults to off,
applying such a policy would change the default Japanese output.

The setting does not currently have that effect. In a Linux x64 experiment
using the released 2.3.2 library, all 13 probe inputs produced byte-identical
PCM and identical phoneme strings with prediction off and on. They included
explicit punctuation, two sentences, mixed Latin text and a repetitive
69-character stress case. In one two-sentence example containing a written
comma, the output contained both an extra internal comma and the source comma;
removing all commas, or only operating on texts with no comma at all, would
therefore be insufficient. Re-run the observation with
`python3 tools/observe_japanese_boundaries.py --library /path/to/libreloq_eci.so --compare-prediction`.
The output reports hashes, comma counts and index callbacks; it does not
judge their linguistic correctness.

That direct ECI probe also inserted one index at an interior Unicode character
boundary. In all 13 Japanese samples, the index callback arrived at the end
of the generated audio, with either prediction setting. Separate German and
English controls returned an interior callback for their tested inputs. This
is a limited native-API observation, not an NVDA end-user diagnosis, but it
must be investigated when comparing or changing the Japanese frontend. Equal
index callbacks between settings do not mean their positions are correct.

A compatibility change to the existing Japanese provider would not replace
its original-derived code or dictionary. The independent alternative needs a
separate text-analysis boundary: use appropriately licensed Japanese word and
accent data with a morphological analyzer, convert its output to ReLoq's
phonetic and prosodic representation, and develop a boundary policy that knows
whether a pause came from user text, an explicit control or prediction.
Numbers, Latin text, unknown words, per-request settings, source positions,
accent, timing, latency and all target platforms require their own tests. The
dictionary experiment above is only a starting point: MeCab is C++ internally
(with a C API), its footprint and platform builds need evaluation, and it
does not replace the original-derived acoustic scheduling on its own. A
distributable fully independent build also has to exclude or replace remaining
original-derived components in other languages and shared code.

## Working toward replacements

1. Inventory source components and the packages that actually contain them,
   recording the evidence, upstream origin, license claims and open questions.
   Include voice/acoustic data, dictionaries and build-time generators.
2. Choose a bounded component and specify its observable inputs and outputs.
   Develop and review a replacement independently or use appropriately
   licensed material with documented sources and license compatibility. A
   mechanical translation of original-derived rules or a copy of their tables
   would not resolve their provenance. Review the provenance and distribution
   rights of comparison fixtures as well as implementation data.
3. Keep the existing provider usable while alternatives are developed. Compare
   pronunciation, prosody, controls, latency and resource use across realistic
   inputs and platforms, with listening tests where needed. A replacement must
   be evaluated on its own evidence; a behavioral comparison does not by itself
   establish its legal status.
4. Track which components remain unresolved before describing any complete
   build as freely redistributable. Do not promise complete language coverage
   or exact sound until tested.

Performance is part of the evaluation: capture startup time, time to first
audio, sustained synthesis cost and memory on relevant devices before and
after a change. The dictionary-loading proposal in
[issue 83](https://github.com/hozosch/Reloq-C/issues/83) is a possible separate
performance improvement; applying it alone would not replace original-derived
rules or data.
