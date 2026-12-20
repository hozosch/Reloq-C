# Issue 81 – Japanese planner flags on ReLoq 2.6.2

The [development build](https://github.com/hozosch/Reloq-C/actions/runs/50548585241)
combines the [previous Japanese work](JAPANESE-INTEGRATION-260.md)
with the changes through [2.6.2](https://github.com/hozosch/Reloq-C/releases/tag/v2.6.2).
The candidate commit is `cc3c0a1056ae23ab6e2fd732783948b1324ecb21`.
The Windows add-on uses the development version 2.6.3-dev81.

## How the offline generator uses NAIST

A final 市 (shi) in a place name can supply a planner default. 市 read
as ichi, the last character of a larger component such as 都市, and 市
followed by more text are excluded. The same test of spelling, reading and
class applies to 区, 郡, 県, 町 and 村. For 町 read as chō, the preceding
component can distinguish a common noun from a proper name. Two-character
words are excluded from these compound rules.

There are separate rules for 港, 性 and 化, including the distinction
between a noun and a verbal noun suffix. A single geographical entry can
also use its script as a cue. These are proposals for two planner bytes.
Each disagreement retains the previous explicit value, including zero.
The unrestricted inventory experiment still uses the previous defaults.

## Counted across 135,640 linked reading slots

| Values from the generated profile | Previous | Gained | Lost | Current |
| --- | ---: | ---: | ---: | ---: |
| First flag | 45,081 | 2,470 | 165 | 47,386 |
| Second flag | 98,563 | 2,261 | 375 | 100,449 |
| Both flags | 37,982 | 3,586 | 61 | 41,507 |
| Both flags, class and accent | 28,165 | 3,213 | 51 | 31,327 |

These rows overlap. The net reduction is 4,191 individual flag overrides.
The selection file with 132,105 recipes is byte-identical to the previous
version. Changed proposals affect 4,809 slots across 4,792 spellings.
The spelling index and profile table together use 9,082 fewer bytes of
generated C source. The compatibility file shrank by 21,023 bytes.

## Verification

The sanitized lookup test checked 136,733 ordered slots and 329,223
missing or empty lookups. The clean rebuild reproduced all three
generated tables without access to the historical word banks. The
separate migration from the pinned 2.6.2 reference reproduced the same
files. The [release inventory](ISSUE81-RELEASE-INVENTORY.md#262) covers
the ten published packages.

Windows and Linux produced identical results in 4,838 checks per platform
against 2.6.2. There were no unexpected differences. All 720 Japanese
reading controls and 24 spelling controls matched. As in the previous
integration, 12 of 108 indexed audio results differ from the published
release, including the accepted changes to the long o in Window and
Windows. Both the 61,254-byte Japanese dictman sequence and its overlapping
16,566-byte English spelling tail were present in the two published x64
cores and absent from the two development cores. This check covers only
the two complete sequences.

On Linux, all 240 indexed comparisons outside Japanese matched 2.6.2
across the other 16 dialects, three number modes and five inputs. An
additional check covered the number modes and fragment boundaries in
all 17 dialects, including Japanese.

## Comparison with the previous development core

Across all 128,587 spellings and 2,400 additional contexts, 130,968
nonempty phoneme traces matched. The remaining 19 inputs were silent in
both builds with identical offsets. All 672 indexed controls covering
seven sample rates matched, including Chicago, Windows, CyberAgent,
achieve and Liverpool. All 28 SSML and repetition checks passed.

For all 4,792 affected spellings, the isolated form and the two
contexts with の音です。 and を使います。 gave 14,376 identical audio
buffers with identical start and end indices. None were silent.

To reproduce the focused test, put the earlier `japanese_words.inc` and
`reloq_japanese_naist.inc` from commit
`001c7829ef694958ac342f2297bea0c90e4c0929` in previous/ next to the Linux
library from the [previous run](https://github.com/hozosch/Reloq-C/actions/runs/50502032402).
Put the current Linux library in candidate/. Compare the actual proposals
even when both versions store an override. The numeric pool indices can
differ when the generator reorders shared records.

```sh
PYTHONPATH=nvda:tools python3 -B nvda/test_eci_japanese_252.py --previous previous/libreloq_eci.so --candidate candidate/libreloq_eci.so --all-words --jobs 6
PYTHONPATH=nvda:tools python3 -B - <<'PY'
from pathlib import Path
import audit_japanese_native_sources as source
from compare_japanese_native import compare_part

def profiles(folder):
    source.POOL = folder / 'reloq_japanese_naist.inc'
    traits = source.profiles()
    for word, link in source.records(folder / 'japanese_words.inc'):
        yield word, traits[link[:2]] if link else b''

changed = set()
pairs = zip(profiles(Path('previous')), profiles(source.JP), strict=True)
for (word, a), (other, b) in pairs:
    assert word == other and a[2:] == b[2:]
    if a != b:
        changed.add(word)
assert len(changed) == 4792
assert compare_part(Path('previous/libreloq_eci.so'),
                    Path('candidate/libreloq_eci.so'), changed) == (14376, 0)
PY
```

## Remaining dependencies

The spelling inventory and reading order are still selected for
compatibility. There are 1,093 inline pronunciations. Linked readings
still use 19,161 retained accents, 27,752 explicit classes and 88,254
and 35,191 explicit first and second flags. Generating every field of a
slot does not establish independent selection of the word. The
[broader review](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81)
also includes the Latin key list, shared engine and other language data.

## Follow-up

The [verb, compound and name updates](JAPANESE-NAIST-VERB-ACCENTS.md)
build on this baseline. They also extend the comparison to profile changes
that keep the same override mask.
