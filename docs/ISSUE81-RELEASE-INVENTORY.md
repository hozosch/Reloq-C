# Issue 81 release inventory

For current development builds see the [provenance review](ISSUE81-PROVENANCE.md)
and its instructions for auditing an individual package.

This is a baseline for the published packages, separate from the
[Japanese development branch results](JAPANESE-ISSUE81-ENCODING.md).
It compares complete byte sequences from selected arrays with the native
files that were shipped. It does not determine which code runs, count
physical copies, or establish the right to redistribute a file. See the
[provider notice](../vendor/openevv61/NOTICE) for the source distinctions.

## Published files checked

The [2.4.2 release](https://github.com/hozosch/Reloq-C/releases/tag/v2.4.2)
updated the three add-ons. The other five files are from
[2.4.1](https://github.com/hozosch/Reloq-C/releases/tag/v2.4.1).
The eight package hashes matched the published SHA-256 digests.

| Package | Native files checked | Language sequences | XML scanner arrays | Klatt arrays |
| --- | ---: | ---: | ---: | ---: |
| 2.4.2 Windows x64 add-on | 1 | 45/45 | 8/8 | 1/9 |
| 2.4.2 Linux x64 and arm64 add-ons | 2 | 45/45 | 0/8 | 0/9 |
| 2.4.1 Windows SAPI5 x86 and x64 | 2 | 45/45 | 8/8 | 1/9 |
| 2.4.1 Android x86_64 and arm64 | 2 | 45/45 | 0/8 | 0/9 |
| 2.4.1 Linux x64 and arm64 standalone | 4 | 45/45 | 0/8 | 0/9 |

Counts in the last three columns apply to **each** native file in that
row. The eleven files have eight distinct hashes. Each Linux add-on core
matches the standalone ECI library for its architecture. Both standalone
packages also contain an sd_reloq executable. The SAPI5 x64 core matches
the Windows add-on DLL byte for byte. The pinned installer is read offline.
There is no second packaged copy to cross-check the x86 DLL extraction.
This check excludes the SAPI adapter, platform wrappers, source archives
and dictionaries shipped outside the selected native files.

## Interpreting the matches

- All eleven contain the 61,254-byte Japanese dictman block, including
  its 16,566-byte English spelling tail, and the 1,981,690-byte Chinese
  string block. The English tail overlaps the full block. The work on
  Japanese since 2.4.2 is measured separately.
- The language sample covers set_table, act_table, setent_store and
  actent_store of at least 64 bytes in the delta_sets C sources. There are
  53 labels in 14 directories and 45 distinct sequences totaling 1,480,044
  bytes before accounting for any overlap. The Spanish pair and Chinese
  pair each share four identical sequences. [Greek](../vendor/openevv61/lang/elgr61/delta_lang_elgr61.c)
  shares Castilian tables. These counts are a sample of the data to review.
- Excluding the Japanese directory leaves **44 distinct sequences**
  (1,478,428 bytes) under 13 other directories. These cover German, both
  English variants, both Spanish variants, Finnish, both French variants,
  Italian, Korean, Brazilian Portuguese and both Chinese variants.
  The Chinese string block above is additional. The provider notice
  describes the origins of the language modules, including those in
  sections 0.2.147 and 0.2.148. For each input, record its source and
  applicable permission or track an independent replacement. A raw match
  does not imply a separate rewrite is required for every table.
- All eight XML tables were found in the Windows cores. A Linux-only
  comparison would miss this dependency in the shipped Windows files.
  Check the Windows build inputs and the supported XML paths before
  removing or replacing the scanner. Verify both Windows architectures.
- The only Klatt match is a 40-byte sequence also present in the
  [fixed-point helper](../eci/reloq_eci_fixed_math.c). All twenty values
  equal `round(16384 * 2**(n/20))` for n from 0 to 19. This match alone
  cannot establish that the original renderer is linked. No complete
  match was found for the eight other selected tables.

A missing match can reflect optimization, a different representation or
linker removal. Review source inputs and attribution even when a sequence
is absent. The candidate audit should be repeated on each target before
making any claim about a new release.

## Reproduce the baseline

Place the eight unmodified files named in the
[package manifest](../tools/issue81_release_sha256.json) in one directory.
Use a separate source checkout at `e044d54aa0b45bdbc3fc3ae6ac69f3d03171d65e`
(2.4.2) as release-source. The selected source tables also match 2.4.1.
From this branch run the following with Python 3.

```sh
python3 -B tools/audit_issue81_releases.py --reference-source release-source packages > inventory.json
diff -u docs/issue81-release-inventory.json inventory.json
```

The [inventory](issue81-release-inventory.json) maps package members to
image hashes and source sequences to labels, lengths and hashes.
Each image matches the union of common_matches and its own entry in
additional_matches, if present. The tool verifies both the probe set
and archive digests. It is specific to these files. For comparisons of
Japanese development builds use [the core audit](../tools/audit_issue81_payloads.py).

## Apple development packages

The [Apple build before dictionary support](https://github.com/hozosch/Reloq-C/actions/runs/50134799676)
at `708c429a7bd00acb0dacf2da19fb5b12737ce310` produced the
`reloq-apple-apps` Actions archive with SHA-256
`0c8ec6ac784322afc1ab2a7184b944fe66282c2d32acdb308e7ba181ee82c625`.

The [build with dictionary support](https://github.com/hozosch/Reloq-C/actions/runs/50147934942)
at `94c38478285dde546693c132b46c8719f6765afd` produced archive SHA-256
`acaff029d3401ca3d7710246a25c289036d52a76a530b09346abf84bb8aecad9`.
The separate community resources in the two apps and extensions
were checked against their manifests at
[revision 6150b68](https://github.com/eigencrow/IBMTTSDictionaries/commit/6150b6817c69e4497c6856f26c23b8f581494ca1).

These are development artifacts outside the published baseline. Both
executables (the app and its speech provider) were checked separately
for macOS x86_64, macOS arm64 and iOS arm64. Each of the six images per build
contains 45/45 language sequences, both overlapping Japanese probes
and the entire Chinese string probe. None contains a complete match
for any of the eight XML or nine Klatt probes. These Apple builds use
the release Japanese code. Track the newer Japanese work separately.
The scan excludes dictionary resources, notices and project files.

To repeat the scan, keep the full Actions ZIP with its nested macOS
archive and iOS IPA. Use the same reference checkout as above.

```sh
python3 -B tools/audit_issue81_apple.py --reference-source release-source reloq-apple-apps.zip > apple-inventory.json
```

Check the reported archive SHA-256 against the matching build. The
script checks the reference probe fingerprint and architecture sets.
Each result includes the slice digest and the matched sequence digests
for cross-reference with the published inventory.

## 2.5.0 rebuild of December 18, 2026

The [published source](https://github.com/hozosch/Reloq-C/commit/48bc66295084979a028375eec2deb771cf20a3c3)
identifies build 1797593660. The [updated inventory](issue81-release-250.json)
uses the same 65 source sequences as the original inventory. Their hashes
and labels are in the earlier [probe list](issue81-release-inventory.json).
The checks covered all ten release downloads and 17 native images, including
the Apple apps and their speech extensions separately for each architecture.
Fourteen images had distinct SHA-256 digests. The SAPI x64 core matched
the NVDA DLL. Both Linda libraries matched the corresponding Linux builds.

* All 17 images matched the 45 language sequences, the Chinese string
  block and both overlapping Japanese probes. These are the released
  Japanese components. The experimental replacements are on this branch.
* None matched any of the eight XML scanner arrays. The [published native
  makefile](https://github.com/hozosch/Reloq-C/blob/48bc66295084979a028375eec2deb771cf20a3c3/vendor/openevv61/Makefile.native)
  now excludes the four scanner and parser sources. The XML source files
  still exist in the source checkout.
* The only other match was the same 40-byte fixed-point sequence
  (klatt_fxl2) in the three Windows cores. The twenty values can all be
  computed from the formula given above. This test cannot identify which
  implementation supplied that sequence.

For a repeat run, put the ten files from this exact rebuild in packages250.
Keep the unmodified 2.4.2 source checkout as the probe reference. Use the
manifest of the published commit since the version number alone does not
distinguish the two builds. The script pins its SHA-256, checks each
package before reading it and never executes the Windows installer.

```sh
git show 48bc66295084979a028375eec2deb771cf20a3c3:.github/release.json > manifest250.json
python3 -B tools/audit_issue81_250.py --reference-source release-source --manifest manifest250.json packages250 > inventory250.json
diff -u docs/issue81-release-250.json inventory250.json
```

## 2.5.1 on December 18, 2026

The [2.5.1 manifest](https://github.com/hozosch/Reloq-C/blob/21aaadbe1a72bc22b8989ae2e9a54390e102d601/.github/release.json)
identifies build 1797608614. The [2.5.1 inventory](issue81-release-251.json)
covers all ten packages. All 17 native images changed from the 2.5.0
rebuild. They have 14 distinct hashes. The x64 SAPI and NVDA cores
match, as do the Linux libraries and the corresponding Linda libraries
on both architectures.

The same 48 of the 65 probes match in all 17 images. These include the
45 language sequences, both overlapping Japanese probes and the Chinese
string block. The Windows cores also contain the previously described
40-byte sequence. No complete XML scanner array matches. These checks
track selected data in the distributed binaries. They do not measure how
the SSML option handles any particular input. The Japanese replacements
on this branch are separate from the published build.

The audit checks the pinned manifest and package hashes. The Windows
installer layout changed in 2.5.1. The reader verifies the decoded stream
size and DLL boundaries, then checks the x64 result against the NVDA DLL.
The x86 result still has no separate package for cross-checking. Repeating
the 2.5.0 audit with this reader reproduced its JSON file byte for byte.

```sh
git show 21aaadbe1a72bc22b8989ae2e9a54390e102d601:.github/release.json > manifest251.json
python3 -B tools/audit_issue81_250.py --reference-source release-source --manifest manifest251.json packages251 > inventory251.json
diff -u docs/issue81-release-251.json inventory251.json
```

## 2.5.2 on December 19, 2026

The [2.5.2 manifest](https://github.com/hozosch/Reloq-C/blob/c296e0b83a7b2b47b94387e8ecb2c15d36b2f880/.github/release.json)
identifies build 1797686117. The [inventory](issue81-release-252.json)
covers all ten packages. The 17 native images have 14 distinct hashes,
none shared with 2.5.1. As before, the x64 SAPI and NVDA cores match,
and the two Linux libraries match the respective Linda cores.

All 17 images match the same 48 of 65 probes as in 2.5.1. These are 45
language sequences, two overlapping Japanese probes and the Chinese
string block. Only the three Windows images also match the 40-byte
Klatt sequence discussed above. No complete XML scanner array matches.
The [Japanese integration tests](JAPANESE-INTEGRATION-252.md) cover
a separate development build.

To reproduce the inventory, use the unmodified probe checkout at
`e044d54aa0b45bdbc3fc3ae6ac69f3d03171d65e` as release-source and put
the ten published files in packages252.

```sh
git show c296e0b83a7b2b47b94387e8ecb2c15d36b2f880:.github/release.json > manifest252.json
python3 -B tools/audit_issue81_250.py --reference-source release-source --manifest manifest252.json packages252 > inventory252.json
diff -u docs/issue81-release-252.json inventory252.json
```

## 2.6.0 on December 19, 2026

The [2.6.0 manifest](https://github.com/hozosch/Reloq-C/blob/a1aea0ca603e64327078f2121f97a888234a3cca/.github/release.json)
identifies build 1797690435. The [inventory](issue81-release-260.json)
covers all ten packages. The 17 native images have 14 distinct hashes,
none shared with 2.5.2. The x64 SAPI and NVDA cores match and both
Linux cores match the respective Linda cores. The build used community
dictionary revision `a66a491b4add1c8044c8f102beccefb5c3522729`.

The same 48 of 65 probes as in 2.5.2 match all images. The additional
40-byte Klatt sequence still matches only the three Windows images.
No complete XML scanner array matches. These checks use the 2.4.2
probes, which do not cover the new Catalan FestCat and CLDR inputs.
See [NOTICE](../NOTICE) for those sources. The Japanese development
changes are separate from the published release.

Use the same unmodified release-source as above. Put the ten files
from [2.6.0](https://github.com/hozosch/Reloq-C/releases/tag/v2.6.0)
in packages260.

```sh
git show a1aea0ca603e64327078f2121f97a888234a3cca:.github/release.json > manifest260.json
python3 -B tools/audit_issue81_250.py --reference-source release-source --manifest manifest260.json packages260 > inventory260.json
diff -u docs/issue81-release-260.json inventory260.json
```

## 2.6.2

The [2.6.2 manifest](https://github.com/hozosch/Reloq-C/blob/77eec00fb6de708a4f5a87135cf08d11d5585dc0/.github/release.json)
identifies build 1797710559. The [inventory](issue81-release-262.json)
covers all ten packages. The 17 native images have 14 distinct hashes,
none shared with 2.6.0. All images match the same 48 probes as in 2.6.0.
The three Windows images have the same additional Klatt match.
The community dictionary revision is still
`a66a491b4add1c8044c8f102beccefb5c3522729`.

Put the ten [published packages](https://github.com/hozosch/Reloq-C/releases/tag/v2.6.2)
in packages262. The unmodified 2.6.2 checkout supplies the same 65 probe
sequences as 2.4.2. The audit checks the probe set and all package hashes.

```sh
git show 77eec00fb6de708a4f5a87135cf08d11d5585dc0:.github/release.json > manifest262.json
python3 -B tools/audit_issue81_250.py --reference-source release-source --manifest manifest262.json packages262 > inventory262.json
diff -u docs/issue81-release-262.json inventory262.json
```

## 2.7.0

The [2.7.0 manifest](https://github.com/hozosch/Reloq-C/blob/d402d1693b382d42a275b49edc0364129a01d129/.github/release.json)
identifies build 1797942200. The [inventory](issue81-release-270.json)
covers the ten published packages and their 17 native images. Their 14
distinct hashes are all new since 2.6.2. The same 48 of the 65 distinct
probes match every image. The three Windows images have the same additional
Klatt match as before. The dictionary revision is
`d88c60a63d3b7be751739153a6dbb30c991d70c3`.

Use an unmodified 2.7.0 checkout in release-source and the ten
[release assets](https://github.com/hozosch/Reloq-C/releases/tag/v2.7.0)
in packages270. The script checks the manifest, package sizes and hashes,
the probe set and the decoded x64 SAPI library against the NVDA library.

```sh
git show d402d1693b382d42a275b49edc0364129a01d129:.github/release.json > manifest270.json
python3 -B tools/audit_issue81_250.py --reference-source release-source --manifest manifest270.json packages270 > inventory270.json
diff -u docs/issue81-release-270.json inventory270.json
```

## 3.0 development, dev6

The upstream notice identifies two extracted C data files for the former
XML scanner and Klatt renderer. They remained in the source checkout after
the normal builds stopped using them. Both files have now been removed
from the development tree. Earlier commits and release archives are
unchanged. Only the optional full-provider comparison needs an external
historical checkout. See the [provider notes](../vendor/openevv61/README-ReLoq.md).

The binary guard uses the digest and byte count of each complete sequence
from the historical inventory. A four-byte search key locates possible
starts. The verifier checks the full digest, including at unaligned
positions. The audit job tests each detector with an intact block and a
one-byte difference, using only the separate 2.7.0 checkout. The eight XML
and eight renderer tables include no samples from the independent Q14
helper described above. This is a source cleanup and a check for exact
copies. It cannot certify independence of language rules or word lists.

The pronunciation check compares phonemes, PCM and ECI indices at 8, 16
and 48 kHz on Linux and Windows. It covers German compounds, numbers and
word transitions, both English and French variants and Japanese. The
development comparison includes approved changes to Japanese Latin
readings that differ from 2.7.0. No recording or phoneme transcript from
a reference library is shipped with these fixtures.

```sh
python3 -B tests/check_legacy_xml_absent.py --reference-source release-source
python3 -B tests/check_legacy_xml_absent.py eci/libreloq_eci.so --archive vendor/openevv61/build/release/libreloq61.a
python3 -B tests/test_eci_pronunciation_compat.py --release previous/libreloq_eci.so --candidate eci/libreloq_eci.so
python3 -B tests/test_eci_pronunciation_compat.py --release dev5/libreloq_eci.so --candidate eci/libreloq_eci.so --development
```
