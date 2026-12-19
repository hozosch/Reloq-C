# Issue 81 – Japanese development on ReLoq 2.6.0

The [December 19 development run](https://github.com/hozosch/Reloq-C/actions/runs/50502032402)
builds commit `41f99df25af036da2b9e1c9199eaee30fa7ab8ed`.
It combines the [published release](https://github.com/hozosch/Reloq-C/releases/tag/v2.6.0)
with the earlier [Japanese integration](JAPANESE-INTEGRATION-252.md),
[name and accent changes](JAPANESE-NAIST-ENDING-ACCENTS.md) and
[compound classes](JAPANESE-NAIST-COMPOUND-CLASSES.md).
The Windows development add-on identifies itself as 2.6.1-dev81.
The published version still uses the previous Japanese implementation.

## Comparison with 2.6.0

All five jobs passed, including regeneration, the sanitized lookup test,
the [ten-package inventory](ISSUE81-RELEASE-INVENTORY.md) and checks
against the Linux and NVDA binaries. Windows and Linux produced identical
JSON results after parsing. There were no unexpected differences. The
720 Japanese reading cases and 24 spelling cases matched. Expected changes
include long o and the handling of Window and Windows. In particular,
12 of 108 indexed audio results differ from the release. A separate
Linux check outside Japanese matched all 255 indexed PCM comparisons
across the other 16 dialects, including Central Catalan.

## Comparison with the previous development build

The reference here is the Linux library from the
[compound class run](https://github.com/hozosch/Reloq-C/actions/runs/50500848517).
The only change to the shared NOTICE was to preserve both sets of data
credits. The Japanese tables are unchanged. Of 128,587 isolated spellings
and 2,400 sampled contexts, 130,968 nonempty phoneme traces matched and
19 inputs were silent with identical offsets. All 672 indexed controls
and 28 SSML and repeat checks passed.

```sh
PYTHONPATH=nvda:tools python3 -B nvda/test_eci_japanese_252.py --previous previous/libreloq_eci.so --candidate candidate/libreloq_eci.so --all-words --jobs 6
```

## Remaining dependencies

Using the same 65 reference probes as the release inventory, the Linux
x64 development core matches 46 instead of 48 and the Windows x64 DLL
matches 47 instead of 49. The absent matches are the 61,254-byte Japanese
dictman sequence and its overlapping 16,566-byte English spelling tail.
These are overlapping probes, so the lengths must not be added.
No new match appeared. This check is limited to complete byte sequences
on these two platforms. The [remaining review](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81)
still includes the selection of spellings, accent and class overrides,
other language data and the shared engine.
