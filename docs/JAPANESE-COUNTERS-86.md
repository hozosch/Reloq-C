# Japanese counter joins in dev86

[Development build 2.7.1-dev86](https://github.com/hozosch/Reloq-C/actions/runs/51110946698)
at [42228d2](https://github.com/hozosch/Reloq-C/commit/42228d22a295328c794a1da1fec425680299723c)
continues the [dev85 number work](JAPANESE-NUMBERS-85.md) for
[issue 81](https://github.com/hozosch/Reloq-C/issues/81). GitHub provides
the [NVDA add-on](https://github.com/hozosch/Reloq-C/actions/runs/51110946698/artifacts/17570165987)
as a zipped build artifact. The published packages remain at 2.7.0.
The proposed release target for the completed issue is 3.0.0.

## Sources and rules

The [generator](../tools/generate_japanese_counters.py) takes the same 519
entries as dev85. The grammar still passes the one-based lookup index in
the phrase record. It now selects the rules attached to the matched
entry. The lookup and the reading share one immutable array. The join
does not borrow the dictionary search's scratch space.

The [word sets](../data/open_jtalk/njd_set_digit_rule_utf_8.h) are the
unchanged [Open JTalk UTF-8 digit rules](https://github.com/r9y9/open_jtalk/blob/462fc38e7520aa89e4d32b2611749208528c901e/src/njd_set_digit/njd_set_digit_rule_utf_8.h).
The generator verifies SHA-256
`b176ec4d0e28ae06ce927756a371dc39c7466be429e48bc39e8d07944b63f9c9`.
Only membership of the numerative word sets is read, at generation time.
See [NOTICE](../NOTICE) for Open JTalk and NAIST-JDIC attribution. The
[local policies](../tools/japanese_counter_rules.py) cover additional
spellings and compounds, reading-specific choices, exceptions and pitch
changes. A word can occur in more than one set. For example, 石 uses
the reading *koku* here, while 品 uses *shina*.

The [reader](../vendor/openevv61/rom/jajp/numread.c) inflects the end
of the numeral, changes the counter onset and assigns the accent of the
last group. For example, 本 gives *ippon*, *sanbon* and *roppon* after 1,
3 and 6. The distinction between 3回 (*sankai*) and 3階 (*sangai*) survives,
as does the accent difference between 1回 and 1階. Calendar forms include
4月 (*shigatsu*) and 4日 (*yokka*). The latter also preserves additional
endings as in 4日目. Serial digits retain their own sounds.

The private reader now reserves additional space after the numeral for
the counter. For example, 88880000 followed by 平方米 requires 16 plus
8 morae, exceeding the old 22-mora reading. The numeral itself retains
its original limit. Record sizes and subsequent offsets follow from the
field lengths, with space for the owner pointer on either word size.

## Accent sources

| Source of base accent | Entries |
| --- | ---: |
| NAIST compound policy on the same spelling | 352 |
| NAIST compound policy on another spelling | 18 |
| Month or language compound rule | 12 |
| Final mora of an ordinal | 3 |
| Initial mora when a tag is unavailable | 25 |
| Explicit compatibility value | 109 |
| Total | 519 |

The [109 exceptions](../tools/japanese_counter_accents.txt) preserve
observations of the last accent group after the serial digits 25. For
that context the counter keeps its ordinary reading and the reader
skips number-specific pitch changes. A flat group, the boundary and
positive positions within the counter are distinguished. The generator
rejects duplicate, unused, redundant or out-of-range overrides.
The exceptional number-dependent pitch groups are a separate
compatibility choice. They are keyed by spelling and, when needed,
the occurrence of the spelling. The 109 count only refers to base
accents. It excludes the separate accent and grammar fields of the
general Japanese dictionary.

The four marked compatibility readings for ｋΩ, ウォン, フィート and 呎
are unchanged. Their spelling in the input list, the counter inventory
and its order, the selection of matching sources, local rules and
compatibility choices still need review.

## Verification

All five GitHub jobs passed, including the inventory comparison of the
ten published packages. The [Windows job](https://github.com/hozosch/Reloq-C/actions/runs/51110946698/job/157834504888)
extracted the two NVDA DLLs from the actual packages. All 348 comparisons
of number audio and ECI positions with 2.7.0 were byte-identical.
Both Windows and Linux also passed 661 repetition tests in 17 dialects.

The native comparison with 2.7.0 used address and undefined behavior
sanitizers on the candidate. It checked all 65,536 byte pairs, 55,971
number inputs, 787 counter lookup keys and **171,270 joins**. Each of the
519 entries was tested in 330 contexts including serial readings, large
units, ranges and multi-digit quantities. Comparisons include source
lengths, accent positions and mora sequences. Additional fixtures check
specific kana and the three long number cases independently. The clean
rebuild reproduced all five generated Japanese tables from their declared
inputs without access to the previous dictionaries.

On Linux x64 the 116 quick examples in all three number modes matched
2.7.0 and dev85. A separate comparison used all 517 spellings with
1 through 9, 10, 100, 1,000 and 10,000 in each mode. All **20,163**
utterances matched both baselines in PCM bytes and ECI index positions.
The full comparison with dev85 matched 130,968 phoneme traces and
confirmed 19 silent inputs across 128,587 spellings and 2,400 sentence
contexts. Another 672 indexed audio comparisons and 28 SSML and repeat
checks passed. The [cross-dialect checks](JAPANESE-INTEGRATION-270.md#additional-checks-against-270)
matched 2.7.0 on all 1,020 inputs. The separate comparison of Latin
and width handling with 2.7.0 retained the dev85 result counts.

A local Linux x64 timing check alternated which engine ran first across
1,536 pairs of utterances after four warm-up rounds. Median time to
first PCM was 0.272 ms for dev85 and 0.278 ms for dev86. Median paired
change was +0.004 ms. Device playback and screen reader queues are
outside this measurement.

## Remaining dependencies

Both the 2,080-byte counter join block and the 652-byte inflection
and accent block matched the 2.7.0 and dev85 Linux builds. Neither
full sequence is present in the new Linux core or NVDA DLL. Together
with the seven [previous blocks](JAPANESE-NUMBERS-85.md#exact-binary-checks)
the fingerprint test now covers nine sequences totaling 9,236 bytes.
This measures the historical blocks only. It does not measure binary
size savings or establish rights to redistribute the engine.

The retained 18,376-byte grammar array contains 13,232 bytes for two
function-word dictionaries, 3,440 for links, penalties and phrase vectors,
264 also present in the separate accent table, 720 for word classes and
720 for phrase data. All five ranges still match the 2.7.0 reference.
See the [function-word experiment](JAPANESE-FUNCTION-WORDS-86.md) and
the [wider issue 81 inventory](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81).
Number segmentation, normalization, other reading paths and selection
of candidates also remain under review.

## Local reproduction

Use the [workflow](../.github/workflows/japanese-integration-270.yml)
for the pinned CSV and release sources. Put the 2.7.0 and dev85 Linux
libraries under release and previous respectively.

```sh
make -C eci -j4 libreloq_eci.so PROVIDER_LTO=-flto=4
lib=eci/libreloq_eci.so
release=release/libreloq_eci.so
previous=previous/libreloq_eci.so
python3 -B tools/generate_japanese_counters.py naist.csv --check
python3 -B tests/test_japanese_native_rebuild.py naist.csv
python3 -B tests/test_japanese_numbers.py --reference-source release-source --naist naist.csv --sanitize
python3 -B tests/test_japanese_numbers.py --release "$release" --candidate "$lib" --previous "$previous"
python3 -B tests/test_japanese_numbers.py --release "$release" --candidate "$lib" --previous "$previous" --all-counters naist.csv
python3 -B tests/check_legacy_japanese_numbers_absent.py --expect-present "$release"
python3 -B tests/check_legacy_japanese_numbers_absent.py "$lib"
python3 -B tools/audit_issue81_payloads.py --reference-source release-source "$release" "$previous" "$lib"
python3 -B nvda/test_eci_japanese_252.py --previous "$previous" --candidate "$lib" --all-words --jobs 4
```
