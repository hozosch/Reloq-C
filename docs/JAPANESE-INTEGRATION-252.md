# Issue 81 on the 2.5.2 code base

The [integration build](https://github.com/hozosch/Reloq-C/commit/cbc01cf4956405525e6b22f3f5a3e4bde6b5532e)
combines the 2.5.2 release and the Japanese work through
`749b6a74ada5bb3ec17ff93b994df1a94b3d2d73`. It keeps 2.5.2's SSML,
symbol and emoji handling and excludes the legacy XML scanner. There
are no planned changes to the earlier development pronunciations.
The x64 Windows test add-on is labelled 2.5.3-dev81. Its build refreshed
the community dictionaries at commit `a66a491b4add1c8044c8f102beccefb5c3522729`.
The [published package inventory](ISSUE81-RELEASE-INVENTORY.md) applies
to the existing 2.5.2 distribution.

## Comparison with the earlier Japanese development core

The [previous Linux x64 build](https://github.com/hozosch/Reloq-C/actions/runs/50412268383)
uses commit `9f65f11e1c87b6c92b020528a056f46d8098449e`. Only documentation
and the pitch measurement tool changed between that build and the
Japanese parent of the integration. Use the candidate from the
[Linux and NVDA build](https://github.com/hozosch/Reloq-C/actions/runs/50497134513).
Both cores must support long Japanese records. Do not pass an unmodified
release library to this inventory test.

```sh
python3 -B nvda/test_eci_japanese_252.py --previous previous/libreloq_eci.so --candidate candidate/libreloq_eci.so --all-words --jobs 6
```

The two Linux libraries produced 130,968 identical nonempty phoneme traces
across 128,587 isolated spellings and 2,400 sampled contexts. For the other
19 inputs both produced empty audio with both marks at the start.

For the 17 Katakana and mixed-script corrections, 12 Latin controls and
three names, 672 indexed PCM comparisons matched across seven sample rates.
Each item was checked alone, before の and before を. With SSML filtering
and both repeat flags enabled, 28 more checks on the candidate matched
the expected plain-text audio and offsets, including sentence punctuation
and a repeated emoji.

## Comparison with the published 2.5.2 core

The release comparison deliberately allows the recorded Window and
Windows differences. On Linux the JSON report matched the earlier
Japanese core's report against 2.5.2 byte for byte. All 614 repeat checks
and 228 pitch decline and language switch checks passed on Linux.

The first Windows check stopped while writing Japanese text to the
CP1252 console. The [UTF-8 replay](https://github.com/hozosch/Reloq-C/actions/runs/50497875661)
checked the same packaged DLL against the NVDA 2.5.2 DLL. Its report
matched Linux after newline normalization, with zero unexpected changes.
All 614 repeat checks passed on Windows as well. This tests the packaged
core outside the NVDA user interface. No listening test is implied.

## Remaining work

The [field counts](JAPANESE-ISSUE81-ENCODING.md#pitch-and-planner-defaults)
still include 1,112 inline readings and 20,476 explicit accents on
generated readings. The remaining explicit fields include 29,110 word
classes, 91,657 first flags and 38,182 second flags. These counts overlap.
Keep checking the sources of written forms, alternative order and accent
choices independently of speech compatibility. The package checks and
audio comparisons alone cannot establish redistribution rights.
