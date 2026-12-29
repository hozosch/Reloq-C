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

The removed 1,616-byte sequence is **also a subrange of each English action store**. The Linux x64 and Windows x64 dev26 images contained three complete occurrences. In the new source only the two English modules retain this sequence. The reference check verifies both overlaps. The scanner reports physical occurrences separately from distinct full arrays. Check a single-architecture image with `--max-character-copies 2` to catch a third copy. An optimizer may merge identical copies. The count alone cannot identify the corresponding module.

The [character tests](../tests/test_japanese_character_names.py) cover isolated, repeated, halfwidth and connected forms, literal command characters and source positions. A lone backquote now takes the same Japanese character-name path during a phoneme request as during synthesis. An empty normalized input no longer causes the reader to scan past its mark array.

### Japanese phrase lookahead in dev28

The [lookahead step](../vendor/openevv61/rom/jajp/txtanal.c) now starts each search with an empty list of continuations. A prefix can still be spoken when no following word is available. The [history test](../tests/test_japanese_incomplete_input.py) feeds `いンー`, `いー`, then `いーー` on one handle. The last request used to replay the nasal from the first request, even on 2.7.0. The test checks both phonemes and indexed audio. This change uses the existing record layout, dictionary search and phrase matching functions. Their provenance remains under review.

## What still needs work

The current Linux x64 build contains the following **selected complete byte sequences**. Each distinct sequence is counted once, even when multiple adapters share it.

| Input | Matches | Where to start |
| --- | ---: | --- |
| Lookup and action data | 44 | Review the individual sets in `vendor/openevv61/lang/*/delta_sets_*.c`, their keys, priorities, actions and callers. Replace a complete set from documented sources, then remove the obsolete entries. |
| Chinese lexical readings | 1 | Review `chinese_strings` in `rom/cjk/reloq_cjk_data.inc`. Test segmentation, alternatives, tones and both Mandarin locales when substituting a licensed lexicon. |
| Current Japanese spelling index | 10 | See the [Japanese audit](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81). Separate the origin of the readings from the inventory of spellings, ranking, accents and flags. |

The first 45 sequences are also listed in every image of the [2.7.0 inventory](issue81-release-270.json). The ten current Japanese banks have a different representation. Their generator still uses original-derived choices. A changed representation cannot resolve provenance.

These probes omit the transcribed language and acoustic rules, constants, initial state, record layouts, symbol tables, other dictionaries and smaller fragments. Review those separately. The report counts definitions in mixed `delta_rules_cNN_*.c` files per module as a navigation aid. These include wrappers and code already maintained by ReLoq. The count measures neither original authorship nor the number of replacements needed. A shared module can affect several dialects.

## How to verify a build

Use the source commit recorded by the package. From its root, after building the Linux core, run

```sh
python3 -B tools/audit_issue81_settings.py --check-source --max-character-copies 2 eci/libreloq_eci.so
python3 -B tests/test_eci_catalog.py --observe --library eci/libreloq_eci.so
python3 -B tools/audit_issue81_candidate.py eci/libreloq_eci.so > inventory.json
```

The first command rejects restored inputs or matches for any of the 14 complete modules, three distinct voice groups and 13 distinct phoneme groups. The group checks overlap the modules. The shipped code does not consume the fingerprints. For a positive control, run the same scanner with `--expect-present` on a 2.7.0 core, or use `--reference-source` with a separate checkout of the [pinned release](https://github.com/hozosch/Reloq-C/tree/d402d1693b382d42a275b49edc0364129a01d129). The second command loads the specified library, so use a trusted build.

The third command reads the files without executing them. It also accepts a Windows add-on, a Linux add-on or tarball, and an Android APK. For SAPI use the individual core DLLs. Each image has a SHA-256 digest and a list of matches. Look up a digest in `probes` to find the corresponding source paths and symbols. Use `--require-no-matches` to return a nonzero status while any tracked data remain. On dev27 that result is expected. The development workflow saves separate Linux and Windows reports. For previous releases see the [package inventory](ISSUE81-RELEASE-INVENTORY.md).

This scan looks for exact little-endian arrays of at least 64 bytes in the selected current sources. It cannot recognize all transformations, establish that a path runs, or certify permission when there are no matches. Check the [project notices](../NOTICE), the source tree and corresponding build scripts alongside the binary.

## Contributing a replacement

Choose a concrete behavior and its inputs. Record the source, revision, license and generator for each new dataset. For new rules, document the intended behavior, boundary cases and independent evidence used to implement it. A useful contribution can start with ordinary text and expected readings without supplying a proprietary file.

Compare pronunciations, accent, PCM and ECI positions with the accepted version. Record intentional improvements separately. Check that the old material is absent from both source inputs and packaged cores. Keep attribution for all data that remain. If the origin is unresolved, record that uncertainty even if the implementation passes every speech test.
