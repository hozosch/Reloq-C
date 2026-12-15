# Issue 81 release inventory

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
